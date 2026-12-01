"""Exercise real PostgreSQL lock overlap and read independently committed state."""

import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from queue import Queue
from threading import Event
from time import monotonic

import pytest
from sqlalchemy.exc import DBAPIError

from .fixtures import (
    PROJECT_INPUTS,
    add_expense,
    approval_fixture,
    approved_total,
    audit_count,
    call,
    execute,
    fixture_id,
    leader,
)


@pytest.fixture
def invoke():
    return call


def writer_pid(connection):
    connection.exec_driver_sql("SET LOCAL lock_timeout = '8s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
    assert connection.exec_driver_sql("SHOW transaction_isolation").scalar_one() == "read committed"
    return connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()


def observe_blocker(observer, first_pid, second_pid, contender):
    poll = Event()
    deadline = monotonic() + 5
    while monotonic() < deadline:
        blockers = execute(observer, "SELECT pg_blocking_pids(:pid)", pid=second_pid).scalar_one()
        if first_pid in blockers:
            return blockers
        if contender.done():
            pytest.fail(f"Contender finished before waiting: {contender.result()}")
        poll.wait(0.015)
    pytest.fail(f"Backend {second_pid} did not wait for backend {first_pid}")


def race(engine, *, scenario, first, second, rejected, constraint=None, inspect, after_overlap=None):
    waiting_pid = Queue(maxsize=1)

    def run_contender():
        with engine.connect() as connection:
            try:
                with connection.begin():
                    waiting_pid.put(writer_pid(connection))
                    return {"out": second(connection), "result": "committed"}
            except DBAPIError as failure:
                return {
                    "result": "rolled_back",
                    "sqlstate": failure.orig.sqlstate,
                    "constraint": failure.orig.diag.constraint_name,
                }

    with ThreadPoolExecutor(max_workers=1) as executor:
        with engine.connect() as observer, engine.connect() as first_connection:
            with first_connection.begin():
                first_pid = writer_pid(first_connection)
                first_output = first(first_connection)
                contender = executor.submit(run_contender)
                second_pid = waiting_pid.get(timeout=5)
                observer_pid = observer.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
                assert len({first_pid, second_pid, observer_pid}) == 3
                blockers = observe_blocker(observer, first_pid, second_pid, contender)
                if after_overlap is not None:
                    after_overlap(first_connection)
            second_outcome = contender.result(timeout=12)
            observer.rollback()
            with observer.begin():
                final_state = inspect(observer, first_output)

    assert second_outcome == {"result": "rolled_back", "sqlstate": rejected, "constraint": constraint}
    print("RH006_RACE " + json.dumps({
        "scenario": scenario,
        "transaction_a": {"pid": first_pid, "result": "committed", "out": first_output},
        "transaction_b": {"pid": second_pid, **second_outcome},
        "overlap": {"observer_pid": observer_pid, "b_blocked_by": blockers},
        "committed_state": final_state,
    }, sort_keys=True, default=str))


def application_fixture(connection, manifest):
    return (
        fixture_id(connection, manifest, "application_ready", "project_id"),
        fixture_id(connection, manifest, "application_ready", "opportunity_id"),
        fixture_id(connection, manifest, "application_ready", "leader_id"),
    )


def close_opportunity(connection, opportunity):
    return dict(execute(connection, """
        UPDATE public.opportunities SET status = 'closed' WHERE id = :o RETURNING status
    """, o=opportunity).mappings().one())


def synthetic_project_count(connection):
    return execute(connection, "SELECT count(*) FROM public.projects WHERE title = :title",
                   title=PROJECT_INPUTS["title"]).scalar_one()


def applications_for(connection, project):
    return execute(connection, """
        SELECT id, status FROM public.applications WHERE project_id = :p
    """, p=project).all()


def test_opportunity_close_blocks_linked_project_creation(seeded, invoke):
    engine, manifest = seeded
    with engine.connect() as connection:
        _, opportunity, _ = application_fixture(connection, manifest)
        actor = fixture_id(connection, manifest, "project_creator", "user_id")
    params = PROJECT_INPUTS | {"opportunity_id": opportunity, "independent_team_limit": None}

    def inspect(connection, _):
        status = execute(connection, "SELECT status FROM public.opportunities WHERE id = :o", o=opportunity).scalar_one()
        projects = synthetic_project_count(connection)
        audits = audit_count(connection)
        assert (status, projects, audits) == ("closed", 0, 0)
        return {"opportunity_status": status, "created_projects": projects, "audit_events": audits}

    race(engine, scenario="opportunity_close_vs_project_creation",
         first=lambda c: close_opportunity(c, opportunity),
         second=lambda c: invoke(c, "sp_create_project", actor, **params),
         rejected="P2001", constraint="rh006_project_window", inspect=inspect)


def test_duplicate_application_submission(seeded, invoke):
    engine, manifest = seeded
    with engine.connect() as connection:
        project, _, actor = application_fixture(connection, manifest)

    def submit(connection):
        return invoke(connection, "sp_submit_application", actor, project_id=project)

    def inspect(connection, first_output):
        applications = applications_for(connection, project)
        audits = audit_count(connection, "application_submitted")
        assert applications == [(first_output["application_id"], "submitted")]
        assert audits == audit_count(connection) == 1
        return {"applications": len(applications), "status": applications[0].status, "audit_events": audits}

    race(engine, scenario="duplicate_application", first=submit, second=submit,
         rejected="23505", constraint="uq_applications_project_id_opportunity_id", inspect=inspect)


def test_opportunity_close_blocks_application_admission(seeded, invoke):
    engine, manifest = seeded
    with engine.connect() as connection:
        project, opportunity, actor = application_fixture(connection, manifest)

    def inspect(connection, _):
        status = execute(connection, "SELECT status FROM public.opportunities WHERE id = :o", o=opportunity).scalar_one()
        applications = applications_for(connection, project)
        audits = audit_count(connection)
        assert (status, applications, audits) == ("closed", [], 0)
        return {"opportunity_status": status, "applications": len(applications), "audit_events": audits}

    race(engine, scenario="opportunity_close_vs_application",
         first=lambda c: close_opportunity(c, opportunity),
         second=lambda c: invoke(c, "sp_submit_application", actor, project_id=project),
         rejected="P2001", constraint="rh006_application_window", inspect=inspect)


def test_competing_candidates_for_final_team_slot(seeded, invoke):
    engine, manifest = seeded
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "spare_team", "project_id")
        candidate_a = fixture_id(connection, manifest, "spare_team", "candidate_id")
        actor = leader(connection, project)
        candidate_b = execute(connection, """
            SELECT u.id FROM public.users u JOIN public.user_roles ur ON ur.user_id = u.id
            JOIN public.roles r ON r.id = ur.role_id
            WHERE u.is_active AND r.code = 'student' AND u.id <> :first
              AND NOT EXISTS (
                  SELECT 1 FROM public.project_members pm WHERE pm.project_id = :p AND pm.user_id = u.id
              )
            ORDER BY u.email LIMIT 1
        """, p=project, first=candidate_a).scalar_one()
        count = manifest["fixtures"]["spare_team"]["active_members"]
        execute(connection, """
            UPDATE public.opportunities SET max_team_size = :limit
            WHERE id = (SELECT opportunity_id FROM public.projects WHERE id = :p)
        """, limit=count + 1, p=project)

    def add_member(connection, candidate):
        return invoke(connection, "sp_add_project_member", actor, project_id=project, candidate_id=candidate)

    def inspect(connection, first_output):
        members = execute(connection, """
            SELECT user_id FROM public.project_members WHERE project_id = :p AND ended_at IS NULL
        """, p=project).scalars().all()
        audits = audit_count(connection, "member_added")
        capacity = execute(connection, """
            SELECT o.max_team_size FROM public.opportunities o JOIN public.projects p ON p.opportunity_id = o.id
            WHERE p.id = :p
        """, p=project).scalar_one()
        assert first_output == {"member_user_id": candidate_a}
        assert candidate_a in members and candidate_b not in members
        assert len(members) == capacity == count + 1
        assert audits == audit_count(connection) == 1
        return {"active_members": len(members), "capacity": capacity, "second_candidate_added": False, "audit_events": audits}

    race(engine, scenario="final_team_slot",
         first=lambda c: add_member(c, candidate_a), second=lambda c: add_member(c, candidate_b),
         rejected="P2001", constraint="rh004_team_capacity", inspect=inspect)


def test_competing_task_updates_with_same_expected_state(seeded, invoke):
    engine, manifest = seeded
    with engine.connect() as connection:
        task = fixture_id(connection, manifest, "task_update", "task_id")
        project = execute(connection, "SELECT project_id FROM public.tasks WHERE id = :t", t=task).scalar_one()
        actor = leader(connection, project)

    def update(connection, status):
        return invoke(connection, "sp_update_task_status", actor, task_id=task, expected_status="todo", new_status=status)

    def inspect(connection, first_output):
        state = execute(connection, "SELECT status, completed_at FROM public.tasks WHERE id = :t", t=task).one()
        audits = audit_count(connection, "task_status_changed")
        assert first_output == {"applied_status": "in_progress"}
        assert state == ("in_progress", None)
        assert audits == audit_count(connection) == 1
        return {"status": state.status, "completed_at": state.completed_at, "audit_events": audits}

    race(engine, scenario="same_expected_task_status",
         first=lambda c: update(c, "in_progress"), second=lambda c: update(c, "done"),
         rejected="P2001", constraint="rh006_stale_task_status", inspect=inspect)


@pytest.mark.parametrize("duplicate", [True, False], ids=["duplicate", "shared-budget"])
def test_competing_expense_approvals(seeded, duplicate, invoke):
    engine, manifest = seeded
    with engine.begin() as connection:
        finance = approval_fixture(connection, manifest)
        first = finance["expense"]
        second = first
        if not duplicate:
            requester = execute(connection, "SELECT requester_id FROM public.expenses WHERE id = :e", e=first).scalar_one()
            second = add_expense(connection, finance["budget"], requester, Decimal("25.00"))
        assert approved_total(connection, finance["budget"]) == Decimal("57.75")

    def approve(connection, expense):
        return invoke(connection, "sp_approve_expense", finance["actor"], expense_id=expense)

    def inspect(connection, first_output):
        decision = execute(connection, """
            SELECT status, decided_by, decided_at IS NOT NULL AS has_decision FROM public.expenses WHERE id = :e
        """, e=first).one()
        second_status, second_decider, second_decided_at = execute(connection, """
            SELECT status, decided_by, decided_at FROM public.expenses WHERE id = :e
        """, e=second).one()
        total = approved_total(connection, finance["budget"])
        audits = audit_count(connection, "expense_approved")
        assert first_output == {"expense_status": "approved", "remaining_amount": Decimal("22.25")}
        assert decision == ("approved", finance["actor"], True)
        if not duplicate:
            assert (second_status, second_decider, second_decided_at) == ("pending", None, None)
        assert total == Decimal("77.75")
        assert audits == audit_count(connection) == 1
        return {"first_expense_status": decision.status, "contended_expense_status": second_status,
                "approved_total": total, "audit_events": audits}

    if duplicate:
        scenario, constraint = "duplicate_expense_approval", "rh006_expense_state"
    else:
        scenario, constraint = "shared_budget_overflow", "rh006_expense_insufficient_budget"
    race(engine, scenario=scenario, first=lambda c: approve(c, first), second=lambda c: approve(c, second),
         rejected="P2001", constraint=constraint, inspect=inspect)


def test_actor_deactivation_while_application_waits(seeded, invoke):
    engine, manifest = seeded
    with engine.connect() as connection:
        project, opportunity, actor = application_fixture(connection, manifest)

    def deactivate(connection):
        execute(connection, "SELECT id FROM public.opportunities WHERE id = :o FOR NO KEY UPDATE",
                o=opportunity).scalar_one()
        return dict(execute(connection, """
            UPDATE public.users SET is_active = false WHERE id = :u RETURNING is_active
        """, u=actor).mappings().one())

    def inspect(connection, _):
        active = execute(connection, "SELECT is_active FROM public.users WHERE id = :u", u=actor).scalar_one()
        applications = applications_for(connection, project)
        audits = audit_count(connection)
        assert (active, applications, audits) == (False, [], 0)
        return {"actor_active": active, "applications": len(applications), "audit_events": audits}

    race(engine, scenario="actor_deactivation_while_waiting", first=deactivate,
         second=lambda c: invoke(c, "sp_submit_application", actor, project_id=project),
         rejected="42501", inspect=inspect)


def test_clock_expires_while_application_waits(seeded, invoke):
    engine, manifest = seeded
    with engine.begin() as connection:
        project, opportunity, actor = application_fixture(connection, manifest)
        deadline = execute(connection, """
            UPDATE public.opportunities SET closes_at = clock_timestamp() + interval '4 seconds'
            WHERE id = :o RETURNING closes_at
        """, o=opportunity).scalar_one()

    def hold_opportunity(connection):
        return dict(execute(connection, """
            SELECT status FROM public.opportunities WHERE id = :o FOR NO KEY UPDATE
        """, o=opportunity).mappings().one())

    def expire_after_observed_overlap(connection):
        assert execute(connection, "SELECT clock_timestamp() < :deadline", deadline=deadline).scalar_one()
        execute(connection, "SELECT pg_sleep_until(:deadline)", deadline=deadline)

    def inspect(connection, _):
        status, expired = execute(connection, """
            SELECT status, closes_at <= clock_timestamp() AS expired FROM public.opportunities WHERE id = :o
        """, o=opportunity).one()
        applications = applications_for(connection, project)
        audits = audit_count(connection)
        assert (status, expired, applications, audits) == ("open", True, [], 0)
        return {"opportunity_status": status, "window_expired": expired,
                "applications": len(applications), "audit_events": audits}

    race(engine, scenario="application_window_expires_while_waiting", first=hold_opportunity,
         second=lambda c: invoke(c, "sp_submit_application", actor, project_id=project),
         rejected="P2001", constraint="rh006_application_window", inspect=inspect,
         after_overlap=expire_after_observed_overlap)

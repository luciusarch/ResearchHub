import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from .fixtures import (
    PROJECT_INPUTS,
    account_with_role,
    add_expense,
    approval_fixture,
    approved_total,
    audit_count,
    call,
    execute,
    fixture_id,
    leader,
    reject,
    set_actor,
)


def exercise_commands(connection, manifest):
    applicant_project = fixture_id(connection, manifest, "application_ready", "project_id")
    applicant = fixture_id(connection, manifest, "application_ready", "leader_id")
    opportunity = fixture_id(connection, manifest, "application_ready", "opportunity_id")
    candidate = fixture_id(connection, manifest, "spare_team", "candidate_id")
    task = fixture_id(connection, manifest, "task_update", "task_id")
    task_actor = execute(connection, "SELECT assignee_id FROM public.tasks WHERE id=:t", t=task).scalar_one()
    approval = approval_fixture(connection, manifest)
    assert approved_total(connection, approval["budget"]) == Decimal("57.75")

    outputs = {
        "sp_create_project": call(connection, "sp_create_project", candidate, **PROJECT_INPUTS),
        "sp_submit_application": call(connection, "sp_submit_application", applicant, project_id=applicant_project),
        "sp_add_project_member": call(connection, "sp_add_project_member", applicant,
                                      project_id=applicant_project, candidate_id=candidate),
        "sp_update_task_status": call(connection, "sp_update_task_status", task_actor,
                                      task_id=task, expected_status="todo", new_status="in_progress"),
        "sp_approve_expense": call(connection, "sp_approve_expense", approval["actor"], expense_id=approval["expense"]),
    }
    project = outputs["sp_create_project"]["project_id"]
    application = outputs["sp_submit_application"]["application_id"]
    assert isinstance(project, int) and isinstance(application, int)
    assert outputs["sp_add_project_member"] == {"member_user_id": candidate}
    assert outputs["sp_update_task_status"] == {"applied_status": "in_progress"}
    assert outputs["sp_approve_expense"] == {"expense_status": "approved", "remaining_amount": Decimal("22.25")}

    events = [
        (candidate, "project_created", "project", project, None, {"status": "planning", "opportunity_id": None}),
        (applicant, "application_submitted", "application", application, None,
         {"project_id": applicant_project, "opportunity_id": opportunity, "status": "submitted"}),
        (applicant, "member_added", "project", applicant_project, None,
         {"member_user_id": candidate, "reactivated": False}),
        (task_actor, "task_status_changed", "task", task, {"status": "todo"}, {"status": "in_progress"}),
        (approval["actor"], "expense_approved", "expense", approval["expense"], {"status": "pending"},
         {"status": "approved", "budget_id": approval["budget"]}),
    ]
    return outputs, events, approval["budget"]


def test_five_call_outputs_and_committed_audit_payloads(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        outputs, expected_events, budget = exercise_commands(connection, manifest)
    with engine.connect() as connection:
        actual = execute(connection, """
            SELECT actor_id, action, entity_type, entity_id, old_data, new_data
            FROM public.audit_logs ORDER BY id
        """).all()
        assert actual == expected_events
        assert approved_total(connection, budget) == Decimal("77.75")
        assert leader(connection, outputs["sp_create_project"]["project_id"]) == expected_events[0][0]
        assert execute(connection, """
            SELECT status FROM public.applications WHERE id = :id
        """, id=outputs["sp_submit_application"]["application_id"]).scalar_one() == "submitted"
        assert execute(connection, """
            SELECT member_role FROM public.project_members
            WHERE project_id = :p AND user_id = :u AND ended_at IS NULL
        """, p=expected_events[2][3], u=outputs["sp_add_project_member"]["member_user_id"]).scalar_one() == "member"
        assert execute(connection, "SELECT status FROM public.tasks WHERE id = :t", t=expected_events[3][3]).scalar_one() == "in_progress"
        assert execute(connection, "SELECT status FROM public.expenses WHERE id = :e", e=expected_events[4][3]).scalar_one() == "approved"
    for name, result in outputs.items():
        print("RH006_CALL " + json.dumps({"procedure": name, "out": result}, sort_keys=True, default=str))
    for event in actual:
        print("RH006_AUDIT " + json.dumps(dict(event._mapping), sort_keys=True))


def test_caller_rollback_removes_all_command_writes_and_audits(seeded):
    engine, manifest = seeded
    with engine.connect() as connection:
        transaction = connection.begin()
        outputs, events, budget = exercise_commands(connection, manifest)
        assert audit_count(connection) == 5
        transaction.rollback()
    with engine.connect() as connection:
        assert audit_count(connection) == 0
        assert execute(connection, "SELECT count(*) FROM public.projects WHERE id = :p",
                       p=outputs["sp_create_project"]["project_id"]).scalar_one() == 0
        assert execute(connection, "SELECT count(*) FROM public.applications WHERE id = :a",
                       a=outputs["sp_submit_application"]["application_id"]).scalar_one() == 0
        assert execute(connection, """
            SELECT count(*) FROM public.project_members WHERE project_id = :p AND user_id = :u
        """, p=events[2][3], u=outputs["sp_add_project_member"]["member_user_id"]).scalar_one() == 0
        assert execute(connection, "SELECT status FROM public.tasks WHERE id = :t", t=events[3][3]).scalar_one() == "todo"
        assert execute(connection, "SELECT status FROM public.expenses WHERE id = :e", e=events[4][3]).scalar_one() == "pending"
        assert approved_total(connection, budget) == Decimal("57.75")


def test_absent_malformed_unknown_and_inactive_actors(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        reject(connection, "sp_create_project", "42501", **PROJECT_INPUTS)
        unknown = execute(connection, "SELECT max(id) + 1 FROM public.users").scalar_one()
        inactive = fixture_id(connection, manifest, "project_creator", "user_id")
        execute(connection, "UPDATE public.users SET is_active = false WHERE id = :a", a=inactive)
        for bad_context in ("", "01", "-2", "1x", " 2", "9223372036854775808", unknown, inactive):
            reject(connection, "sp_create_project", "42501", actor=bad_context, **PROJECT_INPUTS)
        assert audit_count(connection) == 0


def test_actor_context_does_not_survive_transaction_boundaries(seeded):
    engine, manifest = seeded
    with engine.connect() as connection:
        with connection.begin():
            actor = fixture_id(connection, manifest, "project_creator", "user_id")
            set_actor(connection, actor)
        with connection.begin():
            reject(connection, "sp_create_project", "42501", **PROJECT_INPUTS)
        transaction = connection.begin()
        set_actor(connection, actor)
        transaction.rollback()
        with connection.begin():
            reject(connection, "sp_create_project", "42501", **PROJECT_INPUTS)
            assert audit_count(connection) == 0


def test_procedures_require_read_committed(seeded):
    engine, manifest = seeded
    with engine.connect().execution_options(isolation_level="SERIALIZABLE") as connection, connection.begin():
        actor = fixture_id(connection, manifest, "project_creator", "user_id")
        reject(connection, "sp_create_project", "0A000", constraint="rh004_write_isolation", actor=actor, **PROJECT_INPUTS)


def test_create_linked_project_as_own_coordinator_with_audit(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        opportunity = fixture_id(connection, manifest, "application_ready", "opportunity_id")
        actor = execute(connection, "SELECT coordinator_id FROM public.opportunities WHERE id = :o", o=opportunity).scalar_one()
        linked = PROJECT_INPUTS | {"opportunity_id": opportunity, "independent_team_limit": None}
        project = call(connection, "sp_create_project", actor, **linked)["project_id"]
    with engine.connect() as connection:
        assert execute(connection, """
            SELECT opportunity_id, independent_team_limit, status, created_by
            FROM public.projects WHERE id = :p
        """, p=project).one() == (opportunity, None, "planning", actor)
        assert leader(connection, project) == actor
        assert execute(connection, """
            SELECT new_data FROM public.audit_logs WHERE entity_id = :p
        """, p=project).scalar_one() == {"opportunity_id": opportunity, "status": "planning"}


def test_create_input_and_role_validation(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        actor = fixture_id(connection, manifest, "project_creator", "user_id")
        advisor = fixture_id(connection, manifest, "advisor_without_sessions", "advisor_id")
        opportunity = fixture_id(connection, manifest, "application_ready", "opportunity_id")
        reject(connection, "sp_create_project", "42501", actor=advisor, **PROJECT_INPUTS)
        for bad_parameters in (
            {"title": "\t  "}, {"summary": None}, {"starts_at": "infinity"},
            {"target_end_at": datetime(2025, 12, 31, tzinfo=UTC)},
            {"independent_team_limit": 0}, {"independent_team_limit": None},
            {"opportunity_id": opportunity},
        ):
            reject(connection, "sp_create_project", "22023", actor=actor, **(PROJECT_INPUTS | bad_parameters))
        assert audit_count(connection) == 0


def test_scope_denials_conceal_missing_and_other_resources(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        outsider = fixture_id(connection, manifest, "project_creator", "user_id")
        project = fixture_id(connection, manifest, "application_ready", "project_id")
        task = fixture_id(connection, manifest, "task_update", "task_id")
        finance = approval_fixture(connection, manifest)
        coordinator_elsewhere = account_with_role(connection, "coordinator", except_user=finance["actor"])
        missing = 9223372036854775807
        for name, caller, field, existing, options in (
            ("sp_submit_application", outsider, "project_id", project, {}),
            ("sp_add_project_member", outsider, "project_id", project, {"candidate_id": outsider}),
            ("sp_update_task_status", outsider, "task_id", task, {"expected_status": "todo", "new_status": "review"}),
            ("sp_approve_expense", coordinator_elsewhere, "expense_id", finance["expense"], {}),
        ):
            real = reject(connection, name, "42501", actor=caller, **(options | {field: existing}))
            absent = reject(connection, name, "42501", actor=caller, **(options | {field: missing}))
            assert real == absent
        private = execute(connection, "SELECT id FROM public.opportunities WHERE status = 'draft'").scalar_one()
        private_params = PROJECT_INPUTS | {"opportunity_id": private, "independent_team_limit": None}
        hidden = reject(connection, "sp_create_project", "42501", actor=outsider, **private_params)
        unknown = reject(connection, "sp_create_project", "42501", actor=outsider,
                         **(private_params | {"opportunity_id": missing}))
        assert hidden == unknown
        assert audit_count(connection) == 0


@pytest.mark.parametrize("condition", ["expired", "unopened", "closed"])
def test_opportunity_admission_window_for_creation_and_application(seeded, condition):
    engine, manifest = seeded
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "application_ready", "project_id")
        opportunity = fixture_id(connection, manifest, "application_ready", "opportunity_id")
        actor = leader(connection, project)
        mutations = {
            "expired": "closes_at = clock_timestamp() - interval '1 second'",
            "unopened": "opens_at = clock_timestamp() + interval '1 hour'",
            "closed": "status = 'closed'",
        }
        execute(connection, f"UPDATE public.opportunities SET {mutations[condition]} WHERE id = :o", o=opportunity)
        reject(connection, "sp_create_project", "P2001", constraint="rh006_project_window", actor=actor,
               **(PROJECT_INPUTS | {"opportunity_id": opportunity, "independent_team_limit": None}))
        reject(connection, "sp_submit_application", "P2001", constraint="rh006_application_window", actor=actor,
               project_id=project)
        assert audit_count(connection) == 0


def test_application_requires_linked_planning_or_active_project(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        independent = fixture_id(connection, manifest, "empty_progress", "project_id")
        finished = fixture_id(connection, manifest, "application_ready", "project_id")
        execute(connection, "UPDATE public.projects SET status = 'completed' WHERE id = :p", p=finished)
        for project in (independent, finished):
            reject(connection, "sp_submit_application", "P2001", constraint="rh006_application_project",
                   actor=leader(connection, project), project_id=project)
        assert audit_count(connection) == 0


def test_membership_full_duplicate_ineligible_and_planning_project(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        full = fixture_id(connection, manifest, "full_team", "project_id")
        spare = fixture_id(connection, manifest, "spare_team", "project_id")
        candidate = fixture_id(connection, manifest, "spare_team", "candidate_id")
        full_leader = leader(connection, full)
        reject(connection, "sp_add_project_member", "P2001", constraint="rh004_team_capacity",
               actor=full_leader, project_id=full, candidate_id=candidate)
        reject(connection, "sp_add_project_member", "23505", constraint="pk_project_members",
               actor=full_leader, project_id=full, candidate_id=full_leader)
        spare_leader = leader(connection, spare)
        advisor = fixture_id(connection, manifest, "advisor_without_sessions", "advisor_id")
        reject(connection, "sp_add_project_member", "P0002", actor=spare_leader, project_id=spare, candidate_id=advisor)
        execute(connection, "UPDATE public.users SET is_active = false WHERE id = :c", c=candidate)
        reject(connection, "sp_add_project_member", "P0002", actor=spare_leader, project_id=spare, candidate_id=candidate)
        planning = fixture_id(connection, manifest, "empty_progress", "project_id")
        reject(connection, "sp_add_project_member", "P2001", constraint="rh006_member_project_state",
               actor=leader(connection, planning), project_id=planning, candidate_id=candidate)
        assert audit_count(connection) == 0


def test_historical_membership_reactivation_preserves_join_date(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "spare_team", "project_id")
        candidate = fixture_id(connection, manifest, "spare_team", "candidate_id")
        actor = leader(connection, project)
        joined = execute(connection, """
            INSERT INTO public.project_members (project_id, user_id, member_role, joined_at, ended_at)
            VALUES (:p, :u, 'member', clock_timestamp() - interval '2 days', clock_timestamp() - interval '1 day')
            RETURNING joined_at
        """, p=project, u=candidate).scalar_one()
        assert call(connection, "sp_add_project_member", actor, project_id=project, candidate_id=candidate) == {
            "member_user_id": candidate
        }
    with engine.connect() as connection:
        assert execute(connection, """
            SELECT joined_at, ended_at, member_role FROM public.project_members
            WHERE project_id = :p AND user_id = :u
        """, p=project, u=candidate).one() == (joined, None, "member")
        assert execute(connection, "SELECT new_data FROM public.audit_logs").scalar_one() == {
            "member_user_id": candidate, "reactivated": True,
        }


def test_task_assignee_boundary_and_completed_at_lifecycle(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        task = fixture_id(connection, manifest, "task_update", "task_id")
        project = execute(connection, "SELECT project_id FROM public.tasks WHERE id = :t", t=task).scalar_one()
        actor = leader(connection, project)
        assignee = execute(connection, """
            SELECT min(user_id) FROM public.project_members WHERE project_id = :p
              AND ended_at IS NULL AND member_role = 'member'
        """, p=project).scalar_one()
        execute(connection, "UPDATE public.tasks SET assignee_id = :u WHERE id = :t", t=task, u=assignee)
        for restricted_state in ("archived", "cancelled"):
            reject(connection, "sp_update_task_status", "42501", actor=assignee, task_id=task,
                   expected_status="todo", new_status=restricted_state)
        assert call(connection, "sp_update_task_status", assignee, task_id=task,
                    expected_status="todo", new_status="done") == {"applied_status": "done"}
        completed = execute(connection, "SELECT completed_at FROM public.tasks WHERE id = :t", t=task).scalar_one()
        assert completed is not None
        call(connection, "sp_update_task_status", assignee, task_id=task, expected_status="done", new_status="review")
        assert execute(connection, "SELECT completed_at FROM public.tasks WHERE id = :t", t=task).scalar_one() is None
        call(connection, "sp_update_task_status", actor, task_id=task, expected_status="review", new_status="done")
        completed = execute(connection, "SELECT completed_at FROM public.tasks WHERE id = :t", t=task).scalar_one()
        call(connection, "sp_update_task_status", actor, task_id=task, expected_status="done", new_status="archived")
        reject(connection, "sp_update_task_status", "P2001", constraint="ri_tasks_transition",
               actor=actor, task_id=task, expected_status="archived", new_status="todo")
    with engine.connect() as connection:
        assert execute(connection, "SELECT status, completed_at FROM public.tasks WHERE id = :t", t=task).one() == (
            "archived", completed,
        )
        assert audit_count(connection, "task_status_changed") == 4


def test_task_invalid_input_and_stale_or_unchanged_status(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        task = fixture_id(connection, manifest, "task_update", "task_id")
        project = execute(connection, "SELECT project_id FROM public.tasks WHERE id = :t", t=task).scalar_one()
        actor = leader(connection, project)
        for expected, new in ((None, "review"), ("todo", "wrong")):
            reject(connection, "sp_update_task_status", "22023", actor=actor, task_id=task,
                   expected_status=expected, new_status=new)
        reject(connection, "sp_update_task_status", "P2001", constraint="rh006_stale_task_status",
               actor=actor, task_id=task, expected_status="review", new_status="done")
        reject(connection, "sp_update_task_status", "P2001", constraint="rh006_task_status_unchanged",
               actor=actor, task_id=task, expected_status="todo", new_status="todo")
        execute(connection, "UPDATE public.projects SET status = 'completed' WHERE id = :p", p=project)
        reject(connection, "sp_update_task_status", "P2001", constraint="rh006_task_project_state",
               actor=actor, task_id=task, expected_status="todo", new_status="done")
        assert audit_count(connection) == 0


def test_expense_overflow_self_approval_and_independent_scope(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        finance = approval_fixture(connection, manifest)
        overflow = fixture_id(connection, manifest, "budget_overflow", "expense_id")
        overflow_amount = execute(connection, "SELECT amount FROM public.expenses WHERE id = :e",
                                  e=overflow).scalar_one()
        assert overflow_amount == Decimal("60.00")
        message = reject(connection, "sp_approve_expense", "P2001", constraint="rh006_expense_insufficient_budget",
                         actor=finance["actor"], expense_id=overflow)
        self_expense = add_expense(connection, finance["budget"], finance["actor"], Decimal("1.00"))
        reject(connection, "sp_approve_expense", "42501", constraint="rh006_expense_self_approval",
               actor=finance["actor"], expense_id=self_expense)
        independent = fixture_id(connection, manifest, "empty_progress", "project_id")
        independent_budget = execute(connection, """
            INSERT INTO public.budgets (project_id, allocated_amount, currency)
            VALUES (:p, 10.00, 'TRY') RETURNING id
        """, p=independent).scalar_one()
        independent_expense = add_expense(connection, independent_budget, leader(connection, independent), Decimal("1.00"))
        administrator = account_with_role(connection, "admin")
        reject(connection, "sp_approve_expense", "42501", actor=administrator, expense_id=independent_expense)
        assert audit_count(connection) == 0
    with engine.connect() as connection:
        total = approved_total(connection, finance["budget"])
        status = execute(connection, "SELECT status FROM public.expenses WHERE id = :e", e=overflow).scalar_one()
        assert (total, status) == (Decimal("57.75"), "pending")
        print("RH006_BUDGET " + json.dumps({"rejected_amount": overflow_amount, "approved_total": total,
                                           "expense_status": status, "error": message}, sort_keys=True, default=str))


def test_expense_exact_balance(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        finance = approval_fixture(connection, manifest)
        requester = execute(connection, "SELECT requester_id FROM public.expenses WHERE id = :e",
                            e=finance["expense"]).scalar_one()
        expense = add_expense(connection, finance["budget"], requester, Decimal("42.25"))
        output = call(connection, "sp_approve_expense", finance["actor"], expense_id=expense)
        assert output == {
            "expense_status": "approved", "remaining_amount": Decimal("0.00"),
        }
        assert output["remaining_amount"].as_tuple().exponent == -2
    with engine.connect() as connection:
        assert approved_total(connection, finance["budget"]) == Decimal("100.00")
        assert audit_count(connection, "expense_approved") == 1


def test_create_project_with_immediate_leader_constraints(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        actor = fixture_id(connection, manifest, "project_creator", "user_id")
        connection.exec_driver_sql("SET CONSTRAINTS ALL IMMEDIATE")
        project = call(connection, "sp_create_project", actor, **PROJECT_INPUTS)["project_id"]
    with engine.connect() as connection:
        assert leader(connection, project) == actor
        assert audit_count(connection, "project_created") == 1


def test_temporary_tables_do_not_shadow_command_tables(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        actor = fixture_id(connection, manifest, "project_creator", "user_id")
        connection.exec_driver_sql("CREATE TEMP TABLE users (id bigint, is_active boolean) ON COMMIT DROP")
        connection.exec_driver_sql("CREATE TEMP TABLE projects (id bigint) ON COMMIT DROP")
        connection.exec_driver_sql("CREATE TEMP TABLE audit_logs (id bigint) ON COMMIT DROP")
        connection.exec_driver_sql("SET LOCAL search_path = pg_temp, public")
        project = call(connection, "sp_create_project", actor, **PROJECT_INPUTS)["project_id"]
        assert execute(connection, "SELECT count(*) FROM pg_temp.projects").scalar_one() == 0
        assert execute(connection, "SELECT count(*) FROM pg_temp.audit_logs").scalar_one() == 0
    with engine.connect() as connection:
        assert leader(connection, project) == actor
        assert audit_count(connection, "project_created") == 1


def test_audit_failure_rolls_back_the_entire_call(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        actor = fixture_id(connection, manifest, "project_creator", "user_id")
        before = execute(connection, "SELECT count(*) FROM public.project_members").scalar_one()
        connection.exec_driver_sql("""
            ALTER TABLE public.audit_logs ADD CONSTRAINT test_audit_failure
            CHECK (action <> 'project_created') NOT VALID
        """)
        reject(connection, "sp_create_project", "23514", constraint="test_audit_failure",
               actor=actor, **PROJECT_INPUTS)
    with engine.connect() as connection:
        assert execute(connection, "SELECT count(*) FROM public.projects WHERE title = :title",
                       title=PROJECT_INPUTS["title"]).scalar_one() == 0
        assert execute(connection, "SELECT count(*) FROM public.project_members").scalar_one() == before
        assert audit_count(connection) == 0

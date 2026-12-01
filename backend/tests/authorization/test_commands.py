from decimal import Decimal

import pytest
from sqlalchemy.exc import DBAPIError

from procedures.fixtures import (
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
)
from .conftest import actor


def test_five_restricted_calls_commit_with_deferred_integrity_and_audit(authorization_dataset):
    engine, manifest = authorization_dataset
    with engine.connect() as connection:
        project = fixture_id(connection, manifest, "application_ready", "project_id")
        applicant = leader(connection, project)
        candidate = fixture_id(connection, manifest, "spare_team", "candidate_id")
        task = fixture_id(connection, manifest, "task_update", "task_id")
        assignee = execute(connection, "SELECT assignee_id FROM public.tasks WHERE id = :id", id=task).scalar_one()
        finance = approval_fixture(connection, manifest)

    operations = (
        ("sp_create_project", candidate, PROJECT_INPUTS, None),
        ("sp_submit_application", applicant, {"project_id": project}, None),
        ("sp_add_project_member", applicant, {"project_id": project, "candidate_id": candidate},
         {"member_user_id": candidate}),
        ("sp_update_task_status", assignee, {"task_id": task, "expected_status": "todo", "new_status": "in_progress"},
         {"applied_status": "in_progress"}),
        ("sp_approve_expense", finance["actor"], {"expense_id": finance["expense"]},
         {"expense_status": "approved", "remaining_amount": Decimal("22.25")}),
    )
    results = {}
    for name, subject, args, expected in operations:
        with engine.begin() as connection:
            session, effective = actor(connection, subject)
            assert session != effective == "rh_app"
            results[name] = call(connection, name, **args)
            if expected is not None:
                assert results[name] == expected
        print(f"CALL role={effective} actor={subject} command={name} committed output={results[name]}")
    with engine.connect() as connection:
        assert leader(connection, results["sp_create_project"]["project_id"]) == candidate
        assert execute(connection, "SELECT status FROM public.applications WHERE id = :id",
                       id=results["sp_submit_application"]["application_id"]).scalar_one() == "submitted"
        assert execute(connection, "SELECT ended_at FROM public.project_members WHERE project_id = :p AND user_id = :u",
                       p=project, u=candidate).one() == (None,)
        assert execute(connection, "SELECT status FROM public.tasks WHERE id = :id", id=task).scalar_one() == "in_progress"
        assert approved_total(connection, finance["budget"]) == Decimal("77.75")
        assert connection.exec_driver_sql("SELECT action FROM public.audit_logs ORDER BY id").scalars().all() == [
            "project_created", "application_submitted", "member_added", "task_status_changed", "expense_approved"
        ]


def test_restricted_command_denials_and_existing_business_errors(authorization_dataset):
    engine, manifest = authorization_dataset
    with engine.begin() as connection:
        full = fixture_id(connection, manifest, "full_team", "project_id")
        spare = fixture_id(connection, manifest, "spare_team", "project_id")
        candidate = fixture_id(connection, manifest, "spare_team", "candidate_id")
        advisor = fixture_id(connection, manifest, "advisor_without_sessions", "advisor_id")
        full_leader = leader(connection, full)
        spare_leader = leader(connection, spare)
        finance = approval_fixture(connection, manifest)
        overflow = fixture_id(connection, manifest, "budget_overflow", "expense_id")
        task = fixture_id(connection, manifest, "task_update", "task_id")
        admin = account_with_role(connection, "admin")
        foreign_coordinator = account_with_role(connection, "coordinator", except_user=finance["actor"])
        opportunity = fixture_id(connection, manifest, "application_ready", "opportunity_id")
        applicant_project = fixture_id(connection, manifest, "application_ready", "project_id")
        applicant = leader(connection, applicant_project)
        connection.exec_driver_sql("UPDATE public.opportunities SET status = 'closed' WHERE id = %s", (opportunity,))
        connection.exec_driver_sql("""
            INSERT INTO public.project_members(project_id, user_id, member_role, joined_at, ended_at)
            VALUES (%s, %s, 'leader', statement_timestamp() - interval '1 day', statement_timestamp())
        """, (spare, advisor))
        self_expense = add_expense(connection, finance["budget"], finance["actor"], Decimal("1"))
        independent = fixture_id(connection, manifest, "empty_progress", "project_id")
        independent_budget = connection.exec_driver_sql("""
            INSERT INTO public.budgets(project_id, allocated_amount, currency) VALUES (%s, 10, 'TRY') RETURNING id
        """, (independent,)).scalar_one()
        independent_expense = add_expense(connection, independent_budget, candidate, Decimal("1"))
        actor(connection, None)
        reject(connection, "sp_create_project", "42501", **PROJECT_INPUTS)
        for invalid in ("0", "9223372036854775808", admin):
            reject(connection, "sp_create_project", "42501", actor=invalid, **PROJECT_INPUTS)
        cases = (
            ("sp_add_project_member", "42501", advisor, {"project_id": spare, "candidate_id": candidate}),
            ("sp_add_project_member", "P0002", spare_leader, {"project_id": spare, "candidate_id": advisor}),
            ("sp_add_project_member", "23505", full_leader, {"project_id": full, "candidate_id": full_leader}),
            ("sp_add_project_member", "P2001", full_leader, {"project_id": full, "candidate_id": candidate}),
            ("sp_submit_application", "42501", candidate, {"project_id": applicant_project}),
            ("sp_submit_application", "P2001", applicant, {"project_id": applicant_project}),
            ("sp_update_task_status", "42501", admin, {"task_id": task, "expected_status": "todo", "new_status": "done"}),
            ("sp_approve_expense", "42501", foreign_coordinator, {"expense_id": finance["expense"]}),
            ("sp_approve_expense", "42501", finance["actor"], {"expense_id": self_expense}),
            ("sp_approve_expense", "42501", finance["actor"], {"expense_id": independent_expense}),
            ("sp_approve_expense", "P2001", finance["actor"], {"expense_id": overflow}),
        )
        for name, state, subject, args in cases:
            message = reject(connection, name, state, actor=subject, **args)
            print(f"DENIED role=rh_app actor={subject} command={name} state={state} message={message}")
        foreign = reject(connection, "sp_approve_expense", "42501", actor=foreign_coordinator,
                         expense_id=finance["expense"])
        missing = reject(connection, "sp_approve_expense", "42501", actor=foreign_coordinator,
                          expense_id=9223372036854775807)
        assert missing == foreign
        with pytest.raises(DBAPIError) as failure, connection.begin_nested():
            connection.exec_driver_sql("UPDATE public.expenses SET status = 'approved'")
        assert failure.value.orig.sqlstate == "42501"
    with engine.connect() as connection:
        assert audit_count(connection) == 0
        assert approved_total(connection, finance["budget"]) == Decimal("57.75")


def test_unlisted_opportunity_and_unknown_id_return_identical_denial(authorization_dataset):
    engine, manifest = authorization_dataset
    with engine.begin() as connection:
        opportunity = fixture_id(connection, manifest, "application_ready", "opportunity_id")
        subject = fixture_id(connection, manifest, "project_creator", "user_id")
        owner = execute(connection, """
            UPDATE public.opportunities SET status = 'closed' WHERE id = :id RETURNING coordinator_id
        """, id=opportunity).scalar_one()
        actor(connection, subject)
        args = PROJECT_INPUTS | {"independent_team_limit": None}
        del args["opportunity_id"]
        closed = reject(connection, "sp_create_project", "42501", opportunity_id=opportunity, **args)
        absent = reject(connection, "sp_create_project", "42501", opportunity_id=9223372036854775807, **args)
        assert absent == closed == "Opportunity scope is not accessible"
        reject(connection, "sp_create_project", "P2001", actor=owner, opportunity_id=opportunity,
               constraint="rh006_project_window", **args)
        print("REVIEW closed_unlisted_and_absent=42501 owned_closed=P2001")

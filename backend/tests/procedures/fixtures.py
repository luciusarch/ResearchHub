from datetime import UTC, datetime
from decimal import Decimal

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError

PROJECT_INPUTS = {
    "title": "RH-006 synthetic project",
    "summary": "An isolated procedure fixture",
    "starts_at": datetime(2026, 1, 1, tzinfo=UTC),
    "target_end_at": None,
    "opportunity_id": None,
    "independent_team_limit": 3,
}

CALLS = {
    "sp_create_project": """
        CALL public.sp_create_project(:title, :summary, CAST(:starts_at AS timestamptz),
          CAST(:target_end_at AS timestamptz), :opportunity_id, :independent_team_limit, NULL)
    """,
    "sp_submit_application": "CALL public.sp_submit_application(:project_id, NULL)",
    "sp_add_project_member": "CALL public.sp_add_project_member(:project_id, :candidate_id, NULL)",
    "sp_update_task_status": "CALL public.sp_update_task_status(:task_id, :expected_status, :new_status, NULL)",
    "sp_approve_expense": "CALL public.sp_approve_expense(:expense_id, NULL, NULL)",
}

LOOKUP = {
    "users": "SELECT id FROM public.users WHERE email = :email",
    "projects": "SELECT id FROM public.projects WHERE title = :title",
    "opportunities": "SELECT id FROM public.opportunities WHERE title = :title",
    "tasks": """
        SELECT t.id FROM public.tasks t JOIN public.projects p ON p.id = t.project_id
        WHERE p.title = :project_title AND t.title = :title
    """,
    "budgets": """
        SELECT b.id FROM public.budgets b JOIN public.projects p ON p.id = b.project_id
        WHERE p.title = :project_title
    """,
    "expenses": """
        SELECT e.id FROM public.expenses e JOIN public.budgets b ON b.id = e.budget_id
        JOIN public.projects p ON p.id = b.project_id
        WHERE p.title = :project_title AND e.category = :category AND e.amount = :amount
    """,
}


def execute(connection, statement, **params):
    return connection.execute(sa.text(statement), params)


def fixture_id(connection, manifest, fixture, key):
    selector = dict(manifest["fixtures"][fixture]["lookups"][key])
    statement = LOOKUP[selector.pop("table")]
    if "amount" in selector:
        selector["amount"] = Decimal(selector["amount"])
    return execute(connection, statement, **selector).scalar_one()


def set_actor(connection, actor):
    execute(connection, "SELECT set_config('researchhub.actor_id', :actor, true)", actor=str(actor))


def call(connection, name, actor=None, **params):
    if actor is not None:
        set_actor(connection, actor)
    return dict(execute(connection, CALLS[name], **params).mappings().one())


def reject(connection, name, sqlstate, *, constraint=None, actor=None, **params):
    with pytest.raises(DBAPIError) as failure, connection.begin_nested():
        call(connection, name, actor, **params)
    error = failure.value.orig
    assert error.sqlstate == sqlstate
    if constraint is not None:
        assert error.diag.constraint_name == constraint
    return error.diag.message_primary


def leader(connection, project):
    return execute(connection, """
        SELECT user_id FROM public.project_members
        WHERE project_id = :project AND member_role = 'leader' AND ended_at IS NULL
    """, project=project).scalar_one()


def coordinator(connection, budget):
    return execute(connection, """
        SELECT o.coordinator_id FROM public.budgets b
        JOIN public.projects p ON p.id = b.project_id
        JOIN public.opportunities o ON o.id = p.opportunity_id
        WHERE b.id = :budget
    """, budget=budget).scalar_one()


def account_with_role(connection, role, *, except_user=None):
    return execute(connection, """
        SELECT u.id FROM public.users u
        JOIN public.user_roles ur ON ur.user_id = u.id
        JOIN public.roles r ON r.id = ur.role_id
        WHERE r.code = :role AND u.is_active AND u.id IS DISTINCT FROM CAST(:excluded AS bigint)
        ORDER BY u.email LIMIT 1
    """, role=role, excluded=except_user).scalar_one()


def approval_fixture(connection, manifest):
    expense = fixture_id(connection, manifest, "expense_approval", "expense_id")
    budget = fixture_id(connection, manifest, "expense_approval", "budget_id")
    return {"expense": expense, "budget": budget, "actor": coordinator(connection, budget)}


def add_expense(connection, budget, requester, amount):
    return execute(connection, """
        INSERT INTO public.expenses (budget_id, requester_id, category, amount, status, submitted_at)
        VALUES (:budget, :requester, 'RH-006 synthetic expense', :amount, 'pending', clock_timestamp())
        RETURNING id
    """, budget=budget, requester=requester, amount=amount).scalar_one()


def approved_total(connection, budget):
    return execute(connection, """
        SELECT coalesce(sum(amount), 0) FROM public.expenses
        WHERE budget_id = :budget AND status = 'approved'
    """, budget=budget).scalar_one()


def audit_count(connection, action=None):
    return execute(connection, """
        SELECT count(*) FROM public.audit_logs WHERE CAST(:action AS text) IS NULL OR action = :action
    """, action=action).scalar_one()

from contextlib import contextmanager
from datetime import datetime, timezone

import pytest
import sqlalchemy as sa

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
LATER = datetime(2026, 2, 1, tzinfo=timezone.utc)


def execute(connection, statement, **params):
    return connection.execute(sa.text(statement), params)


@contextmanager
def expect_error(sqlstate, rule=None):
    with pytest.raises(sa.exc.DBAPIError) as failure:
        yield
    assert failure.value.orig.sqlstate == sqlstate
    if rule is not None:
        assert failure.value.orig.diag.constraint_name == rule


def reject(connection, sqlstate, rule, statement, **params):
    with expect_error(sqlstate, rule), connection.begin_nested():
        execute(connection, statement, **params)


def add_user(connection, email):
    return execute(connection, """
        INSERT INTO users (email, display_name, password_hash, is_active, created_at)
        VALUES (:email, 'Fixture', 'fixture-not-a-credential', true, :start)
        RETURNING id
    """, email=email, start=START).scalar_one()


def add_opportunity(connection, owner, limit=3, state="open", opens=None, closes=None):
    return execute(connection, """
        INSERT INTO opportunities (
            coordinator_id, title, organizer, category, eligibility_text,
            opens_at, closes_at, status, max_team_size
        )
        VALUES (
            :owner, 'Fixture opportunity', 'Fixture organizer', 'fixture', 'Fixture',
            COALESCE(:opens, statement_timestamp() - interval '1 day'),
            COALESCE(:closes, statement_timestamp() + interval '1 day'),
            :state, :capacity
        )
        RETURNING id
    """, owner=owner, opens=opens, closes=closes, state=state, capacity=limit).scalar_one()


def add_project(connection, owner, opportunity=None, capacity=3, leader=True, state="planning"):
    project_id = execute(connection, """
        INSERT INTO projects (
            opportunity_id, created_by, title, summary, starts_at, status,
            independent_team_limit, created_at
        )
        VALUES (:opportunity, :owner, 'Fixture project', 'Fixture', :start, :state, :capacity, :start)
        RETURNING id
    """, opportunity=opportunity, owner=owner, start=START, state=state,
        capacity=capacity if opportunity is None else None).scalar_one()
    if leader:
        add_member(connection, project_id, owner, role="leader")
    return project_id


def add_member(connection, project, user, role="member", ended=None):
    execute(connection, """
        INSERT INTO project_members (project_id, user_id, member_role, joined_at, ended_at)
        VALUES (:project, :member, :role, :start, :ended)
    """, project=project, member=user, role=role, start=START, ended=ended)


def add_advisor(connection, project, user, ended=None):
    execute(connection, """
        INSERT INTO project_advisors (project_id, advisor_id, assigned_at, ended_at)
        VALUES (:project, :advisor, :start, :ended)
    """, project=project, advisor=user, start=START, ended=ended)


def add_task(connection, project, assignee=None, due_at=None, state="todo", completed_at=None):
    return execute(connection, """
        INSERT INTO tasks (
            project_id, assignee_id, title, priority, status, due_at, updated_at, completed_at
        )
        VALUES (:project, :member, 'Fixture task', 'normal', :state, :due, :start, :completed)
        RETURNING id
    """, project=project, member=assignee, state=state, due=due_at, start=START,
        completed=completed_at).scalar_one()


def add_budget(connection, project, allocated=100):
    return execute(connection, """
        INSERT INTO budgets (project_id, allocated_amount, currency)
        VALUES (:project, :allocated, 'TRY') RETURNING id
    """, project=project, allocated=allocated).scalar_one()


def add_expense(connection, budget, requester, amount=100):
    return execute(connection, """
        INSERT INTO expenses (budget_id, requester_id, category, amount, status, submitted_at)
        VALUES (:budget, :requester, 'fixture', :amount, 'pending', :start)
        RETURNING id
    """, budget=budget, requester=requester, amount=amount, start=START).scalar_one()


def approve(connection, expense, actor):
    execute(connection, """
        UPDATE expenses SET status = 'approved', decided_by = :actor, decided_at = :later
        WHERE id = :expense
    """, actor=actor, later=LATER, expense=expense)

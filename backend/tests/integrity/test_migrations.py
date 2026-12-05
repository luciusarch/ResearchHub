import pytest
from alembic import command

from .conftest import BASELINE, migration_config
from .fixtures import (
    LATER, START, add_budget, add_expense, add_project, add_task, add_user, approve,
    execute, expect_error,
)

HEAD = "0031_observatory_revision_read"


def native_objects(connection):
    return execute(connection, """
        SELECT 'function', p.oid::regprocedure::text
        FROM pg_proc AS p JOIN pg_namespace AS n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.proname LIKE 'rh004_%'
        UNION ALL
        SELECT 'trigger', t.tgname || ' on ' || t.tgrelid::regclass::text
        FROM pg_trigger AS t
        WHERE NOT t.tgisinternal AND t.tgname LIKE '%rh004%'
        UNION ALL
        SELECT 'index', c.relname
        FROM pg_class AS c JOIN pg_namespace AS n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relname = 'ux_project_members_active_leader'
        ORDER BY 1, 2
    """).all()


def public_tables(connection):
    return execute(connection, """
        SELECT c.relname, c.oid
        FROM pg_class AS c JOIN pg_namespace AS n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'r'
        ORDER BY c.relname
    """).all()


def check_constraints(connection):
    return execute(connection, """
        SELECT c.conname, pg_get_constraintdef(c.oid)
        FROM pg_constraint AS c
        JOIN pg_namespace AS n ON n.oid = c.connamespace
        WHERE n.nspname = 'public' AND c.contype = 'c'
        ORDER BY c.conname
    """).all()


@pytest.mark.parametrize(("violation", "rule"), [
    ("leader", "rh004_active_leader"),
    ("deadline", "ri_tasks_project_start"),
    ("budget", "rh004_budget_limit"),
])
def test_preflight_refuses_legacy_violations_atomically(disposable_engine, violation, rule):
    with disposable_engine.connect() as connection:
        command.upgrade(migration_config(connection), BASELINE)

    with disposable_engine.begin() as connection:
        owner = add_user(connection, "legacy-owner@example.invalid")
        project = add_project(connection, owner, leader=violation != "leader")
        if violation == "deadline":
            add_task(connection, project, due_at=START.replace(year=2025))
        elif violation == "budget":
            reviewer = add_user(connection, "legacy-reviewer@example.invalid")
            budget = add_budget(connection, project, allocated=1)
            approve(connection, add_expense(connection, budget, owner, amount=2), reviewer)
        tables = public_tables(connection)
        checks = check_constraints(connection)
        before = legacy_rows(connection, project)

    with expect_error("P2001", rule), disposable_engine.connect() as connection:
        command.upgrade(migration_config(connection), "head")

    with disposable_engine.connect() as connection:
        assert execute(connection, "SELECT version_num FROM alembic_version").scalar_one() == BASELINE
        assert public_tables(connection) == tables
        assert check_constraints(connection) == checks
        assert native_objects(connection) == []
        assert legacy_rows(connection, project) == before


def legacy_rows(connection, project):
    return execute(connection, """
        SELECT
            (SELECT row_to_json(p) FROM projects AS p WHERE p.id = :project),
            (SELECT json_agg(m ORDER BY m.user_id) FROM project_members AS m WHERE m.project_id = :project),
            (SELECT json_agg(t ORDER BY t.id) FROM tasks AS t WHERE t.project_id = :project),
            (SELECT row_to_json(b) FROM budgets AS b WHERE b.project_id = :project),
            (SELECT json_agg(e ORDER BY e.id)
             FROM expenses AS e JOIN budgets AS b ON b.id = e.budget_id WHERE b.project_id = :project)
    """, project=project).one()


def test_downgrade_and_reupgrade_preserve_rh003_objects_and_rows(integrity_engine):
    with integrity_engine.begin() as connection:
        owner = add_user(connection, "roundtrip-owner@example.invalid")
        reviewer = add_user(connection, "roundtrip-reviewer@example.invalid")
        project = add_project(connection, owner)
        add_task(connection, project, assignee=owner, due_at=LATER)
        budget = add_budget(connection, project, allocated=10)
        approve(connection, add_expense(connection, budget, owner, amount=5), reviewer)
        rows = legacy_rows(connection, project)
        tables = public_tables(connection)
        checks = check_constraints(connection)
        objects = native_objects(connection)
        assert len(tables) == 21
        assert len(checks) == 34
        assert "ck_recommendation_profiles_consent_state" in dict(checks)
        assert objects

    with integrity_engine.connect() as connection:
        command.downgrade(migration_config(connection), BASELINE)
    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT version_num FROM alembic_version").scalar_one() == BASELINE
        assert public_tables(connection) == tables
        assert legacy_rows(connection, project) == rows
        assert native_objects(connection) == []
        assert len(check_constraints(connection)) == 29

    with integrity_engine.connect() as connection:
        command.upgrade(migration_config(connection), "head")
    with integrity_engine.begin() as connection:
        assert execute(connection, "SELECT version_num FROM alembic_version").scalar_one() == HEAD
        assert public_tables(connection) == tables
        assert legacy_rows(connection, project) == rows
        assert check_constraints(connection) == checks
        assert native_objects(connection) == objects
        with expect_error("P2001", "rh004_budget_limit"), connection.begin_nested():
            approve(connection, add_expense(connection, budget, owner, amount=6), reviewer)

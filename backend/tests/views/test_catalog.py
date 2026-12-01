from collections import defaultdict
from uuid import uuid4

import pytest
from sqlalchemy.exc import DBAPIError

from integrity.fixtures import add_user
from procedures.fixtures import PROJECT_INPUTS, call, execute

from .conftest import BASELINE, HEAD, migrate

VIEW_COLUMNS = {
    "v_project_progress": (
        ("project_id", "bigint"), ("eligible_count", "bigint"), ("done_count", "bigint"), ("progress_pct", "numeric(5,2)"),
    ),
    "v_student_skills": (
        ("user_id", "bigint"), ("skill_id", "bigint"), ("skill_label", "text"), ("proficiency", "integer"),
    ),
    "v_team_workload": (
        ("project_id", "bigint"), ("user_id", "bigint"), ("open_count", "bigint"), ("done_count", "bigint"),
    ),
    "v_active_opportunities": (
        ("opportunity_id", "bigint"), ("title", "text"), ("organizer", "text"), ("category", "text"),
        ("closes_at", "timestamp with time zone"), ("max_team_size", "integer"),
    ),
    "v_mentor_workload": (
        ("advisor_id", "bigint"), ("active_project_count", "bigint"), ("upcoming_session_count", "bigint"),
    ),
    "v_project_budget_summary": (
        ("project_id", "bigint"), ("currency", "text"), ("allocated_amount", "numeric(14,2)"),
        ("approved_amount", "numeric(14,2)"), ("pending_amount", "numeric"),
        ("remaining_amount", "numeric(14,2)"), ("utilization_pct", "numeric(5,2)"),
    ),
    "v_project_success_stats": (
        ("project_id", "bigint"), ("application_count", "bigint"), ("accepted_count", "bigint"),
        ("published_avg_score", "numeric(5,2)"),
    ),
    "v_masked_student_profiles": (
        ("user_id", "bigint"), ("display_name", "text"), ("masked_email", "text"), ("masked_phone", "text"),
    ),
}

VIEW_DEPENDENCIES = {
    "v_project_progress": {"projects", "tasks"},
    "v_student_skills": {"users", "user_roles", "roles", "user_skills", "skills"},
    "v_team_workload": {"project_members", "tasks"},
    "v_active_opportunities": {"opportunities"},
    "v_mentor_workload": {"project_advisors", "mentor_sessions"},
    "v_project_budget_summary": {"budgets", "expenses"},
    "v_project_success_stats": {"projects", "applications", "application_evaluations"},
    "v_masked_student_profiles": {"users", "user_roles", "roles"},
}


def view_catalog(connection):
    return execute(connection, """
        SELECT c.relname, CAST(c.relkind AS text) AS kind, c.reloptions,
               pg_get_viewdef(c.oid, true) AS definition,
               ARRAY(
                   SELECT DISTINCT b.relname
                   FROM pg_catalog.pg_rewrite r JOIN pg_catalog.pg_depend d ON d.objid = r.oid
                   JOIN pg_catalog.pg_class b ON b.oid = d.refobjid
                   WHERE r.ev_class = c.oid AND r.rulename = '_RETURN' AND b.oid <> c.oid
                     AND d.classid = 'pg_catalog.pg_rewrite'::regclass AND d.refclassid = 'pg_catalog.pg_class'::regclass
               ) AS dependencies,
               EXISTS (
                   SELECT 1 FROM aclexplode(COALESCE(c.relacl, acldefault('r', c.relowner))) a WHERE a.grantee = 0
               ) AS public_has_privileges
        FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relname ~ '^v_'
        ORDER BY c.relname
    """).all()


def assert_catalog(connection):
    views = view_catalog(connection)
    assert {row.relname for row in views} == VIEW_COLUMNS.keys()
    for row in views:
        options = {"security_invoker=true"}
        if row.relname == "v_masked_student_profiles":
            options.add("security_barrier=true")
        assert set(row.reloptions) == options
        assert row.kind == "v" and not row.public_has_privileges
        assert set(row.dependencies) == VIEW_DEPENDENCIES[row.relname]
        assert row.definition and "SELECT *" not in row.definition

    columns = defaultdict(list)
    for view, column, data_type in execute(connection, """
        SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod)
        FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid
        WHERE n.nspname = 'public' AND c.relkind = 'v' AND c.relname ~ '^v_'
          AND a.attnum > 0 AND NOT a.attisdropped
        ORDER BY c.relname, a.attnum
    """):
        columns[view].append((column, data_type))
    assert {view: tuple(fields) for view, fields in columns.items()} == VIEW_COLUMNS


def test_fresh_install_has_eight_native_views_with_expected_contracts(view_engine):
    with view_engine.connect() as connection:
        migrate(connection)
        assert execute(connection, "SELECT version_num FROM public.alembic_version").scalar_one() == HEAD
        assert_catalog(connection)


def test_public_revocation_and_invoker_checks_base_table_grants(view_engine):
    with view_engine.connect() as connection:
        migrate(connection, BASELINE)
        with connection.begin():
            # Exercise an explicit revocation, even when the creator's default grants would expose the views.
            connection.exec_driver_sql("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO PUBLIC")
        migrate(connection)
        role = f"rh007_probe_{uuid4().hex}"
        with connection.begin() as transaction:
            assert_catalog(connection)
            connection.exec_driver_sql(f'CREATE ROLE "{role}" NOLOGIN')
            connection.exec_driver_sql(f'GRANT SELECT ON public.v_project_progress TO "{role}"')
            connection.exec_driver_sql(f'SET LOCAL ROLE "{role}"')
            with pytest.raises(DBAPIError) as direct, connection.begin_nested():
                execute(connection, "SELECT project_id FROM public.v_project_progress")
            assert direct.value.orig.sqlstate == "42501"
            assert "permission denied for table" in direct.value.orig.diag.message_primary
            with pytest.raises(DBAPIError) as masked, connection.begin_nested():
                execute(connection, "SELECT user_id FROM public.v_masked_student_profiles")
            assert masked.value.orig.sqlstate == "42501"
            assert "permission denied for view v_masked_student_profiles" == masked.value.orig.diag.message_primary
            transaction.rollback()


def protected_objects(connection):
    return execute(connection, """
        SELECT 'table' AS kind, c.relname AS name, NULL::text AS definition
        FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'r'
        UNION ALL
        SELECT 'trigger', c.relname || '.' || t.tgname, pg_get_triggerdef(t.oid)
        FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_class c ON c.oid = t.tgrelid
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND NOT t.tgisinternal
        UNION ALL
        SELECT CAST(p.prokind AS text), p.proname, pg_get_functiondef(p.oid)
        FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.prokind IN ('p', 'f')
        ORDER BY kind, name, definition
    """).all()


def test_upgrade_downgrade_and_reupgrade_preserve_rh004_rh006_and_data(view_engine):
    with view_engine.connect() as connection:
        migrate(connection, BASELINE)
        with connection.begin():
            actor = add_user(connection, "rh007-lifecycle@researchhub.example")
            role = execute(connection, "INSERT INTO public.roles (code) VALUES ('student') RETURNING id").scalar_one()
            execute(connection, "INSERT INTO public.user_roles (user_id, role_id) VALUES (:u, :r)", u=actor, r=role)
            project = call(connection, "sp_create_project", actor, **PROJECT_INPUTS)["project_id"]
            before = protected_objects(connection)
            assert sum(row.kind == "table" for row in before) == 21
            assert sum(row.kind == "p" for row in before) == 5
            assert any(row.kind == "trigger" for row in before)

        migrate(connection)
        with connection.begin():
            assert_catalog(connection)
            head_objects = protected_objects(connection)
            assert [row for row in head_objects if row in before] == before
            assert [(row.kind, row.name) for row in head_objects if row not in before] == [
                ("f", "fn_calculate_project_eval_score"),
                ("f", "fn_calculate_project_progress"),
                ("f", "fn_get_remaining_budget"),
                ("f", "fn_mask_email"),
            ]
            assert execute(connection, """
                SELECT eligible_count, done_count, progress_pct
                FROM public.v_project_progress WHERE project_id = :id
            """, id=project).one() == (0, 0, 0)

        migrate(connection, BASELINE, downgrade=True)
        with connection.begin():
            assert view_catalog(connection) == []
            assert execute(connection, "SELECT version_num FROM public.alembic_version").scalar_one() == BASELINE
            assert protected_objects(connection) == before
            assert execute(connection, "SELECT created_by FROM public.projects WHERE id = :id", id=project).scalar_one() == actor
            assert execute(connection, "SELECT action FROM public.audit_logs").scalar_one() == "project_created"

        migrate(connection)
        assert_catalog(connection)
        assert protected_objects(connection) == head_objects
        assert execute(connection, "SELECT version_num FROM public.alembic_version").scalar_one() == HEAD

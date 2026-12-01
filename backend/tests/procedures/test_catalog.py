from uuid import uuid4

import pytest
from sqlalchemy.exc import DBAPIError

from .conftest import BASELINE, HEAD, migrate
from .fixtures import PROJECT_INPUTS, call, execute, reject

PROCEDURE_ARGUMENTS = {
    "sp_create_project": (
        ("title", "i", "text"),
        ("summary", "i", "text"),
        ("starts_at", "i", "timestamp with time zone"),
        ("target_end_at", "i", "timestamp with time zone"),
        ("opportunity_id", "i", "bigint"),
        ("independent_team_limit", "i", "integer"),
        ("project_id", "o", "bigint"),
    ),
    "sp_submit_application": (("project_id", "i", "bigint"), ("application_id", "o", "bigint")),
    "sp_add_project_member": (
        ("project_id", "i", "bigint"), ("candidate_id", "i", "bigint"), ("member_user_id", "o", "bigint"),
    ),
    "sp_update_task_status": (
        ("task_id", "i", "bigint"), ("expected_status", "i", "text"),
        ("new_status", "i", "text"), ("applied_status", "o", "text"),
    ),
    "sp_approve_expense": (
        ("expense_id", "i", "bigint"), ("expense_status", "o", "text"), ("remaining_amount", "o", "numeric"),
    ),
}
HELPERS = {"rh006_actor_id", "rh006_has_role", "rh006_lock_led_project"}


def routines(connection):
    return execute(connection, """
        SELECT p.proname, CAST(p.prokind AS text) AS kind, l.lanname,
               p.proargnames, CAST(p.proargmodes AS text[]) AS modes,
               ARRAY(
                   SELECT format_type(args.oid, NULL)
                   FROM unnest(COALESCE(p.proallargtypes, CAST(p.proargtypes AS oid[])))
                       WITH ORDINALITY AS args(oid, pos)
                   ORDER BY args.pos
               ) AS types,
               p.prosecdef, p.proconfig, p.pronargdefaults,
               pg_get_functiondef(p.oid) AS definition,
               EXISTS (
                   SELECT 1 FROM aclexplode(COALESCE(p.proacl, acldefault('f', p.proowner))) a
                   WHERE a.grantee = 0 AND a.privilege_type = 'EXECUTE'
               ) AS public_execute
        FROM pg_catalog.pg_proc p
        JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
        JOIN pg_catalog.pg_language l ON l.oid = p.prolang
        WHERE n.nspname = 'public' AND p.proname ~ '^(sp_|rh006_)'
    """).all()


def assert_catalog(connection):
    catalog = routines(connection)
    assert len(catalog) == 8
    assert {row.proname for row in catalog if row.kind == "p"} == PROCEDURE_ARGUMENTS.keys()
    assert {row.proname for row in catalog if row.kind == "f"} == HELPERS
    for row in catalog:
        assert row.lanname == "plpgsql"
        assert not row.prosecdef and not row.public_execute
        assert set(row.proconfig) == {"search_path=pg_catalog, pg_temp", "row_security=off"}
        if row.kind == "p":
            assert row.pronargdefaults == 0
            assert tuple(zip(row.proargnames, row.modes, row.types, strict=True)) == PROCEDURE_ARGUMENTS[row.proname]
            assert row.definition.startswith(f"CREATE OR REPLACE PROCEDURE public.{row.proname}(")
        else:
            assert row.definition.startswith(f"CREATE OR REPLACE FUNCTION public.{row.proname}(")


def test_fresh_install_has_native_procedures_and_exact_catalog(procedure_engine):
    with procedure_engine.connect() as connection:
        migrate(connection)
        assert execute(connection, "SELECT version_num FROM public.alembic_version").scalar_one() == HEAD
        assert_catalog(connection)


def test_public_cannot_call_or_execute_helpers(procedure_engine):
    with procedure_engine.connect() as connection:
        migrate(connection)
        # The temporary role exists only in this rolled-back transaction.
        role = f"rh006_probe_{uuid4().hex}"
        with connection.begin() as transaction:
            connection.exec_driver_sql(f'CREATE ROLE "{role}" NOLOGIN')
            connection.exec_driver_sql(f'SET LOCAL ROLE "{role}"')
            message = reject(connection, "sp_create_project", "42501", **PROJECT_INPUTS)
            assert message == "permission denied for procedure sp_create_project"
            with pytest.raises(DBAPIError) as failure, connection.begin_nested():
                execute(connection, "SELECT public.rh006_actor_id()")
            assert failure.value.orig.sqlstate == "42501"
            assert failure.value.orig.diag.message_primary == "permission denied for function rh006_actor_id"
            transaction.rollback()


def schema_inventory(connection):
    return (
        execute(connection, """
            SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public' ORDER BY tablename
        """).scalars().all(),
        execute(connection, """
            SELECT c.relname, t.tgname, pg_get_triggerdef(t.oid)
            FROM pg_catalog.pg_trigger t
            JOIN pg_catalog.pg_class c ON c.oid = t.tgrelid
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND NOT t.tgisinternal ORDER BY c.relname, t.tgname
        """).all(),
    )


def test_upgrade_downgrade_and_reupgrade_preserve_tables_triggers_and_data(procedure_engine):
    with procedure_engine.connect() as connection:
        migrate(connection, BASELINE)
    with procedure_engine.begin() as connection:
        actor = execute(connection, """
            INSERT INTO public.users (email, display_name, password_hash, is_active, created_at)
            VALUES ('migration@researchhub.example', 'Synthetic migration actor', 'test-only', true, clock_timestamp())
            RETURNING id
        """).scalar_one()
        role = execute(connection, "INSERT INTO public.roles (code) VALUES ('student') RETURNING id").scalar_one()
        execute(connection, "INSERT INTO public.user_roles (user_id, role_id) VALUES (:u, :r)", u=actor, r=role)
        before = schema_inventory(connection)
        assert len(before[0]) == 21 and before[1]

    with procedure_engine.connect() as connection:
        migrate(connection)
        with connection.begin():
            assert_catalog(connection)
            project = call(connection, "sp_create_project", actor, **PROJECT_INPUTS)["project_id"]

        migrate(connection, BASELINE, downgrade=True)
        with connection.begin():
            assert routines(connection) == []
            assert execute(connection, "SELECT version_num FROM public.alembic_version").scalar_one() == BASELINE
            assert schema_inventory(connection) == before
            assert execute(connection, "SELECT created_by FROM public.projects WHERE id = :p", p=project).scalar_one() == actor
            assert execute(connection, "SELECT action FROM public.audit_logs").scalar_one() == "project_created"

        migrate(connection)
        assert_catalog(connection)
        assert execute(connection, "SELECT version_num FROM public.alembic_version").scalar_one() == HEAD
        assert schema_inventory(connection) == before

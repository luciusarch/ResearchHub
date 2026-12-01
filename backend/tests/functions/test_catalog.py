import pytest
from sqlalchemy.exc import DBAPIError

from integrity.fixtures import add_user
from procedures.fixtures import PROJECT_INPUTS, call, execute
from views.test_catalog import assert_catalog as assert_view_catalog
from views.test_catalog import protected_objects, view_catalog

from .conftest import BASELINE, HEAD, migrate
from .fixtures import create_reader_role, record

SIGNATURES = {
    "fn_calculate_project_progress": ("project_id", "bigint", "numeric", "s", "r"),
    "fn_calculate_project_eval_score": ("project_id", "bigint", "numeric", "s", "r"),
    "fn_get_remaining_budget": ("project_id", "bigint", "numeric", "s", "r"),
    "fn_mask_email": ("email", "text", "text", "i", "s"),
}
MASK_VIEW = "v_masked_student_profiles"


def business_catalog(connection):
    return execute(connection, """
        SELECT p.proname, CAST(p.prokind AS text) AS kind, l.lanname, p.proargnames, p.pronargs,
               format_type(p.proargtypes[0], NULL) AS input_type, pg_get_function_result(p.oid) AS result_type,
               CAST(p.provolatile AS text) AS volatility, CAST(p.proparallel AS text) AS parallel,
               p.proisstrict, p.prosecdef, p.proconfig, p.proowner, p.proretset, p.prosqlbody IS NOT NULL AS parsed_body,
               ARRAY(
                   SELECT a.grantee FROM aclexplode(COALESCE(p.proacl, acldefault('f', p.proowner))) a
                   WHERE a.privilege_type = 'EXECUTE'
               ) AS execute_grantees,
               pg_get_functiondef(p.oid) AS definition
        FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
        JOIN pg_catalog.pg_language l ON l.oid = p.prolang
        WHERE n.nspname = 'public' AND p.proname ~ '^fn_' ORDER BY p.proname
    """).all()


def mask_dependencies(connection):
    return execute(connection, """
        SELECT DISTINCT v.relname, p.proname FROM pg_catalog.pg_class v
        JOIN pg_catalog.pg_namespace n ON n.oid = v.relnamespace
        JOIN pg_catalog.pg_rewrite r ON r.ev_class = v.oid AND r.rulename = '_RETURN'
        JOIN pg_catalog.pg_depend d ON d.objid = r.oid AND d.classid = 'pg_catalog.pg_rewrite'::regclass
          AND d.refclassid = 'pg_catalog.pg_proc'::regclass
        JOIN pg_catalog.pg_proc p ON p.oid = d.refobjid JOIN pg_catalog.pg_namespace s ON s.oid = p.pronamespace
        WHERE n.nspname = 'public' AND v.relkind = 'v' AND s.nspname = 'public' AND p.proname ~ '^fn_'
    """).all()


def assert_function_catalog(connection):
    rows = business_catalog(connection)
    assert len(rows) == 4 and {row.proname for row in rows} == SIGNATURES.keys()
    for row in rows:
        name, input_type, result_type, volatility, parallel = SIGNATURES[row.proname]
        assert (row.kind, row.lanname, row.pronargs, row.proargnames) == ("f", "sql", 1, [name])
        assert (row.input_type, row.result_type, row.volatility, row.parallel) == (
            input_type, result_type, volatility, parallel,
        )
        assert row.proisstrict and not row.prosecdef and not row.proretset and row.parsed_body
        assert row.proconfig == ["search_path=pg_catalog, pg_temp"]
        assert row.execute_grantees == [row.proowner]
        assert row.definition.startswith(f"CREATE OR REPLACE FUNCTION public.{row.proname}(")
    dependencies = execute(connection, """
        SELECT DISTINCT p.proname, s.nspname, v.relname
        FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
        JOIN pg_catalog.pg_depend d ON d.objid = p.oid AND d.classid = 'pg_catalog.pg_proc'::regclass
          AND d.refclassid = 'pg_catalog.pg_class'::regclass
        JOIN pg_catalog.pg_class v ON v.oid = d.refobjid AND v.relkind = 'v'
        JOIN pg_catalog.pg_namespace s ON s.oid = v.relnamespace
        WHERE n.nspname = 'public' AND p.proname ~ '^fn_'
    """).all()
    assert set(dependencies) == {
        ("fn_calculate_project_progress", "public", "v_project_progress"),
        ("fn_get_remaining_budget", "public", "v_project_budget_summary"),
        ("fn_calculate_project_eval_score", "public", "v_project_success_stats"),
    }
    assert mask_dependencies(connection) == [(MASK_VIEW, "fn_mask_email")]
    assert_view_catalog(connection)


def test_clean_install_catalog_signatures_options_and_dependencies(migrated):
    with migrated.connect() as connection:
        assert_function_catalog(connection)
        assert execute(connection, "SELECT version_num FROM public.alembic_version").scalar_one() == HEAD


def assert_denied(connection, statement, expected):
    with pytest.raises(DBAPIError) as denied, connection.begin_nested():
        execute(connection, statement)
    assert denied.value.orig.sqlstate == "42501"
    assert expected in denied.value.orig.diag.message_primary


def test_public_default_privileges_are_revoked_and_execute_does_not_grant_select(function_engine):
    with function_engine.connect() as connection:
        migrate(connection, BASELINE)
        with connection.begin():
            connection.exec_driver_sql("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO PUBLIC")
        migrate(connection)
        with connection.begin() as transaction:
            assert_function_catalog(connection)
            role = create_reader_role(connection)
            connection.exec_driver_sql(f'SET LOCAL ROLE "{role}"')
            for name in SIGNATURES:
                argument = "'a@sample.example'" if name == "fn_mask_email" else "1"
                assert_denied(connection, f"SELECT public.{name}({argument})", f"permission denied for function {name}")
            assert_denied(connection, f"SELECT user_id FROM public.{MASK_VIEW}", f"permission denied for view {MASK_VIEW}")
            connection.exec_driver_sql("RESET ROLE")
            connection.exec_driver_sql(f'GRANT EXECUTE ON FUNCTION public.fn_calculate_project_progress(bigint) TO "{role}"')
            connection.exec_driver_sql(f'SET LOCAL ROLE "{role}"')
            assert_denied(connection, "SELECT public.fn_calculate_project_progress(1)", "permission denied for view")
            transaction.rollback()
    record("REVIEW", case="actual_role_permissions", denied_functions=4, masked_view_denied=True,
           missing_relation_permission_sqlstate="42501")


def masked_value(connection, student):
    return execute(connection, f"SELECT masked_email FROM public.{MASK_VIEW} WHERE user_id = :id", id=student).scalar_one()


def existing_objects(connection):
    return [item for item in protected_objects(connection) if item.name not in SIGNATURES]


def test_migration_restores_exact_placeholder_and_preserves_existing_objects_and_data(function_engine):
    with function_engine.connect() as connection:
        migrate(connection, BASELINE)
        with connection.begin():
            student = add_user(connection, "rh008-lifecycle@researchhub.example")
            role = execute(connection, "INSERT INTO public.roles (code) VALUES ('student') RETURNING id").scalar_one()
            execute(connection, "INSERT INTO public.user_roles (user_id, role_id) VALUES (:u, :r)", u=student, r=role)
            project = call(connection, "sp_create_project", student, **PROJECT_INPUTS)["project_id"]
            baseline_objects = existing_objects(connection)
            baseline_views = view_catalog(connection)
            assert sum(row.kind == "table" for row in baseline_objects) == 21
            assert sum(row.kind == "p" for row in baseline_objects) == 5
            assert any(row.kind == "trigger" for row in baseline_objects)
            assert len(baseline_views) == 8
            assert masked_value(connection, student) == "***"
            assert mask_dependencies(connection) == []

        migrate(connection)
        with connection.begin():
            assert_function_catalog(connection)
            assert masked_value(connection, student) == "r***"
            assert existing_objects(connection) == baseline_objects
            upgraded_views = view_catalog(connection)
            assert [r for r in upgraded_views if r.relname != MASK_VIEW] == [
                r for r in baseline_views if r.relname != MASK_VIEW
            ]

        migrate(connection, BASELINE, downgrade=True)
        with connection.begin():
            assert business_catalog(connection) == [] and mask_dependencies(connection) == []
            assert execute(connection, "SELECT version_num FROM public.alembic_version").scalar_one() == BASELINE
            assert view_catalog(connection) == baseline_views and existing_objects(connection) == baseline_objects
            assert masked_value(connection, student) == "***"
            assert execute(connection, "SELECT created_by FROM public.projects WHERE id = :id", id=project).scalar_one() == student
            assert execute(connection, "SELECT action FROM public.audit_logs").scalar_one() == "project_created"

        migrate(connection)
        assert_function_catalog(connection)
        assert view_catalog(connection) == upgraded_views and existing_objects(connection) == baseline_objects
        assert execute(connection, "SELECT version_num FROM public.alembic_version").scalar_one() == HEAD
        assert masked_value(connection, student) == "r***"
        record("MIGRATION", upgrade=HEAD, downgrade=BASELINE, placeholder_restored=True, reupgrade_mask="r***")

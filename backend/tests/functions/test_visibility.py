from decimal import Decimal

import pytest

from procedures.fixtures import execute, fixture_id

from .fixtures import canonical_reports, create_reader_role, record


def grant_report_reads(connection, role):
    connection.exec_driver_sql(f"""
        GRANT SELECT ON public.v_project_progress, public.v_project_budget_summary, public.v_project_success_stats
        TO "{role}";
        GRANT SELECT (id) ON public.projects TO "{role}";
        GRANT SELECT (project_id, status) ON public.tasks TO "{role}";
        GRANT SELECT (id, project_id, allocated_amount, currency) ON public.budgets TO "{role}";
        GRANT SELECT (budget_id, amount, status) ON public.expenses TO "{role}";
        GRANT SELECT (id, project_id, status) ON public.applications TO "{role}";
        GRANT SELECT (application_id, score, published_at) ON public.application_evaluations TO "{role}";
        GRANT EXECUTE ON FUNCTION public.fn_calculate_project_progress(bigint),
            public.fn_get_remaining_budget(bigint), public.fn_calculate_project_eval_score(bigint) TO "{role}";
    """)


@pytest.mark.parametrize(("table", "condition", "view", "column", "routine", "owner_value", "visible_value"), [
    (
        "tasks", "status = 'done'", "v_project_progress", "progress_pct",
        "fn_calculate_project_progress", Decimal("25.00"), Decimal("100.00"),
    ),
    (
        "applications", "status = 'accepted'", "v_project_success_stats", "published_avg_score",
        "fn_calculate_project_eval_score", Decimal("85.00"), Decimal("85.00"),
    ),
    (
        "application_evaluations", "score <= 80", "v_project_success_stats", "published_avg_score",
        "fn_calculate_project_eval_score", Decimal("85.00"), Decimal("80.00"),
    ),
    (
        "expenses", "status = 'pending'", "v_project_budget_summary", "remaining_amount",
        "fn_get_remaining_budget", Decimal("42.25"), None,
    ),
], ids=["tasks", "applications", "evaluations", "expenses"])
def test_routines_fail_closed_under_child_rls(seeded, table, condition, view, column, routine, owner_value, visible_value):
    engine, manifest = seeded
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "fan_out", "project_id")
        assert execute(connection, f"SELECT public.{routine}(:p)", p=project).scalar_one() == owner_value
        role = create_reader_role(connection)
        grant_report_reads(connection, role)
        connection.exec_driver_sql(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        connection.exec_driver_sql(f"CREATE POLICY partial_test ON public.{table} FOR SELECT USING ({condition})")
        connection.exec_driver_sql(f'SET LOCAL ROLE "{role}"')
        assert execute(connection, "SELECT row_security_active(CAST(:relation AS regclass))",
                       relation=f"public.{table}").scalar_one()
        view_result = execute(connection, f"SELECT {column} FROM public.{view} WHERE project_id = :p",
                              p=project).scalar_one_or_none()
        assert view_result == visible_value
        result = execute(connection, f"SELECT public.{routine}(:p)", p=project).scalar_one()
        assert result is None
        if table == "expenses":
            unguarded = execute(connection, """
                SELECT b.allocated_amount - COALESCE((
                    SELECT sum(e.amount) FROM public.expenses e WHERE e.budget_id = b.id AND e.status = 'approved'
                ), 0) FROM public.budgets b WHERE b.project_id = :p
            """, p=project).scalar_one()
            assert unguarded == Decimal("100.00")
        else:
            unguarded = view_result
        connection.rollback()
    record("REVIEW", case="child_rls", relation=table, owner_value=owner_value, unguarded_value=unguarded,
           view_value=view_result, function_value=result)


def test_inaccessible_project_and_budget_rows_are_null(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "fan_out", "project_id")
        role = create_reader_role(connection)
        grant_report_reads(connection, role)
        connection.exec_driver_sql("ALTER TABLE public.projects ENABLE ROW LEVEL SECURITY")
        connection.exec_driver_sql("ALTER TABLE public.budgets ENABLE ROW LEVEL SECURITY")
        connection.exec_driver_sql(f'SET LOCAL ROLE "{role}"')
        actual = canonical_reports(connection, project)
        assert actual == {"progress": None, "remaining_budget": None, "published_score": None}
        connection.rollback()
    record("REVIEW", case="inaccessible_rows", values=actual)


def test_temporary_decoy_relations_do_not_change_canonical_function_results(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "fan_out", "project_id")
        expected = canonical_reports(connection, project)
        for view, column in (
            ("v_project_progress", "progress_pct"),
            ("v_project_budget_summary", "remaining_amount"),
            ("v_project_success_stats", "published_avg_score"),
        ):
            connection.exec_driver_sql(
                f"CREATE TEMP TABLE {view} (project_id bigint, {column} numeric) ON COMMIT DROP"
            )
            execute(connection, f"INSERT INTO pg_temp.{view} (project_id, {column}) VALUES (:p, -1)", p=project)
        connection.exec_driver_sql("SET LOCAL search_path = pg_temp, public, pg_catalog")
        assert execute(connection, "SELECT progress_pct FROM v_project_progress").scalar_one() == Decimal("-1")
        assert canonical_reports(connection, project) == expected

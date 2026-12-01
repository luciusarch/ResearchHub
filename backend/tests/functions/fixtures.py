import json
from uuid import uuid4

from procedures.fixtures import execute


def canonical_reports(connection, project_id):
    actual = execute(connection, """
        SELECT public.fn_calculate_project_progress(:p) AS progress,
               public.fn_get_remaining_budget(:p) AS remaining_budget,
               public.fn_calculate_project_eval_score(:p) AS published_score
    """, p=project_id).mappings().one()
    expected = execute(connection, """
        SELECT (SELECT progress_pct FROM public.v_project_progress WHERE project_id = :p) AS progress,
               (SELECT remaining_amount FROM public.v_project_budget_summary WHERE project_id = :p) AS remaining_budget,
               (SELECT published_avg_score FROM public.v_project_success_stats WHERE project_id = :p) AS published_score
    """, p=project_id).mappings().one()
    assert actual == expected
    for value in actual.values():
        if value is not None:
            assert value.as_tuple().exponent == -2
    return dict(actual)


def record(kind, **payload):
    print(f"RH008_{kind} " + json.dumps(payload, sort_keys=True, default=str))


def create_reader_role(connection):
    role = f"rh008_probe_{uuid4().hex}"
    connection.exec_driver_sql(f'CREATE ROLE "{role}" NOLOGIN NOSUPERUSER NOBYPASSRLS')
    return role

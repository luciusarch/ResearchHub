"""Real PostgreSQL execution, isolated candidate lifecycle and correctness checks."""

from contextlib import contextmanager
from time import perf_counter

import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError

from .dataset import snapshot
from .evidence import result_signature, sample, statistics
from .registry import CANDIDATES, WORKLOADS

EXPLAIN = "EXPLAIN (ANALYZE, BUFFERS, SETTINGS, WAL, FORMAT JSON) "

INDEX_SQL = """
    SELECT ix.relname, t.relname, pg_get_indexdef(ix.oid), i.indisvalid, i.indisready,
           i.indisunique, i.indisprimary, pg_relation_size(ix.oid)
    FROM pg_catalog.pg_index i JOIN pg_catalog.pg_class ix ON ix.oid=i.indexrelid
    JOIN pg_catalog.pg_class t ON t.oid=i.indrelid
    WHERE t.relnamespace='public'::regnamespace AND t.relname<>'alembic_version'
    ORDER BY ix.relname
"""


def inventory(db):
    return {row[0]: tuple(row[1:]) for row in db.exec_driver_sql(INDEX_SQL)}


def structure(indexes):
    return {key: value[:-1] for key, value in indexes.items()}


@contextmanager
def configuration(engine, baseline, keys):
    created = []
    sizes = {}
    try:
        with engine.begin() as db:
            if structure(inventory(db)) != structure(baseline):
                raise ValueError("Required benchmark baseline index inventory changed")
            for key in keys:
                candidate = CANDIDATES[key]
                started = perf_counter()
                db.exec_driver_sql(candidate.ddl)
                build_ms = (perf_counter() - started) * 1000
                created.append(candidate)
                idx_bytes, heap_bytes, indexes_bytes, total_bytes = db.exec_driver_sql("""
                    SELECT pg_relation_size(to_regclass(%s)), pg_relation_size(to_regclass(%s)),
                           pg_indexes_size(to_regclass(%s)), pg_total_relation_size(to_regclass(%s))
                """, (f"public.{candidate.name}", *((f"public.{candidate.table}",) * 3))).one()
                sizes[key] = dict(index_bytes=idx_bytes, heap_bytes=heap_bytes, indexes_bytes=indexes_bytes,
                                  total_relation_bytes=total_bytes, build_ms=build_ms)
            current = inventory(db)
            expected = set(baseline) | {CANDIDATES[k].name for k in keys}
            if set(current) != expected or not all(r[2] and r[3] for r in current.values()):
                raise ValueError("Candidate index inventory is missing or invalid")
            if structure({name: current[name] for name in baseline}) != structure(baseline):
                raise ValueError("Candidate changed an existing index")
            db.exec_driver_sql("ANALYZE")
        yield sizes
    finally:
        if created:
            with engine.begin() as db:
                for idx in reversed(created):
                    db.exec_driver_sql(f"DROP INDEX IF EXISTS public.{idx.name}")


def activate(db, actor):
    db.exec_driver_sql("SET LOCAL SESSION AUTHORIZATION rh_app")
    db.exec_driver_sql("SELECT set_config('researchhub.actor_id', %s, true)", (str(actor),))
    if db.exec_driver_sql("SELECT current_user").scalar_one() != "rh_app":
        raise ValueError("Restricted role switch failed")


def signature(result, ordered):
    columns = [[c.name, c.type_code] for c in result.cursor.description]
    return result_signature(columns, result.all(), ordered)


def measure_query(engine, workload_id, params, warmups, repetitions, timeout):
    workload = WORKLOADS[workload_id]
    with engine.begin() as db:
        db.exec_driver_sql("SELECT set_config('statement_timeout', %s, true)", (f"{timeout}ms",))
        db.exec_driver_sql("SET LOCAL TIME ZONE 'UTC'")
        if workload.role == "rh_app":
            activate(db, params[workload.actor_key])
        query = sa.text(workload.sql)
        value = signature(db.execute(query, params), workload.ordered)
        if value["rows"] == 0:
            raise ValueError(f"{workload_id} returned an empty result")
        explain = sa.text(EXPLAIN + workload.sql)
        plans = []
        for n in range(warmups + repetitions):
            document = db.execute(explain, params).scalar_one()
            if n >= warmups:
                plans.append(document)
        if signature(db.execute(query, params), workload.ordered) != value:
            raise ValueError(f"{workload_id} result changed during measurement")
        role = db.exec_driver_sql("SELECT current_user").scalar_one()
    return value, plans, role


def measure_write(engine, warmups, repetitions):
    with engine.connect() as db:
        task = db.exec_driver_sql("""
            SELECT min(id) FROM public.tasks WHERE project_id=3 AND status='todo'
        """).scalar_one()
    plans = []
    for n in range(warmups + repetitions):
        with engine.connect() as db, db.begin() as transaction:
            plan = db.exec_driver_sql(EXPLAIN + """
                UPDATE public.tasks SET updated_at=updated_at + interval '1 second' WHERE id=%s
            """, (task,)).scalar_one()
            if n >= warmups:
                plans.append(plan)
            transaction.rollback()
    return plans


def check_security(engine, params):
    from decimal import Decimal

    with engine.begin() as db:
        activate(db, params["fanout_leader"])
        progress = db.exec_driver_sql("""
            SELECT progress_pct FROM public.v_project_progress WHERE project_id=2
        """).scalar_one()
        budget = db.exec_driver_sql("""
            SELECT approved_amount,pending_amount,remaining_amount
            FROM public.v_project_budget_summary WHERE project_id=2
        """).one()
        score = db.exec_driver_sql("""
            SELECT published_avg_score FROM public.v_project_success_stats WHERE project_id=2
        """).scalar_one()
        if (progress, *budget, score) != tuple(map(Decimal, ("25.00", "57.75", "80.00", "42.25", "85.00"))):
            raise ValueError("The fan_out reporting fixture changed")
        student_audit = db.exec_driver_sql("SELECT count(*) FROM public.v_audit_events").scalar_one()
        if student_audit != 0:
            raise ValueError("Student benchmark actor can view audit events")
        for sql in ("SELECT email,phone,password_hash FROM public.users", "SELECT new_data FROM public.audit_logs"):
            try:
                with db.begin_nested():
                    db.exec_driver_sql(sql)
            except DBAPIError as error:
                if error.orig.sqlstate != "42501":
                    raise
            else:
                raise ValueError("A protected source column became readable")
    with engine.connect() as db:
        outsider = db.exec_driver_sql("""
            SELECT u.id FROM public.users u
            WHERE NOT EXISTS (SELECT FROM public.project_members m WHERE m.user_id=u.id)
            AND EXISTS (SELECT FROM public.user_roles ur JOIN public.roles r ON r.id=ur.role_id
                        WHERE ur.user_id=u.id AND r.code='student') ORDER BY u.id DESC LIMIT 1
        """).scalar_one()
    with engine.begin() as db:
        activate(db, outsider)
        outsider_tasks = db.exec_driver_sql("SELECT count(*) FROM public.tasks WHERE project_id=3").scalar_one()
        profiles = db.exec_driver_sql("SELECT user_id FROM public.v_masked_student_profiles").scalars().all()
        if outsider_tasks != 0 or profiles != [outsider]:
            raise ValueError("Outsider benchmark actor has unexpected visibility")
    with engine.begin() as db:
        activate(db, params["admin"])
        admin_audit = db.exec_driver_sql("SELECT count(*) FROM public.v_audit_events").scalar_one()
        if admin_audit <= 0:
            raise ValueError("Administrator benchmark actor cannot view the audit fixture")
    return {"progress": str(progress), "approved_try": str(budget.approved_amount),
            "pending_try": str(budget.pending_amount), "remaining_try": str(budget.remaining_amount),
            "published_score": str(score), "student_audit_rows": student_audit,
            "outsider_task_rows": outsider_tasks, "outsider_profile_rows": len(profiles),
            "protected_column_sqlstate": "42501", "admin_audit_visible": admin_audit > 0}

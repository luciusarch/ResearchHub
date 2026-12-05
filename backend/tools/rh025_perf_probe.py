"""RH-025 isolated PostgreSQL 18.6 query & EXPLAIN (ANALYZE, BUFFERS) performance probe.

Follows RH-011's 2-warmup + 7-measured methodology on an isolated seeded PostgreSQL
database without modifying any RH-011 historical benchmark artifacts.
"""

from __future__ import annotations

import json
import os
import statistics
import sys
from datetime import datetime, timezone
from sqlalchemy import create_engine, text

THRESHOLDS_MS = {
    "P01_dashboard_projects": 100.0,
    "P02_project_progress_view": 100.0,
    "P03_budget_balance_view": 100.0,
    "P04_opportunity_search": 100.0,
    "P05_research_resources": 100.0,
    "P06_mentor_workload": 100.0,
    "P07_observatory_catalog": 150.0,
    "P08_admin_accounts": 100.0,
}

QUERIES = {
    "P01_dashboard_projects": "SELECT id, title, status FROM public.projects ORDER BY id DESC LIMIT 20",
    "P02_project_progress_view": "SELECT project_id, progress_pct, done_count, eligible_count FROM public.v_project_progress ORDER BY project_id LIMIT 50",
    "P03_budget_balance_view": "SELECT project_id, currency, allocated_amount, remaining_amount FROM public.v_project_budget_summary ORDER BY project_id LIMIT 50",
    "P04_opportunity_search": "SELECT id, title, status FROM public.opportunities WHERE status = 'open' ORDER BY id LIMIT 20",
    "P05_research_resources": "SELECT id, project_id, title, doi FROM public.research_resources ORDER BY id LIMIT 50",
    "P06_mentor_workload": "SELECT advisor_id, active_project_count, upcoming_session_count FROM public.v_mentor_workload ORDER BY advisor_id LIMIT 50",
    "P07_observatory_catalog": "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY relname",
    "P08_admin_accounts": "SELECT id, display_name, is_active FROM public.users ORDER BY id LIMIT 50",
}


def measure(conn, sql: str, warmups: int = 2, runs: int = 7) -> dict:
    for _ in range(warmups):
        conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}")).scalar_one()
    times: list[float] = []
    plans: list[dict] = []
    row_counts: list[int] = []
    for _ in range(runs):
        plan = conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}")).scalar_one()[0]
        times.append(float(plan["Execution Time"]))
        row_counts.append(int(plan["Plan"].get("Actual Rows", 0)))
        plans.append(plan)
    sorted_t = sorted(times)
    p95_idx = min(len(sorted_t) - 1, int(round(0.95 * (len(sorted_t) - 1))))
    last_plan = plans[-1]["Plan"]
    return {
        "warmups": warmups,
        "runs": runs,
        "median_ms": round(statistics.median(times), 3),
        "p95_ms": round(sorted_t[p95_idx], 3),
        "min_ms": round(min(times), 3),
        "max_ms": round(max(times), 3),
        "rows_consistent": len(set(row_counts)) == 1,
        "rows": row_counts[0],
        "shared_hit_blocks": int(last_plan.get("Shared Hit Blocks", 0)),
        "shared_read_blocks": int(last_plan.get("Shared Read Blocks", 0)),
        "node_type": last_plan.get("Node Type", ""),
    }


def main() -> int:
    dsn = os.environ["RH025_PERF_DSN"]
    engine = create_engine(dsn)
    with engine.connect() as conn:
        pg_version = conn.execute(text("SHOW server_version")).scalar_one()
        revision = conn.execute(text("SELECT version_num FROM public.alembic_version")).scalar_one()
        counts = {
            tbl: conn.execute(text(f"SELECT count(*) FROM public.{tbl}")).scalar_one()
            for tbl in ("users", "projects", "tasks", "opportunities", "expenses", "research_resources", "mentor_sessions")
        }
        index_bytes = conn.execute(text("""
            SELECT COALESCE(sum(pg_relation_size(i.indexrelid)), 0)
            FROM pg_index i JOIN pg_class c ON c.oid = i.indrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public'
        """)).scalar_one()
        results = {}
        all_pass = True
        for name, sql in QUERIES.items():
            m = measure(conn, sql)
            m["threshold_ms"] = THRESHOLDS_MS[name]
            m["pass"] = m["median_ms"] <= THRESHOLDS_MS[name] and m["rows_consistent"]
            if not m["pass"]:
                all_pass = False
            results[name] = m
    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "postgres_version": pg_version,
        "alembic_revision": revision,
        "methodology": "2 warmups + 7 EXPLAIN (ANALYZE, BUFFERS) runs; P95 = nearest-rank on n=7 (small-sample limitation noted)",
        "table_counts": counts,
        "public_index_bytes": int(index_bytes),
        "all_thresholds_passed": all_pass,
        "queries": results,
    }
    print(json.dumps(report, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())

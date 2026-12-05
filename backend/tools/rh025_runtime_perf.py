"""RH-025 restricted-role SQL + controlled HTTP API performance probe.

Measures product SQL under the real restricted rh_app LOGIN + transaction-local actor
context (verifying live session_user, current_user, and current_setting('researchhub.actor_id', true)
inside each transaction, 7 raw execution samples, SHA-256 normalized result-row hashes,
nearest-rank P95, and safe EXPLAIN ANALYZE BUFFERS plan nodes), including both empty-scope
and non-empty coordinator/advisor workloads, plus controlled HTTP API latency at
concurrency 1 and 4 with cross-group hash equality and canonical SQL-to-HTTP checks.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
import statistics
import sys
import time
from urllib.request import Request, urlopen

from sqlalchemy import create_engine, text

SQL_THRESHOLDS_MS = {
    "P01_dashboard_projects": 100.0,
    "P02_project_progress_view": 100.0,
    "P03_budget_balance_view": 100.0,
    "P04_opportunity_search": 100.0,
    "P04b_opportunity_search_coordinator": 100.0,
    "P05_research_resources": 100.0,
    "P06_mentor_workload": 100.0,
    "P06b_mentor_workload_advisor": 100.0,
    "P07_observatory_catalog": 150.0,
    "P08_admin_accounts": 100.0,
}

HTTP_THRESHOLD_MS = 500.0

LEADER_QUERIES = {
    "P01_dashboard_projects": "SELECT id, title, status FROM public.projects ORDER BY id DESC LIMIT 20",
    "P02_project_progress_view": "SELECT project_id, progress_pct, done_count, eligible_count FROM public.v_project_progress ORDER BY project_id LIMIT 50",
    "P03_budget_balance_view": "SELECT project_id, currency, allocated_amount, remaining_amount FROM public.v_project_budget_summary ORDER BY project_id LIMIT 50",
    "P04_opportunity_search": "SELECT id, title, status FROM public.opportunities WHERE status = 'open' ORDER BY id LIMIT 20",
    "P05_research_resources": "SELECT id, project_id, title, doi FROM public.research_resources ORDER BY id LIMIT 50",
    "P06_mentor_workload": "SELECT advisor_id, active_project_count, upcoming_session_count FROM public.v_mentor_workload ORDER BY advisor_id LIMIT 50",
}

NONEMPTY_ROLE_QUERIES = {
    "P04b_opportunity_search_coordinator": (
        "SELECT id, title, status FROM public.opportunities WHERE status = 'open' ORDER BY id LIMIT 20",
        "coordinator",
    ),
    "P06b_mentor_workload_advisor": (
        "SELECT advisor_id, active_project_count, upcoming_session_count FROM public.v_mentor_workload ORDER BY advisor_id LIMIT 50",
        "advisor",
    ),
}

CATALOG_QUERIES = {
    "P07_observatory_catalog": "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY relname",
    "P08_admin_accounts": "SELECT id, display_name, is_active FROM public.users ORDER BY id LIMIT 50",
}


def nearest_rank_p95(values: list[float]) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int((0.95 * len(s) + 0.999999)) - 1))
    return round(s[idx], 3)


def result_digest(rows: list) -> str:
    payload = json.dumps([[str(c) for c in row] for row in rows], separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def collect_nodes(node: dict) -> list[str]:
    out = [node.get("Node Type", "")]
    for child in node.get("Plans", []) or []:
        out.extend(collect_nodes(child))
    return out


def measure_sql(engine, sql: str, actor_id: int | None, warmups: int = 2, runs: int = 7) -> dict:
    def exec_once(explain: bool):
        with engine.connect() as conn:
            with conn.begin():
                if actor_id is not None:
                    conn.execute(text("SELECT set_config('researchhub.actor_id', :aid, true)"), {"aid": str(actor_id)})
                ctx = conn.execute(
                    text("SELECT session_user::text, current_user::text, current_setting('researchhub.actor_id', true)")
                ).one()
                if explain:
                    plan = conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}")).scalar_one()[0]
                    return ctx, plan
                rows = conn.execute(text(sql)).fetchall()
                return ctx, rows

    for _ in range(warmups):
        exec_once(True)

    samples: list[float] = []
    hashes: list[str] = []
    observed_contexts: set[tuple[str, str, str | None]] = set()
    last_plan: dict = {}
    last_ctx: tuple[str, str, str | None] = ("", "", None)
    row_count = 0
    for _ in range(runs):
        last_ctx, rows = exec_once(False)
        observed_contexts.add((last_ctx[0], last_ctx[1], last_ctx[2]))
        hashes.append(result_digest(rows))
        row_count = len(rows)
        plan_ctx, plan = exec_once(True)
        observed_contexts.add((plan_ctx[0], plan_ctx[1], plan_ctx[2]))
        samples.append(round(float(plan["Execution Time"]), 3))
        last_plan = plan["Plan"]

    expected_setting = str(actor_id) if actor_id is not None else None
    actor_context_verified = (
        len(observed_contexts) == 1
        and (last_ctx[2] == expected_setting if actor_id is not None else last_ctx[2] in (None, ""))
    )

    return {
        "session_user": last_ctx[0],
        "current_user": last_ctx[1],
        "actor_id": actor_id,
        "observed_actor_id": last_ctx[2],
        "actor_context_verified": actor_context_verified,
        "warmups": warmups,
        "runs": runs,
        "samples_ms": samples,
        "median_ms": round(statistics.median(samples), 3),
        "p95_ms": nearest_rank_p95(samples),
        "min_ms": min(samples),
        "max_ms": max(samples),
        "rows": row_count,
        "result_sha256": hashes[0],
        "result_hash_consistent": len(set(hashes)) == 1,
        "shared_hit_blocks": int(last_plan.get("Shared Hit Blocks", 0)),
        "shared_read_blocks": int(last_plan.get("Shared Read Blocks", 0)),
        "plan_nodes": collect_nodes(last_plan),
        "threshold_metric": "median_ms",
    }


def http_get_json(base_url: str, path: str, token: str) -> tuple[int, float, str, bytes]:
    req = Request(f"{base_url}{path}", headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
    t0 = time.perf_counter()
    with urlopen(req, timeout=15) as resp:
        body = resp.read()
        ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return resp.status, ms, hashlib.sha256(body).hexdigest(), body


def measure_http(base_url: str, path: str, token: str, actor_scope: str, actor_id: int, concurrency: int, total: int = 8) -> tuple[dict, bytes | None]:
    def one(_: int):
        try:
            return http_get_json(base_url, path, token)
        except Exception:
            return (0, 0.0, "", b"")

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(one, range(total)))
    ok = [r for r in results if r[0] == 200]
    times = [r[1] for r in ok]
    hashes = [r[2] for r in ok]
    med = round(statistics.median(times), 3) if times else -1.0
    consistent = len(ok) == total and len(set(hashes)) == 1
    entry = {
        "endpoint": path,
        "actor_scope": actor_scope,
        "actor_id": actor_id,
        "concurrency": concurrency,
        "requests": total,
        "succeeded": len(ok),
        "failed": total - len(ok),
        "samples_ms": times,
        "median_ms": med,
        "p95_ms": nearest_rank_p95(times) if times else -1.0,
        "min_ms": min(times) if times else -1.0,
        "max_ms": max(times) if times else -1.0,
        "response_sha256": hashes[0] if consistent else "",
        "result_hash_consistent": consistent,
        "threshold_metric": "median_ms",
        "threshold_ms": HTTP_THRESHOLD_MS,
        "pass": consistent and med <= HTTP_THRESHOLD_MS,
    }
    return entry, (ok[0][3] if ok else None)


def main() -> int:
    app_engine = create_engine(os.environ["RH025_APP_DSN"])
    owner_engine = create_engine(os.environ["RH025_OWNER_DSN"])
    actor_id = int(os.environ["RH025_ACTOR_ID"])
    coordinator_id = int(os.environ["RH025_COORDINATOR_ACTOR_ID"])
    advisor_id = int(os.environ["RH025_ADVISOR_ACTOR_ID"])
    project_id = int(os.environ["RH025_PROJECT_ID"])
    base_url = os.environ["RH025_API_URL"].rstrip("/")
    token = os.environ["RH025_API_TOKEN"]
    source_commit = os.environ.get("RH025_SOURCE_COMMIT", "unknown")

    with owner_engine.connect() as conn:
        pg_version = conn.execute(text("SHOW server_version")).scalar_one()
        revision = conn.execute(text("SELECT version_num FROM public.alembic_version")).scalar_one()
        counts = {
            tbl: conn.execute(text(f"SELECT count(*) FROM public.{tbl}")).scalar_one()
            for tbl in ("users", "projects", "tasks", "opportunities", "expenses", "research_resources", "mentor_sessions")
        }
        index_bytes = int(conn.execute(text("""
            SELECT COALESCE(sum(pg_relation_size(i.indexrelid)), 0)
            FROM pg_index i JOIN pg_class c ON c.oid = i.indrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public'
        """)).scalar_one())

    with app_engine.connect() as conn:
        with conn.begin():
            conn.execute(text("SELECT set_config('researchhub.actor_id', :aid, true)"), {"aid": str(actor_id)})
            sql_project_resources_count = int(conn.execute(
                text("SELECT count(*) FROM public.research_resources WHERE project_id = :pid"),
                {"pid": project_id},
            ).scalar_one())

    me_status, _, _, me_body = http_get_json(base_url, "/api/v1/auth/me", token)
    me_payload = json.loads(me_body.decode("utf-8")) if me_status == 200 else {}
    http_actor_id = int(me_payload.get("id", -1)) if isinstance(me_payload, dict) else -1
    http_actor_matches_sql = me_status == 200 and http_actor_id == actor_id

    sql_results = {}
    all_pass = http_actor_matches_sql

    for name, sql in LEADER_QUERIES.items():
        m = measure_sql(app_engine, sql, actor_id=actor_id)
        m["category"] = "restricted_runtime_rh_app"
        m["actor_role"] = "leader"
        m["threshold_ms"] = SQL_THRESHOLDS_MS[name]
        m["pass"] = (
            m["median_ms"] <= m["threshold_ms"]
            and m["result_hash_consistent"]
            and m["session_user"] == "rh_app"
            and m["current_user"] == "rh_app"
            and m["actor_context_verified"]
        )
        if not m["pass"]:
            all_pass = False
        sql_results[name] = m

    role_ids = {"coordinator": coordinator_id, "advisor": advisor_id}
    for name, (sql, role_label) in NONEMPTY_ROLE_QUERIES.items():
        rid = role_ids[role_label]
        m = measure_sql(app_engine, sql, actor_id=rid)
        m["category"] = "restricted_runtime_rh_app_nonempty"
        m["actor_role"] = role_label
        m["threshold_ms"] = SQL_THRESHOLDS_MS[name]
        m["pass"] = (
            m["median_ms"] <= m["threshold_ms"]
            and m["result_hash_consistent"]
            and m["session_user"] == "rh_app"
            and m["current_user"] == "rh_app"
            and m["actor_context_verified"]
            and m["rows"] >= 1
        )
        if not m["pass"]:
            all_pass = False
        sql_results[name] = m

    for name, sql in CATALOG_QUERIES.items():
        m = measure_sql(owner_engine, sql, actor_id=None)
        m["category"] = "owner_catalog"
        m["actor_role"] = "owner"
        m["threshold_ms"] = SQL_THRESHOLDS_MS[name]
        m["pass"] = (
            m["median_ms"] <= m["threshold_ms"]
            and m["result_hash_consistent"]
            and m["actor_context_verified"]
        )
        if not m["pass"]:
            all_pass = False
        sql_results[name] = m

    http_endpoints = [
        ("/api/v1/dashboard/summary", "authenticated_leader"),
        ("/api/v1/opportunities?limit=20", "authenticated_leader"),
        ("/api/v1/projects?limit=20", "authenticated_leader"),
        ("/api/v1/analytics/summary", "authenticated_leader"),
        (f"/api/v1/projects/{project_id}/resources", "authenticated_leader"),
    ]
    http_results = []
    sample_bodies: dict[str, bytes] = {}
    by_endpoint: dict[str, dict[int, dict]] = {}
    for path, scope in http_endpoints:
        by_endpoint[path] = {}
        for conc in (1, 4):
            r, body = measure_http(base_url, path, token, scope, actor_id=actor_id, concurrency=conc, total=8)
            if not r["pass"]:
                all_pass = False
            http_results.append(r)
            by_endpoint[path][conc] = r
            if conc == 1 and body is not None:
                sample_bodies[path] = body

    concurrency_equiv: dict[str, dict] = {}
    for path, groups in by_endpoint.items():
        h1 = groups[1]["response_sha256"]
        h4 = groups[4]["response_sha256"]
        eq = bool(h1) and h1 == h4
        concurrency_equiv[path] = {
            "concurrency_1_sha256": h1,
            "concurrency_4_sha256": h4,
            "equal": eq,
        }
        if not eq:
            all_pass = False

    projects_payload = json.loads(sample_bodies["/api/v1/projects?limit=20"].decode("utf-8"))
    resources_payload = json.loads(sample_bodies[f"/api/v1/projects/{project_id}/resources"].decode("utf-8"))
    http_projects_count = len(projects_payload.get("items", []))
    http_resources_count = len(resources_payload.get("items", []))
    sql_projects_count = sql_results["P01_dashboard_projects"]["rows"]

    sql_http_consistency = {
        "http_actor_id": http_actor_id,
        "sql_actor_id": actor_id,
        "actor_identity_match": http_actor_matches_sql,
        "projects_sql_rows": sql_projects_count,
        "projects_http_items": http_projects_count,
        "projects_match": http_projects_count == sql_projects_count,
        "project_resources_project_id": project_id,
        "project_resources_sql_rows": sql_project_resources_count,
        "project_resources_http_items": http_resources_count,
        "project_resources_match": http_resources_count == sql_project_resources_count,
    }
    if not (
        sql_http_consistency["actor_identity_match"]
        and sql_http_consistency["projects_match"]
        and sql_http_consistency["project_resources_match"]
    ):
        all_pass = False

    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": source_commit,
        "postgres_version": pg_version,
        "alembic_revision": revision,
        "sql_methodology": "2 warmups + 7 measured runs (result SHA-256 hash + EXPLAIN ANALYZE BUFFERS); nearest-rank P95 on n=7 (reported separately from pre-defined median threshold); product queries executed under restricted rh_app LOGIN + SET LOCAL researchhub.actor_id verified via current_setting('researchhub.actor_id', true)",
        "http_methodology": "Controlled Compose HTTP reads at concurrency 1 and 4 (8 requests each); nearest-rank P95 on n=8 (reported separately from pre-defined median threshold 500.0 ms); cross-group SHA-256 equality and canonical SQL-to-HTTP checks enforced",
        "p95_note": "Nearest-rank P95 is reported separately from the pre-defined median threshold (small-sample limitation: n=7 SQL, n=8 HTTP).",
        "actors": {
            "leader_id": actor_id,
            "coordinator_id": coordinator_id,
            "advisor_id": advisor_id,
            "project_id": project_id,
        },
        "table_counts": counts,
        "public_index_bytes": index_bytes,
        "all_thresholds_passed": all_pass,
        "sql_queries": sql_results,
        "http_endpoints": http_results,
        "http_concurrency_equivalence": concurrency_equiv,
        "sql_http_consistency": sql_http_consistency,
    }
    print(json.dumps(report, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())

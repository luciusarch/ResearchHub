"""Command-line entry point for reproducible, disposable PostgreSQL measurements."""

import argparse
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
import os
import platform
from random import Random
import re
from uuid import uuid4

from app.core.config import Settings
from app.seed.dataset import DEFAULT_REFERENCE_TIME

from .dataset import BASE, DISTRIBUTIONS, SCALES, allocation, prepare, snapshot
from .evidence import SCHEMA, digest, effect, manifest, read_json, read_plan, safe_plan, sample, statistics, validate, write_json
from .measure import check_security, configuration, inventory, measure_query, measure_write
from .registry import CANDIDATES, VERSION, WORKLOADS, parameters
from .targets import connect, identity, target, validate_settings

SETTINGS = (
    "shared_buffers", "work_mem", "effective_cache_size", "random_page_cost", "seq_page_cost", "jit",
    "max_parallel_workers", "max_parallel_workers_per_gather", "max_worker_processes", "block_size",
    "track_io_timing", "track_wal_io_timing", "default_transaction_isolation", "temp_buffers", "plan_cache_mode",
)


def environment(engine):
    with engine.connect() as db:
        values = {k: db.exec_driver_sql("SELECT current_setting(%s)", (k,)).scalar_one() for k in SETTINGS}
        pg = db.exec_driver_sql("SHOW server_version").scalar_one()
        version = db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one()
    limits = {}
    for name in ("cpu.max", "memory.max"):
        path = Path("/sys/fs/cgroup") / name
        limits[name] = path.read_text().strip() if path.is_file() else None
    return {"postgresql": pg, "alembic": version, "settings": values, "os": platform.system(),
            "kernel": platform.release(), "architecture": platform.machine(),
            "container_runtime": "Docker" if Path("/.dockerenv").exists() else None,
            "runner_visible_logical_cpus": os.cpu_count(), "runner_cgroup_limits": limits,
            "postgresql_storage_medium": None, "host_cpu_model": None}


@contextmanager
def reuse(settings, data):
    name = data["database"]["name"]
    engine = connect(settings, name)
    try:
        with engine.begin() as db:
            if identity(db, name) != data["database"]["oid"]:
                raise ValueError("Reused benchmark database identity does not match")
            if db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() != BASE:
                raise ValueError("Reused benchmark database revision does not match")
            counts, fingerprint = snapshot(db)
            if counts != data["data"]["counts"] or fingerprint != data["data"]["fingerprint"]:
                raise ValueError("Reused benchmark dataset does not match the measurements")
        yield engine, data["database"]
    finally:
        engine.dispose()


def ordered_blocks(phase, retained, workload_ids, seed, scale, profile):
    work = set(workload_ids)
    order = [("baseline", (), workload_ids)]
    if phase in ("candidates", "full"):
        for key in CANDIDATES:
            associated = [wid for wid in workload_ids if key in WORKLOADS[wid].candidates]
            if associated:
                order.append((key, (key,), associated))
    if phase in ("optimized", "full"):
        order.append(("optimized", tuple(retained), workload_ids))
    if phase == "optimized":
        order = order[1:]
    Random(seed).shuffle(order)
    offset = (list(SCALES).index(scale) * len(DISTRIBUTIONS) + DISTRIBUTIONS.index(profile)) % len(order)
    order = order[offset:] + order[:offset]
    assert all(set(ids) <= work for _, _, ids in order)
    return order


def compare_records(records, prior):
    base = {r["workload"]: r for r in prior + records if r["configuration"] == "baseline"}
    for record in records:
        if record["workload"] not in base:
            raise ValueError("Missing compatible baseline workload")
        other = base[record["workload"]]
        for key in ("signature", "parameter_fingerprint", "role", "actor", "security_scope"):
            if record[key] != other[key]:
                raise ValueError(f"Non-equivalent result or context for {record['workload']}")
        record["equivalent"] = True
        record["effect"] = effect(other["statistics"], record["statistics"])
    refs = {}
    relevant = {(r["configuration"], r["workload"]): r for r in prior + records}
    for config in ("baseline", "optimized"):
        for app, ref in (("Q01", "Q01R"), ("Q04", "Q04R")):
            a, b = relevant.get((config, app)), relevant.get((config, ref))
            if a and b:
                if a["signature"] != b["signature"]:
                    raise ValueError("Administrative reference differs from authorized result")
                refs[f"{config}:{app}"] = {
                    "reference": ref, "equivalent": True, "authorized_ms": a["statistics"]["median_ms"],
                    "explicit_scope_reference_ms": b["statistics"]["median_ms"],
                    "interpretation": "authorized-path cost; query and role differ",
                }
    return refs


def measure_dataset(engine, identification, dataset, options, scale, profile, prior):
    params = {}
    records = []
    writes = {}
    inventories = {}
    with engine.begin() as db:
        baseline = inventory(db)
        if len(baseline) != 29 or not all(row[2] and row[3] and row[4] for row in baseline.values()):
            raise ValueError("Baseline must contain the 29 valid unique or constraint-backed indexes")
        params = parameters(db, options.reference_time)
    security = check_security(engine, params)
    order = ordered_blocks(options.phase, options.retain, options.workload, options.seed, scale, profile)
    for label, keys, ids in order:
        with configuration(engine, baseline, keys) as sizes:
            with engine.connect() as db:
                indexes = inventory(db)
            inventories[label] = {"indexes": indexes, "storage": sizes}
            raw = {}
            for wid in ids:
                result, plans, role = measure_query(engine, wid, params, options.warmups,
                                                   options.repetitions, options.timeout_ms)
                workload = WORKLOADS[wid]
                bind_names = set(re.findall(r"(?<!:):([a-z_]+)", workload.sql))
                raw[wid] = plans
                records.append({
                    "workload": wid, "configuration": label, "signature": result,
                    "actor": params[workload.actor_key], "security_scope": workload.role, "role": role,
                    "parameter_fingerprint": digest({k: params[k] for k in bind_names}),
                    "statistics": statistics([sample(p) for p in plans]),
                    "node_summary": safe_plan(read_plan(plans[0])["Plan"]),
                    "raw": f"plans-{scale}-{profile}-{label}.json.gz",
                })
            write_json(options.output / f"plans-{scale}-{profile}-{label}.json.gz", raw)
            # Preserve calibrated observations even if a later configuration fails.
            write_json(options.output / f"checkpoint-{scale}-{profile}-{label}.json", {
                "database": identification, "data": dataset, "inventory": inventories[label],
                "experiments": [row for row in records if row["configuration"] == label],
                "warmups": options.warmups, "repetitions": options.repetitions,
            })
            if label in ("baseline", "optimized"):
                write = measure_write(engine, options.warmups, options.repetitions)
                path = f"write-{scale}-{profile}-{label}.json.gz"
                write_json(options.output / path, write)
                writes[label] = {"raw": path, "statistics": statistics([sample(p) for p in write]),
                                 "rows": 1, "operation": "bootstrap task timestamp update, rolled back"}
                if check_security(engine, params) != security:
                    raise ValueError("A benchmark index changed authorized visibility")
    with engine.begin() as db:
        counts, fingerprint = snapshot(db)
    if counts != dataset["counts"] or fingerprint != dataset["fingerprint"]:
        raise ValueError("Measured configuration changed the logical dataset")
    refs = compare_records(records, prior)
    return {"scale": scale, "distribution": profile, "database": identification, "data": dataset,
            "experiments": records, "inventories": inventories, "writes": writes,
            "reference_comparisons": refs, "security": security, "order": [label for label, _, _ in order]}


def summaries(output):
    data = read_json(output / "benchmark-results.json")
    rows = []
    equivalence = []
    for dataset in data["datasets"]:
        baselines = {b["workload"]: b["statistics"]["median_ms"] for b in dataset["experiments"]
                     if b["configuration"] == "baseline"}
        optimized = {b["workload"]: b["statistics"]["median_ms"] for b in dataset["experiments"]
                     if b["configuration"] == "optimized"}
        for record in dataset["experiments"]:
            workload = WORKLOADS[record["workload"]]
            label = record["configuration"]
            rows.append({
                "workload": record["workload"], "description": workload.description,
                "scale": dataset["scale"], "distribution": dataset["distribution"], "configuration": label,
                "statistics": record["statistics"], "effect": record["effect"],
                "baseline_median_ms": baselines.get(record["workload"]),
                "optimized_median_ms": optimized.get(record["workload"]),
                "selected_indexes": {
                    CANDIDATES[key].name: {"relation": CANDIDATES[key].table, **size}
                    for key, size in dataset["inventories"][label]["storage"].items()
                },
                "plan": record["node_summary"], "equivalent": record["equivalent"],
            })
            equivalence.append({k: record[k] for k in ("workload", "configuration", "signature", "equivalent")})
            equivalence[-1].update(scale=dataset["scale"], distribution=dataset["distribution"],
                                   dataset_fingerprint=dataset["data"]["fingerprint"])
    write_json(output / "observatory-summary.json", {"schema_version": SCHEMA, "rows": rows,
               "limitations": ["Warm-cache synthetic results, no personal data", "Derived plan fields; no raw filter or SQL"]})
    write_json(output / "query-equivalence.json", {"schema_version": SCHEMA, "rows": equivalence})
    manifest(output)


def bounded(value, lower, upper):
    n = int(value)
    if not lower <= n <= upper:
        raise argparse.ArgumentTypeError(f"Expected a value from {lower} through {upper}")
    return n


def parse_time(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise argparse.ArgumentTypeError("Reference time needs an explicit UTC offset")
    return stamp.astimezone(UTC)


def run(options):
    settings = Settings()
    validate_settings(settings)
    options.output.mkdir(parents=True, exist_ok=True)
    if any(options.output.iterdir()):
        raise ValueError("Use a new empty benchmark output directory")
    previous = {}
    if options.compare:
        validate(options.compare)
        old = read_json(options.compare / "benchmark-results.json")
        if (old["seed"], old["reference_time"], old["warmups"], old["repetitions"], old["timeout_ms"]) != (
            options.seed, options.reference_time.isoformat(), options.warmups, options.repetitions, options.timeout_ms,
        ):
            raise ValueError("Earlier evidence has different experiment settings")
        previous = {(d["scale"], d["distribution"]): d for d in old["datasets"]}
    data = {
        "schema_version": SCHEMA, "registry_version": VERSION, "run_id": uuid4().hex, "phase": options.phase,
        "seed": options.seed, "reference_time": options.reference_time.isoformat(), "warmups": options.warmups,
        "repetitions": options.repetitions, "timeout_ms": options.timeout_ms, "git_commit": options.git_commit,
        "retained": options.retain, "datasets": [], "limitations": ["local Docker synthetic data", "warm cache only"],
    }
    case_scales = list(SCALES) if options.scale == "all" else [options.scale]
    case_profiles = list(DISTRIBUTIONS) if options.distribution == "all" else [options.distribution]
    data["expected_cases"] = [[scale, profile] for scale in case_scales for profile in case_profiles]
    for scale in case_scales:
        for profile in case_profiles:
            matching = previous.get((scale, profile))
            if options.phase == "optimized" and not matching:
                raise ValueError("Optimized run requires compatible candidate/baseline evidence for every dataset")
            context = reuse(settings, matching) if matching and options.reuse else target(settings, keep=options.keep_database)
            with context as (engine, identification):
                try:
                    dataset = matching["data"] if matching and options.reuse else prepare(
                        engine, settings.model_copy(update={"postgres_db": engine.url.database}),
                        scale, profile, options.seed, options.reference_time,
                    )
                    if matching and matching["data"]["fingerprint"] != dataset["fingerprint"]:
                        raise ValueError("Different data fingerprint from baseline")
                    env = environment(engine)
                    if env["alembic"] != BASE or (options.compare and env != read_json(options.compare / "environment.json")):
                        raise ValueError("Different environment from baseline")
                    write_json(options.output / "environment.json", env)
                    entry = ({"scale": scale, "distribution": profile, "database": identification, "data": dataset,
                              "experiments": [], "inventories": {}, "writes": {}}
                             if options.phase == "prepare" else measure_dataset(
                                 engine, identification, dataset, options, scale, profile,
                                 matching["experiments"] if matching else [],
                             ))
                except Exception as failure:
                    write_json(options.output / f"failure-{scale}-{profile}.json",
                               {"type": type(failure).__name__, "sqlstate": getattr(getattr(failure, "orig", None), "sqlstate", None)})
                    manifest(options.output)
                    raise
                data["datasets"].append(entry)
                write_json(options.output / "benchmark-results.json", data)
                summaries(options.output)
                print(f"{scale}/{profile}: {len(entry['experiments'])} blocks, {dataset['fingerprint']}", flush=True)
    validate(options.output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan")
    plan.add_argument("--scale", choices=SCALES, default="small")
    plan.add_argument("--distribution", choices=DISTRIBUTIONS, default="balanced")
    for command in ("validate", "summary"):
        commands.add_parser(command).add_argument("--output", type=Path, required=True)
    benchmark = commands.add_parser("run")
    benchmark.add_argument("--output", type=Path, required=True)
    benchmark.add_argument("--scale", choices=("all", *SCALES), default="all")
    benchmark.add_argument("--distribution", choices=("all", *DISTRIBUTIONS), default="all")
    benchmark.add_argument("--phase", choices=("prepare", "baseline", "candidates", "optimized", "full"), default="candidates")
    benchmark.add_argument("--seed", type=int, default=42)
    benchmark.add_argument("--reference-time", type=parse_time, default=DEFAULT_REFERENCE_TIME)
    benchmark.add_argument("--warmups", type=lambda v: bounded(v, 0, 10), default=2)
    benchmark.add_argument("--repetitions", type=lambda v: bounded(v, 1, 25), default=7)
    benchmark.add_argument("--timeout-ms", type=lambda v: bounded(v, 500, 120000), default=15000)
    benchmark.add_argument("--workload", action="append", choices=WORKLOADS, default=None)
    benchmark.add_argument("--retain", nargs="*", choices=CANDIDATES, default=[])
    benchmark.add_argument("--keep-database", action="store_true")
    benchmark.add_argument("--compare", type=Path)
    benchmark.add_argument("--reuse", action="store_true")
    benchmark.add_argument("--smoke", action="store_true")
    benchmark.add_argument("--git-commit", required=True)
    options = parser.parse_args()
    if options.command == "plan":
        from .evidence import canonical

        print(canonical({"tasks": SCALES[options.scale], "allocation": allocation(options.scale, options.distribution)}))
    elif options.command == "run":
        if not re.fullmatch(r"[0-9a-f]{40}", options.git_commit):
            parser.error("Supply the exact 40-character Git commit")
        if options.reuse and (not options.compare or options.phase != "optimized"):
            parser.error("--reuse requires optimized phase and previous local evidence")
        if options.phase == "optimized" and not options.compare:
            parser.error("Optimized phase requires --compare")
        if options.smoke:
            options.scale, options.distribution, options.warmups, options.repetitions = "small", "balanced", 0, 1
            options.workload = options.workload or ["Q01", "Q01R", "Q04", "Q04R", "Q09"]
        options.workload = list(dict.fromkeys(options.workload or WORKLOADS))
        run(options)
    elif options.command == "validate":
        print(f"{validate(options.output)} measurement blocks validated")
    else:
        validate(options.output)
        summaries(options.output)


if __name__ == "__main__":
    main()

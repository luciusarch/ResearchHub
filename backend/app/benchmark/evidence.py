"""Portable evidence, value equivalence and privacy-safe plan summaries."""

from datetime import datetime, UTC
from decimal import Decimal
import gzip
from hashlib import sha256
import json
import math
import re
from pathlib import Path
from statistics import median

SCHEMA = 1
METRICS = ("Shared Hit Blocks", "Shared Read Blocks", "Shared Dirtied Blocks", "Shared Written Blocks",
           "Local Hit Blocks", "Local Read Blocks", "Temp Read Blocks", "Temp Written Blocks",
           "WAL Records", "WAL FPI", "WAL Bytes")
SAFE_NODE = ("Node Type", "Relation Name", "Index Name", "Startup Cost", "Total Cost", "Plan Rows",
             "Actual Rows", "Actual Loops", "Rows Removed by Filter", "Heap Fetches",
             "Sort Method", "Sort Space Used", "Sort Space Type", "Hash Batches", "Peak Memory Usage", *METRICS)


def encode(value):
    if isinstance(value, datetime):
        return {"timestamp_utc": value.astimezone(UTC).isoformat()}
    if isinstance(value, Decimal):
        return {"decimal": format(value, "f")}
    raise TypeError(f"Unsupported result scalar {type(value).__name__}")


def canonical(value):
    return json.dumps(value, default=encode, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode("utf-8")).hexdigest()


def result_signature(columns, values, ordered):
    rows = [canonical(list(row)) for row in values]
    if not ordered:
        rows.sort()
    return {"rows": len(rows), "columns": columns, "sha256": digest([columns, rows])}


def read_plan(document):
    if isinstance(document, str):
        document = json.loads(document)
    if not isinstance(document, list) or len(document) != 1:
        raise ValueError("Expected one PostgreSQL EXPLAIN JSON document")
    root = document[0]
    if not isinstance(root, dict):
        raise ValueError("EXPLAIN document is not an object")
    for field in ("Planning Time", "Execution Time"):
        value = root.get(field)
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Missing or invalid EXPLAIN field {field}")
    if not root.get("Plan", {}).get("Node Type"):
        raise ValueError("EXPLAIN root plan is absent")
    return root


def sample(document):
    root = read_plan(document)
    buffers = {k: root["Plan"].get(k) for k in METRICS}
    if any(value is not None and (type(value) is not int or value < 0) for value in buffers.values()):
        raise ValueError("Invalid EXPLAIN buffer or WAL counter")
    return {"execution_ms": root["Execution Time"], "planning_ms": root["Planning Time"], "root": buffers}


def safe_plan(node):
    return {**{k: node[k] for k in SAFE_NODE if k in node},
            "children": [safe_plan(child) for child in node.get("Plans", [])]}


def statistics(samples):
    if not samples:
        raise ValueError("Cannot summarize missing measurements")
    values = sorted(s["execution_ms"] for s in samples)
    half = len(values) // 2
    upper = values[(len(values) + 1) // 2:]
    iqr = median(upper) - median(values[:half]) if half else 0
    return {"median_ms": median(values), "min_ms": values[0], "max_ms": values[-1], "iqr_ms": iqr,
            "median_planning_ms": median(s["planning_ms"] for s in samples),
            "median_buffers": {
                k: median(s["root"][k] for s in samples) if all(s["root"].get(k) is not None for s in samples) else None
                for k in METRICS
            }}


def effect(before, after):
    a, b = before["median_ms"], after["median_ms"]
    return {"speedup": a / b if b else None, "reduction_percent": 100 * (a - b) / a if a else None}


def write_json(path, value):
    data = (canonical(value) + "\n").encode("utf-8")
    if path.suffix == ".gz":
        data = gzip.compress(data, mtime=0)
    partial = path.with_suffix(path.suffix + ".part")
    partial.write_bytes(data)
    partial.replace(path)


def read_json(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)


def manifest(directory):
    paths = sorted(p for p in directory.iterdir() if p.is_file() and p.name != "manifest.json" and p.suffix != ".part")
    write_json(directory / "manifest.json", {
        "schema_version": SCHEMA,
        "artifacts": [{"path": p.name, "sha256": sha256(p.read_bytes()).hexdigest()} for p in paths],
    })


def validate(directory):
    inventory = read_json(directory / "manifest.json")
    if inventory.get("schema_version") != SCHEMA or not inventory.get("artifacts"):
        raise ValueError("Invalid evidence inventory")
    names = set()
    for artifact in inventory["artifacts"]:
        name = artifact["path"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name) or name in names or name == "manifest.json":
            raise ValueError("Invalid evidence artifact path")
        path = directory / name
        if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != artifact["sha256"]:
            raise ValueError("Artifact integrity check failed")
        names.add(name)
    if names != {p.name for p in directory.iterdir() if p.name != "manifest.json"}:
        raise ValueError("Unlisted evidence artifact")
    runs = read_json(directory / "benchmark-results.json")
    if runs.get("schema_version") != SCHEMA or not runs.get("datasets"):
        raise ValueError("Invalid benchmark schema")
    if any(name.startswith("failure-") for name in names):
        raise ValueError("Evidence contains an invalidated measurement block")
    actual_cases = [[d["scale"], d["distribution"]] for d in runs["datasets"]]
    if runs.get("expected_cases", actual_cases) != actual_cases:
        raise ValueError("Incomplete benchmark cases")
    if len({tuple(case) for case in actual_cases}) != len(actual_cases):
        raise ValueError("Duplicate experiment case")
    for dataset in runs["datasets"]:
        blocks = dataset["experiments"]
        if not blocks and runs["phase"] != "prepare":
            raise ValueError("Missing experiment blocks")
        seen = set()
        baseline = {b["workload"]: b for b in blocks if b["configuration"] == "baseline"}
        for block in blocks:
            key = (block["configuration"], block["workload"])
            if key in seen or block["signature"]["rows"] <= 0 or not re.fullmatch(
                r"[0-9a-f]{64}", block["signature"]["sha256"]
            ):
                raise ValueError("Invalid or duplicate measured workload")
            seen.add(key)
            before = baseline.get(block["workload"])
            if before is not None:
                for field in ("signature", "role", "actor", "parameter_fingerprint", "security_scope"):
                    if block[field] != before[field]:
                        raise ValueError("Benchmark context or result mismatch")
                if effect(before["statistics"], block["statistics"]) != block["effect"]:
                    raise ValueError("Invalid derived performance effect")
            reference = block["raw"]
            if reference not in names or not block["equivalent"]:
                raise ValueError("Missing raw evidence or unproven equivalence")
            actual = read_json(directory / reference)[block["workload"]]
            if not actual or len(actual) != runs["repetitions"]:
                raise ValueError("Missing measured repetitions")
            if statistics([sample(p) for p in actual]) != block["statistics"]:
                raise ValueError("Summary does not match original observations")
            if safe_plan(read_plan(actual[0])["Plan"]) != block["node_summary"]:
                raise ValueError("Plan summary does not match the original observation")
        for write in dataset["writes"].values():
            if write["raw"] not in names or write["rows"] != 1:
                raise ValueError("Missing isolated write evidence")
            plans = read_json(directory / write["raw"])
            if len(plans) != runs["repetitions"] or statistics([sample(p) for p in plans]) != write["statistics"]:
                raise ValueError("Invalid isolated write observations")
    return sum(len(d["experiments"]) for d in runs["datasets"])

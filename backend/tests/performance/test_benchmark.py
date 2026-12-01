"""Focused harness checks. Timings are observations, never pass thresholds."""

from argparse import Namespace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from subprocess import run as subprocess_run

import pytest

from app.benchmark.__main__ import run
from app.benchmark.dataset import DISTRIBUTIONS, SCALES, allocation, seed_base
from app.benchmark.evidence import (
    effect, manifest, read_json, read_plan, result_signature, safe_plan, sample, statistics, validate, write_json,
)
from app.benchmark.registry import CANDIDATES, WORKLOADS
from app.benchmark.targets import connect, target, validate_target
from app.core.config import Settings
from app.seed.dataset import DEFAULT_REFERENCE_TIME, generate
from app.seed.loader import describe


def test_exact_three_scale_distribution_contract():
    assert SCALES == {"small": 1000, "medium": 10000, "large": 100000}
    for scale, size in SCALES.items():
        for profile in DISTRIBUTIONS:
            tasks = allocation(scale, profile)
            assert sum(tasks.values()) == size and tasks[1] == 0 and tasks[2] == 6
            assert len(tasks) == size // 100
        assert allocation(scale, "skewed")[3] > allocation(scale, "balanced")[3]


def test_benchmark_seed_is_reproducible_and_rh005_canonical_data_is_preserved():
    for scale in SCALES:
        first = describe(seed_base(scale, 42, DEFAULT_REFERENCE_TIME))
        assert first == describe(seed_base(scale, 42, DEFAULT_REFERENCE_TIME))
        assert first["fingerprint"] != describe(seed_base(scale, 43, DEFAULT_REFERENCE_TIME))["fingerprint"]
    assert describe(generate("demo", 42))["fingerprint"] == (
        "5f76aaaa20ee506c819b96a7da24b5d4feb9652b6e8feae231806962597bd807"
    )


@pytest.mark.parametrize("name", ["researchhub", "postgres", "researchhub_seed_bench_a", "bench.with.dot"])
def test_rejects_non_disposable_target(name):
    with pytest.raises(ValueError, match="generated benchmark"):
        validate_target(name)


def test_value_equivalence_preserves_columns_order_null_scale_and_duplicates():
    values = [(Decimal("1.00"), None), (Decimal("2.00"), None), (Decimal("1.00"), None)]
    cols = [["amount", 1700], ["note", 25]]
    reordered = [values[1], values[0], values[2]]
    assert result_signature(cols, values, False) == result_signature(cols, reordered, False)
    assert result_signature(cols, values, True) != result_signature(cols, reordered, True)
    assert result_signature(cols, values, False) != result_signature(cols, values[:-1], False)
    assert result_signature(cols, values, False) != result_signature(cols, [(Decimal("1.0"), None), *values[1:]], False)
    assert result_signature(cols, values, True) != result_signature([cols[1], cols[0]], values, True)


def test_plan_statistics_and_allowlisted_projection():
    document = [{
        "Execution Time": 3.0, "Planning Time": 0.1,
        "Plan": {"Node Type": "Seq Scan", "Filter": "synthetic-private-marker",
                 "Shared Hit Blocks": 9, "Plans": [{"Node Type": "Result", "Shared Hit Blocks": 9}]},
    }]
    assert sample(document)["root"]["Shared Hit Blocks"] == 9
    assert sample(document)["root"]["Shared Read Blocks"] is None
    assert "Filter" not in safe_plan(read_plan(document)["Plan"])
    numbers = statistics([{"execution_ms": k, "planning_ms": 2, "root": {}} for k in range(1, 8)])
    assert [numbers[n] for n in ("median_ms", "min_ms", "max_ms", "iqr_ms")] == [4, 1, 7, 4]
    assert effect({"median_ms": 4}, {"median_ms": 8}) == {"speedup": 0.5, "reduction_percent": -100}
    assert effect({"median_ms": 0}, {"median_ms": 0}) == {"speedup": None, "reduction_percent": None}
    with pytest.raises(ValueError, match="Missing or invalid"):
        read_plan([{"Plan": {"Node Type": "Result"}}])
    with pytest.raises(ValueError, match="missing"):
        statistics([])


def test_invalid_cli_workload_is_rejected_before_database_access():
    result = subprocess_run(["python", "-m", "app.benchmark", "run", "--workload", "not-a-workload",
                             "--output", "unused", "--git-commit", "a" * 40], capture_output=True, text=True)
    assert result.returncode == 2 and "invalid choice" in result.stderr


def test_disposable_cleanup_after_failure():
    settings = Settings()
    with pytest.raises(RuntimeError, match="synthetic failure"):
        with target(settings) as (engine, meta):
            with engine.connect() as db:
                assert db.exec_driver_sql("SELECT current_database()").scalar_one() == meta["name"]
            raise RuntimeError("synthetic failure")
    admin = connect(settings, "postgres", administrative=True)
    try:
        with admin.connect() as db:
            assert db.exec_driver_sql("SELECT 1 FROM pg_database WHERE datname=%s", (meta["name"],)).scalar() is None
    finally:
        admin.dispose()


def test_real_postgres_smoke_equivalence_artifacts_and_authorization(tmp_path: Path):
    output = tmp_path / "real"
    run(Namespace(
        scale="small", distribution="balanced", seed=42, reference_time=datetime(2026, 1, 1, tzinfo=UTC),
        warmups=0, repetitions=1, timeout_ms=15000, workload=list(WORKLOADS), phase="candidates",
        output=output, compare=None, reuse=False, keep_database=False, git_commit="a" * 40, retain=[],
    ))
    assert validate(output) == len(WORKLOADS) + sum(len(w.candidates) for w in WORKLOADS.values())
    results_file = output / "benchmark-results.json"
    benchmark = read_json(results_file)
    results = benchmark["datasets"][0]
    assert results["data"]["counts"]["tasks"] == 1000 and results["data"]["counts"]["audit_logs"] > 10
    assert all(r["equivalent"] and r["signature"]["rows"] > 0 for r in results["experiments"])
    assert results["security"]["outsider_task_rows"] == 0 and results["security"]["protected_column_sqlstate"] == "42501"
    assert len(results["inventories"]["baseline"]["indexes"]) == 29
    for label, candidate in CANDIDATES.items():
        indexes = results["inventories"][label]["indexes"]
        assert set(indexes) - set(results["inventories"]["baseline"]["indexes"]) == {candidate.name}
    assert all(r["equivalent"] for r in results["reference_comparisons"].values())
    original = results_file.read_bytes()
    candidate = next(block for block in results["experiments"] if block["configuration"] == "page")
    candidate["actor"] = "different_actor"
    write_json(results_file, benchmark)
    manifest(output)
    with pytest.raises(ValueError, match="context or result mismatch"):
        validate(output)
    results_file.write_bytes(original)
    manifest(output)
    path = output / results["experiments"][0]["raw"]
    path.write_bytes(path.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="integrity"):
        validate(output)

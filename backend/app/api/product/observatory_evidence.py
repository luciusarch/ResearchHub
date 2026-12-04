"""Typed allowlist for archived benchmark records and recursive plan projections."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from .contracts import Projection

Environment = Literal["cloud", "windows"]
Scale = Literal["small", "medium", "large"]
Distribution = Literal["balanced", "skewed"]
Configuration = Literal["baseline", "optimized", "application", "audit_brin", "audit_btree",
                        "expense", "kanban", "member", "membership", "mentor", "opportunity", "page", "skill"]
Workload = Literal["Q01", "Q01K", "Q01R", "Q02", "Q03", "Q04", "Q04R", "Q05", "Q06", "Q07",
                   "Q08", "Q09", "Q10", "Q11"]
Metric = Annotated[float, Field(ge=0, le=10**15, allow_inf_nan=False, strict=True)]
DATA = Path(__file__).with_name("observatory_evidence.json")
DIGEST = DATA.with_suffix(".sha256")
NODE_TYPES = (
    "Aggregate", "Append", "Bitmap Heap Scan", "Bitmap Index Scan", "BitmapAnd", "BitmapOr",
    "CTE Scan", "Gather", "Gather Merge", "Hash", "Hash Join", "Incremental Sort", "Index Only Scan",
    "Index Scan", "Limit", "Materialize", "Memoize", "Merge Join", "Nested Loop", "Result",
    "Seq Scan", "Sort", "Subquery Scan", "Unique", "Values Scan", "WindowAgg",
)
METRICS = {
    "Plan Rows": "plan_rows", "Actual Rows": "actual_rows", "Actual Loops": "loops",
    "Startup Cost": "startup_cost", "Total Cost": "total_cost", "Shared Hit Blocks": "shared_hit",
    "Shared Read Blocks": "shared_read", "Temp Read Blocks": "temp_read",
    "Temp Written Blocks": "temp_written", "Heap Fetches": "heap_fetches",
}


class BenchIndex(Projection):
    name: str
    relation: str
    bytes: int
    build_ms: Metric


class BenchCase(Projection):
    scenario_key: str
    environment: Environment
    scale: Scale
    distribution: Distribution
    configuration: Configuration
    workload: Workload
    description: str
    baseline_ms: Metric
    median_ms: Metric
    min_ms: Metric
    max_ms: Metric
    iqr_ms: Metric
    planning_ms: Metric
    shared_hit: Metric | None
    shared_read: Metric | None
    speedup: float | None
    reduction_percent: float | None
    equivalent: bool
    indexes: list[BenchIndex]


class BenchEnvironment(Projection):
    environment: Environment
    postgres: str
    datasets: int
    read_blocks: int
    write_blocks: int
    warmups: int
    repetitions: int
    workloads: int
    candidates: int
    retained: int
    source_sha256: str


class BenchPage(Projection):
    source: Literal["archived_benchmark"] = "archived_benchmark"
    experiment: BenchEnvironment
    items: list[BenchCase]
    next_offset: int | None


class PlanNode(Projection):
    node_type: str
    relation: str | None = None
    index: str | None = None
    plan_rows: Metric | None = None
    actual_rows: Metric | None = None
    loops: Metric | None = None
    startup_cost: Metric | None = None
    total_cost: Metric | None = None
    shared_hit: Metric | None = None
    shared_read: Metric | None = None
    temp_read: Metric | None = None
    temp_written: Metric | None = None
    heap_fetches: Metric | None = None
    children: list["PlanNode"]


class BenchPlan(Projection):
    source: Literal["archived_benchmark"] = "archived_benchmark"
    case: BenchCase
    root: PlanNode


class Archive(Projection):
    schema_version: Literal[1]
    experiments: list[BenchEnvironment]
    cases: list[BenchPlan]


def sanitize_plan(plan, tables, indexes):
    budget = 80

    def visit(node, depth):
        nonlocal budget
        budget -= 1
        if budget < 0 or depth > 15 or not isinstance(node, dict):
            raise ValueError("Plan limits exceeded")
        if node.get("Node Type") not in NODE_TYPES or not isinstance(node.get("children"), list):
            raise ValueError("Invalid plan shape")
        relation = node.get("Relation Name")
        index = node.get("Index Name")
        if (relation is not None and (not isinstance(relation, str) or relation not in tables)) or (index is not None and (not isinstance(index, str) or index not in indexes)):
            raise ValueError("Unexpected archive identifier")
        return PlanNode(node_type=node["Node Type"], relation=relation, index=index,
                        **{target: node[key] for key, target in METRICS.items() if key in node},
                        children=[visit(child, depth + 1) for child in node["children"]])

    return visit(plan, 0)


@lru_cache(maxsize=1)
def read_archive():
    with DATA.open("rb") as source:
        payload = source.read(4_000_001)
    if len(payload) > 4_000_000 or sha256(payload).hexdigest() != DIGEST.read_text(encoding="ascii").strip():
        raise ValueError("Invalid packaged archive integrity")
    saved = Archive.model_validate_json(payload)
    if len(saved.cases) != 480 or len({row.case.scenario_key for row in saved.cases}) != 480:
        raise ValueError("Invalid case inventory")
    if {row.environment for row in saved.experiments} != {"cloud", "windows"} or len(saved.experiments) != 2:
        raise ValueError("Invalid experiment inventory")
    return saved

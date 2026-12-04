"""Deterministically project the two verified RH-011 archives into the server package."""

from functools import lru_cache
import gzip
from hashlib import sha256
import json
import re
from pathlib import Path
import sys

from app.api.product.observatory_catalog import TABLES
from app.api.product.observatory_evidence import (
    Archive, BenchCase, BenchEnvironment, BenchIndex, BenchPlan, DATA, DIGEST, sanitize_plan,
)
from app.benchmark.registry import CANDIDATES, WORKLOADS


ROOT = Path(__file__).resolve().parents[2] / "docs/evidence/RH-011"


def pack(directory, environment):
    manifest = json.loads((directory / "manifest.json").read_bytes())
    assert manifest["schema_version"] == 1
    entries = {item["path"]: item["sha256"] for item in manifest["artifacts"]}
    assert len(entries) == len(manifest["artifacts"])
    for name, digest in entries.items():
        assert Path(name).name == name and name not in ("", ".", "..")
        if name != "progress.md":  # The active narrative is not a measurement input.
            assert sha256((directory / name).read_bytes()).hexdigest() == digest

    def load(name):
        assert name in entries
        data = json.loads((directory / name).read_bytes())
        if data.get("schema_version") != 1 and name != "environment.json":
            raise ValueError("Unsupported evidence version")
        return data

    summary = load("observatory-summary.json")["rows"]
    benchmark = load("benchmark-results.json")
    equivalence = load("query-equivalence.json")["rows"]
    env = load("environment.json")
    key = lambda r: (r["scale"], r["distribution"], r["workload"], r["configuration"])
    equivalent = {key(row): row["equivalent"] for row in equivalence}
    datasets = benchmark["datasets"]
    experiments = {(d["scale"], d["distribution"], row["workload"], row["configuration"]): row
                   for d in datasets for row in d["experiments"]}
    write_blocks = sum(len(d["writes"]) for d in datasets)
    indexes = {candidate.name for candidate in CANDIDATES.values()}
    # Only reviewed index identifiers belonging to inventoried public domain tables.
    indexes.update(name for d in datasets for inventory in d["inventories"].values()
                   for name, metadata in inventory["indexes"].items()
                   if re.fullmatch(r"[a-z][a-z0-9_]{0,62}", name) and metadata[0] in TABLES)
    eligibility = {(row["scale"], row["distribution"], row["workload"]): row["statistics"]["median_ms"]
                   for row in summary if row["configuration"] == "baseline"}
    assert len(summary) == len(experiments) == len(equivalent) == 240 and write_blocks == 12
    assert len(datasets) == 6 and benchmark["warmups"] == 2 and benchmark["repetitions"] == 7
    assert len(CANDIDATES) == 11 and len(benchmark["retained"]) == 4
    @lru_cache
    def raw(name):
        assert name in entries
        return json.loads(gzip.decompress((directory / name).read_bytes()))

    assert all(len(raw(row["raw"])[row["workload"]]) == 7 for row in experiments.values())
    assert all(len(raw(row["raw"])) == 7 for d in datasets for row in d["writes"].values())
    assert env["postgresql"].startswith("18.6 ")
    cases = []
    for row in sorted(summary, key=key):
        scale, distribution, workload, configuration = key(row)
        s = row["statistics"]
        archive = experiments[key(row)]
        assert archive["statistics"] == s and archive["node_summary"] == row["plan"]
        assert archive["equivalent"] == equivalent[key(row)] == row["equivalent"]
        before = eligibility[scale, distribution, workload]
        assert before == row["baseline_median_ms"]
        after = s["median_ms"]
        case = BenchCase(scenario_key="-".join((environment, scale, distribution, workload.lower(), configuration)),
                         environment=environment, scale=scale, distribution=distribution,
                         configuration=configuration, workload=workload, description=WORKLOADS[workload].description,
                         baseline_ms=before, median_ms=after, min_ms=s["min_ms"], max_ms=s["max_ms"],
                         iqr_ms=s["iqr_ms"], planning_ms=s["median_planning_ms"],
                         shared_hit=s["median_buffers"]["Shared Hit Blocks"],
                         shared_read=s["median_buffers"]["Shared Read Blocks"],
                         speedup=before / after if before and after else None,
                         reduction_percent=100 * (before - after) / before if before else None,
                         equivalent=row["equivalent"], indexes=[
                             BenchIndex(name=n, relation=v["relation"], bytes=v["index_bytes"], build_ms=v["build_ms"])
                             for n, v in sorted(row["selected_indexes"].items())
                             if n in indexes and v["relation"] in TABLES
                         ])
        cases.append(BenchPlan(case=case, root=sanitize_plan(row["plan"], TABLES, indexes)))
    return BenchEnvironment(
        environment=environment, postgres=env["postgresql"], datasets=len(datasets), read_blocks=len(cases),
        write_blocks=write_blocks, warmups=benchmark["warmups"], repetitions=benchmark["repetitions"],
        workloads=len({c.case.workload for c in cases}), candidates=len(CANDIDATES),
        retained=len(benchmark["retained"]), source_sha256=sha256((directory / "observatory-summary.json").read_bytes()).hexdigest(),
    ), cases


def main():
    cloud, cloud_cases = pack(ROOT, "cloud")
    windows, windows_cases = pack(ROOT / "windows/full", "windows")
    data = Archive(schema_version=1, experiments=[cloud, windows], cases=cloud_cases + windows_cases)
    content = (data.model_dump_json(exclude_none=True) + "\n").encode()
    digest = (sha256(content).hexdigest() + "\n").encode()
    if "--check" in sys.argv:
        if DATA.read_bytes() != content or DIGEST.read_bytes() != digest:
            raise SystemExit("Packaged Observatory evidence drift")
    else:
        DATA.write_bytes(content)
        DIGEST.write_bytes(digest)
    print("RH022_ARCHIVE environments=2 cases=480 validated=true")


if __name__ == "__main__":
    main()

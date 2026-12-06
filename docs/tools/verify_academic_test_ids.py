"""Fail-closed verifier for ResearchHub canonical test inventory and academic traceability.

Checks:
1. ``docs/evidence/RH-026/test-inventory.json`` preserves exact 660 unique canonical test IDs
   (395 backend pytest, 173 Vitest, 42 Node contract, 50 Chromium E2E), 659 unique raw display
   titles, zero duplicates, zero skipped/xfail/deleted/renamed tests, and keeps the 135 Windows
   repetitions separate from ``unique_total``.
2. ``docs/evidence/RH-026/criterion-traceability.json`` defines AC-01..AC-10 totaling 100 max
   points with ``score_guarantee_claimed == false``, ``unresolved_test_ids == 0``, and every
   positive/negative test reference (52/52) resolving in the 660 canonical IDs.
3. ``docs/evidence/RH-026/endpoint-security-matrix.json`` preserves exact 63 OpenAPI operations
   (60 generated-client operations + 3 health endpoints, semantic_drift == 0) and resolves every
   direct positive/negative assertion ``test_id`` in the 660 canonical IDs.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

EXPECTED_SUITES = {
    "backend_pytest": 395,
    "frontend_vitest": 173,
    "frontend_node_contract": 42,
    "frontend_chromium_e2e": 50,
}
EXPECTED_UNIQUE_TOTAL = 660
EXPECTED_CRITERION_REFS = 52


def verify_data(test_inv: dict, crit_doc: dict, endpoint_doc: dict) -> tuple[list[str], dict]:
    errors: list[str] = []
    summary = test_inv.get("summary", {})
    suites = test_inv.get("suites", {})

    canonical_ids: list[str] = []
    for suite_name, expected_count in EXPECTED_SUITES.items():
        items = suites.get(suite_name)
        if not isinstance(items, list):
            errors.append(f"missing or invalid suite list: {suite_name}")
            continue
        if len(items) != expected_count:
            errors.append(f"suite {suite_name} count {len(items)} != expected {expected_count}")
        if summary.get(suite_name) != expected_count:
            errors.append(f"summary.{suite_name} {summary.get(suite_name)} != expected {expected_count}")
        if len(set(items)) != len(items):
            errors.append(f"duplicate test IDs inside suite {suite_name}")
        for item in items:
            if not isinstance(item, str) or not item.strip():
                errors.append(f"empty or non-string test ID in {suite_name}")
            else:
                canonical_ids.append(item)

    canonical_set = set(canonical_ids)
    if len(canonical_ids) != EXPECTED_UNIQUE_TOTAL or len(canonical_set) != EXPECTED_UNIQUE_TOTAL:
        errors.append(
            f"canonical unique test ID count {len(canonical_set)} (raw list {len(canonical_ids)}) != {EXPECTED_UNIQUE_TOTAL}"
        )
    if summary.get("unique_total") != EXPECTED_UNIQUE_TOTAL:
        errors.append(f"summary.unique_total {summary.get('unique_total')} != {EXPECTED_UNIQUE_TOTAL}")
    if summary.get("canonical_unique_ids") != EXPECTED_UNIQUE_TOTAL:
        errors.append(f"summary.canonical_unique_ids {summary.get('canonical_unique_ids')} != {EXPECTED_UNIQUE_TOTAL}")
    if summary.get("raw_display_titles_unique") != 659:
        errors.append(f"summary.raw_display_titles_unique {summary.get('raw_display_titles_unique')} != 659")
    for zero_field in ("skipped", "xfail", "deleted", "renamed", "delta_from_rh025"):
        if summary.get(zero_field) != 0:
            errors.append(f"summary.{zero_field} must be 0, got {summary.get(zero_field)}")

    if crit_doc.get("score_guarantee_claimed") is not False:
        errors.append("criterion-traceability score_guarantee_claimed must be false")
    if crit_doc.get("unique_canonical_test_ids") != EXPECTED_UNIQUE_TOTAL:
        errors.append("criterion-traceability unique_canonical_test_ids != 660")
    if crit_doc.get("unresolved_test_ids") != 0:
        errors.append(f"criterion-traceability unresolved_test_ids field is {crit_doc.get('unresolved_test_ids')}")

    criteria = crit_doc.get("criteria")
    if not isinstance(criteria, list) or len(criteria) != 10:
        errors.append("criterion-traceability must contain exactly 10 criteria (AC-01..AC-10)")
        criteria = []

    expected_ac_ids = [f"AC-{i:02d}" for i in range(1, 11)]
    actual_ac_ids = [c.get("id") for c in criteria if isinstance(c, dict)]
    if actual_ac_ids != expected_ac_ids:
        errors.append(f"criterion IDs {actual_ac_ids} != {expected_ac_ids}")

    max_points_sum = sum(c.get("max_points", 0) for c in criteria if isinstance(c, dict))
    if max_points_sum != 100:
        errors.append(f"criterion max_points sum {max_points_sum} != 100")

    total_refs = 0
    unresolved_crit: list[str] = []
    for crit in criteria:
        if not isinstance(crit, dict):
            continue
        cid = crit.get("id", "<unknown>")
        pos = crit.get("positive_test_ids")
        neg = crit.get("negative_test_ids")
        if not isinstance(pos, list) or not pos:
            errors.append(f"{cid} must have non-empty positive_test_ids")
            pos = []
        if not isinstance(neg, list) or not neg:
            errors.append(f"{cid} must have non-empty negative_test_ids")
            neg = []
        for tid in [*pos, *neg]:
            total_refs += 1
            if tid not in canonical_set:
                unresolved_crit.append(f"{cid}:{tid}")

    if unresolved_crit:
        errors.append(f"unresolved criterion test references ({len(unresolved_crit)}): {unresolved_crit[:5]}")
    if total_refs != EXPECTED_CRITERION_REFS:
        errors.append(f"criterion reference count {total_refs} != expected {EXPECTED_CRITERION_REFS}")

    em_summary = endpoint_doc.get("summary", {})
    ops = endpoint_doc.get("operations")
    if not isinstance(ops, list) or len(ops) != 63:
        errors.append(f"endpoint-security-matrix operations length != 63")
        ops = []
    if em_summary.get("total_openapi_operations") != 63:
        errors.append("endpoint-security-matrix total_openapi_operations != 63")
    if em_summary.get("generated_client_total_operations") != 60:
        errors.append("endpoint-security-matrix generated_client_total_operations != 60")
    if em_summary.get("system_health_operations") != 3:
        errors.append("endpoint-security-matrix system_health_operations != 3")
    if em_summary.get("semantic_drift") != 0:
        errors.append("endpoint-security-matrix semantic_drift != 0")

    unresolved_endpoint_refs: list[str] = []
    pos_verified = 0
    neg_verified = 0
    for op in ops:
        if not isinstance(op, dict):
            continue
        op_id = op.get("operation_id", "<unknown>")
        pos_assertions = op.get("direct_positive_assertions", [])
        neg_assertions = op.get("direct_negative_assertions", [])
        if op.get("direct_positive_coverage_verified"):
            pos_verified += 1
            if not pos_assertions:
                errors.append(f"{op_id} marked direct_positive_coverage_verified without assertions")
        if op.get("direct_negative_coverage_verified"):
            neg_verified += 1
            if not neg_assertions:
                errors.append(f"{op_id} marked direct_negative_coverage_verified without assertions")
        for item in [*pos_assertions, *neg_assertions]:
            tid = item.get("test_id") if isinstance(item, dict) else None
            if not tid or tid not in canonical_set:
                unresolved_endpoint_refs.append(f"{op_id}:{tid}")

    if unresolved_endpoint_refs:
        errors.append(f"unresolved endpoint matrix test_ids ({len(unresolved_endpoint_refs)}): {unresolved_endpoint_refs[:5]}")
    if pos_verified != em_summary.get("all_ops_direct_positive"):
        errors.append(f"endpoint positive verified count {pos_verified} != summary {em_summary.get('all_ops_direct_positive')}")
    if neg_verified != em_summary.get("all_ops_direct_negative"):
        errors.append(f"endpoint negative verified count {neg_verified} != summary {em_summary.get('all_ops_direct_negative')}")

    stats = {
        "canonical_unique_ids": len(canonical_set),
        "criterion_refs_resolved": total_refs - len(unresolved_crit),
        "criterion_refs_total": total_refs,
        "unresolved_test_ids": len(unresolved_crit) + len(unresolved_endpoint_refs),
        "openapi_operations": len(ops),
    }
    return errors, stats


def run_self_test(test_inv: dict, crit_doc: dict, endpoint_doc: dict) -> int:
    ok_errors, _ = verify_data(test_inv, crit_doc, endpoint_doc)
    if ok_errors:
        print("FAIL baseline data failed self-test:", ok_errors)
        return 1

    bad_crit = copy.deepcopy(crit_doc)
    bad_crit["criteria"][0]["positive_test_ids"][0] = "tests/nonexistent/test_fake.py::test_missing"
    err1, _ = verify_data(test_inv, bad_crit, endpoint_doc)

    bad_inv = copy.deepcopy(test_inv)
    bad_inv["suites"]["backend_pytest"].pop()
    err2, _ = verify_data(bad_inv, crit_doc, endpoint_doc)

    bad_ep = copy.deepcopy(endpoint_doc)
    for op in bad_ep["operations"]:
        if op["direct_negative_assertions"]:
            op["direct_negative_assertions"][0]["test_id"] = "tests/fake.py::test_ghost"
            break
    err3, _ = verify_data(test_inv, crit_doc, bad_ep)

    if not (err1 and err2 and err3):
        print("FAIL self-test negative mutations were not all rejected")
        return 1
    print("ACADEMIC_TEST_IDS_SELFTEST PASS cases=4")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    repo = Path(args.repo)
    ev_dir = repo / "docs" / "evidence" / "RH-026"
    try:
        test_inv = json.loads((ev_dir / "test-inventory.json").read_text(encoding="utf-8"))
        crit_doc = json.loads((ev_dir / "criterion-traceability.json").read_text(encoding="utf-8"))
        endpoint_doc = json.loads((ev_dir / "endpoint-security-matrix.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL cannot read RH-026 evidence JSON: {exc}")
        return 1

    if args.self_test:
        return run_self_test(test_inv, crit_doc, endpoint_doc)

    errors, stats = verify_data(test_inv, crit_doc, endpoint_doc)
    if errors:
        for err in errors:
            print("FAIL", err)
        print(f"ACADEMIC_TEST_IDS_FAILED errors={len(errors)}")
        return 1

    print(
        f"ACADEMIC_TEST_IDS_PASS canonical_ids={stats['canonical_unique_ids']} "
        f"criterion_refs={stats['criterion_refs_resolved']}/{stats['criterion_refs_total']} "
        f"unresolved_test_ids={stats['unresolved_test_ids']} "
        f"openapi_ops={stats['openapi_operations']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

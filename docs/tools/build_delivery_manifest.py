"""Regenerate the RH-027 delivery documentation manifest from an immutable Git commit.

The manifest is an inventory of documentation and evidence files only (it is NOT the full
source package; use build_delivery_package.py for that). Hashes are Git blob hashes of the
given commit, so the result is independent of Windows line-ending conversion. The manifest
never lists itself, which avoids a self-referential hash loop.

Usage:
    python docs/tools/build_delivery_manifest.py --source-commit <40-hex> --output docs/delivery/delivery-manifest.json
Verify afterwards from the same or a later commit:
    python docs/tools/verify_delivery_manifest.py docs/delivery/delivery-manifest.json --commit HEAD
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_delivery_manifest import SHA40, path_error, git_bytes  # noqa: E402

BASELINE_MAIN = "ce28f1f45103d447fb64075281a70138ad3452bd"
SELF_NAME = "docs/delivery/delivery-manifest.json"
INCLUDE_PREFIXES = ("docs/delivery/",)
INCLUDE_FILES = [
    "README.md", "LICENSE", "ROADMAP.md", "docs/ACADEMIC_AUDIT.md", "docs/ACCEPTANCE_MATRIX.md",
    "docs/PROJECT_STATUS.md",
    "docs/evidence/RH-025/runtime-performance-v2.json",
    "docs/evidence/RH-026/criterion-traceability.json", "docs/evidence/RH-026/schema-inventory.json",
    "docs/evidence/RH-026/sql-object-inventory.json", "docs/evidence/RH-026/endpoint-security-matrix.json",
    "docs/evidence/RH-026/test-inventory.json", "docs/evidence/RH-026/dependency-audit.json",
    "docs/evidence/RH-026/open-risks.md",
    "docs/evidence/RH-027.md", "docs/evidence/RH-027-windows.md", "docs/evidence/RH-027/progress.md",
    "docs/evidence/RH-027/windows-acceptance-summary.json",
    "docs/evidence/RH-027/schema-columns.json", "docs/evidence/RH-027/er-verification.json",
    "docs/evidence/RH-027/manifest-selftest.json", "docs/evidence/RH-027/demo-rehearsal-result.json",
    "docs/evidence/run-rh027-windows.ps1", "docs/evidence/run-rh027-rehearsal.ps1",
    "docs/tools/validate_foundation.py",
    "docs/tools/verify_delivery_manifest.py", "docs/tools/build_delivery_manifest.py",
    "docs/tools/build_delivery_package.py", "docs/tools/verify_academic_test_ids.py",
    "docs/tools/build_er_diagrams.py", "docs/tools/extract_schema_columns.py",
    "docs/tools/build_rh011_table.py", "docs/tools/extract_presentation_screenshots.ps1",
    "docs/tools/rh027_provision_rehearsal.py", "docs/tools/rh027_ui_rehearsal.mjs",
]


def tracked_files(repo: Path, commit: str) -> set[str]:
    code, out = git_bytes(repo, "ls-tree", "-r", "--name-only", "-z", commit)
    if code != 0:
        raise SystemExit(f"cannot list tree for {commit}")
    return {p for p in out.decode("utf-8").split("\0") if p}


def build_manifest(repo: Path, commit: str, paths: list[str] | None = None, status: str = "CANDIDATE",
                   task: str = "RH-027", allow_forbidden: bool = False) -> dict:
    if not SHA40.match(commit):
        raise SystemExit("source commit must be a full 40-hex SHA")
    code, _ = git_bytes(repo, "cat-file", "-e", f"{commit}^{{commit}}")
    if code != 0:
        raise SystemExit(f"commit not found: {commit}")
    present = tracked_files(repo, commit)
    if paths is None:
        selected = {p for p in present if p.startswith(INCLUDE_PREFIXES) and p != SELF_NAME}
        selected |= {p for p in INCLUDE_FILES if p in present}
        paths = sorted(selected)
    rows = []
    for path in sorted(set(paths)):
        err = path_error(path)
        if err and not allow_forbidden:
            raise SystemExit(err)
        code, blob = git_bytes(repo, "show", f"{commit}:{path}")
        if code != 0:
            raise SystemExit(f"file not present at {commit[:12]}: {path}")
        rows.append({"path": path, "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()})
    return {
        "schema_version": 1,
        "package_status": status,
        "task": task,
        "scope": "documentation and evidence inventory only; the full source package is built by docs/tools/build_delivery_package.py",
        "baseline_main_commit": BASELINE_MAIN,
        "source_commit": commit,
        "pdf_status": "NOT_GENERATED",
        "pptx_status": "NOT_GENERATED",
        "file_count": len(rows),
        "files": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--status", default="CANDIDATE", choices=["CANDIDATE", "FINAL"])
    args = parser.parse_args()
    manifest = build_manifest(Path(args.repo), args.source_commit, status=args.status)
    Path(args.output).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"MANIFEST_BUILT files={manifest['file_count']} source_commit={args.source_commit} status={args.status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Build and verify a deterministic ResearchHub CANDIDATE source delivery package from Git.

Unlike ``docs/delivery/delivery-manifest.json`` (which inventories documentation and evidence
files), this tool packages the full tracked source tree from an immutable 40-hex Git commit
using ``git ls-tree -r -z`` and ``git cat-file --batch``:
- ``frontend/``, ``backend/``, ``database/``, ``tests/``, ``docs/``, ``.github/``
- ``compose.yaml``, ``compose.runtime.yaml``, ``.env.example``, ``LICENSE``, ``README.md``,
  ``ROADMAP.md``, ``.gitattributes``, ``.dockerignore``
- Embedded ``package-manifest.json`` (never embeds the ZIP's own SHA-256).

Untracked files, ``.env``, ``node_modules/``, ``venv/``, ``dist/``, ``__pycache__/``, raw ``.zip``
archives, private keys, and credentials are strictly excluded/rejected. Writes a separate
``<output>.sha256`` sidecar and reopens the archive to verify every entry's byte count and SHA-256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_delivery_manifest import SECRET_PATTERNS, SHA40, path_error  # noqa: E402

BASELINE_MAIN = "ce28f1f45103d447fb64075281a70138ad3452bd"
FIXED_ZIP_TIME = (2026, 1, 1, 0, 0, 0)
MANIFEST_ENTRY = "package-manifest.json"
REQUIRED_TOP_ITEMS = {
    "backend",
    "frontend",
    "database",
    "tests",
    "docs",
    "compose.yaml",
    "compose.runtime.yaml",
    ".env.example",
    "LICENSE",
    "README.md",
    "ROADMAP.md",
}
SYNTHETIC_FIXTURE_ALLOWLIST = {
    "frontend/scripts/browser-safe-output.test.mjs": re.compile(
        "^" + "postgresql" + "://user:(?:secret|pass)@$"
    ),
}


def read_tracked_blobs(repo: Path, commit: str) -> list[tuple[str, str, bytes]]:
    proc = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", f"{commit}^{{commit}}"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or proc.stdout.strip() != commit:
        raise SystemExit(f"commit not found or does not match exact 40-hex SHA: {commit}")

    tree_proc = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "-r", "-z", commit],
        capture_output=True,
    )
    if tree_proc.returncode != 0:
        raise SystemExit(f"git ls-tree failed for {commit}")

    entries: list[tuple[str, str, str]] = []
    for raw in tree_proc.stdout.decode("utf-8").split("\0"):
        if not raw:
            continue
        meta, path = raw.split("\t", 1)
        mode, obj_type, obj_sha = meta.split()
        if obj_type != "blob":
            continue
        entries.append((mode, obj_sha, path))

    entries.sort(key=lambda item: item[2])
    batch = subprocess.Popen(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    query = "".join(f"{sha}\n" for _, sha, _ in entries).encode("ascii")
    out, _ = batch.communicate(query)
    if batch.returncode != 0:
        raise SystemExit("git cat-file --batch failed")

    pos = 0
    results: list[tuple[str, str, bytes]] = []
    for mode, sha, path in entries:
        nl = out.index(b"\n", pos)
        header = out[pos:nl].decode("ascii").split()
        if len(header) < 3 or header[0] != sha or header[1] != "blob":
            raise SystemExit(f"unexpected batch header for {path}: {header}")
        size = int(header[2])
        blob = out[nl + 1 : nl + 1 + size]
        pos = nl + 1 + size + 1
        results.append((mode, path, blob))
    return results


def check_security(path: str, blob: bytes) -> None:
    err = path_error(path)
    if err:
        raise SystemExit(f"package security gate rejected path: {err}")
    if path == MANIFEST_ENTRY:
        raise SystemExit(f"tracked path collides with reserved {MANIFEST_ENTRY}")
    text = blob.decode("utf-8", errors="ignore")
    allow_re = SYNTHETIC_FIXTURE_ALLOWLIST.get(path)
    for pattern in SECRET_PATTERNS:
        for match in pattern.finditer(text):
            if allow_re and allow_re.match(match.group(0)):
                continue
            raise SystemExit(f"package security gate rejected sensitive pattern in {path}")


def write_zip_entry(zf: zipfile.ZipFile, arcname: str, data: bytes, executable: bool = False) -> None:
    info = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    perms = 0o100755 if executable else 0o100644
    info.external_attr = perms << 16
    zf.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def verify_archive(zip_path: Path, expected_rows: list[dict], manifest_bytes: bytes) -> str:
    expected = {row["path"]: (row["bytes"], row["sha256"]) for row in expected_rows}
    expected[MANIFEST_ENTRY] = (len(manifest_bytes), hashlib.sha256(manifest_bytes).hexdigest())

    seen: set[str] = set()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            if name in seen:
                raise SystemExit(f"duplicate ZIP entry: {name}")
            if name not in expected:
                raise SystemExit(f"unexpected ZIP entry: {name}")
            seen.add(name)
            payload = zf.read(name)
            exp_size, exp_sha = expected[name]
            if len(payload) != exp_size or info.file_size != exp_size:
                raise SystemExit(f"ZIP entry size mismatch for {name}: expected {exp_size}, got {len(payload)}")
            actual_sha = hashlib.sha256(payload).hexdigest()
            if actual_sha != exp_sha:
                raise SystemExit(f"ZIP entry SHA-256 mismatch for {name}")
        if seen != set(expected):
            missing = sorted(set(expected) - seen)
            raise SystemExit(f"missing entries in ZIP: {missing[:5]}")

    h = hashlib.sha256()
    with zip_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_package(repo: Path, commit: str, output_zip: Path, status: str = "CANDIDATE") -> dict:
    if not SHA40.match(commit):
        raise SystemExit("--commit must be a full 40-character lowercase hexadecimal SHA")
    blobs = read_tracked_blobs(repo, commit)
    top_seen = {path.split("/", 1)[0] for _, path, _ in blobs}
    missing_top = sorted(REQUIRED_TOP_ITEMS - top_seen)
    if missing_top:
        raise SystemExit(f"source tree missing required top-level items: {missing_top}")

    rows: list[dict] = []
    for _, path, blob in blobs:
        check_security(path, blob)
        rows.append(
            {
                "path": path,
                "bytes": len(blob),
                "sha256": hashlib.sha256(blob).hexdigest(),
            }
        )

    manifest = {
        "schema_version": 1,
        "package_type": "FULL_TRACKED_SOURCE_PACKAGE",
        "package_status": status,
        "task": "RH-027",
        "baseline_main_commit": BASELINE_MAIN,
        "source_commit": commit,
        "tracked_file_count": len(rows),
        "total_entries_with_manifest": len(rows) + 1,
        "files": rows,
    }
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")

    output_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_zip, "w") as zf:
        for mode, path, blob in blobs:
            write_zip_entry(zf, path, blob, executable=(mode == "100755"))
        write_zip_entry(zf, MANIFEST_ENTRY, manifest_bytes, executable=False)

    zip_sha256 = verify_archive(output_zip, rows, manifest_bytes)
    sidecar = Path(f"{output_zip}.sha256")
    sidecar.write_text(f"{zip_sha256}  {output_zip.name}\n", encoding="utf-8")
    return {
        "zip_path": str(output_zip),
        "sidecar_path": str(sidecar),
        "zip_bytes": output_zip.stat().st_size,
        "zip_sha256": zip_sha256,
        "tracked_file_count": len(rows),
        "total_zip_entries": len(rows) + 1,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "package_status": status,
        "source_commit": commit,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--commit", required=True, help="Immutable 40-hex Git commit SHA")
    parser.add_argument("--output", required=True, help="Output .zip path (outside git worktree)")
    parser.add_argument("--status", default="CANDIDATE", choices=["CANDIDATE", "FINAL"])
    parser.add_argument("--allow-final", action="store_true", help="Allow FINAL status after main merge")
    args = parser.parse_args()

    if args.status == "FINAL" and not args.allow_final:
        print("FAIL FINAL package status requires --allow-final on a merged main commit; use CANDIDATE.")
        return 1

    out = Path(args.output).resolve()
    repo = Path(args.repo).resolve()
    try:
        out.relative_to(repo)
        print(f"FAIL output ZIP must not be written inside the Git repository: {out}")
        return 1
    except ValueError:
        pass

    result = build_package(repo, args.commit, out, status=args.status)
    print(
        f"DELIVERY_PACKAGE_VERIFIED status={result['package_status']} "
        f"commit={result['source_commit']} tracked_files={result['tracked_file_count']} "
        f"zip_entries={result['total_zip_entries']} zip_bytes={result['zip_bytes']} "
        f"sha256={result['zip_sha256']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

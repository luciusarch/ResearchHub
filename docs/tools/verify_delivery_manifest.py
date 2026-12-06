"""Fail-closed verifier for the RH-027 delivery documentation manifest.

Hashes are taken over Git blob bytes (``git show <commit>:<path>``), so Windows CRLF working-tree
conversion cannot change the result. Every violation produces a non-zero exit code; PASS is printed
only after all checks succeed.

Usage:
    python docs/tools/verify_delivery_manifest.py docs/delivery/delivery-manifest.json --commit HEAD
    python docs/tools/verify_delivery_manifest.py --self-test --report docs/evidence/RH-027/manifest-selftest.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA64 = re.compile(r"^[0-9a-f]{64}$")
FORBIDDEN = [
    re.compile(r"(^|/)\.env($|\.(?!example$)[^/]*$)"),
    re.compile(r"(^|/)node_modules/"),
    re.compile(r"(^|/)(\.?venv|env)/"),
    re.compile(r"(^|/)dist/"),
    re.compile(r"(^|/)__pycache__/"),
    re.compile(r"(^|/)\.(pytest|mypy|ruff)_cache/"),
    re.compile(r"(^|/)pgdata(/|$)"),
    re.compile(r"\.(zip|pem|key|p12|pfx)$", re.I),
]
SECRET_PATTERNS = [
    re.compile(r"eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"BEGIN (?:RSA |EC |OPENSSH |)PRIVATE KEY"),
    re.compile(r"postgresql(?:\+\w+)?://(?!\$\()[^:\s$<{]+:(?!\$\()[^@\s$<{]{3,}@"),
]
REQUIRED_KEYS = {"schema_version", "package_status", "task", "source_commit", "file_count", "files"}
STATUSES = {"CANDIDATE", "FINAL"}


def git_bytes(repo: Path, *args: str) -> tuple[int, bytes]:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    return proc.returncode, proc.stdout


def path_error(path: object) -> str | None:
    if not isinstance(path, str) or not path:
        return "path must be a non-empty string"
    if path.startswith("/") or re.match(r"^[A-Za-z]:", path) or "\\" in path:
        return f"absolute or backslash path rejected: {path}"
    parts = PurePosixPath(path).parts
    if ".." in parts or "." in parts or path != str(PurePosixPath(path)):
        return f"path traversal or non-normalized path rejected: {path}"
    for rule in FORBIDDEN:
        if rule.search(path):
            return f"forbidden file rejected: {path}"
    return None


def verify(manifest_path: Path, repo: Path, commit: str, skip_ancestry: bool = False) -> list[str]:
    errors: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"manifest unreadable: {exc}"]
    if not isinstance(manifest, dict) or not REQUIRED_KEYS <= set(manifest):
        return [f"manifest schema invalid; required keys {sorted(REQUIRED_KEYS)}"]
    if manifest["schema_version"] != 1:
        errors.append("unsupported schema_version")
    if manifest["package_status"] not in STATUSES:
        errors.append(f"package_status must be one of {sorted(STATUSES)}")
    source = manifest["source_commit"]
    if not isinstance(source, str) or not SHA40.match(source):
        errors.append("source_commit must be a full 40-hex SHA")
        source = None
    files = manifest["files"]
    if not isinstance(files, list):
        return errors + ["files must be a list"]
    if manifest["file_count"] != len(files):
        errors.append(f"file_count {manifest['file_count']} != actual {len(files)}")

    code, out = git_bytes(repo, "rev-parse", "--verify", f"{commit}^{{commit}}")
    if code != 0:
        return errors + [f"verification commit not found: {commit}"]
    head = out.decode().strip()
    if source:
        code, _ = git_bytes(repo, "cat-file", "-e", f"{source}^{{commit}}")
        if code != 0:
            errors.append(f"source_commit {source} does not exist in repository")
        elif not skip_ancestry:
            code, _ = git_bytes(repo, "merge-base", "--is-ancestor", source, head)
            if code != 0:
                errors.append(f"source_commit {source} is not an ancestor of {head}")

    seen: set[str] = set()
    for i, row in enumerate(files):
        if not isinstance(row, dict) or set(row) != {"path", "bytes", "sha256"}:
            errors.append(f"files[{i}] must contain exactly path, bytes, sha256")
            continue
        path, size, digest = row["path"], row["bytes"], row["sha256"]
        err = path_error(path)
        if err:
            errors.append(err)
            continue
        if path in seen:
            errors.append(f"duplicate path rejected: {path}")
            continue
        seen.add(path)
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            errors.append(f"invalid size for {path}")
            continue
        if not isinstance(digest, str) or not SHA64.match(digest):
            errors.append(f"sha256 must be 64 lowercase hex characters for {path}")
            continue
        code, blob = git_bytes(repo, "show", f"{head}:{path}")
        if code != 0:
            errors.append(f"missing file at {head[:12]}: {path}")
            continue
        if len(blob) != size:
            errors.append(f"size mismatch for {path}: manifest {size} actual {len(blob)}")
        if hashlib.sha256(blob).hexdigest() != digest:
            errors.append(f"sha256 mismatch for {path}")
        text = blob.decode("utf-8", errors="ignore")
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f"sensitive content pattern in {path}")
                break
    return errors


def run_cli(manifest: Path, repo: Path, commit: str, skip_ancestry: bool) -> int:
    errors = verify(manifest, repo, commit, skip_ancestry)
    if errors:
        for err in errors:
            print("FAIL", err)
        print(f"MANIFEST_VERIFICATION_FAILED errors={len(errors)}")
        return 1
    count = json.loads(manifest.read_text(encoding="utf-8"))["file_count"]
    print(f"MANIFEST_VERIFICATION_PASS files={count} commit={commit}")
    return 0


def self_test(report_path: Path | None) -> int:
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    from build_delivery_manifest import build_manifest  # noqa: E402

    results = []
    with tempfile.TemporaryDirectory(prefix="rh027-manifest-selftest-") as tmp:
        repo = Path(tmp) / "repo"
        repo.mkdir()

        def git(*args: str) -> str:
            proc = subprocess.run(
                ["git", "-C", str(repo), "-c", "user.name=selftest", "-c", "user.email=selftest@example.invalid",
                 "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args],
                capture_output=True, text=True, check=True)
            return proc.stdout.strip()

        git("init", "-q")
        (repo / "a.md").write_text("alpha\n", encoding="utf-8")
        (repo / "sub").mkdir()
        (repo / "sub" / "b.txt").write_text("beta\n", encoding="utf-8")
        (repo / ".env").write_text("FORBIDDEN=1\n", encoding="utf-8")
        dummy_jwt = ".".join(["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9", "eyJzdWIiOiIxMjM0NTY3ODkwIn0", "abcdefghij"])
        (repo / "leak.md").write_text(dummy_jwt + "\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "first")
        first = git("rev-parse", "HEAD")
        valid = build_manifest(repo, first, ["a.md", "sub/b.txt"], status="CANDIDATE", task="SELFTEST")
        mpath = Path(tmp) / "manifest.json"

        def cli(doc: dict, commit: str | None = None, skip_ancestry: bool = False) -> int:
            mpath.write_text(json.dumps(doc), encoding="utf-8")
            argv = [sys.executable, str(Path(__file__).resolve()), str(mpath), "--repo", str(repo), "--commit", commit or "HEAD"]
            if skip_ancestry:
                argv.append("--skip-ancestry")
            return subprocess.run(argv, capture_output=True).returncode

        def case(name: str, expected_fail: bool, code: int) -> None:
            ok = (code != 0) if expected_fail else (code == 0)
            results.append({"case": name, "expected": "FAIL" if expected_fail else "PASS", "exit_code": code, "passed": ok})

        def mutate(**changes):
            doc = json.loads(json.dumps(valid))
            doc.update(changes)
            return doc

        case("1_valid_manifest", False, cli(valid))
        bad_hash = mutate(); bad_hash["files"][0]["sha256"] = "0" * 64
        case("3_wrong_hash", True, cli(bad_hash))
        bad_size = mutate(); bad_size["files"][0]["bytes"] += 1
        case("5_wrong_size", True, cli(bad_size))
        dup = mutate(); dup["files"].append(dict(dup["files"][0])); dup["file_count"] = len(dup["files"])
        case("6_duplicate_path", True, cli(dup))
        trav = mutate(); trav["files"][0]["path"] = "../outside.txt"
        case("7_path_traversal", True, cli(trav))
        absolute = mutate(); absolute["files"][0]["path"] = "/etc/passwd"
        case("10_absolute_path", True, cli(absolute))
        missing = mutate(); missing["files"].append({"path": "gone.md", "bytes": 1, "sha256": "1" * 64}); missing["file_count"] = len(missing["files"])
        case("4_missing_file", True, cli(missing))
        wrong_commit = mutate(source_commit="0" * 40)
        case("8_wrong_source_commit", True, cli(wrong_commit))
        forbidden = build_manifest(repo, first, ["a.md", ".env"], status="CANDIDATE", task="SELFTEST", allow_forbidden=True)
        case("9_forbidden_file", True, cli(forbidden))
        count_bad = mutate(file_count=99)
        case("11_file_count_mismatch", True, cli(count_bad))
        leak = build_manifest(repo, first, ["leak.md"], status="CANDIDATE", task="SELFTEST")
        case("12_sensitive_content", True, cli(leak))

        (repo / "a.md").write_text("alpha changed\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "second")
        case("2_modified_file_after_manifest", True, cli(valid))
        case("13_valid_manifest_with_unchanged_files_only",
             False, cli(build_manifest(repo, git("rev-parse", "HEAD"), ["sub/b.txt"], status="CANDIDATE", task="SELFTEST")))
        nonanc = mutate(source_commit=first)
        git("checkout", "-q", "--orphan", "other")
        (repo / "z.md").write_text("z\n", encoding="utf-8")
        git("add", "z.md"); git("commit", "-q", "-m", "orphan")
        case("14_source_commit_not_ancestor", True, cli(nonanc))

    passed = all(r["passed"] for r in results)
    report = {"schema_version": 1, "cases": results, "positive_cases": sum(1 for r in results if r["expected"] == "PASS"),
              "negative_cases": sum(1 for r in results if r["expected"] == "FAIL"), "all_passed": passed}
    if report_path:
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for r in results:
        print(("OK  " if r["passed"] else "BAD ") + r["case"], "expected", r["expected"], "exit", r["exit_code"])
    print("MANIFEST_SELFTEST", "PASS" if passed else "FAIL", f"cases={len(results)}")
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("manifest", nargs="?")
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--skip-ancestry", action="store_true",
                        help="skip the source-commit ancestry check (shallow CI checkouts only)")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args()
    if args.self_test:
        return self_test(Path(args.report) if args.report else None)
    if not args.manifest:
        parser.error("manifest path required")
    return run_cli(Path(args.manifest), Path(args.repo), args.commit, args.skip_ancestry)


if __name__ == "__main__":
    sys.exit(main())

"""Fail-closed audit of committed SHA256SUMS files.

By default hashes are read from Git blobs, which avoids newline-normalization
ambiguity on Windows.  Use --worktree only when auditing an unpacked source
tree without a Git object database.
"""

from __future__ import annotations

import argparse
import hashlib
import posixpath
import re
import subprocess
import sys
from pathlib import Path


LINE = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$")


class AuditError(Exception):
    pass


def run_git(repo: Path, *args: str) -> bytes:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode:
        detail = proc.stderr.decode("utf-8", "replace").strip()
        raise AuditError(f"git {' '.join(args)} failed: {detail}")
    return proc.stdout


def blob_bytes(repo: Path, path: str) -> bytes:
    return run_git(repo, "cat-file", "blob", f"HEAD:{path}")


def worktree_bytes(repo: Path, path: str) -> bytes:
    target = (repo / Path(path)).resolve()
    try:
        target.relative_to(repo.resolve())
    except ValueError as exc:
        raise AuditError(f"path escapes repository: {path}") from exc
    try:
        return target.read_bytes()
    except OSError as exc:
        raise AuditError(f"missing worktree file: {path}") from exc


def manifest_paths(repo: Path, use_worktree: bool) -> list[str]:
    if use_worktree:
        return sorted(
            path.relative_to(repo).as_posix()
            for path in repo.rglob("SHA256SUMS")
            if path.is_file()
        )
    text = run_git(repo, "ls-files", "--", "**/SHA256SUMS", "SHA256SUMS")
    return sorted(line for line in text.decode("utf-8").splitlines() if line)


def audit(repo: Path, use_worktree: bool) -> tuple[int, int, int]:
    manifests = entries = comments = 0
    for manifest in manifest_paths(repo, use_worktree):
        manifests += 1
        raw = (
            worktree_bytes(repo, manifest)
            if use_worktree
            else blob_bytes(repo, manifest)
        )
        try:
            lines = raw.decode("utf-8").splitlines()
        except UnicodeDecodeError as exc:
            raise AuditError(f"manifest is not UTF-8: {manifest}") from exc
        for line_number, raw_line in enumerate(lines, 1):
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("#"):
                comments += 1
                continue
            match = LINE.fullmatch(line)
            if match is None:
                raise AuditError(f"malformed entry: {manifest}:{line_number}")
            expected, relative = match.groups()
            target = posixpath.normpath(
                posixpath.join(posixpath.dirname(manifest), relative.replace("\\", "/"))
            )
            if target == ".." or target.startswith("../"):
                raise AuditError(f"path escapes repository: {manifest}:{line_number}")
            try:
                actual_bytes = (
                    worktree_bytes(repo, target)
                    if use_worktree
                    else blob_bytes(repo, target)
                )
            except AuditError as exc:
                raise AuditError(f"missing target: {manifest}:{line_number}: {target}") from exc
            actual = hashlib.sha256(actual_bytes).hexdigest()
            entries += 1
            if actual.lower() != expected.lower():
                raise AuditError(
                    f"hash mismatch: {manifest}:{line_number}: {target} "
                    f"expected {expected}, got {actual}"
                )
    return manifests, entries, comments


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument(
        "--worktree",
        action="store_true",
        help="hash filesystem bytes instead of committed Git blobs",
    )
    args = parser.parse_args()
    repo = args.repo.resolve()
    try:
        manifests, entries, comments = audit(repo, args.worktree)
    except AuditError as exc:
        print(f"FAIL_SHA256SUMS_AUDIT: {exc}", file=sys.stderr)
        return 1
    mode = "worktree" if args.worktree else "git-blobs"
    print(
        f"PASS_SHA256SUMS_AUDIT mode={mode} manifests={manifests} "
        f"entries={entries} comments={comments}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

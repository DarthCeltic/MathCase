#!/usr/bin/env python3
"""Run the release gates from one deterministic, provider-free command.

The source checkout is the default scope. Pass ``--site-root`` when the
companion Pages checkout is available; the same command then runs its Node and
Python public-reading checks and applies the text-integrity guards there too.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Sequence


ROOT = Path(__file__).resolve().parents[1]
MOJIBAKE_MARKERS = ("\u00e2\u20ac", "\u00c3", "\u00c2", "\ufffd")
MOJIBAKE_ALLOWLIST = {"tests/test_two_engine_contract.py"}
HISTORY_PATTERN = re.compile(r"\[\s*[\"']git[\"']\s*,\s*[\"'](?:rev-list|log|show|cat-file)[\"']")
SHALLOW_SAFE_HISTORY_FILES = {
    "tests/test_registered_replay.py": "needs full history: source revision",
    "scripts/check_text_hygiene.py": "needs full history: commit-range scan",
    "scripts/build_visitor_manifest.py": "needs full history: engine pin ancestry",
}


def _run(command: Sequence[str], *, cwd: Path, label: str, timeout: int = 900) -> None:
    print(f"[{label}] {' '.join(command)}")
    result = subprocess.run(
        list(command), cwd=cwd, check=False, text=True, encoding="utf-8", errors="strict",
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
    )
    if result.stdout:
        print(result.stdout.rstrip())
    if result.returncode:
        raise SystemExit(f"{label} failed with exit {result.returncode}")


def _tracked(root: Path) -> list[Path]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], cwd=root, check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="strict",
    )
    return [root / name for name in result.stdout.split("\x00") if name]


def check_text_integrity(root: Path) -> None:
    """Reject undecodable text, mojibake, and unapproved indexed CRLF files."""
    bad: list[str] = []
    tracked = _tracked(root)
    eol_result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--eol"], cwd=root, check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="strict",
    )
    index_eol: dict[str, str] = {}
    for line in eol_result.stdout.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4:
            index_eol[parts[3]] = parts[0]
    for path in tracked:
        relative = path.relative_to(root).as_posix()
        data = path.read_bytes()
        if b"\x00" in data[:8192]:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            bad.append(f"not-utf8:{relative}")
            continue
        if relative not in MOJIBAKE_ALLOWLIST and any(marker in text for marker in MOJIBAKE_MARKERS):
            bad.append(f"mojibake:{relative}")
        indexed = index_eol.get(relative, "")
        if indexed in {"i/crlf", "i/mixed"}:
            attr = subprocess.run(
                ["git", "-C", str(root), "check-attr", "text", "--", relative],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                encoding="utf-8", errors="strict",
            ).stdout
            if not attr.rstrip().endswith(": unset"):
                bad.append(f"crlf:{relative}")
    if bad:
        raise SystemExit("TEXT_INTEGRITY_FAIL " + ", ".join(bad))
    print(f"PASS_TEXT_INTEGRITY {len(tracked)} tracked files")


def check_no_history_calls(root: Path) -> None:
    """Keep tests shallow-clone safe: no history-walking Git subcommands."""
    findings: list[str] = []
    for base in (root / "tests", root / "scripts"):
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.suffix not in {".py", ".pyw", ".cjs", ".js"} or not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            if HISTORY_PATTERN.search(text):
                relative = path.relative_to(root).as_posix()
                marker = SHALLOW_SAFE_HISTORY_FILES.get(relative)
                if marker and marker in text:
                    continue
                findings.append(path.relative_to(root).as_posix())
    if findings:
        raise SystemExit("SHALLOW_HISTORY_CALLS " + ", ".join(sorted(findings)))
    print("PASS_SHALLOW_HISTORY_GUARD")


# test_static_case_desk.cjs takes an exported directory as an argument; the
# export test in scripts/test_public_case_desk.py runs it with one.
NODE_TESTS_NEEDING_ARGUMENTS = frozenset({"scripts/test_static_case_desk.cjs"})


def _node_checks(root: Path) -> None:
    # The runner provides Node unpinned; print its version so every run records it.
    _run(["node", "--version"], cwd=root, label="node-version")
    runner = [str(path.relative_to(root).as_posix()) for path in sorted((root / "tests").glob("*.cjs"))]
    if runner:
        _run(["node", "--test", *runner], cwd=root, label="node-tests")
    for path in sorted((root / "scripts").glob("test_*.cjs")):
        relative = path.relative_to(root).as_posix()
        if relative not in NODE_TESTS_NEEDING_ARGUMENTS:
            _run(["node", relative], cwd=root, label=f"node:{relative}")


def _source_checks(root: Path) -> None:
    check_text_integrity(root)
    check_no_history_calls(root)
    _run([sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=root, label="python")
    _run([sys.executable, "-I", "-B", "-O", "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=root, label="python-optimized")
    _run(["go", "test", "./..."], cwd=root, label="go-test", timeout=1200)
    _node_checks(root)
    _run(["go", "vet", "./..."], cwd=root, label="go-vet", timeout=1200)
    _run([sys.executable, "-I", "-B", "scripts/build_case_registry.py", "--check"], cwd=root, label="case-registry")
    _run(["go", "run", "./cmd/mathcase", "package-index", "--root", ".", "--check", "reproduction/PACKAGE_INDEX.json"], cwd=root, label="package-index", timeout=1200)
    _run([sys.executable, "-I", "-B", "scripts/check_citations.py", "--check", "reproduction/CITATION_AUDIT.json"], cwd=root, label="citations")
    _run([sys.executable, "-I", "-B", "scripts/check_explanations.py", "--check", "reproduction/EXPLANATION_AUDIT.json"], cwd=root, label="explanations")
    with tempfile.TemporaryDirectory(prefix="mathcase-check-all-") as directory:
        work = Path(directory)
        binary = work / ("mathcase.exe" if os.name == "nt" else "mathcase")
        _run(["go", "build", "-o", str(binary), "./cmd/mathcase"], cwd=root, label="go-build", timeout=1200)
        _run([sys.executable, "-I", "-B", "scripts/check_registry_two_engines.py", "--mathcase", str(binary)], cwd=root, label="connector-parity", timeout=1200)
        _run([sys.executable, "-I", "-B", "scripts/end_to_end_walk.py", "--work-dir", str(work / "end-to-end")], cwd=root, label="two-engine-walk", timeout=1200)


def _site_checks(site_root: Path) -> None:
    check_text_integrity(site_root)
    _run(["node", "--test", "tests/*.cjs", "test-*.cjs"], cwd=site_root, label="site-node")
    _run([sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "public_reading.py"], cwd=site_root, label="site-python")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-root", type=Path, help="also run the companion Pages checkout")
    args = parser.parse_args()
    _source_checks(ROOT)
    if args.site_root:
        _site_checks(args.site_root.resolve())
    print("CHECK_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Replay the saved weak-Schur candidate check without rewriting package bytes."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CANDIDATE = ROOT / "evidence" / "candidate.json"
SAVED = ROOT / "evidence" / "verification.json"
EXPECTED_CANDIDATE_SHA = "6785bedcdd3e37ce2733f977d3fe19674bbbeb5ade0b6d80822884cd73ed5b1e"
EXPECTED_CONFLICT = {"a": 4, "b": 8, "sum": 12, "color": 3}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_bytes(path: Path) -> bytes:
    """Compare generated JSON independent of Windows text newline translation."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def fail(message: str) -> int:
    print(json.dumps({"status": "FAIL", "message": message}, indent=2))
    return 1


def replay_once(package: Path, optimized: bool) -> bytes:
    generated = package / "evidence" / "generated-verification.json"
    command = [sys.executable]
    if optimized:
        command.append("-O")
    command.extend(
        [
            "-I",
            "-B",
            str(package / "verify_candidate.py"),
            str(package / "evidence" / "candidate.json"),
            "--output",
            str(generated),
        ]
    )
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 1:
        raise ValueError(f"candidate checker returned {completed.returncode}, expected conflict exit 1")
    try:
        stdout = json.loads(completed.stdout)
        saved = json.loads(generated.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"candidate checker output is not valid JSON: {exc}") from exc
    if stdout != saved:
        raise ValueError("candidate checker stdout and --output JSON differ")
    if stdout.get("status") != "CONFLICTS_FOUND":
        raise ValueError("saved candidate did not produce the expected conflict status")
    if stdout.get("conflict_count") != 1 or stdout.get("conflicts") != [EXPECTED_CONFLICT]:
        raise ValueError("saved candidate conflict does not match the recorded near-miss")
    return generated.read_bytes()


def main() -> int:
    for required in (CANDIDATE, SAVED, ROOT / "adaptive-run.json", ROOT / "verify_candidate.py"):
        if not required.is_file():
            return fail(f"missing package input: {required.name}")
    candidate_digest = sha256(CANDIDATE)
    if candidate_digest != EXPECTED_CANDIDATE_SHA:
        return fail("saved candidate bytes changed")
    try:
        run_record = json.loads((ROOT / "adaptive-run.json").read_text(encoding="utf-8"))
        if run_record.get("status") != "TIMEOUT" or run_record.get("best_conflict_count") != 1:
            return fail("adaptive run record is not the expected bounded near-miss")
        if run_record.get("best_violation_triples") != [[4, 8, 12, 3]]:
            return fail("adaptive run record has an unexpected best conflict")
        expected_bytes = canonical_bytes(SAVED)
        with tempfile.TemporaryDirectory(prefix="mathcase-ws5-package-") as temporary:
            package = Path(temporary) / "package"
            shutil.copytree(ROOT, package)
            normal_bytes = replay_once(package, optimized=False).replace(b"\r\n", b"\n")
            optimized_bytes = replay_once(package, optimized=True).replace(b"\r\n", b"\n")
        if normal_bytes != expected_bytes or optimized_bytes != expected_bytes:
            return fail("normal or optimized replay differs from saved verification bytes")
    except (OSError, UnicodeError, ValueError, subprocess.SubprocessError) as exc:
        return fail(str(exc))
    result = {
        "schema": "mathcase-weak-schur-5-candidate-package-check-v1",
        "status": "PASS_SAVED_WEAK_SCHUR_CANDIDATE",
        "candidate_sha256": candidate_digest,
        "verification_sha256": sha256(SAVED),
        "normal_optimized": "BYTE_IDENTICAL",
        "candidate_checker_exit": 1,
        "recorded_conflict": EXPECTED_CONFLICT,
        "meaning": "The saved assignment is a finite near-miss; it does not witness a conflict-free 208-coloring or determine WS(5).",
        "fresh_search": "NOT_RUN",
        "global_weak_schur_claim": "NOT_MADE",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

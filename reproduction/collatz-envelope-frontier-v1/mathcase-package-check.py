#!/usr/bin/env python3
"""Replay the saved 64-row Collatz envelope frontier without overwriting it."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_sums() -> int:
    count = 0
    for raw in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        expected, name = line.split(maxsplit=1)
        path = (ROOT / name).resolve()
        if ROOT not in path.parents or not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"SHA256SUMS mismatch for {name}")
        count += 1
    if count != 6:
        raise RuntimeError(f"expected 6 checksum entries, found {count}")
    return count


def check_receipt() -> dict:
    receipt = json.loads((ROOT / "receipt.json").read_text(encoding="utf-8"))
    if receipt.get("schema") != "mathcase-collatz-envelope-frontier-v1":
        raise RuntimeError("receipt schema mismatch")
    if receipt.get("status") != "PASS_EXACT_FINITE_FRONTIER":
        raise RuntimeError("receipt status mismatch")
    if receipt.get("max_steps") != 64 or len(receipt.get("rows", [])) != 64:
        raise RuntimeError("saved frontier is not the 64-row record")
    if receipt.get("damaged_boundary_control") != "REJECTED" or receipt.get("damaged_count_control") != "REJECTED":
        raise RuntimeError("saved damaged controls are not rejected")
    if set(receipt.get("density_milestones", {})) != {"90_percent", "95_percent", "98_percent"}:
        raise RuntimeError("saved density milestone set mismatch")
    return receipt


def replay() -> bytes:
    saved = (ROOT / "verification.json").read_bytes()
    saved_result = json.loads(saved)
    if saved_result.get("status") != "PASS_INDEPENDENT_RECOMPUTATION" or saved_result.get("rows_recomputed") != 64:
        raise RuntimeError("saved verification status mismatch")
    generated: list[bytes] = []
    for optimized in (False, True):
        with tempfile.TemporaryDirectory(prefix="mathcase-envelope-frontier-20261203-") as temporary:
            scratch = Path(temporary)
            shutil.copyfile(ROOT / "receipt.json", scratch / "receipt.json")
            shutil.copyfile(ROOT / "verify_frontier.py", scratch / "verify_frontier.py")
            flags = ["-I", "-B"] + (["-O"] if optimized else [])
            completed = subprocess.run(
                [sys.executable, *flags, "verify_frontier.py", "receipt.json", "--output", "verification.json"],
                cwd=scratch,
                capture_output=True,
                timeout=120,
            )
            if completed.returncode != 0:
                raise RuntimeError(
                    f"verify_frontier.py {'optimized' if optimized else 'normal'} failed: "
                    f"{completed.stderr.decode('utf-8', 'replace')}"
                )
            result = (scratch / "verification.json").read_bytes()
            if result != saved:
                raise RuntimeError("generated verification differs from saved verification")
            generated.append(result)
    if generated[0] != generated[1]:
        raise RuntimeError("normal and optimized verification differ")
    return saved


def main() -> int:
    try:
        count = check_sums()
        receipt = check_receipt()
        verification = json.loads(replay())
        result = {
            "schema": "mathcase-collatz-envelope-frontier-package-check-v1",
            "status": "PASS_SAVED_ENVELOPE_FRONTIER",
            "checksum_entries": count,
            "max_steps": receipt["max_steps"],
            "rows_recomputed": verification["rows_recomputed"],
            "threshold_boundaries_rechecked": verification["threshold_boundaries_rechecked"],
            "normal_optimized_saved_verification": "BYTE_IDENTICAL",
            "producer_regeneration": "NOT_RUN",
            "lean_replay": "NOT_RUN",
            "global_collatz_claim": "NOT_MADE",
            "novelty": "NOT_MADE",
        }
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "FAIL", "message": str(exc)}, sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

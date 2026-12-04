#!/usr/bin/env python3
"""Replay the saved 23/14 residue-aware finite screen without overwriting it."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
EXPECTED_MASKS = 7_507_638
EXPECTED_ROWS = 15


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_sums() -> int:
    count = 0
    for raw in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        expected, name = line.split(maxsplit=1)
        path = (ROOT / name).resolve()
        if ROOT not in path.parents or not path.is_file() or sha256(path) != expected:
            raise RuntimeError(f"SHA256SUMS mismatch for {name}")
        count += 1
    if count != 25:
        raise RuntimeError(f"expected 25 checksum entries, found {count}")
    return count


def check_saved_receipt() -> dict:
    receipt = json.loads((ROOT / "run-receipt-public.json").read_text(encoding="utf-8"))
    if receipt.get("schema") != "mathcase-computational-run-receipt-v1":
        raise RuntimeError("saved receipt schema mismatch")
    full = receipt.get("full_enumeration_result", {})
    if full.get("parity_masks_checked") != EXPECTED_MASKS:
        raise RuntimeError("saved mask count mismatch")
    if len(full.get("minimum_accelerated_drop_by_h", [])) != EXPECTED_ROWS:
        raise RuntimeError("saved row count mismatch")
    if not full.get("independent_implementations_match"):
        raise RuntimeError("saved Python/C++ agreement is absent")
    limitations = json.dumps(receipt.get("limitations", []), sort_keys=True).lower()
    if "not lean" not in limitations or "not a separate lean theorem" not in limitations:
        raise RuntimeError("saved receipt does not state its Lean limitation")
    return receipt


def replay() -> str:
    with tempfile.TemporaryDirectory(prefix="mathcase-residue-aware-") as temporary:
        scratch = Path(temporary)
        # reproduce.py keeps all generated artifacts in its own temporary area;
        # this scratch directory only makes the command's working directory explicit.
        completed = subprocess.run(
            [sys.executable, "-I", "-B", "reproduce.py"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                "reproduce.py failed:\n" + completed.stdout[-4000:] + "\n" + completed.stderr[-4000:]
            )
        output = completed.stdout
        required = (
            "PASS Python split enumeration",
            "PASS C++ direct enumeration",
            "PASS cross-check and negative controls",
            f"PASS: {EXPECTED_MASKS:,} parity masks",
            "PASS: damaged zero-margin control rejected; altered residue control rejected",
            "PASS one-command reproduction complete",
        )
        for marker in required:
            if marker not in output:
                raise RuntimeError(f"reproduction output missing: {marker}")
        return output


def main() -> int:
    try:
        checksum_entries = check_sums()
        receipt = check_saved_receipt()
        output = replay()
        result = {
            "schema": "mathcase-collatz-23-14-residue-aware-package-check-v1",
            "status": "PASS_SAVED_RESIDUE_AWARE_SCREEN",
            "checksum_entries": checksum_entries,
            "masks_checked": EXPECTED_MASKS,
            "rows_checked": EXPECTED_ROWS,
            "normal_reproduction": "PASS",
            "python_cpp_agreement": "PASS",
            "negative_controls": "PASS",
            "minimum_drops": [8388607, 2097151, 524287, 131071, 32767, 8191, 2047, 511, 127, 31, 7, 2, 97, 97, 67],
            "saved_receipt_schema": receipt.get("schema"),
            "fresh_lean_prefix_replay": "NOT_RUN",
            "full_lean_enumeration": "NOT_CLAIMED",
            "global_collatz_claim": "NOT_MADE",
            "independent_review": "NOT_RUN",
            "novelty": "NOT_MADE",
        }
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "FAIL", "message": str(exc)}, sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

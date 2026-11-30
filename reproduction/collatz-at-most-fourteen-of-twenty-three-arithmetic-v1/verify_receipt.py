"""Fail-closed verifier for the saved 14-of-23 arithmetic receipt."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys


SOURCE_SHA = "cc79a10915dfb88d89477d01799085bfec915f6b461b18c6f64fe6c9ff98748d"
EXPECTED = {
    "schema": "mathcase-collatz-at-most-14-of-23-all-residues-control-v1",
    "status": "PASS_ALL_RESIDUES_VECTOR_CONTROL",
    "scope": "Three progression representatives of every residue modulo 2^23; exact integer/vector arithmetic only.",
    "modulus": 8388608,
    "qualifying_residues": 7507638,
    "expected_binomial_count": 7507638,
    "counterexamples": [],
    "max_accelerated_values": [94143178826, 188286357653, 282429536480],
    "max_ordinary_values": [37192366942, 74384733886, 111577100830],
    "checked_progression_multipliers": [0, 1, 2],
    "shifted_parity_matches": [True, True],
    "source_sha256": SOURCE_SHA,
    "normal_stdout_sha256": "30103da52b77321db0b1f50f3eaad890ed0ed9df5c067704e014685de356bde5",
    "optimized_stdout_sha256": "30103da52b77321db0b1f50f3eaad890ed0ed9df5c067704e014685de356bde5",
    "commands": ["python -I -B check_all_residues.py", "python -I -B -O check_all_residues.py"],
    "external_calls": 0,
    "cost_usd": 0,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    try:
        actual = json.loads(args.receipt.read_bytes())
        if actual != EXPECTED:
            raise ValueError("receipt differs from the pinned exact result")
        source = Path("check_all_residues.py")
        if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA:
            raise ValueError("source hash mismatch")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print("PASS_SAVED_RECEIPT_BINDING")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

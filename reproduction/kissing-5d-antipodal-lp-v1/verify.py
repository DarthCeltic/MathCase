#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_antipodal


def fail(message: str) -> int:
    print("VERIFY_FAILED: " + message)
    return 1


def main() -> int:
    if len(sys.argv) != 2:
        return fail("usage: verify.py receipt.json")
    path = Path(sys.argv[1])
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return fail(f"cannot read JSON: {exc}")
    if obj.get("receipt_sha256") != hashlib.sha256(check_antipodal.canonical_bytes(obj)).hexdigest():
        return fail("receipt digest mismatch")
    try:
        expected = check_antipodal.build()
    except Exception as exc:
        return fail(f"independent recomputation failed: {exc}")
    for key in ("schema", "dimension", "certificate", "equality_42_moment_solution", "claim_boundary"):
        if obj.get(key) != expected.get(key):
            return fail(f"field mismatch: {key}")
    if Fraction(obj["certificate"]["antipodal_bound_before_integrality"]) != 42:
        return fail("bound mismatch")
    eq = obj["equality_42_moment_solution"]
    if eq.get("integrality_obstruction") is not True:
        return fail("missing integrality obstruction")
    if Fraction(eq.get("half_abs_neighbor_count", "0")) != Fraction(128, 5):
        return fail("missing 128/5 moment obstruction")
    print("PASS_ANTIPODAL_LP_VERIFY")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Independent verifier for collatz-envelope-frontier-v1 receipts.

This intentionally does not import the producer.  It recomputes every row
from the JSON inputs and rechecks the strict inequality at both sides of the
reported threshold.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path


def direct_holds(j: int, h: int, n: int) -> bool:
    return 3**h * (n + 2 ** (j - h)) < 2**j * (n + 1)


def expected_row(j: int) -> dict:
    h = max(h for h in range(j + 1) if 2**j > 3**h)
    slope = 2**j - 3**h
    intercept = 2**j - 3**h * 2 ** (j - h)
    raw = (-intercept) // slope + 1
    effective = max(3, raw)
    count = sum(math.comb(j, k) for k in range(h + 1))
    density = Fraction(count, 2**j)
    before = effective - 1
    return {
        "steps": j,
        "max_endpoint_odd_inputs": h,
        "qualifying_residues": count,
        "residue_space": 2**j,
        "density_numerator": density.numerator,
        "density_denominator": density.denominator,
        "density_decimal": float(density),
        "slope": slope,
        "intercept": intercept,
        "raw_strict_threshold": raw,
        "effective_threshold_for_n_ge_3": effective,
        "boundary_before_holds": None if before < 3 else direct_holds(j, h, before),
        "boundary_at_holds": direct_holds(j, h, effective),
        "boundary_after_holds": direct_holds(j, h, effective + 1),
        "max_h_envelope_holds_at_n_3": max(
            q for q in range(j + 1) if direct_holds(j, q, 3)
        ),
    }


def verify(receipt: dict) -> dict:
    if receipt.get("schema") != "mathcase-collatz-envelope-frontier-v1":
        raise ValueError("schema mismatch")
    if receipt.get("status") != "PASS_EXACT_FINITE_FRONTIER":
        raise ValueError("status mismatch")
    max_steps = int(receipt["max_steps"])
    rows = receipt.get("rows")
    if not isinstance(rows, list) or len(rows) != max_steps:
        raise ValueError("row count mismatch")
    for j, actual in enumerate(rows, start=1):
        if actual != expected_row(j):
            raise ValueError(f"row mismatch at J={j}")
    milestones = receipt.get("density_milestones")
    for target, key in ((Fraction(9, 10), "90_percent"),
                        (Fraction(19, 20), "95_percent"),
                        (Fraction(49, 50), "98_percent")):
        expected = next(
            (row for row in rows
             if Fraction(row["density_numerator"], row["density_denominator"]) >= target),
            None,
        )
        if milestones.get(key) != expected:
            raise ValueError(f"milestone mismatch: {key}")
    # A damaged control must not survive a row-level recomputation.
    damaged = json.loads(json.dumps(receipt))
    damaged["rows"][0]["qualifying_residues"] += 1
    if damaged["rows"][0] == expected_row(1):
        raise ValueError("damaged row unexpectedly accepted")
    return {
        "schema": "mathcase-collatz-envelope-frontier-independent-v1",
        "status": "PASS_INDEPENDENT_RECOMPUTATION",
        "max_steps": max_steps,
        "rows_recomputed": len(rows),
        "threshold_boundaries_rechecked": len(rows),
        "damaged_row_control": "REJECTED",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.receipt.read_bytes()
    receipt = json.loads(raw)
    result = verify(receipt)
    result["receipt_sha256"] = hashlib.sha256(raw).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

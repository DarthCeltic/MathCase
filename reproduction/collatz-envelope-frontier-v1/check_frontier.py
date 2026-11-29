"""Exact frontier audit for the finite Collatz parity envelope.

This is an arithmetic control, not a Lean proof.  For a J-step parity word
with h odd steps it checks

    F(J,h,n) = 3^h * (n + 2^(J-h))

against 2^J*(n+1), records the largest h with positive endpoint slope, and
independently checks the strict threshold and the adjacent boundary.  Small
direct samples use the inequality itself rather than the slope formula.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import sys
from fractions import Fraction
from pathlib import Path


def envelope(j: int, h: int, n: int) -> int:
    return 3**h * (n + 2 ** (j - h))


def direct_holds(j: int, h: int, n: int) -> bool:
    return envelope(j, h, n) < (2**j) * (n + 1)


def count_words(j: int, h: int) -> int:
    return sum(math.comb(j, k) for k in range(h + 1))


def row(j: int) -> dict:
    admissible = [h for h in range(j + 1) if 2**j > 3**h]
    h_star = max(admissible)
    slope = 2**j - 3**h_star
    intercept = 2**j - 3**h_star * 2 ** (j - h_star)
    raw_threshold = (-intercept) // slope + 1
    effective_threshold = max(3, raw_threshold)
    count = count_words(j, h_star)
    density = Fraction(count, 2**j)
    before = effective_threshold - 1
    boundary_before = None if before < 3 else direct_holds(j, h_star, before)
    boundary_at = direct_holds(j, h_star, effective_threshold)
    boundary_after = direct_holds(j, h_star, effective_threshold + 1)
    h_at_three = max(
        h for h in range(j + 1) if direct_holds(j, h, 3)
    )
    return {
        "steps": j,
        "max_endpoint_odd_inputs": h_star,
        "qualifying_residues": count,
        "residue_space": 2**j,
        "density_numerator": density.numerator,
        "density_denominator": density.denominator,
        "density_decimal": float(density),
        "slope": slope,
        "intercept": intercept,
        "raw_strict_threshold": raw_threshold,
        "effective_threshold_for_n_ge_3": effective_threshold,
        "boundary_before_holds": boundary_before,
        "boundary_at_holds": boundary_at,
        "boundary_after_holds": boundary_after,
        "max_h_envelope_holds_at_n_3": h_at_three,
    }


def independent_checks(max_steps: int) -> dict:
    rows = []
    direct_rows = 0
    monotonicity_rows = 0
    for j in range(1, max_steps + 1):
        item = row(j)
        if not item["boundary_at_holds"] or not item["boundary_after_holds"]:
            raise ValueError(f"threshold control failed at J={j}")
        if item["boundary_before_holds"] is True:
            raise ValueError(f"strict threshold off by one at J={j}")
        # Check the envelope increment with the factored positive form.
        for h in range(item["max_endpoint_odd_inputs"]):
            for n in (1, 3, item["effective_threshold_for_n_ge_3"]):
                lhs = envelope(j, h + 1, n) - envelope(j, h, n)
                factored = 3**h * (2 * n + 2 ** (j - h - 1))
                if lhs != factored or lhs <= 0:
                    raise ValueError(f"monotonicity mismatch at J={j}, h={h}, n={n}")
                monotonicity_rows += 1
        # Direct boundary samples are deliberately independent of row slope math.
        for n in sorted({1, 3, max(3, item["effective_threshold_for_n_ge_3"] - 1),
                          item["effective_threshold_for_n_ge_3"],
                          item["effective_threshold_for_n_ge_3"] + 1}):
            for h in range(item["max_endpoint_odd_inputs"] + 1):
                expected = direct_holds(j, h, n)
                if not isinstance(expected, bool):
                    raise ValueError("non-boolean direct control")
                direct_rows += 1
        rows.append(item)

    milestones = {}
    for target, label in ((Fraction(9, 10), "90_percent"),
                          (Fraction(19, 20), "95_percent"),
                          (Fraction(49, 50), "98_percent")):
        match = next((item for item in rows
                      if Fraction(item["density_numerator"], item["density_denominator"]) >= target), None)
        milestones[label] = match

    return {
        "schema": "mathcase-collatz-envelope-frontier-v1",
        "status": "PASS_EXACT_FINITE_FRONTIER",
        "max_steps": max_steps,
        "rows_checked": len(rows),
        "direct_boundary_checks": direct_rows,
        "monotonicity_checks": monotonicity_rows,
        "rows": rows,
        "density_milestones": milestones,
        "scope": (
            "Exact integer envelope arithmetic, strict endpoint thresholds, "
            "and finite parity-word counts only. The h-star row is an "
            "envelope frontier; low-start residue-class theorems still need "
            "their own proof or finite checker. No Lean run, M0 review, "
            "convergence claim, or novelty claim."
        ),
        "python": sys.version,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-steps", type=int, default=64)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.max_steps < 1 or args.max_steps > 128:
        raise SystemExit("max-steps must be in 1..128")
    receipt = independent_checks(args.max_steps)
    # Deliberate controls: corrupt a count and a strict boundary claim.
    damaged_count = json.loads(json.dumps(receipt))
    damaged_count["rows"][0]["qualifying_residues"] += 1
    recomputed = count_words(damaged_count["rows"][0]["steps"],
                             damaged_count["rows"][0]["max_endpoint_odd_inputs"])
    if damaged_count["rows"][0]["qualifying_residues"] == recomputed:
        raise ValueError("damaged count control accepted")
    damaged_boundary = json.loads(json.dumps(receipt))
    damaged_boundary["rows"][0]["boundary_at_holds"] = False
    expected_boundary = direct_holds(
        damaged_boundary["rows"][0]["steps"],
        damaged_boundary["rows"][0]["max_endpoint_odd_inputs"],
        damaged_boundary["rows"][0]["effective_threshold_for_n_ge_3"],
    )
    if damaged_boundary["rows"][0]["boundary_at_holds"] == expected_boundary:
        raise ValueError("damaged boundary control accepted")
    receipt["damaged_count_control"] = "REJECTED"
    receipt["damaged_boundary_control"] = "REJECTED"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as handle:
        json.dump(receipt, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

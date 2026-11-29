"""Finite actual-state bridge for the Collatz parity envelope at J = 27.

This is a bounded arithmetic computation only.  It checks every residue
n < 2^27, the accelerated/ordinary bridge, the parity-word histogram and the
scaled upper inequality.  It is not a Lean proof or a convergence claim.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path


def ordinary(n: int) -> int:
    return n // 2 if n % 2 == 0 else 3 * n + 1


def accelerated(n: int) -> int:
    return n // 2 if n % 2 == 0 else (3 * n + 1) // 2


def state_after(n: int, steps: int) -> tuple[int, int, int]:
    value = n
    odd_count = 0
    word = 0
    for index in range(steps):
        odd = value & 1
        odd_count += odd
        word |= odd << index
        value = accelerated(value)
    return value, odd_count, word


def ordinary_after(n: int, steps: int) -> int:
    for _ in range(steps):
        n = ordinary(n)
    return n


def validate(max_steps: int) -> dict:
    if max_steps != 27:
        raise ValueError("max_steps must be exactly 27")
    histogram = [0] * (max_steps + 1)
    words = bytearray(1 << max_steps)
    bridge_checks = 0
    scaled_checks = 0
    for n in range(1 << max_steps):
        accelerated_value, odd_count, word = state_after(n, max_steps)
        histogram[odd_count] += 1
        words[word] = 1
        ordinary_value = ordinary_after(n, max_steps + odd_count)
        if ordinary_value != accelerated_value:
            raise ValueError(f"ordinary bridge failed at J={max_steps}, n={n}")
        bridge_checks += 1
        lhs = (1 << max_steps) * (accelerated_value + 1)
        rhs = 3**odd_count * (n + (1 << (max_steps - odd_count)))
        if lhs > rhs:
            raise ValueError(f"scaled upper failed at J={max_steps}, n={n}")
        scaled_checks += 1
    expected = [math.comb(max_steps, h) for h in range(max_steps + 1)]
    if histogram != expected:
        raise ValueError("binomial histogram mismatch")
    if sum(words) != (1 << max_steps):
        raise ValueError("parity-word bijection mismatch")
    receipt = {
        "schema": "mathcase-collatz-parity-bridge-j27-v1",
        "status": "PASS_FINITE_ACTUAL_STATE_BRIDGE",
        "max_steps": max_steps,
        "rows_checked": 1,
        "states_checked": 1 << max_steps,
        "row": {
            "steps": max_steps,
            "states_checked": 1 << max_steps,
            "histogram": histogram,
            "expected_binomial_histogram": expected,
            "distinct_parity_words": sum(words),
            "bridge_checks": bridge_checks,
            "scaled_upper_checks": scaled_checks,
        },
        "scope": (
            "All residues n < 2^27 at J=27. Checks the actual "
            "ordinary/accelerated bridge, parity-word bijection, and scaled "
            "upper inequality. No global Collatz convergence, Lean run, "
            "M0 review, or novelty claim."
        ),
        "python": sys.version,
    }
    damaged = json.loads(json.dumps(receipt))
    damaged["row"]["histogram"][0] += 1
    if damaged["row"]["histogram"] == damaged["row"]["expected_binomial_histogram"]:
        raise ValueError("damaged histogram control accepted")
    receipt["damaged_histogram_control"] = "REJECTED"
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-steps", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = validate(args.max_steps)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as handle:
        json.dump(receipt, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


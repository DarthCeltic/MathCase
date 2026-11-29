"""Finite actual-state bridge for the Collatz parity envelope at J = 26.

For every residue n < 2^26 this independently checks the accelerated
implementation against ordinary iteration, the binomial parity-word
histogram, and the exact scaled-upper inequality. A bytearray records parity
words so the full finite row does not require a Python integer set.
This is finite computation only; it is not a Lean proof or a convergence
claim.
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
        odd = value % 2
        odd_count += odd
        word |= odd << index
        value = accelerated(value)
    return value, odd_count, word


def ordinary_after(n: int, steps: int) -> int:
    value = n
    for _ in range(steps):
        value = ordinary(value)
    return value


def validate(max_steps: int) -> dict:
    rows: list[dict] = []
    total_states = 0
    for steps in (max_steps,):
        histogram = [0] * (steps + 1)
        words = bytearray(1 << steps)
        bridge_checks = 0
        scaled_checks = 0
        for n in range(1 << steps):
            accelerated_value, odd_count, word = state_after(n, steps)
            histogram[odd_count] += 1
            words[word] = 1
            ordinary_value = ordinary_after(n, steps + odd_count)
            if ordinary_value != accelerated_value:
                raise ValueError(f"ordinary bridge failed at J={steps}, n={n}")
            bridge_checks += 1
            lhs = (1 << steps) * (accelerated_value + 1)
            rhs = 3**odd_count * (n + (1 << (steps - odd_count)))
            if lhs > rhs:
                raise ValueError(f"scaled upper failed at J={steps}, n={n}")
            scaled_checks += 1
        expected = [math.comb(steps, h) for h in range(steps + 1)]
        if histogram != expected:
            raise ValueError(f"histogram mismatch at J={steps}")
        if sum(words) != (1 << steps):
            raise ValueError(f"word bijection mismatch at J={steps}")
        rows.append({
            "steps": steps,
            "states_checked": 1 << steps,
            "histogram": histogram,
            "expected_binomial_histogram": expected,
            "distinct_parity_words": sum(words),
            "bridge_checks": bridge_checks,
            "scaled_upper_checks": scaled_checks,
        })
        total_states += 1 << steps
    return {
        "schema": "mathcase-collatz-parity-bridge-j26-v1",
        "status": "PASS_FINITE_ACTUAL_STATE_BRIDGE",
        "max_steps": max_steps,
        "rows_checked": len(rows),
        "states_checked": total_states,
        "rows": rows,
        "scope": (
            "All residues n < 2^26 at J=26. Checks the actual "
            "ordinary/accelerated bridge, parity-word bijection, and scaled "
            "upper inequality. No global Collatz convergence, Lean run, M0 "
            "review, or novelty claim."
        ),
        "python": sys.version,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-steps", type=int, default=23)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.max_steps != 26:
        raise SystemExit("max-steps must be exactly 26")
    receipt = validate(args.max_steps)
    damaged = json.loads(json.dumps(receipt))
    damaged["rows"][0]["histogram"][0] += 1
    if damaged["rows"][0]["histogram"] == damaged["rows"][0]["expected_binomial_histogram"]:
        raise ValueError("damaged histogram control accepted")
    receipt["damaged_histogram_control"] = "REJECTED"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as handle:
        json.dump(receipt, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

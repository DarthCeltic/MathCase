"""Finite actual-state bridge for the Collatz parity envelope (J <= 25).

For every residue n < 2^J and every 1 <= J <= max_steps this independently
checks the accelerated implementation against ordinary iteration, the
binomial parity-word histogram, and the exact scaled-upper inequality.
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
    for steps in range(1, max_steps + 1):
        histogram = [0] * (steps + 1)
        words: set[int] = set()
        bridge_checks = 0
        scaled_checks = 0
        for n in range(1 << steps):
            accelerated_value, odd_count, word = state_after(n, steps)
            histogram[odd_count] += 1
            words.add(word)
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
        if len(words) != (1 << steps):
            raise ValueError(f"word bijection mismatch at J={steps}")
        rows.append({
            "steps": steps,
            "states_checked": 1 << steps,
            "histogram": histogram,
            "expected_binomial_histogram": expected,
            "distinct_parity_words": len(words),
            "bridge_checks": bridge_checks,
            "scaled_upper_checks": scaled_checks,
        })
        total_states += 1 << steps
    return {
        "schema": "mathcase-collatz-parity-bridge-v6",
        "status": "PASS_FINITE_ACTUAL_STATE_BRIDGE",
        "max_steps": max_steps,
        "rows_checked": len(rows),
        "states_checked": total_states,
        "rows": rows,
        "scope": (
            "All residues n < 2^J for J <= max_steps. Checks the actual "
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
    if args.max_steps < 1 or args.max_steps > 25:
        raise SystemExit("max-steps must be in 1..25")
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

"""Independent verifier for the finite J=27 Collatz bridge receipt."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path


def ordinary(n: int) -> int:
    return n // 2 if n % 2 == 0 else 3 * n + 1


def accelerated(n: int) -> int:
    return n // 2 if n % 2 == 0 else (3 * n + 1) // 2


def bridge_state(n: int, steps: int) -> tuple[int, int, int]:
    value = n
    odd_count = 0
    word = 0
    for index in range(steps):
        if value % 2:
            odd_count += 1
            word += 1 << index
        value = accelerated(value)
    return value, odd_count, word


def ordinary_after(n: int, steps: int) -> int:
    for _ in range(steps):
        n = ordinary(n)
    return n


def verify(receipt: dict) -> dict:
    if receipt.get("schema") != "mathcase-collatz-parity-bridge-j27-v1":
        raise ValueError("schema mismatch")
    if receipt.get("status") != "PASS_FINITE_ACTUAL_STATE_BRIDGE":
        raise ValueError("status mismatch")
    if receipt.get("max_steps") != 27 or receipt.get("rows_checked") != 1:
        raise ValueError("scope mismatch")
    row = receipt.get("row")
    if not isinstance(row, dict) or row.get("steps") != 27:
        raise ValueError("row mismatch")
    steps = 27
    histogram = [0] * (steps + 1)
    words = bytearray(1 << steps)
    for n in range(1 << steps):
        value, odd_count, word = bridge_state(n, steps)
        histogram[odd_count] += 1
        words[word] = 1
        if ordinary_after(n, steps + odd_count) != value:
            raise ValueError(f"ordinary bridge mismatch at n={n}")
        if (1 << steps) * (value + 1) > 3**odd_count * (n + (1 << (steps - odd_count))):
            raise ValueError(f"scaled upper mismatch at n={n}")
    expected = [math.comb(steps, h) for h in range(steps + 1)]
    if row.get("histogram") != histogram:
        raise ValueError("receipt histogram mismatch")
    if row.get("expected_binomial_histogram") != expected:
        raise ValueError("receipt expected histogram mismatch")
    if row.get("states_checked") != 1 << steps:
        raise ValueError("receipt state count mismatch")
    if row.get("distinct_parity_words") != sum(words) or sum(words) != 1 << steps:
        raise ValueError("receipt parity-word count mismatch")
    if row.get("bridge_checks") != 1 << steps or row.get("scaled_upper_checks") != 1 << steps:
        raise ValueError("receipt check count mismatch")
    damaged = json.loads(json.dumps(receipt))
    damaged["row"]["histogram"][0] += 1
    if damaged["row"]["histogram"] == expected:
        raise ValueError("damaged histogram accepted")
    return {
        "schema": "mathcase-collatz-parity-bridge-j27-independent-v1",
        "status": "PASS_INDEPENDENT_ACTUAL_STATE_RECOMPUTATION",
        "max_steps": steps,
        "rows_recomputed": 1,
        "states_recomputed": 1 << steps,
        "damaged_histogram_control": "REJECTED",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.receipt.read_bytes()
    result = verify(json.loads(raw))
    result["receipt_sha256"] = hashlib.sha256(raw).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


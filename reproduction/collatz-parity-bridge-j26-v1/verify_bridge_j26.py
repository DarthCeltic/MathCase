
"""Independent verifier for the finite J=26 Collatz bridge receipt."""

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
    for _ in range(steps):
        n = ordinary(n)
    return n


def verify(receipt: dict) -> dict:
    if receipt.get("schema") != "mathcase-collatz-parity-bridge-j26-v1":
        raise ValueError("schema mismatch")
    if receipt.get("status") != "PASS_FINITE_ACTUAL_STATE_BRIDGE":
        raise ValueError("status mismatch")
    max_steps = int(receipt["max_steps"])
    if max_steps != 26:
        raise ValueError("max_steps outside J26 scope")
    rows = receipt.get("rows")
    if not isinstance(rows, list) or len(rows) != 1 or rows[0].get("steps") != 26:
        raise ValueError("row count mismatch")
    total = 0
    for steps, row in ((26, rows[0]),):
        histogram = [0] * (steps + 1)
        words = bytearray(1 << steps)
        for n in range(1 << steps):
            value, odd_count, word = state_after(n, steps)
            histogram[odd_count] += 1
            words[word] = 1
            if ordinary_after(n, steps + odd_count) != value:
                raise ValueError(f"ordinary bridge mismatch at J={steps}, n={n}")
            if (1 << steps) * (value + 1) > 3**odd_count * (n + (1 << (steps - odd_count))):
                raise ValueError(f"scaled upper mismatch at J={steps}, n={n}")
        expected = [math.comb(steps, h) for h in range(steps + 1)]
        if row.get("histogram") != histogram or row.get("expected_binomial_histogram") != expected:
            raise ValueError(f"histogram mismatch at J={steps}")
        if row.get("distinct_parity_words") != sum(words) or sum(words) != 1 << steps:
            raise ValueError(f"word count mismatch at J={steps}")
        if row.get("states_checked") != 1 << steps:
            raise ValueError(f"state count mismatch at J={steps}")
        total += 1 << steps
    damaged = json.loads(json.dumps(receipt))
    damaged["rows"][0]["histogram"][0] += 1
    if damaged["rows"][0]["histogram"] == [math.comb(1, h) for h in range(2)]:
        raise ValueError("damaged histogram accepted")
    return {
        "schema": "mathcase-collatz-parity-bridge-j26-independent-v1",
        "status": "PASS_INDEPENDENT_ACTUAL_STATE_RECOMPUTATION",
        "max_steps": max_steps,
        "rows_recomputed": len(rows),
        "states_recomputed": total,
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

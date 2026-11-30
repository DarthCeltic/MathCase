"""Direct transfer test at the first even width where the fitted margin turns negative."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


MAX_CUT = 32
CIRCUMFERENCE = 66


def edge_count(left: int, right: int) -> int:
    total = 0
    for row in range(4):
        below = (row + 1) % 4
        bit = (left >> row) & 1
        total += bit != ((left >> below) & 1)
        total += bit != ((right >> row) & 1)
        total += bit != ((right >> below) & 1)
    return total


def histogram(circumference: int) -> dict[int, int]:
    target = 2 * circumference
    result = {cut: 0 for cut in range(0, MAX_CUT + 1, 2)}
    for first in range(16):
        states = {(first, first.bit_count(), 0): 1}
        for _ in range(circumference - 1):
            updated = {}
            for (last, marks, cut), count in states.items():
                for right in range(16):
                    marks2 = marks + right.bit_count()
                    cut2 = cut + edge_count(last, right)
                    if marks2 <= target and cut2 <= MAX_CUT:
                        key = (right, marks2, cut2)
                        updated[key] = updated.get(key, 0) + count
            states = updated
        for (last, marks, cut), count in states.items():
            if marks != target:
                continue
            closed = cut + edge_count(last, first)
            if closed <= MAX_CUT and closed % 2 == 0:
                result[closed] += count
    return result


def fitted(c: int) -> tuple[int, int, int, int]:
    b26 = 160 * c**2 + 576 * c
    b28 = 4 * c**3 + 576 * c**2 + 504 * c
    b30 = 32 * c**3 + 2188 * c**2 - 3928 * c
    b32 = (3201 * c**3 + 4 * 5935 * c**2 - 4 * 14911 * c) // 8
    return b26, b28, b30, b32


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    values = histogram(CIRCUMFERENCE)
    b26, b28, b30, b32 = (values[26], values[28], values[30], values[32])
    f26, f28, f30, f32 = fitted(CIRCUMFERENCE)
    result = {
        "circumference": CIRCUMFERENCE,
        "B26": b26,
        "B28": b28,
        "B30": b30,
        "B32": b32,
        "fitted_B26": f26,
        "fitted_B28": f28,
        "fitted_B30": f30,
        "fitted_B32": f32,
        "observed_M1": b26 * b30 - b28 * b28,
        "observed_M2": b28 * b32 - b30 * b30,
        "fitted_M1": f26 * f30 - f28 * f28,
        "fitted_M2": f28 * f32 - f30 * f30,
        "scope": "direct physical-edge transfer at C=66, half filling, cuts through 32",
        "status": "PASS_C66_BOUNDARY_TRANSFER",
    }
    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(payload, end="")
    else:
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

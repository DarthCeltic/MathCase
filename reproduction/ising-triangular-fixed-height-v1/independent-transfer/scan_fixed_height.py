"""Exact low-cut transfer for the h-by-C triangular torus.

Edges are right, down, and down-right with both coordinates periodic.  This
is a bounded exploratory producer; it makes no asymptotic claim.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path


def weight(h: int, left: int, right: int) -> int:
    total = 0
    for row in range(h):
        nxt = (row + 1) % h
        total += ((left >> row) & 1) != ((left >> nxt) & 1)
        total += ((left >> row) & 1) != ((right >> row) & 1)
        total += ((left >> row) & 1) != ((right >> nxt) & 1)
    return total


def transfer(h: int, circumference: int) -> dict[str, int | float]:
    if circumference % 2 or h * circumference % 2:
        raise ValueError("circumference must be even and the board must be half-fillable")
    mask_count = 1 << h
    target = h * circumference // 2
    cap = 4 * h + 8
    weights = tuple(
        tuple(weight(h, left, right) for right in range(mask_count))
        for left in range(mask_count)
    )
    started = time.perf_counter()
    histogram = [0] * (cap + 1)
    for first in range(mask_count):
        states = {(first, first.bit_count(), 0): 1}
        for _ in range(circumference - 1):
            updated: dict[tuple[int, int, int], int] = defaultdict(int)
            for (last, marks, cut), copies in states.items():
                for right in range(mask_count):
                    marks2 = marks + right.bit_count()
                    cut2 = cut + weights[last][right]
                    if marks2 <= target and cut2 <= cap:
                        updated[right, marks2, cut2] += copies
            states = updated
        for (last, marks, cut), copies in states.items():
            if marks != target:
                continue
            closed = cut + weights[last][first]
            if closed <= cap:
                histogram[closed] += copies
    return {
        "h": h,
        "C": circumference,
        "B_first": histogram[4 * h + 4],
        "B_middle": histogram[4 * h + 6],
        "B_next": histogram[4 * h + 8],
        "elapsed_seconds": round(time.perf_counter() - started, 6),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--h", type=int, required=True)
    parser.add_argument("--widths", type=int, nargs="+", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.h < 3:
        raise SystemExit("h must be at least 3")
    rows = [transfer(args.h, width) for width in args.widths]
    result = {
        "status": "PASS_FIXED_HEIGHT_TRANSFER",
        "scope": "exact half-filled h-by-C triangular torus, cuts 4h+4/4h+6/4h+8",
        "h": args.h,
        "rows": rows,
        "claim_boundary": "finite transfer rows only; no all-width or asymptotic claim",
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

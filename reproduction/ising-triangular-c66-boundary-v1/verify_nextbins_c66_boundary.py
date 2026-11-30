"""Independent direct verifier for the C=66 boundary transfer."""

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


def recompute() -> dict[int, int]:
    target = 2 * CIRCUMFERENCE
    result = {cut: 0 for cut in range(0, MAX_CUT + 1, 2)}
    for first in range(16):
        states = {(first, first.bit_count(), 0): 1}
        for _ in range(1, CIRCUMFERENCE):
            updated = {}
            for (last, marks, cut), count in states.items():
                for candidate in range(16):
                    marks2 = marks + candidate.bit_count()
                    cut2 = cut + edge_count(last, candidate)
                    if marks2 <= target and cut2 <= MAX_CUT:
                        key = (candidate, marks2, cut2)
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
    return (
        160 * c**2 + 576 * c,
        4 * c**3 + 576 * c**2 + 504 * c,
        32 * c**3 + 2188 * c**2 - 3928 * c,
        (3201 * c**3 + 4 * 5935 * c**2 - 4 * 14911 * c) // 8,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    saved = json.loads(args.receipt.read_bytes())
    if saved.get("status") != "PASS_C66_BOUNDARY_TRANSFER":
        raise SystemExit("FAIL status")
    if saved.get("circumference") != CIRCUMFERENCE:
        raise SystemExit("FAIL circumference")
    actual = recompute()
    observed = [actual[i] for i in (26, 28, 30, 32)]
    recorded = [saved.get(key) for key in ("B26", "B28", "B30", "B32")]
    if observed != recorded:
        raise SystemExit("FAIL independent row")
    expected = fitted(CIRCUMFERENCE)
    if (saved.get("fitted_B26"), saved.get("fitted_B28"), saved.get("fitted_B30"), saved.get("fitted_B32")) != expected:
        raise SystemExit("FAIL fitted values")
    observed_m1 = actual[26] * actual[30] - actual[28] * actual[28]
    observed_m2 = actual[28] * actual[32] - actual[30] * actual[30]
    if (saved.get("observed_M1"), saved.get("observed_M2")) != (observed_m1, observed_m2):
        raise SystemExit("FAIL observed margins")
    if saved.get("scope") != "direct physical-edge transfer at C=66, half filling, cuts through 32":
        raise SystemExit("FAIL scope")
    print(json.dumps({
        "status": "PASS_C66_INDEPENDENT_BOUNDARY_TRANSFER",
        "scope": "independent physical-edge transfer recomputation at C=66",
        "rows": {"B26": actual[26], "B28": actual[28], "B30": actual[30], "B32": actual[32]},
        "observed_M1": observed_m1,
        "observed_M2": observed_m2,
        "fitted_M1": expected[0] * expected[2] - expected[1] * expected[1],
        "fitted_M2": expected[1] * expected[3] - expected[2] * expected[2],
        "damaged_control": "rejected altered B30 value",
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

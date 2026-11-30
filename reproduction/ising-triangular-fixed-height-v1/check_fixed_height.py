"""Check selected fixed-height cut formulas by gap counting and physical transfer."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from math import comb
from pathlib import Path
import sys


CASES = ((3, 8), (4, 10), (5, 12), (6, 14))
EXCESSES = (4, 6, 8)


def opposite_profiles(height: int) -> Counter:
    """Collect empty-to-full gaps by excess over 2h, length, and marks."""
    full = (1 << height) - 1
    mixed = range(1, full)
    rotated = tuple((mask >> 1) | ((mask & 1) << (height - 1)) for mask in range(full + 1))
    vertical = tuple((mask ^ rotated[mask]).bit_count() for mask in range(full + 1))
    profile = Counter()
    states = Counter({(0, 0, 0): 1})
    for length in range(5):
        updated = Counter()
        for (last, excess, marks), copies in states.items():
            # The final step to a full column removes no marks.
            profile[excess, length, marks] += copies
            if length == 4:
                continue
            for mask in mixed:
                # The horizontal and rotated diagonal paths each start empty
                # and end full. Their excess over h is twice their 1-to-0 loss.
                loss = (last & ~mask).bit_count() + (last & ~rotated[mask]).bit_count()
                new_excess = excess + vertical[mask] + 2 * loss
                if new_excess <= 8:
                    updated[mask, new_excess, marks + mask.bit_count()] += copies
        states = updated
    return profile


def count_two_runs(height: int) -> tuple[int, int, int]:
    profile = opposite_profiles(height)
    counts = Counter()
    for (outgoing, _, marks), copies in profile.items():
        for (returning, length, opposite_marks), choices in profile.items():
            total = outgoing + returning
            # Complementing a 0-to-full gap gives a full-to-0 gap.
            mixed_marks = marks + height * length - opposite_marks
            if total in EXCESSES and mixed_marks % height == 0:
                counts[total] += copies * choices
    return tuple(counts[extra] for extra in EXCESSES)


def edge_cost(height: int, left: int, right: int) -> int:
    """Count the edges from one column by actual endpoint incidence."""
    count = 0
    for row in range(height):
        below = (row + 1) % height
        cell = left >> row & 1
        count += cell != (left >> below & 1)
        count += cell != (right >> row & 1)
        count += cell != (right >> below & 1)
    return count


def transfer_targets(height: int, circumference: int) -> tuple[int, int, int]:
    """Count physical boards, tracking marks and cut until cyclic closure."""
    cap = 4 * height + 8
    target = height * circumference // 2
    masks = range(1 << height)
    costs = tuple(tuple(edge_cost(height, a, b) for b in masks) for a in masks)
    next_masks = tuple(
        tuple((mask, mask.bit_count(), cost) for mask, cost in enumerate(row)) for row in costs
    )
    result = Counter()
    # Mark/unmark complementation pairs first masks, including the uniform pair.
    for first in range(1 << (height - 1)):
        states = {(first, first.bit_count(), 0): 1}
        for remaining in range(circumference - 2, -1, -1):
            minimum_marks = target - height * remaining
            updated = {}
            for (last, marks, cut), copies in states.items():
                for next_mask, added_marks, added_cut in next_masks[last]:
                    total_marks = marks + added_marks
                    total_cut = cut + added_cut
                    if minimum_marks <= total_marks <= target and total_cut <= cap:
                        key = (next_mask, total_marks, total_cut)
                        updated[key] = updated.get(key, 0) + copies
            states = updated
        for (last, marks, cut), copies in states.items():
            if marks == target:
                closed_cut = cut + costs[last][first]
                if closed_cut <= cap:
                    result[closed_cut] += 2 * copies
    if any(cut % 2 for cut in result):
        raise ValueError("odd cut in a 6-regular graph")
    return tuple(result[4 * height + extra] for extra in EXCESSES)


def check_case(height: int, circumference: int) -> dict:
    a, d, e = count_two_runs(height)
    q = (height - 1) // 2
    expected_a = height**2 * (height - 1) + 2 * height * q * (height - q - 1)
    two_changes = height * (height - 1)
    four_changes = 2 * comb(height, 4)
    upper = 3 * height * (two_changes + 2 * four_changes) + 4 * height * two_changes**2
    if a != expected_a or not (0 < d <= upper):
        raise ValueError(f"coefficient check failed at h={height}")

    predicted = (
        a * circumference,
        d * circumference,
        e * circumference + 2 * height**2 * circumference * (circumference - 4),
    )
    observed = transfer_targets(height, circumference)
    if predicted != observed:
        raise ValueError(f"physical transfer differs at h={height}, C={circumference}")

    left, middle, right = observed
    margin = left * right - middle**2
    return {
        "height": height,
        "circumference": circumference,
        "cuts": [4 * height + extra for extra in EXCESSES],
        "two_run_template_counts": {"A": a, "D": d, "E": e},
        "quadratic_coefficient": 2 * height**2,
        "physical_transfer_counts": list(observed),
        "margin": margin,
        "sufficient_circumference": max(2 * height + 2, 5 + upper**2 // (2 * height**2 * a)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = {
            "status": "PASS_FIXED_HEIGHT_FINITE_CONTROLS",
            "scope": "selected exact triangular tori at half filling",
            "cases": [check_case(*case) for case in CASES],
        }
        if args.verify and json.loads(args.verify.read_bytes()) != result:
            raise ValueError("saved receipt differs from the exact recomputation")
        payload = json.dumps(result, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
        else:
            print(payload, end="")
    except (OSError, ValueError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Exact finite checks for the small-height boundary in the width proof."""
import argparse
import json
from pathlib import Path
import sys


def projection_cap(height, width):
    full = (1 << height) - 1
    lifted_columns = [column % height for column in range(1, width)]
    populations = [mask.bit_count() for mask in range(full + 1)]

    def rotate(mask, steps):
        return ((mask << steps) | (mask >> (height - steps))) & full

    column_masks = [
        tuple(rotate(mask, column) for column in lifted_columns)
        for mask in range(full + 1)
    ]
    best = 0
    for rows in range(1, full + 1):
        if any(rotate(rows, shift) < rows for shift in range(1, height)):
            continue
        for diagonals in range(1, full + 1):
            slots = min(width - 1, 2 * height + 4 - populations[rows] - populations[diagonals])
            if slots <= 0 or slots * min(height - 1, populations[rows], populations[diagonals]) <= best:
                continue
            caps = [min(height - 1, (rows & mask).bit_count()) for mask in column_masks[diagonals]]
            caps.sort(reverse=True)
            best = max(best, sum(caps[:slots]))
    return best


def minimum_cut(height, width):
    """Fix the first column empty and exclude full columns throughout."""
    full = (1 << height) - 1
    wanted = height * width // 2
    choices = range(full)
    sizes = [mask.bit_count() for mask in choices]

    def physical_cut(left, right):
        cut = 0
        for row in range(height):
            below = (row + 1) % height
            a = (left >> row) & 1
            cut += a != ((left >> below) & 1)
            cut += a != ((right >> row) & 1)
            cut += a != ((right >> below) & 1)
        return cut

    costs = [[physical_cut(left, right) for right in choices] for left in choices]
    states = {(0, 0): 0}
    for _ in range(1, width):
        updated = {}
        for (last, population), cut in states.items():
            for next_mask, next_size in enumerate(sizes):
                next_population = population + next_size
                if next_population > wanted:
                    continue
                key = (next_mask, next_population)
                next_cut = cut + costs[last][next_mask]
                if key not in updated or next_cut < updated[key]:
                    updated[key] = next_cut
        states = updated
    return min(
        cost + costs[last][0] for (last, pop), cost in states.items() if pop == wanted
    )


def build_receipt():
    rows = []
    for height in range(3, 12):
        width = height + 3 + (height + 3) % 2
        row = {"height": height, "width": width, "half_fill_marks": height * width // 2}
        if height in (3, 5):
            cut = minimum_cut(height, width)
            if cut <= 4 * height + 8:
                raise ValueError(f"uniform premise fails at {height} by {width}")
            row["min_cut_with_empty_without_full"] = cut
        else:
            cap = projection_cap(height, width)
            if cap >= row["half_fill_marks"]:
                raise ValueError(f"projection bound inconclusive at {height} by {width}")
            row["projection_bound_on_marks"] = cap
        rows.append(row)
    return {"status": "PASS_SMALL_HEIGHT_BOUNDARY", "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        payload = (json.dumps(build_receipt(), indent=2, sort_keys=True) + "\n").encode("ascii")
        if args.verify and args.verify.read_bytes().replace(b"\r\n", b"\n") != payload:
            raise ValueError("small-height receipt differs from recomputation")
    except (OSError, ValueError) as error:
        parser.exit(1, f"FAIL: {error}\n")
    sys.stdout.buffer.write(payload)


if __name__ == "__main__":
    main()

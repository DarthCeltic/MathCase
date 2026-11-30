"""Check the integer bounds and explicit stripe obstructions in the width lemma."""
import argparse
import json
from pathlib import Path
import sys


def count_stripe(height, width):
    half = height // 2

    def marked(row, column):
        return row < half or (
            height % 2 == 1 and row == half and column >= width // 2
        )

    population = 0
    cut = 0
    mixed_columns = 0
    for column in range(width):
        next_column = (column + 1) % width
        occupancy = 0
        for row in range(height):
            below = (row + 1) % height
            state = marked(row, column)
            occupancy += state
            cut += state != marked(below, column)
            cut += state != marked(row, next_column)
            cut += state != marked(below, next_column)
        population += occupancy
        mixed_columns += 0 < occupancy < height
    return population, cut, mixed_columns


def projection_cap(height, width):
    duplicate_columns = max(0, width - 1 - height)
    budget = 2 * height + 4
    best = 0
    for smaller in range(1, height + 1):
        for larger in range(smaller, height + 1):
            mixed_cols = min(width - 1, budget - smaller - larger)
            if mixed_cols >= 1:
                projection_cap = smaller * (larger + duplicate_columns)
                best = max(best, min(smaller * mixed_cols, projection_cap))
    return best


def make_receipt():
    rows = []
    for height in range(12, 81):
        first_width = height + 3 + (height + 3) % 2
        stripe_width = first_width - 2
        target_cut = 4 * height + (6 if height % 2 else 8)
        population, cut, mixed_columns = count_stripe(height, stripe_width)
        if (2 * population, cut, mixed_columns) != (
            height * stripe_width, target_cut, stripe_width
        ):
            raise ValueError(f"stripe obstruction failed at height {height}")

        cap = projection_cap(height, first_width)
        if 2 * cap >= height * first_width:
            raise ValueError(f"projection bound inconclusive at height {height}")
        broad_width = height + 5 + (height + 5) % 2
        if height * broad_width <= (height + 2) ** 2:
            raise ValueError(f"wide-board bound inconclusive at height {height}")
        rows.append({
            "height": height,
            "first_even_width": first_width,
            "one_missing_uniform_max_marks_bound": cap,
            "half_fill_marks": height * first_width // 2,
            "stripe_width": stripe_width,
            "stripe_cut": cut,
        })
    return {
        "status": "PASS_WIDTH_BOUND_ARITHMETIC_AND_STRIPES",
        "scope": (
            "Finite arithmetic and explicit stripe edge counts for h=12..80. "
            "The projection and width arguments are given in the written proof."
        ),
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        result = (json.dumps(make_receipt(), sort_keys=True, indent=2) + "\n").encode("ascii")
        if args.verify and args.verify.read_bytes().replace(b"\r\n", b"\n") != result:
            raise ValueError("saved boundary receipt differs from recomputation")
    except (ValueError, OSError) as error:
        parser.exit(1, f"FAIL: {error}\n")
    sys.stdout.buffer.write(result)


if __name__ == "__main__":
    main()

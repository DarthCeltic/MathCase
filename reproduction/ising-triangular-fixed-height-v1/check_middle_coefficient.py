"""Cross-check the middle coefficient by the independent interval census."""

from itertools import combinations
import json
from math import comb
from pathlib import Path
import runpy


def interval_count(height):
    q = (height - 1) // 2
    four_changes = 2 * comb(height, 4)
    mixed_orders = height * sum(
        (size - 1) * comb(height - 2 * size, 2)
        for size in range(2, (height - 2) // 2 + 1)
    )
    three_inside = sum(
        (b - a) * (c - b)
        for a, b, c in combinations(range(1, height), 3)
        if (a + b + c) % height == 0
    )
    return (
        2 * height * four_changes
        + 4 * height * (height // 2)
        + 4 * mixed_orders
        + 2 * height**2 * (comb(height, 3) - q * (height - q - 1))
        + 2 * height * three_inside
    )


def main():
    script = Path(__file__).with_name("check_fixed_height.py")
    count_two_runs = runpy.run_path(str(script))["count_two_runs"]
    rows = []
    for height in range(3, 9):
        formula = interval_count(height)
        _, other, _ = count_two_runs(height)
        if formula != other:
            raise ValueError(f"different middle coefficients at height {height}")
        rows.append({"height": height, "middle_coefficient": formula})
    print(json.dumps({"status": "PASS_MIDDLE_COEFFICIENT_AGREEMENT", "rows": rows}, indent=2))


if __name__ == "__main__":
    main()

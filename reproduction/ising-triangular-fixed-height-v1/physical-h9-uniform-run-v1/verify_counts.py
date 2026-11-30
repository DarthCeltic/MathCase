"""Count low-cut, half-filled triangular tori with labeled vertices and columns."""

import argparse
import json
from collections import Counter
from functools import lru_cache
from itertools import combinations
from math import comb
from pathlib import Path


def count_reduced_cycles(height):
    """Root at an empty run. Count walks after suppressing uniform self-loops."""
    full = (1 << height) - 1
    cap = 4 * height + 8
    cut_bins = (cap - 4, cap - 2, cap)
    masks = range(full + 1)
    marks = [mask.bit_count() for mask in masks]
    shifted = [((mask << 1) & full) | (mask >> (height - 1)) for mask in masks]
    vertical = [(mask ^ shifted[mask]).bit_count() for mask in masks]

    @lru_cache(maxsize=None)
    def next_masks(left, seen_full, budget):
        edges = []
        for right in masks:
            weight = (vertical[left] + (left ^ right).bit_count()
                      + (left ^ shifted[right]).bit_count())
            if weight == 0:
                continue
            # Each horizontal and diagonal distance covers at least the
            # change in the number of marks. A walk must return to empty.
            change = marks[right]
            if not seen_full and right != full:
                change = (height - marks[right]) + height
            if weight + vertical[right] + 2 * change <= budget:
                edges.append((right, weight))
        return edges

    pending = [Counter() for _ in range(cap + 1)]
    # Last mask, empty runs, full runs, mixed columns, marks in mixed columns.
    pending[0][(0, 1, 0, 0, 0)] = 1
    closed = Counter()
    for paid, layer in enumerate(pending):
        for (left, empty_runs, full_runs, mixed, mixed_marks), ways in layer.items():
            for right, weight in next_masks(left, full_runs > 0, cap - paid):
                total = paid + weight
                if right == 0 and full_runs and total in cut_bins:
                    closed[total, empty_runs, full_runs, mixed, mixed_marks] += ways
                if total == cap:
                    continue
                is_mixed = 0 < right < full
                state = (right, empty_runs + (right == 0), full_runs + (right == full),
                         mixed + is_mixed, mixed_marks + (marks[right] if is_mixed else 0))
                pending[total][state] += ways
        layer.clear()
    return cut_bins, closed


def restore_column_lengths(height, width, cut_bins, closed, *, require_all=True):
    if height * width % 2:
        raise ValueError("Half filling requires an even number of vertices")
    half = height * width // 2
    # By the triangle inequality the total cut is at least twice the sum
    # of the vertical boundaries. Each mixed column contributes at least 4.
    # Without either uniform type, one spin occupies at most (height-1)
    # sites per mixed column. The strict inequality forces both types.
    if require_all and half <= (height - 1) * (max(cut_bins) // 4):
        raise ValueError("This width requires counting boards missing a uniform type")
    rooted = Counter()
    for (cut, empty_runs, full_runs, mixed, mixed_marks), ways in closed.items():
        full_columns, remainder = divmod(half - mixed_marks, height)
        empty_columns = width - mixed - full_columns
        if remainder or full_columns < full_runs or empty_columns < empty_runs:
            continue
        choices = comb(empty_columns - 1, empty_runs - 1) * comb(full_columns - 1, full_runs - 1)
        rooted[cut, empty_runs] += width * ways * choices
    counts = dict.fromkeys(cut_bins, 0)
    for (cut, empty_runs), total in rooted.items():
        boards, remainder = divmod(total, empty_runs)
        if remainder:
            raise ArithmeticError("Rooted count failed the labeled-board double count")
        counts[cut] += boards
    return list(counts.values())


def small_graph_control():
    height, width = 3, 4
    bins, closed = count_reduced_cycles(height)
    expected = dict.fromkeys(bins, 0)
    edges = []
    for c in range(width):
        for r in range(height):
            vertex = c * height + r
            next_column = (c + 1) % width
            next_row = (r + 1) % height
            edges.extend([(vertex, c * height + next_row),
                          (vertex, next_column * height + r),
                          (vertex, next_column * height + next_row)])
    inspected = 0
    for marked_tuple in combinations(range(width * height), width * height // 2):
        marked = set(marked_tuple)
        populations = [sum(c * height + r in marked for r in range(height)) for c in range(width)]
        if 0 not in populations or height not in populations:
            continue
        inspected += 1
        cut = sum((a in marked) != (b in marked) for a, b in edges)
        if cut in expected:
            expected[cut] += 1
    actual = restore_column_lengths(height, width, bins, closed, require_all=False)
    if actual != list(expected.values()):
        raise ArithmeticError(f"Small explicit-graph control differs: {expected} vs {actual}")
    return {"height": height, "width": width, "both_uniform_boards": inspected,
            "bins": list(bins), "counts": actual}


def calculate():
    control = small_graph_control()
    rows = []
    for height, widths in [(8, (18, 242, 244)), (9, (20, 548, 550))]:
        bins, closed = count_reduced_cycles(height)
        for width in widths:
            low, middle, high = restore_column_lengths(height, width, bins, closed)
            rows.append({"height": height, "width": width, "bins": list(bins),
                         "counts": [low, middle, high], "margin": low * high - middle * middle})
    return {"small_graph_control": control, "rows": rows}


def height_nine_sweep():
    height = 9
    bins, closed = count_reduced_cycles(height)
    rows = []
    for width in range(20, 551, 2):
        low, middle, high = restore_column_lengths(height, width, bins, closed)
        rows.append({"width": width, "counts": [low, middle, high],
                     "margin": low * high - middle * middle})
    return {"height": height, "bins": list(bins), "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, help="Compare a saved JSON receipt against fresh counts")
    parser.add_argument("--height-nine-sweep", action="store_true",
                        help="Count every even width from 20 through 550 at height nine")
    args = parser.parse_args()
    result = height_nine_sweep() if args.height_nine_sweep else calculate()
    if args.verify is not None and result != json.loads(args.verify.read_text(encoding="utf-8")):
        parser.exit(1, "Saved counts or scope differ from the fresh physical-edge calculation.\n")
    print(json.dumps(result, indent=2))

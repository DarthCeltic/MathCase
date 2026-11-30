"""Exact finite checks for the half-filled and strip-gap Ising theorems."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def axis_types(period, occupied):
    """Group cyclic supports by the induced adjacency and coordinate parities."""
    groups = Counter()
    for positions in combinations(range(period), occupied):
        adjacent = tuple(
            (i, j) for i, j in combinations(range(occupied), 2)
            if positions[j] - positions[i] in (1, period - 1)
        )
        parity = tuple(index % 2 for index in positions)
        groups[adjacent, parity] += 1
    return groups


def footprint_patterns(rows, columns):
    row_masks = [
        ((1 << columns) - 1) << (r * columns)
        for r in range(rows)
    ]
    column_masks = [
        sum(1 << (r * columns + c) for r in range(rows))
        for c in range(columns)
    ]
    return [
        (mask, mask.bit_count())
        for mask in range(1, 1 << (rows * columns))
        if mask.bit_count() % 2 == 0
        and all(mask & line for line in row_masks + column_masks)
    ]


def balanced_defects(rows, columns, largest):
    """Exhaust all small representatives with a pure row and column."""
    require(rows % 2 == columns % 2 == 0, "Checkerboard requires even sides")
    line_cap = largest // 2
    require(min(rows, columns) > line_cap, "Cut cap must force pure lines")
    counts = Counter({0: 2})
    row_types = {r: axis_types(rows, r) for r in range(1, line_cap)}
    column_types = {c: axis_types(columns, c) for c in range(1, line_cap)}
    for r in row_types:
        for c in range(1, line_cap - r + 1):
            patterns = footprint_patterns(r, c)
            for (row_edges, row_parity), row_weight in row_types[r].items():
                for (column_edges, column_parity), column_weight in column_types[c].items():
                    even = sum(
                        1 << (i * c + j)
                        for i in range(r) for j in range(c)
                        if row_parity[i] == column_parity[j]
                    )
                    edges = [
                        (1 << (i * c + j)) | (1 << (a * c + j))
                        for i, a in row_edges for j in range(c)
                    ] + [
                        (1 << (i * c + j)) | (1 << (i * c + b))
                        for i in range(r) for j, b in column_edges
                    ]
                    weight = 2 * row_weight * column_weight
                    for mask, size in patterns:
                        if (mask & even).bit_count() != size // 2:
                            continue
                        internal = sum(mask & edge == edge for edge in edges)
                        deficit = 4 * size - 2 * internal
                        if deficit <= largest:
                            counts[deficit] += weight
    return counts


def torus_edges(rows, columns):
    return {
        tuple(sorted((r * columns + c, nr * columns + nc)))
        for r in range(rows) for c in range(columns)
        for nr, nc in (((r + 1) % rows, c), (r, (c + 1) % columns))
    }


def boundary(selected, edges):
    return sum((x in selected) != (y in selected) for x, y in edges)


def matching_lower_bound(rows, columns):
    edges = torus_edges(rows, columns)
    nearby = [set() for _ in range(rows * columns)]
    for u, v in edges:
        nearby[u].add(v)
        nearby[v].add(u)
    matches = 0
    for (u, v), (x, y) in combinations(sorted(edges), 2):
        forbidden = nearby[u] | nearby[v]
        if x in forbidden or y in forbidden:
            continue
        require(boundary({u, v, x, y}, edges) == 12, "Invalid matching witness")
        matches += 1
    return 2 * matches


def transfer_counts(rows, columns, marked, cap):
    """Count in the original spin coordinates by exact cyclic column transfer."""
    masks = tuple(range(1 << rows))
    full = len(masks) - 1
    ones = tuple(mask.bit_count() for mask in masks)
    vertical = tuple(
        (mask ^ (((mask << 1) & full) | (mask >> (rows - 1)))).bit_count()
        for mask in masks
    )
    additions = tuple(
        tuple(vertical[nxt] + (prev ^ nxt).bit_count() for nxt in masks)
        for prev in masks
    )
    counts = Counter()
    for first in masks:
        states = {(first, ones[first], vertical[first]): 1}
        for used_columns in range(1, columns):
            next_states = defaultdict(int)
            remaining = rows * (columns - used_columns - 1)
            for (previous, count, cut), multiplicity in states.items():
                for following, addition in enumerate(additions[previous]):
                    new_count = count + ones[following]
                    new_cut = cut + addition
                    if new_count <= marked <= new_count + remaining and new_cut <= cap:
                        next_states[following, new_count, new_cut] += multiplicity
            states = next_states
        for (previous, count, cut), multiplicity in states.items():
            closed_cut = cut + (previous ^ first).bit_count()
            if count == marked and closed_cut <= cap:
                counts[closed_cut] += multiplicity
    return counts


def check_high_end():
    recorded = {}
    for rows, columns in ((6, 6), (6, 8), (8, 8), (8, 10), (10, 10)):
        n = rows * columns
        ceiling = 12 if min(rows, columns) >= 8 else 10
        counts = balanced_defects(rows, columns, ceiling)
        at8, at10 = n * n // 2 - 2 * n, 32 * n
        require(counts[8] == at8 and counts[10] == at10, "Deficit 8 or 10 count mismatch")
        at12_lower = matching_lower_bound(rows, columns)
        require(at12_lower >= 2 * n * (2 * n - 32), "Matching bound mismatch")
        require(at10**2 < at8 * at12_lower, "All-positive inequality failed")
        row = {
            "B8": counts[8],
            "B10": counts[10],
            "B12_matching_lower_bound": at12_lower,
            "positive_violation": True,
        }
        if ceiling == 12:
            require(counts[12] == 10 * n * n - 54 * n, "Exact deficit 12 count mismatch")
            row["B12_exact"] = counts[12]
        recorded[f"{rows}x{columns}"] = row
    raw = transfer_counts(4, 4, 8, 32)
    direct = balanced_defects(4, 4, 6)
    require(raw.total() == 12870, "4x4 transfer total mismatch")
    require(
        all(raw[32 - d] == direct[d] for d in range(0, 7, 2)),
        "4x4 full-transfer versus footprint mismatch"
    )
    return recorded, {str(d): direct[d] for d in range(0, 7, 2)}


def check_strips():
    examples = ((3, 5, 2), (4, 6, 2), (4, 6, 3), (4, 8, 3), (5, 7, 2), (5, 7, 3))
    recorded = {}
    for rows, columns, full_columns in examples:
        mark = rows * full_columns
        counts = transfer_counts(rows, columns, mark, 2 * rows + 6)
        expected = [counts[2 * rows + delta] for delta in (0, 2, 4, 6)]
        require(
            min(counts) == 2 * rows and expected[:2] == [columns, 0] and min(expected[2:]) > 0,
            "Unexpected strip bins"
        )
        recorded[f"{rows}x{columns},k={mark}"] = expected
    misaligned = transfer_counts(4, 6, 9, 10)
    require(min(misaligned) == 10 and misaligned[10] > 0, "Misaligned control failed")
    vertices = {r * 8 + c for r in range(3) for c in range(4)}
    require(
        len(vertices) == 12 and boundary(vertices, torus_edges(6, 8)) == 14,
        "Strict area control failed"
    )
    controls = {"4x6_k9_first_bin": [10, misaligned[10]], "6x8_k12_droplet_boundary": 14}
    return recorded, controls


def compute():
    high, crosscheck = check_high_end()
    stripes, controls = check_strips()
    return {
        "schema": "mathcase-ising-fixed-density-replay-v1",
        "status": "PASS_EXACT_FINITE_CHECKS",
        "half_filling_upper_end": high,
        "4x4_full_transfer_crosscheck": crosscheck,
        "strip_minimum_and_next_three_even_bins": stripes,
        "changed_hypothesis_controls": controls,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, help="Require an exact match to this receipt")
    parser.add_argument("--output", type=Path, help="Write the recomputed receipt to a new file")
    args = parser.parse_args()
    result = json.dumps(compute(), indent=2) + "\n"
    if args.verify and args.verify.read_bytes().replace(b"\r\n", b"\n") != result.encode("utf-8"):
        raise SystemExit("FAIL: receipt differs from the exact recomputation")
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8", newline="\n") as receipt:
                receipt.write(result)
        except OSError as error:
            raise SystemExit(f"FAIL: {error}") from error
        print("PASS_EXACT_FINITE_CHECKS")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()

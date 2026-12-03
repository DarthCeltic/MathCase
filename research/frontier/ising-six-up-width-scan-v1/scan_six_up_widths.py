"""Exact transfer scan for six marked sites on longer small-side tori."""

import argparse
from collections import defaultdict
from itertools import combinations
import json
from math import comb
from pathlib import Path

K = 6


def require(condition, message):
    if not condition:
        raise ValueError(message)


def transfer(rows, columns):
    masks = range(1 << rows)
    pop = [m.bit_count() for m in masks]
    within = [(m & ((m << 1) | (m >> (rows - 1)))).bit_count() for m in masks]
    choices = [[m for m in masks if pop[m] <= remaining] for remaining in range(K + 1)]
    across = [[(m & n).bit_count() for n in masks] for m in masks]
    counts = [0] * (2 * K + 1)
    for first in masks:
        states = {(first, pop[first], within[first]): 1}
        for _ in range(1, columns):
            following = defaultdict(int)
            for (last, used, edges), count in states.items():
                for nxt in choices[K - used]:
                    following[(nxt, used + pop[nxt], edges + within[nxt] + across[last][nxt])] += count
            states = following
        for (last, used, edges), count in states.items():
            if used == K:
                counts[edges + across[last][first]] += count
    require(sum(counts) == comb(rows * columns, K), f"total mismatch {rows}x{columns}")
    return counts


def passes(counts):
    support = [i for i, value in enumerate(counts) if value]
    return all(counts[j] * counts[j] >= counts[j - 1] * counts[j + 1]
               for j in range(support[0] + 1, support[-1]))


def first_negative(counts):
    support = [i for i, value in enumerate(counts) if value]
    for j in range(support[0] + 1, support[-1]):
        margin = counts[j] * counts[j] - counts[j - 1] * counts[j + 1]
        if margin < 0:
            return {"bin": j, "margin": margin}
    return None


def direct(rows, columns):
    n = rows * columns
    edges = set()
    for x in range(rows):
        for y in range(columns):
            a = x * columns + y
            for b in ((x + 1) % rows * columns + y, x * columns + (y + 1) % columns):
                edges.add(tuple(sorted((a, b))))
    counts = [0] * (2 * K + 1)
    for chosen in combinations(range(n), K):
        selected = set(chosen)
        counts[sum(a in selected and b in selected for a, b in edges)] += 1
    require(sum(counts) == comb(n, K), f"direct total mismatch {rows}x{columns}")
    return counts


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    rows_out = {}
    passing = []
    for rows in range(3, 6):
        for columns in range(rows, 129):
            counts = transfer(rows, columns)
            key = f"{rows}x{columns}"
            valid = passes(counts)
            rows_out[key] = {
                "counts": counts,
                "passes_log_concavity": valid,
                "first_negative": first_negative(counts),
            }
            if valid:
                passing.append([rows, columns])

    # Independent direct controls at the observed boundaries and at a distant
    # passing width.  These are intentionally modest combinations.
    direct_controls = {}
    for rows, columns in ((3, 3), (3, 4), (3, 8), (4, 4), (4, 5), (4, 9), (4, 10), (5, 5), (5, 6)):
        direct_counts = direct(rows, columns)
        key = f"{rows}x{columns}"
        require(direct_counts == rows_out[key]["counts"], f"direct disagreement {key}")
        direct_controls[key] = True

    result = {
        "status": "PASS_SIX_UP_WIDTH_SCAN",
        "site_count": K,
        "widths": "3<=r<=5 and r<=c<=128",
        "row_count": len(rows_out),
        "rows": rows_out,
        "passing": passing,
        "direct_controls": direct_controls,
        "scope": "exact transfer scan with nine independent direct controls; finite screen only",
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({
        "status": result["status"],
        "rows": result["row_count"],
        "direct_controls": len(direct_controls),
        "passing_count": len(passing),
        "passing_first_last": {str(r): [c for rr, c in passing if rr == r][0:1] + [c for rr, c in passing if rr == r][-1:] for r in range(3, 6)},
    }))


if __name__ == "__main__":
    main()

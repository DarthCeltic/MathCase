"""Independent column-DP replay for the six first/preceding width rows."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path


def edge_cost(h: int, left: int, right: int) -> int:
    out = 0
    for r in range(h):
        x = (left >> r) & 1
        out += x != ((left >> ((r + 1) % h)) & 1)
        out += x != ((right >> r) & 1)
        out += x != ((right >> ((r + 1) % h)) & 1)
    return out


def count(h: int, c: int) -> tuple[list[int], dict[str, int]]:
    masks = range(1 << h)
    sizes = [m.bit_count() for m in masks]
    costs = [[edge_cost(h, a, b) for b in masks] for a in masks]
    wanted = h * c // 2
    answer = Counter()
    missing = Counter()
    # Fix the first column and close the cycle explicitly. No complement
    # shortcut or project checker is used here.
    for first in masks:
        states = {(first, sizes[first], 0, first == 0, first == (1 << h) - 1): 1}
        for _ in range(1, c):
            nxt = defaultdict(int)
            for (last, marks, cut, have_zero, have_full), multiplicity in states.items():
                for b in masks:
                    nm = marks + sizes[b]
                    if nm > wanted:
                        continue
                    nc = cut + costs[last][b]
                    if nc <= 4 * h + 8:
                        nxt[(b, nm, nc, have_zero or b == 0, have_full or b == (1 << h) - 1)] += multiplicity
            states = nxt
        for (last, marks, cut, have_zero, have_full), multiplicity in states.items():
            if marks != wanted:
                continue
            closed = cut + costs[last][first]
            answer[closed] += multiplicity
            if closed in (4 * h + 4, 4 * h + 6, 4 * h + 8) and not (have_zero and have_full):
                missing[(closed, have_zero, have_full)] += multiplicity
    return [answer[4 * h + d] for d in (4, 6, 8)], {"%d/%s/%s" % key: value for key, value in sorted(missing.items())}


def main() -> None:
    cases = [(3, 4), (3, 6), (4, 6), (4, 8), (5, 6), (5, 8)]
    rows = []
    for h, c in cases:
        counts, missing = count(h, c)
        rows.append({"height": h, "width": c, "counts": counts, "target_missing_uniform": missing})
    expected = [
        [108, 264, 264],
        [144, 72, 738],
        [384, 672, 3064],
        [512, 896, 4384],
        [870, 3300, 21180],
        [1120, 3520, 19040],
    ]
    if [row["counts"] for row in rows] != expected:
        raise SystemExit(json.dumps({"status": "FAIL_COUNTS", "rows": rows}, indent=2))
    for row in rows:
        if (row["height"], row["width"]) in {(3, 6), (4, 8), (5, 8)} and row["target_missing_uniform"]:
            raise SystemExit(json.dumps({"status": "FAIL_FIRST_WIDTH_PREMISE", "rows": rows}, indent=2))
    print(json.dumps({"status": "PASS_REDTEAM_INDEPENDENT_COLUMN_DP", "rows": rows}, indent=2))


if __name__ == "__main__":
    main()

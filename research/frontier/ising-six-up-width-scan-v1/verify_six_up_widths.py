"""Independent verifier for the finite six-up width scan."""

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


def transfer_again(rows, columns):
    masks = list(range(1 << rows))
    pop = {mask: mask.bit_count() for mask in masks}
    within = {mask: (mask & ((mask << 1) | (mask >> (rows - 1)))).bit_count() for mask in masks}
    across = {(left, right): (left & right).bit_count() for left in masks for right in masks}
    states_by_first = []
    for first in masks:
        states = {(first, pop[first], within[first]): 1}
        for _column in range(1, columns):
            next_states = defaultdict(int)
            for (last, used, edge_count), number in states.items():
                for nxt in masks:
                    new_used = used + pop[nxt]
                    if new_used <= K:
                        key = (nxt, new_used, edge_count + within[nxt] + across[last, nxt])
                        next_states[key] += number
            states = next_states
        states_by_first.append(states)
    counts = [0] * (2 * K + 1)
    for first, states in zip(masks, states_by_first):
        for (last, used, edge_count), number in states.items():
            if used == K:
                counts[edge_count + across[last, first]] += number
    require(sum(counts) == comb(rows * columns, K), f"transfer total mismatch {rows}x{columns}")
    return counts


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


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--input", type=Path, required=True)
    args = cli.parse_args()
    result = json.loads(args.input.read_text(encoding="utf-8"))
    require(result.get("status") == "PASS_SIX_UP_WIDTH_SCAN", "wrong producer status")
    rows = result["rows"]
    require(len(rows) == 375, "wrong row count")
    passing = []
    for r in range(3, 6):
        for c in range(r, 129):
            key = f"{r}x{c}"
            counts = rows[key]["counts"]
            require(counts == transfer_again(r, c), f"transfer mismatch {key}")
            require(rows[key]["passes_log_concavity"] == passes(counts), f"pass flag mismatch {key}")
            require(rows[key]["first_negative"] == first_negative(counts), f"margin mismatch {key}")
            if rows[key]["passes_log_concavity"]:
                passing.append([r, c])
    require(passing == result["passing"], "passing list mismatch")

    direct_keys = ["3x3", "3x4", "3x8", "4x4", "4x5", "4x9", "4x10", "5x5", "5x6"]
    for key in direct_keys:
        r, c = map(int, key.split("x"))
        require(rows[key]["counts"] == direct(r, c), f"direct mismatch {key}")
    require(sorted(result["direct_controls"]) == sorted(direct_keys), "direct-control list mismatch")
    print({
        "status": "PASS_INDEPENDENT_SIX_UP_WIDTH_READBACK",
        "transfer_rows": len(rows),
        "direct_controls": len(direct_keys),
        "all_margins_and_controls": True,
    })


if __name__ == "__main__":
    main()

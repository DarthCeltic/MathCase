#!/usr/bin/env python3
"""Small independent checks of the first-cycle histogram identity.

For equal-order, equal-degree simple graphs with girth at least k, this
recomputes the fixed-k induced-edge histograms and checks

    P_G(z)-P_H(z) = (c_k(G)-c_k(H)) (z-1)^k.

The cases deliberately include degree two, degree three, and a disconnected
regular graph.  This is an adversarial control for the private proof audit,
not a classification theorem.
"""

from __future__ import annotations

import argparse
import itertools
import json
from collections import Counter
from math import comb
from pathlib import Path


def graph(n: int, edges: list[tuple[int, int]]) -> tuple[int, tuple[tuple[int, ...], ...]]:
    adj = [set() for _ in range(n)]
    for u, v in edges:
        if u == v or not (0 <= u < n and 0 <= v < n):
            raise ValueError("invalid edge")
        if v in adj[u]:
            raise ValueError("duplicate edge")
        adj[u].add(v)
        adj[v].add(u)
    return n, tuple(tuple(sorted(row)) for row in adj)


def cycle_graph(n: int):
    return graph(n, [(i, (i + 1) % n) for i in range(n)])


def union(*graphs):
    edges: list[tuple[int, int]] = []
    offset = 0
    for n, adj in graphs:
        edges.extend((offset + u, offset + v) for u in range(n) for v in adj[u] if u < v)
        offset += n
    return graph(offset, edges)


def k33():
    return graph(6, [(u, v) for u in range(3) for v in range(3, 6)])


def triangular_prism():
    return graph(6, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (0, 3), (1, 4), (2, 5)])


def cube():
    return graph(8, [(u, v) for u in range(8) for v in range(u + 1, 8) if (u ^ v).bit_count() == 1])


def mobius_ladder_8():
    return graph(8, [(i, (i + 1) % 8) for i in range(8)] + [(i, i + 4) for i in range(4)])


def complete_4():
    return graph(4, list(itertools.combinations(range(4), 2)))


def complement(g):
    n, adj = g
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if v not in adj[u]]
    return graph(n, edges)


def degree(g) -> int:
    return len(g[1][0])


def simple_cycles(g, length: int) -> set[tuple[tuple[int, int], ...]]:
    n, adj = g
    found: set[tuple[tuple[int, int], ...]] = set()
    for start in range(n):
        def extend(path: list[int]) -> None:
            if len(path) == length:
                if start in adj[path[-1]]:
                    edges = tuple(sorted(tuple(sorted((path[i], path[(i + 1) % length]))) for i in range(length)))
                    found.add(edges)
                return
            for nxt in adj[path[-1]]:
                if nxt != start and nxt not in path:
                    extend(path + [nxt])
        extend([start])
    return found


def histogram(g, k: int) -> Counter:
    n, adj = g
    result: Counter = Counter()
    for subset in itertools.combinations(range(n), k):
        selected = set(subset)
        edges = sum(v in selected for u in subset for v in adj[u]) // 2
        result[edges] += 1
    return result


def check_case(name: str, g, h, k: int, tamper: bool = False) -> dict:
    n_g, adj_g = g
    n_h, adj_h = h
    if n_g != n_h or degree(g) != degree(h):
        raise AssertionError(f"{name}: order/degree mismatch")
    if any(simple_cycles(g, j) or simple_cycles(h, j) for j in range(3, k)):
        raise AssertionError(f"{name}: girth bound failed")
    hist_g = histogram(g, k)
    hist_h = histogram(h, k)
    if tamper and name == "d3-k4":
        hist_h[0] += 1
    cycles_g = len(simple_cycles(g, k))
    cycles_h = len(simple_cycles(h, k))
    delta = cycles_g - cycles_h
    observed = [hist_g.get(j, 0) - hist_h.get(j, 0) for j in range(k + 1)]
    expected = [delta * comb(k, j) * ((-1) ** (k - j)) for j in range(k + 1)]
    if observed != expected:
        raise AssertionError(f"{name}: identity mismatch observed={observed} expected={expected}")
    return {
        "name": name,
        "n": n_g,
        "degree": degree(g),
        "k": k,
        "cycles_g": cycles_g,
        "cycles_h": cycles_h,
        "delta_cycles": delta,
        "histogram_difference": observed,
        "identity": "PASS",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tamper", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    cases = [
        ("d2-k3", cycle_graph(6), union(cycle_graph(3), cycle_graph(3)), 3),
        ("d2-k4", cycle_graph(8), union(cycle_graph(4), cycle_graph(4)), 4),
        ("d3-k3", k33(), triangular_prism(), 3),
        ("d3-k4", cube(), mobius_ladder_8(), 4),
        ("d3-disconnected-k3", union(complete_4(), complete_4()), cube(), 3),
        ("d4-k3", complement(cycle_graph(7)), complement(union(cycle_graph(3), cycle_graph(4))), 3),
    ]
    rows = [check_case(*case, tamper=args.tamper) for case in cases]
    payload = {
        "status": "PASS_FIRST_CYCLE_GENERAL_CHECK",
        "scope": "six small simple regular graph pairs; degree 2/3/4, k=3/4, one disconnected pair",
        "cases": rows,
    }
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

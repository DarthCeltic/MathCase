#!/usr/bin/env python3
"""Small exact audit of the four-vertex formulas in triangle-free d-regular graphs.

The audit is intentionally independent of the cubic archive checker.  It
enumerates every four-set in C4, C6, a 3-regular prism, K_{4,4}, and a cyclic
bipartite 4-regular graph, then compares A2/A3/A4 with the closed forms.
It also checks the deterministic 1268-vertex d=4, q=60 construction using
common-neighbor counts rather than enumerating its four-subsets.
"""

from __future__ import annotations

import itertools
import json
import argparse
from collections import deque
from fractions import Fraction
from math import comb, ceil


def add_edge(edges, a, b):
    if a == b:
        raise ValueError("loop")
    edges.add(tuple(sorted((a, b))))


def cycle(n):
    e = set()
    for i in range(n):
        add_edge(e, i, (i + 1) % n)
    return n, e


def prism(m):
    e = set()
    for off in (0, m):
        for i in range(m):
            add_edge(e, off + i, off + ((i + 1) % m))
    for i in range(m):
        add_edge(e, i, m + i)
    return 2 * m, e


def k44():
    e = set()
    for i in range(4):
        for j in range(4):
            add_edge(e, i, 4 + j)
    return 8, e


def cyclic_bipartite(m=6, shifts=(0, 1, 2, 3)):
    e = set()
    for i in range(m):
        for s in shifts:
            add_edge(e, i, m + ((i + s) % m))
    return 2 * m, e


def q_from_common(n, edges):
    adj = [set() for _ in range(n)]
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    q_twice = 0
    triangles = 0
    for a, b in edges:
        triangles += len(adj[a] & adj[b])
    for a in range(n):
        for b in range(a + 1, n):
            q_twice += comb(len(adj[a] & adj[b]), 2)
    return triangles // 3, q_twice // 2


def four_hist(n, edges):
    e = set(edges)
    hist = [0] * 5
    for S in itertools.combinations(range(n), 4):
        ss = set(S)
        k = sum(a in ss and b in ss for a, b in e)
        hist[k] += 1
    return hist


def formula(d, n, q):
    s = Fraction(d * (d - 1) * (4 * d - 5), 6)
    alpha = Fraction(d * (5 * d - 4), 8)
    beta = Fraction(2 * d * (d - 1), 1) + Fraction(d, 4) + 3 * s
    a3 = s * n - 4 * q
    a2 = alpha * n * n - beta * n + 6 * q
    return s, alpha, beta, a2, a3, q


def check_graph(name, d, n, edges):
    deg = [0] * n
    for a, b in edges:
        deg[a] += 1
        deg[b] += 1
    if set(deg) != {d}:
        raise AssertionError((name, "degree", sorted(set(deg))))
    tri, q = q_from_common(n, edges)
    if tri:
        raise AssertionError((name, "triangles", tri))
    hist = four_hist(n, edges)
    s, alpha, beta, a2, a3, a4 = formula(d, n, q)
    expected = [None, None, int(a2), int(a3), q]
    if hist[2:] != expected[2:]:
        raise AssertionError((name, hist, expected))
    return {"name": name, "d": d, "n": n, "q": q, "histogram": hist,
            "s": str(s), "alpha": str(alpha), "beta": str(beta),
            "formula_A2": str(a2), "formula_A3": str(a3)}


def degree4_q60(expected_q=60):
    n = 1268
    e = set()
    # 8x8 square torus.
    for r in range(8):
        for c in range(8):
            v = 8 * r + c
            add_edge(e, v, 8 * r + ((c + 1) % 8))
            add_edge(e, v, 8 * ((r + 1) % 8) + c)
    # Bipartite 4-regular side with distinct ordered shift differences.
    for i in range(602):
        u = 64 + i
        for r in (0, 1, 4, 10):
            add_edge(e, u, 666 + ((i + r) % 602))
    for a, b in ((0, 1), (36, 37), (64, 666), (365, 967)):
        e.remove(tuple(sorted((a, b))))
    for a, b in ((0, 666), (1, 64), (36, 967), (37, 365)):
        add_edge(e, a, b)
    deg = [0] * n
    for a, b in e:
        deg[a] += 1
        deg[b] += 1
    if set(deg) != {4}:
        raise AssertionError(("q60", "degree", sorted(set(deg))))
    tri, q = q_from_common(n, e)
    if tri or q != expected_q:
        raise AssertionError(("q60", tri, q, expected_q))
    # Connectivity is checked without materializing the huge four-set row.
    adj = [[] for _ in range(n)]
    for a, b in e:
        adj[a].append(b)
        adj[b].append(a)
    seen = {0}
    todo = deque([0])
    while todo:
        v = todo.popleft()
        for w in adj[v]:
            if w not in seen:
                seen.add(w)
                todo.append(w)
    if len(seen) != n:
        raise AssertionError(("q60", "connected", len(seen)))
    _, _, _, a2, a3, a4 = formula(4, n, q)
    total = comb(n, 4)
    a1 = (sum(j * hist for j, hist in enumerate([])) if False else None)
    # Recover A1 and A0 from B1 and the already-known higher bins.
    m = 4 * n // 2
    b1 = m * comb(n - 2, 2)
    a1 = b1 - 2 * a2 - 3 * a3 - 4 * a4
    a0 = total - a1 - a2 - a3 - a4
    D = a2 * a4 - a3 * a3
    return {"n": n, "d": 4, "q": q, "triangles": tri,
            "edges": len(e), "A": [int(a0), int(a1), int(a2), int(a3), int(a4)],
            "D_A2A4_minus_A3sq": int(D), "connected": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tamper", action="store_true",
                        help="replace the expected q=60 witness count and fail")
    args = parser.parse_args()
    rows = [
        check_graph("C4", 2, *cycle(4)),
        check_graph("C6", 2, *cycle(6)),
        check_graph("prism12", 3, *prism(6)),
        check_graph("K4,4", 4, *k44()),
        check_graph("cyclic-bipartite-12", 4, *cyclic_bipartite()),
    ]
    thresholds = []
    for d in range(2, 9):
        s = Fraction(d * (d - 1) * (4 * d - 5), 6)
        alpha = Fraction(d * (5 * d - 4), 8)
        beta = Fraction(2 * d * (d - 1), 1) + Fraction(d, 4) + 3 * s
        q0 = ceil(s * s / alpha)
        bound_gap = (8 * s - beta) - Fraction(5, 4) * d * (d - 1) ** 2
        thresholds.append({"d": d, "s": str(s), "alpha": str(alpha),
                           "beta": str(beta), "q_cutoff": q0,
                           "bound_bracket_gap": str(bound_gap)})
    return {"status": "PASS_GENERAL_DEGREE_FORMULAS", "rows": rows,
            "thresholds": thresholds,
            "q60": degree4_q60(61 if args.tamper else 60),
            "scope": "finite exact audit plus the four-vertex formulas; no all-slice theorem"}


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True))



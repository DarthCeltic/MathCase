#!/usr/bin/env python3
"""Exact low-cut replay for the 24-subset row of the 64-vertex witness.

The witness is two 2m-vertex generalized-prism halves.  One outer-cycle edge
is removed from each half and the two pairs of exposed endpoints are spliced.
For the published witness m=12,20 and inner steps 1,3.  A transfer over the
two rows of each half keeps cardinality, cut count, the two splice endpoint
bits, and the short inner-cycle memory.  Only cuts through six are retained;
cuts never decrease, so this is exact for the requested low bins.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
from collections import defaultdict
from pathlib import Path


def half_edges(m: int, step: int):
    """Return local edges for the outer path, inner cycle, and spokes."""
    edges = set()
    def add(a: int, b: int):
        if a == b:
            raise ValueError("loop")
        edges.add(tuple(sorted((a, b))))

    # Vertices are in the rotated path order 1,2,...,m-1,0.  The removed
    # outer edge is therefore the missing wrap; the surviving path has all
    # edges (i-1,i), 1<=i<m.
    for i in range(1, m):
        add(i - 1, i)
    # Inner cycle in the same rotated order.  Add each undirected edge once.
    for i in range(m):
        add(m + i, m + ((i + step) % m))
    for i in range(m):
        add(i, m + i)
    return tuple(sorted(edges))


def _half_dp(m: int, step: int, cap: int = 8):
    """Return (chosen-cardinality, internal-cut, first-top, last-top) counts."""
    if not (1 <= step < m and math.gcd(m, step) == 1):
        raise ValueError("step must define a simple cycle")
    # State: (cardinality, cut, first_top, last_top, history, first_bottom).
    states = {(0, 0, -1, -1, (), ()): 1}
    for i in range(m):
        nxt = defaultdict(int)
        for (card, cut, first_top, last_top, hist, first_bottom), ways in states.items():
            for top in (0, 1):
                for bottom in (0, 1):
                    ncard = card + top + bottom
                    if ncard > 2 * m:
                        continue
                    ncut = cut
                    if i:
                        ncut += top != last_top
                        # The edge to i-step is already known once i>=step.
                        if i >= step:
                            ncut += bottom != hist[-step]
                    ncut += top != bottom
                    if ncut > cap:
                        continue
                    nft = top if i == 0 else first_top
                    nfb = (bottom,) if i == 0 else first_bottom
                    if i and i < step:
                        nfb = first_bottom + (bottom,)
                    nhist = (hist + (bottom,))[-step:]
                    nxt[(ncard, ncut, nft, top, nhist, nfb)] += ways
        states = nxt

    out = defaultdict(int)
    for (card, cut, first_top, last_top, hist, first_bottom), ways in states.items():
        # Close the step-offset inner cycle across the m/0 seam.
        wrap = sum(first_bottom[j] != hist[j] for j in range(step))
        total_cut = cut + wrap
        if total_cut <= cap:
            out[(card, total_cut, first_top, last_top)] += ways
    return out


def combined_dp(m_left: int, step_left: int, m_right: int, step_right: int,
                target_card: int, cap: int = 8):
    left = _half_dp(m_left, step_left, cap)
    right = _half_dp(m_right, step_right, cap)
    hist = defaultdict(int)
    for (kl, cl, lf, ll), lw in left.items():
        kr = target_card - kl
        for cr in range(cap - cl + 1):
            for rf in (0, 1):
                for rl in (0, 1):
                    rw = right.get((kr, cr, rf, rl), 0)
                    if not rw:
                        continue
                    splice = (lf != rf) + (ll != rl)
                    total = cl + cr + splice
                    if total <= cap:
                        hist[total] += lw * rw
    return dict(sorted(hist.items()))


def combined_low_histogram(cap: int = 8):
    return combined_dp(12, 1, 20, 3, 24, cap)


def direct_histogram(m: int, step_left: int, step_right: int):
    """Small direct control for two m-by-2 halves (n=4m)."""
    n = 4 * m
    edges = []
    for off, step in ((0, step_left), (2 * m, step_right)):
        for a, b in half_edges(m, step):
            edges.append((off + a, off + b))
    # Exposed endpoints in path order: first=1, last=0 in original labels.
    edges.extend(((0, 2 * m + 0), (m - 1, 3 * m - 1)))
    hist = defaultdict(int)
    for chosen in itertools.combinations(range(n), n // 2):
        s = set(chosen)
        cut = sum((a in s) != (b in s) for a, b in edges)
        hist[cut] += 1
    return dict(sorted(hist.items()))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tamper", action="store_true", help="expect a wrong cut-6 count and fail")
    args = ap.parse_args()

    low = combined_low_histogram()
    expected = {2: 1, 4: 2, 6: 130}
    observed = {k: low.get(k, 0) for k in expected}
    expected_check = dict(expected)
    if args.tamper:
        expected_check[6] += 1
    if observed != expected_check:
        print(json.dumps({"status": "FAIL", "observed": observed,
                          "expected": expected_check}, sort_keys=True))
        return 1

    # The direct control is intentionally tiny but exercises both the transfer
    # convention and the splice endpoint pairing.
    control = direct_histogram(4, 1, 3)
    control_transfer = combined_dp(4, 1, 4, 3, 8, cap=8)
    if {k: control.get(k, 0) for k in range(0, 9)} != {
        k: control_transfer.get(k, 0) for k in range(0, 9)
    }:
        print(json.dumps({"status": "FAIL", "control": control,
                          "transfer": control_transfer}, sort_keys=True))
        return 1
    result = {
        "status": "PASS_K24_EXACT_LOW_CUT",
        "construction": {
            "left_half": {"m": 12, "inner_step": 1},
            "right_half": {"m": 20, "inner_step": 3},
            "removed_outer_edges": [[0, 1], [24, 25]],
            "splice_edges": [[0, 24], [1, 25]],
            "vertices": 64,
            "marked_vertices": 24,
        },
        "low_histogram": {str(k): low.get(k, 0) for k in range(0, 9, 2)},
        "target_counts": {"cut_2": 1, "cut_4": 2, "cut_6": 130},
        "total_marked_subsets": math.comb(64, 24),
        "small_direct_control": {
            "m": 4,
            "histogram": {str(k): v for k, v in control.items()},
            "transfer_low_histogram": {str(k): control_transfer.get(k, 0)
                                        for k in range(0, 9)},
            "total": sum(control.values()),
        },
        "method": "half-transfer with cardinality and two splice endpoint bits; inner-cycle wrap retained",
        "scope": "exact cuts 0..8 for the 24-subset row; no all-slice claim",
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())



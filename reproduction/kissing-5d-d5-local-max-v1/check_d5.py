#!/usr/bin/env python3
"""Exact D5 kissing configuration and local maximality certificate.

The 40 vectors are the roots (±e_i ± e_j)/sqrt(2), represented by their
integer numerators.  All checks below use integer arithmetic; the proof that
no extra unit vector can be added is the sorted-coordinate inequality recorded
in result.json and README.md.
"""

from __future__ import annotations

import hashlib
import json
import argparse
from itertools import combinations, product
from pathlib import Path


HERE = Path(__file__).resolve().parent


def source_digest() -> str:
    """Hash canonical LF source bytes so Windows checkout EOLs do not drift."""
    return hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def roots():
    out = []
    for i, j in combinations(range(5), 2):
        for si, sj in product((-1, 1), repeat=2):
            v = [0] * 5
            v[i] = si
            v[j] = sj
            out.append(v)
    return out


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="write a new receipt to this path; existing files are never overwritten",
    )
    args = parser.parse_args()
    rs = roots()
    if len(rs) != 40 or len({tuple(v) for v in rs}) != 40:
        raise RuntimeError("D5 root enumeration is not 40 distinct roots")
    norms = [dot(v, v) for v in rs]
    pairs = [dot(rs[i], rs[j]) for i in range(len(rs)) for j in range(i + 1, len(rs))]
    if any(n != 2 for n in norms):
        raise RuntimeError("root norm failure")
    # Normalized inner product is integer_dot / 2, so <= 1/2 means dot <= 1.
    if max(pairs) > 1:
        raise RuntimeError("pairwise kissing condition failure")

    # Exact local-maximality certificate.  If x is an extra unit vector then,
    # because both r and -r occur, the two sign choices force
    # |x_i|+|x_j| <= 1/sqrt(2) for every i != j.  Sort absolute coordinates
    # a >= b >= c >= d >= e >= 0.  Since c,d,e <= b,
    #   S <= a^2 + 4 b^2,
    # and the following exact identity gives 5(a+b)^2 - 4S >= 0:
    #   5(a+b)^2 - 4(a^2+4b^2) = (a-b)(a+11b).
    certificate = {
        "unit_norm_S": "a^2+b^2+c^2+d^2+e^2=1",
        "sorted": "a>=b>=c>=d>=e>=0",
        "sum_bound": "S<=a^2+4*b^2",
        "identity": "5*(a+b)^2-4*(a^2+4*b^2)=(a-b)*(a+11*b)",
        "forced_by_D5": "(a+b)^2<=1/2",
        "derived": "(a+b)^2>=4/5",
        "strict_rational_contradiction": "4/5>1/2",
    }
    result = {
        "schema": "mathcase-kissing-5d-d5-local-max-v1",
        "status": "D5_40_VERIFIED_LOCAL_MAXIMUM",
        "dimension": 5,
        "normalized_vectors": 40,
        "integer_numerators": rs,
        "numerator_norm_squared": {"value": 2, "count": len(norms)},
        "unordered_pair_checks": len(pairs),
        "max_integer_dot": max(pairs),
        "normalized_pair_bound": "dot/2<=1/2",
        "local_extension": "NO_EXTRA_UNIT_VECTOR_CAN_BE_ADDED_TO_THIS_D5_CONFIGURATION",
        "certificate": certificate,
        "claim_boundary": "This is a local maximality proof for the D5 40-point configuration, not a global proof that tau(5)=40 or an upper bound of 42.",
        "source_sha256": source_digest(),
    }
    if args.output is not None:
        try:
            with args.output.open("xb") as handle:
                handle.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        except FileExistsError:
            print(f"REPLAY_FAILED: output exists: {args.output}")
            return 2
        except OSError as error:
            print(f"REPLAY_FAILED: cannot write output: {error}")
            return 2
    print("PASS_D5_40_LOCAL_MAX", len(rs), len(pairs), max(pairs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

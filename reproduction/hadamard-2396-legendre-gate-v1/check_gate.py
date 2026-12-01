#!/usr/bin/env python3
"""Exact arithmetic gate for the length-1197 Legendre-pair route to H_2396."""

from __future__ import annotations

import hashlib
import json
import argparse
from math import isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent


def source_digest() -> str:
    """Hash canonical LF source bytes so Windows checkout EOLs do not drift."""
    return hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    p = 2
    while p * p <= n:
        if n % p == 0:
            return n == p
        p += 1
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="write a new receipt to this path; existing files are never overwritten",
    )
    args = parser.parse_args()
    p = 599
    if not is_prime(p):
        raise RuntimeError("599 is not prime")
    if p % 4 != 3:
        raise RuntimeError("599 is not 3 mod 4")
    # Exact finite check of the Gaussian norm equation used in the source's
    # even-multiplier obstruction: x^2+y^2=599 has no integer solution.
    sols = []
    r = isqrt(p)
    for x in range(-r - 1, r + 2):
        y2 = p - x * x
        if y2 >= 0:
            y = isqrt(y2)
            for yy in {y, -y}:
                if yy * yy == y2:
                    sols.append((x, yy))
    if sols:
        raise RuntimeError(f"unexpected sum-of-two-squares solutions: {sols}")
    result = {
        "schema": "mathcase-hadamard-2396-legendre-gate-v1",
        "status": "LEGENDRE_1197_EVEN_MULTIPLIER_ARITHMETIC_GATE_PASS",
        "order": 2396,
        "factorization": "2396=4*599; 1197=9*7*19",
        "prime": p,
        "prime_mod_4": p % 4,
        "tested_equation": "x^2+y^2=599",
        "integer_solutions": sols,
        "tested_x_range": [-r - 1, r + 1],
        "scope": "Arithmetic premise only; the source theorem's cyclotomic norm argument is not re-proved by this script, and unrestricted H_2396 existence remains open.",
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
    print("PASS_2396_LEGENDRE_ARITHMETIC_GATE", p, "mod4", p % 4, "solutions", len(sols))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

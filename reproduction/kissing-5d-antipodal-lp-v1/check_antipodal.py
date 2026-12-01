#!/usr/bin/env python3
"""Exact rational replay of the published 5D antipodal LP certificate.

This is a certificate replay, not a replacement for the published
distance-invariance theorem used in the equality case.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path


def phi2(t: Fraction) -> Fraction:
    return (5 * t * t - 1) / 4


def phi4(t: Fraction) -> Fraction:
    return (21 * t**4 - 14 * t * t + 1) / 8


def canonical_bytes(obj: dict) -> bytes:
    """Canonical bytes used for the digest (receipt field excluded)."""
    body = dict(obj)
    body.pop("receipt_sha256", None)
    return (json.dumps(body, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def receipt_bytes(obj: dict) -> bytes:
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def build() -> dict:
    f2 = Fraction(28, 3)
    f4 = Fraction(32, 3)

    # Exact expansion: 1 + (28/3) Phi_2 + (32/3) Phi_4
    # = 28 t^2 (t^2 - 1/4).
    samples = [Fraction(0), Fraction(1, 8), Fraction(1, 4), Fraction(1, 2)]
    for t in samples:
        lhs = 1 + f2 * phi2(t) + f4 * phi4(t)
        rhs = 28 * t * t * (t * t - Fraction(1, 4))
        if lhs != rhs:
            raise AssertionError((t, lhs, rhs))

    # The factorization proves nonpositivity on the whole interval [0,1/2].
    factor_at = {str(t): str(28 * t * t * (t * t - Fraction(1, 4))) for t in samples}
    if any(Fraction(v) > 0 for v in factor_at.values()):
        raise AssertionError("factor is positive on the checked interval")

    lp_sum = f2 + f4
    antipodal_bound = 2 + 2 * lp_sum
    if antipodal_bound != 42:
        raise AssertionError(antipodal_bound)

    # Equality at M=42: the positive coefficients in the LP certificate
    # force the degree-2 and degree-4 Gegenbauer kernel sums to vanish.
    # The degree-2 PSD kernel then gives, for every point,
    # sum_j Phi2(<x_i,x_j>)=0 and hence sum_j <x_i,x_j>^2=42/5.
    second_moment = Fraction(42, 5)
    half_abs_neighbor_count = 4 * (second_moment - 2)
    if half_abs_neighbor_count != Fraction(128, 5):
        raise AssertionError(half_abs_neighbor_count)

    # As a secondary arithmetic cross-check, the two even moment equations for
    # the per-point counts b=alpha(0) and a=alpha(1/2) are
    #   b Phi_2(0) + 2 a Phi_2(1/2) = -2,
    #   b Phi_4(0) + 2 a Phi_4(1/2) = -2.
    # Solve them exactly by elimination.
    p20, p2h = phi2(Fraction(0)), phi2(Fraction(1, 2))
    p40, p4h = phi4(Fraction(0)), phi4(Fraction(1, 2))
    det = p20 * (2 * p4h) - (2 * p2h) * p40
    b = ((-2) * (2 * p4h) - (2 * p2h) * (-2)) / det
    a = (p20 * (-2) - (-2) * p40) / det
    if (b, a) != (Fraction(72, 5), Fraction(64, 5)):
        raise AssertionError((b, a))
    if 1 + 1 + b + 2 * a != 42:
        raise AssertionError("distance counts do not sum to 42")

    return {
        "schema": "mathcase-5d-antipodal-lp-replay-v1",
        "dimension": 5,
        "inner_product_interval": ["-1", "1/2"],
        "positive_interval": ["0", "1/2"],
        "gegenbauer": {
            "Phi2": "(5*t^2-1)/4",
            "Phi4": "(21*t^4-14*t^2+1)/8",
        },
        "certificate": {
            "f2": str(f2),
            "f4": str(f4),
            "factorization": "28*t^2*(t^2-1/4)",
            "lp_sum": str(lp_sum),
            "antipodal_bound_before_integrality": str(antipodal_bound),
        },
        "equality_42_moment_solution": {
            "standard_psd_kernel_used": "Gegenbauer degree-2 and degree-4 kernels",
            "second_moment_from_Phi2": str(second_moment),
            "half_abs_neighbor_count": str(half_abs_neighbor_count),
            "half_abs_neighbor_integrality_obstruction": True,
            "alpha_0": str(b),
            "alpha_half": str(a),
            "self_and_antipode": "1+1",
            "count_sum": "42",
            "integrality_obstruction": True,
        },
        "claim_boundary": (
            "Exact replay of the Boyvalenkov/Anstreicher antipodal LP certificate. "
            "At equality, the standard Gegenbauer PSD-kernel fact makes the degree-2 "
            "moment sum vanish, forcing 128/5 half-inner-product neighbors; this is the "
            "exact integrality contradiction recorded here. "
            "It is not a global tau_5 proof and does not produce a 41-vector code."
        ),
        "sources": [
            "https://doi.org/10.1007/BF01389356",
            "https://doi.org/10.1007/s00454-001-0080-5",
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--output",
        type=Path,
        default=None,
        help="write a new receipt to this path; existing files are never overwritten",
    )
    args = ap.parse_args()
    receipt = build()
    receipt["receipt_sha256"] = hashlib.sha256(canonical_bytes(receipt)).hexdigest()
    if args.output is not None:
        try:
            with args.output.open("xb") as handle:
                handle.write(receipt_bytes(receipt))
        except FileExistsError:
            print(f"REPLAY_FAILED: output exists: {args.output}")
            return 2
        except OSError as error:
            print(f"REPLAY_FAILED: cannot write output: {error}")
            return 2
    print("PASS_ANTIPODAL_LP_REPLAY")
    print(json.dumps(receipt, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Enumerate compressed uniform runs and derive the low-cut polynomials."""

from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import sys


CAPS = {3: 20, 4: 32}
UNIFORMS_REQUIRED_FROM = {3: 6, 4: 12}
DEGREE_BOUND = {3: 2, 4: 3}


def transition_weights(rows: int) -> tuple[tuple[int, ...], ...]:
    full = (1 << rows) - 1
    masks = range(full + 1)
    rotated = tuple((mask >> 1) | ((mask & 1) << (rows - 1)) for mask in masks)
    return tuple(
        tuple(
            (a ^ rotated[a]).bit_count() + (a ^ b).bit_count() + (a ^ rotated[b]).bit_count()
            for b in masks
        )
        for a in masks
    )


def gap_profile(weights, start: int, stop: int, cap: int) -> Counter:
    """Count gaps by cost, length and marked vertices."""
    full = len(weights) - 1
    gaps = Counter()
    layer = Counter({(start, 0, 0): 1})
    mixed = range(1, full)
    for length in range(1 + (cap - 2) // 4):
        next_layer = Counter()
        for (last, cost, marks), copies in layer.items():
            close = cost + weights[last][stop]
            if close <= cap and (length or start != stop):
                gaps[close, length, marks] += copies
            for mask in mixed:
                step = cost + weights[last][mask]
                if step <= cap:
                    next_layer[mask, step, marks + mask.bit_count()] += copies
        layer = next_layer
    return gaps


def by_gaps(rows: int, weights, cap: int) -> Counter:
    full = len(weights) - 1
    profiles = {
        (a, b): gap_profile(weights, a, b, cap)
        for a in (0, full) for b in (0, full)
    }
    if min(cost for profile in profiles.values() for cost, _, _ in profile) < 6:
        raise ValueError("uniform gap below six")
    rooted = Counter()
    for count in range(2, 1 + cap // 6):
        for tail in product((0, full), repeat=count - 1):
            if full not in tail:
                continue
            skeleton = (0, *tail)
            partial = Counter({(0, 0, 0): 1})
            for a, b in zip(skeleton, skeleton[1:] + (0,)):
                updated = Counter()
                for (cost, mixed, marks), copies in partial.items():
                    for (extra, length, ones), multiplicity in profiles[a, b].items():
                        if cost + extra <= cap:
                            updated[cost + extra, mixed + length, marks + ones] += copies * multiplicity
                partial = updated
            zeros = skeleton.count(0)
            for (cost, mixed, marks), copies in partial.items():
                if marks % rows == 0:
                    rooted[cost, zeros, count - zeros, mixed, marks] += copies
    return rooted


def by_walk(rows: int, weights, cap: int) -> Counter:
    """Count rooted compressed words by positive accumulated transition cost."""
    full = len(weights) - 1
    layers = [Counter() for _ in range(cap + 1)]
    layers[0][0, 1, 0, 0, 0] = 1
    rooted = Counter()
    for cost, layer in enumerate(layers):
        for (last, zeros, fulls, mixed, marks), copies in layer.items():
            closing = weights[last][0]
            if last != 0 and fulls and marks % rows == 0 and cost + closing <= cap:
                rooted[cost + closing, zeros, fulls, mixed, marks] += copies
            for mask, step in enumerate(weights[last]):
                if 0 < step <= cap - cost:
                    is_mixed = 0 < mask < full
                    layers[cost + step][
                        mask, zeros + (mask == 0), fulls + (mask == full),
                        mixed + is_mixed, marks + (mask.bit_count() if is_mixed else 0),
                    ] += copies
    return rooted


def polynomial_factor(coefficients: list[Fraction], shift: int, degree: int) -> list[Fraction]:
    """Multiply by binom(C/2 + shift - 1, degree) as an exact polynomial."""
    for term in range(1, degree + 1):
        updated = [Fraction(0)] * (1 + len(coefficients))
        for power, coefficient in enumerate(coefficients):
            updated[power] += coefficient * Fraction(shift - term, term)
            updated[power + 1] += coefficient / (2 * term)
        coefficients = updated
    return coefficients


def summarize(rows: int) -> dict:
    cap = CAPS[rows]
    full = (1 << rows) - 1
    weights = transition_weights(rows)
    zeros = {(a, b) for a in range(full + 1) for b in range(full + 1) if weights[a][b] == 0}
    if zeros != {(0, 0), (full, full)}:
        raise ValueError("unexpected zero-cost transition")
    if min(min(weights[a]) for a in range(1, full)) < 4 or min(weights[0][1:full]) < 2:
        raise ValueError("unexpected mixed-column transition bound")
    rooted = by_gaps(rows, weights, cap)
    if rooted != by_walk(rows, weights, cap):
        raise ValueError("gap and walk template enumerations disagree")

    degree = DEGREE_BOUND[rows]
    counts = {cut: [Fraction(0)] * (degree + 1) for cut in range(0, cap + 1, 2)}
    threshold = 0
    for (cut, z, o, p, u), multiplicity in rooted.items():
        zero_shift, full_shift = u // rows - p, -u // rows
        threshold = max(threshold, 2 * max(z - zero_shift, o - full_shift))
        coefficients = polynomial_factor([Fraction(0), Fraction(multiplicity, z)], zero_shift, z - 1)
        coefficients = polynomial_factor(coefficients, full_shift, o - 1)
        for power, coefficient in enumerate(coefficients):
            counts[cut][power] += coefficient

    if threshold > UNIFORMS_REQUIRED_FROM[rows]:
        raise ValueError("a template enters above the claimed uniform-column threshold")
    return {
        "rows": rows,
        "cut_cap": cap,
        "even_columns_at_least": UNIFORMS_REQUIRED_FROM[rows],
        "all_compositions_valid_from": threshold,
        "rooted_template_classes": len(rooted),
        "rooted_templates_with_multiplicity": sum(rooted.values()),
        "templates": [list(key) + [value] for key, value in sorted(rooted.items())],
        "coefficients_constant_first": {str(k): list(map(str, v)) for k, v in counts.items()},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, metavar="RECEIPT")
    args = parser.parse_args()
    try:
        result = {
            "schema": "mathcase.triangular-tori.compressed-templates.v1",
            "status": "PASS_COMPRESSED_TEMPLATE_AGREEMENT",
            "cases": [summarize(3), summarize(4)],
        }
        if args.verify and json.loads(args.verify.read_bytes()) != result:
            raise ValueError("compressed certificate differs from recomputation")
    except (OSError, ValueError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

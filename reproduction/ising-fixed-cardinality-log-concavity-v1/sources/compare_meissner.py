"""Recover finite low-spin counts from the published high-field expansion."""

import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
from math import comb, factorial, isqrt
from pathlib import Path


# Meissner et al. (2023), Eq. (16)-(17) and Appendix M1-M4.
# The paper lists M_k in descending powers of u=x^4.
MAGNETIC = ((2,), (6,), (-26, 20, 1), (-127, 71, 8))
MAX_FLIPS = 5
SOURCE_URL = "https://doi.org/10.1007/s10955-023-03161-z"


def one_site_series():
    """Compute Q=exp(f_inf) through t^5, with t=z^-2 and u=x^4."""
    series = defaultdict(int, {(0, 0): 1, (1, 2): 1})
    for k, magnetic in enumerate(MAGNETIC, 1):
        base_u = isqrt(4 * k + 3) + 1
        exponent = k // 2 + 1
        for power, coefficient in enumerate(reversed(magnetic)):
            for b in range(exponent + 1):
                # Multiply by (1-u)^exponent.
                for m in range(MAX_FLIPS - k):
                    # Expand (1+u^2*t)^(-k) at t=0.
                    t = k + 1 + m
                    u = base_u + power + b + 2 * m
                    series[t, u] += (-1) ** (b + m) * comb(exponent, b) * comb(k + m - 1, m) * coefficient
    return {monomial: coefficient for monomial, coefficient in series.items() if coefficient}


def binomial_in_area(j):
    """Return coefficients of binom(N,j), in ascending powers of N."""
    polynomial = [1]
    for a in range(j):
        result = [0] * (len(polynomial) + 1)
        for i, coefficient in enumerate(polynomial):
            result[i] -= a * coefficient
            result[i + 1] += coefficient
        polynomial = result
    return [Fraction(c, factorial(j)) for c in polynomial]


def truncated_product(left, right):
    result = defaultdict(int)
    for (t1, u1), first in left.items():
        for (t2, u2), second in right.items():
            if t1 + t2 <= MAX_FLIPS:
                result[t1 + t2, u1 + u2] += first * second
    return {exponents: coefficient for exponents, coefficient in result.items() if coefficient}


def recover_counts(site_series):
    # Use Q^N = sum_j binom(N,j)(Q-1)^j in the truncated series.
    delta = {m: c for m, c in site_series.items() if m[0]}
    counts = defaultdict(lambda: [Fraction(0)] * (MAX_FLIPS + 1))
    term = {(0, 0): 1}
    for j in range(MAX_FLIPS + 1):
        for monomial, coefficient in term.items():
            for power, binomial in enumerate(binomial_in_area(j)):
                counts[monomial][power] += coefficient * binomial
        term = truncated_product(term, delta)
    return counts


def compare(formulas, counts):
    published = {}
    for flips, rows in formulas["formula"].items():
        k = int(flips)
        published[k] = []
        for edges, row in enumerate(rows):
            # Disagreements = 4k-2j; x^(2*disagreements) = u^(2k-j).
            rederived = counts[k, 2 * k - edges][:k + 1]
            if rederived != [Fraction(c) for c in row]:
                raise ValueError(f"Published formula disagrees at {k} flips and {edges} induced edges")
            published[k].append([str(c) for c in rederived])
        nonzero_exponents = {u for (t, u), row in counts.items() if t == k and any(row)}
        if nonzero_exponents != set(range(2 * k - len(rows) + 1, 2 * k + 1)):
            raise ValueError(f"Unexpected published bin support for {k} flips")
    if set(published) != {4, 5} or sum(map(len, published.values())) != 11:
        raise ValueError("Expected the five four-spin rows and the six five-spin rows")
    return published


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--formulas", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    original = args.formulas.read_bytes()
    formulas = json.loads(original)
    derived = compare(formulas, recover_counts(one_site_series()))
    result = {"status": "PASS_PUBLISHED_FORMULA_EQUIVALENCE", "source": SOURCE_URL,
              "sections": ["Eq. (5)", "Eq. (16)-(17)", "Appendix M1-M4"],
              "formula_sha256": hashlib.sha256(original).hexdigest(),
              "matching_symbolic_rows": sum(map(len, derived.values())),
              "source_geometry": "periodic square when the period exceeds the number of flips",
              "comparison_scope": "all coefficients in N for the no-wrap rows; no short-side or priority conclusion",
              "coefficients_by_flips_and_induced_edges": derived}
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(f"{result['status']}: {result['matching_symbolic_rows']} exact rows")


if __name__ == "__main__":
    main()

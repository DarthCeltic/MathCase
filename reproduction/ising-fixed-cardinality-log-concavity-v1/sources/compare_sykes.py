"""Cross-check a reconstruction of the 1965 high-field polynomials through five flips."""

import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
from math import factorial
from pathlib import Path

from compare_meissner import MAX_FLIPS, compare, truncated_product


# Sykes, Essam and Gaunt (1965), Appendix III, Simple Quadratic, p. 295.
# Read the nonterminal integer coefficients in order of increasing u powers.
# Recover the last coefficient from the zero-interaction limit because the
# scan's text layer does not reliably show the printed fractions.
NONTERMINAL = ((2, ()), (3, (2,)), (4, (6, -16)),
               (4, (1, 18, -85, 118)), (5, (8, 43, -400, 926, -872)))
SOURCE = "https://doi.org/10.1063/1.1704279"


def reconstruct_log_series():
    series = {}
    for k, (first_power, prefix) in enumerate(NONTERMINAL, 1):
        if first_power + len(prefix) != 2 * k:
            raise ValueError(f"Unexpected terminal degree on historical row {k}")
        # At u=1 independently occupied sites give log(1+t), where t is the
        # paper's high-field parameter. Its coefficient at t^k is (-1)^(k-1)/k.
        terminal = Fraction((-1) ** (k - 1), k) - sum(prefix)
        for u, coefficient in enumerate((*prefix, terminal), first_power):
            series[k, u] = Fraction(coefficient)
    return series


def finite_counts(log_series):
    counts = defaultdict(lambda: [Fraction(0)] * (MAX_FLIPS + 1))
    term = {(0, 0): 1}
    for power in range(MAX_FLIPS + 1):
        for monomial, coefficient in term.items():
            # Finite coefficients are those of exp(N * log_series) at orders
            # too low for a selected cluster to wind around the torus.
            counts[monomial][power] = coefficient / Fraction(factorial(power))
        term = truncated_product(term, log_series)
    return counts


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--formulas", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    original = args.formulas.read_bytes()
    formulas = json.loads(original)
    historical = reconstruct_log_series()
    comparison = compare(formulas, finite_counts(historical))
    receipt = {
        "status": "PASS_1965_RECONSTRUCTED_EXPANSION_EQUIVALENCE",
        "source": SOURCE,
        "location": "Appendix III, Simple Quadratic, p. 295, polynomials L1 through L5",
        "input_method": "Text-layer transcription of integer entries and analytic recovery of terminal fractions",
        "formula_sha256": hashlib.sha256(original).hexdigest(),
        "row_count": sum(map(len, comparison.values())),
        "historical_log_coefficients": {f"t^{k}u^{j}": str(x) for (k, j), x in historical.items()},
        "finite_coefficients_by_flips_and_induced_edges": comparison,
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(f"{receipt['status']}: {receipt['row_count']} exact rows")


if __name__ == "__main__":
    main()

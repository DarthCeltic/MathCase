"""Independent direct-count and receipt verifier for the k=6 certificate."""

import argparse
from itertools import combinations
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import sys


ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def graph_edges(g, m):
    edges = set()
    for component in range(m):
        base = g * component
        for offset in range(g):
            edges.add(tuple(sorted((base + offset, base + ((offset + 1) % g)))))
    for component in range(m - 1):
        edges.add((g * component, g * (component + 1)))
    return edges


def direct_bins(g, m):
    edges = graph_edges(g, m)
    bins = [0] * (g + 1)
    for subset in combinations(range(g * m), 6):
        chosen = set(subset)
        induced = sum(left in chosen and right in chosen for left, right in edges)
        if induced <= g:
            bins[induced] += 1
    return bins


def polynomial(coefficients, m):
    return sum(Fraction(num, den) * m**degree for degree, (num, den) in enumerate(coefficients))


EXPECTED = {
    3: {
        "dimension": 56,
        "edges": [1, 2, 3],
        "powers": [6, 5, 5],
        "tail": 29,
        "coefficients": [
            [[-6218, 1], [30503, 4], [-32825, 8], [4871, 4], [-1575, 8], [27, 2]],
            [[8223, 1], [-16917, 2], [7053, 2], [-1423, 2], [117, 2]],
            [[-4873, 1], [23171, 6], [-2083, 2], [487, 6], [9, 2]],
        ],
    },
    4: {
        "dimension": 70,
        "edges": [2, 3, 4],
        "powers": [5, 4, 4],
        "tail": 34,
        "coefficients": [
            [[10350, 1], [-25327, 2], [6642, 1], [-3535, 2], [196, 1]],
            [[-6970, 1], [40645, 6], [-2465, 1], [2021, 6]],
            [[2170, 1], [-2981, 2], [525, 2], [8, 1]],
        ],
    },
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=ROOT / "replay-summary.json")
    parser.add_argument("--receipt", type=Path, default=ROOT / "receipt.json")
    parser.add_argument("--optimized-receipt", type=Path, default=ROOT / "receipt-optimized.json")
    options = parser.parse_args()
    summary = json.loads(options.summary.read_text(encoding="utf-8"))
    receipt_bytes = options.receipt.read_bytes()
    optimized_bytes = options.optimized_receipt.read_bytes()
    require(summary["status"] == "PASS_BYTE_IDENTICAL", "bad replay status")
    require(receipt_bytes == optimized_bytes, "normal/optimized receipt bytes differ")
    require(digest(receipt_bytes) == summary["normal_sha256"], "normal digest mismatch")
    require(digest(optimized_bytes) == summary["optimized_sha256"], "optimized digest mismatch")
    receipt = json.loads(receipt_bytes)
    require(receipt["status"] == "PASS_OPERATOR_CERTIFICATES", "producer status mismatch")
    require(len(receipt["cases"]) == 2, "wrong case count")
    for case in receipt["cases"]:
        g = case["g"]
        expected = EXPECTED[g]
        require(case["operator_dimension"] == expected["dimension"], f"dimension mismatch g={g}")
        require(case["operator_checks"] == [
            {"edge_count": edge, "power": power, "zero_prefix_length": expected["dimension"]}
            for edge, power in zip(expected["edges"], expected["powers"])
        ], f"operator metadata mismatch g={g}")
        require(case["formulas_low_to_high"] == expected["coefficients"], f"formula mismatch g={g}")
        for m in range(2, 7):
            bins = direct_bins(g, m)
            for edge, coeff in zip(expected["edges"], expected["coefficients"]):
                if m >= 5:
                    require(Fraction(bins[edge]) == polynomial(coeff, m), f"direct polynomial mismatch g={g},m={m},A{edge}")
        damaged = [list(pair) for pair in expected["coefficients"][2]]
        damaged[0][0] += 1
        require(
            Fraction(direct_bins(g, 5)[g]) != polynomial(damaged, 5),
            f"damaged polynomial unexpectedly accepted g={g}",
        )
        shifted = [Fraction(num, den) for num, den in case["margin_shifted_at_m_low_to_high"]]
        require(all(value > 0 for value in shifted), f"shifted margin not positive g={g}")
        require(case["first_positive_m"] == expected["tail"], f"tail mismatch g={g}")
        require(case["damaged_formula_rejected"] is True, f"damage control missing g={g}")
    print(json.dumps({"schema": "mathcase-cycle-chain-k6-independent-check-v1", "status": "PASS_INDEPENDENT_DIRECT_AND_RECEIPT_CHECK", "cases": [3, 4]}, separators=(",", ":")))


if __name__ == "__main__":
    main()

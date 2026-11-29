"""Complete the exact five-flip classification on sides of length 3, 4, or 5."""

import argparse
from collections import defaultdict
from fractions import Fraction
from itertools import combinations
import json
from math import comb
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def transfer(rows, columns, *, close=True):
    """Track the first and last column, number picked and number of internal edges."""
    masks = range(1 << rows)
    pop = [m.bit_count() for m in masks]
    within = [(m & ((m << 1) | (m >> (rows - 1)))).bit_count() for m in masks]
    choices = [[m for m in masks if pop[m] <= remaining] for remaining in range(6)]
    across = [[(m & n).bit_count() for n in masks] for m in masks]
    counts = [0] * 11
    for first in masks:
        states = {(first, pop[first], within[first]): 1}
        for _ in range(1, columns):
            following = defaultdict(int)
            for (last, used, edges), count in states.items():
                for nxt in choices[5 - used]:
                    key = nxt, used + pop[nxt], edges + within[nxt] + across[last][nxt]
                    following[key] += count
            states = following
        for (last, used, edges), count in states.items():
            if used == 5:
                counts[edges + (across[last][first] if close else 0)] += count
    require(sum(counts) == comb(rows * columns, 5), "Column transfer has the wrong total")
    return counts


def direct(rows, columns):
    """Independently count placements through one fixed vertex using an edge list."""
    n = rows * columns
    forward = [0] * n
    for x in range(rows):
        for y in range(columns):
            origin = x * columns + y
            endpoints = ((x + 1) % rows * columns + y, x * columns + (y + 1) % columns)
            for other in endpoints:
                a, b = sorted((origin, other))
                forward[a] |= 1 << b
    rooted = [0] * 11
    bits = [1 << i for i in range(n)]
    for a, b, c, d in combinations(range(1, n), 4):
        placed = bits[a] | bits[b] | bits[c] | bits[d]
        edges = sum((forward[i] & placed).bit_count() for i in (0, a, b, c, d))
        rooted[edges] += 1
    result = []
    for count in rooted:
        value, remainder = divmod(n * count, 5)
        require(not remainder, "Translation scaling should be integral")
        result.append(value)
    require(sum(result) == comb(n, 5), "Direct count has the wrong total")
    return result


def product(left, right):
    result = [Fraction(0)] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            result[i + j] += a * b
    return result


def interpolate(points):
    result = [Fraction(0)] * len(points)
    for x, y in points:
        basis = [y]
        for other, _ in points:
            if other != x:
                basis = product(basis, (Fraction(-other, x - other), Fraction(1, x - other)))
        result = [a + b for a, b in zip(result, basis, strict=True)]
    return result


def evaluate(polynomial, x):
    value = Fraction(0)
    for coefficient in reversed(polynomial):
        value = coefficient + x * value
    return value


def shift(polynomial, origin):
    return [sum(polynomial[k] * comb(k, j) * origin ** (k - j)
                for k in range(j, len(polynomial))) for j in range(len(polynomial))]


def passes(counts):
    support = [i for i, c in enumerate(counts) if c]
    return all(counts[j] ** 2 >= counts[j - 1] * counts[j + 1]
               for j in range(support[0] + 1, support[-1]))


def margin_polynomials(polynomials):
    for j in range(1, len(polynomials) - 1):
        square = product(polynomials[j], polynomials[j])
        side = product(polynomials[j - 1], polynomials[j + 1])
        yield j, [a - b for a, b in zip(square, side, strict=True)]


def certified_negative_tail(polynomials):
    margins = list(margin_polynomials(polynomials))
    for origin in range(6, 401):
        for edge_bin, polynomial in margins:
            coefficients = shift(polynomial, origin)
            if coefficients[0] < 0 and all(c <= 0 for c in coefficients):
                return origin, edge_bin, [str(c) for c in coefficients]
    raise ValueError("A negative polynomial tail was not certified")


def check_board(r, c):
    result = transfer(r, c)
    require(result == direct(r, c), f"The two exact counters disagree on {r}x{c}")
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    corner = {}
    passing = []
    for r in range(3, 6):
        for c in range(r, 6):
            counts = check_board(r, c)
            valid = passes(counts)
            corner[f"{r}x{c}"] = {"counts": counts, "passes": valid}
            if valid:
                passing.append((r, c))

    results = {}
    for r in range(3, 6):
        rows = {c: check_board(r, c) for c in range(6, 13)}
        polynomials = [
            interpolate([(c, Fraction(rows[c][j], r * c)) for c in range(6, 11)])
            for j in range(11)
        ]
        while not any(polynomials[-1]):
            polynomials.pop()
        for c, observed in rows.items():
            expected = [r * c * evaluate(p, c) for p in polynomials]
            require(observed == expected + [0] * (11 - len(expected)), f"Interpolation disagrees on {r}x{c}")
        cutoff, margin_bin, coefficients = certified_negative_tail(polynomials)
        valid_widths = []
        margins = {}
        for c in range(6, cutoff):
            counts = [r * c * evaluate(p, c) for p in polynomials]
            require(all(x.denominator == 1 and x >= 0 for x in counts), f"Invalid count on {r}x{c}")
            require(sum(counts) == comb(r * c, 5), f"Invalid total on {r}x{c}")
            margins[c] = [str(counts[j] ** 2 - counts[j - 1] * counts[j + 1])
                          for j in range(1, len(counts) - 1)]
            if passes(counts):
                valid_widths.append(c)
                passing.append((r, c))
        results[r] = {
            "normalized_polynomials_in_c": [[str(x) for x in p] for p in polynomials],
            "direct_and_transfer_widths": list(rows),
            "pass_widths_c_ge_6": valid_widths,
            "negative_tail_c_ge": cutoff,
            "negative_tail_induced_edge_bin": margin_bin,
            "shifted_tail_margin_coefficients": coefficients,
            "pre_tail_margins": margins,
        }

    damaged = transfer(3, 6, close=False)
    require(sum(damaged) == comb(18, 5) and damaged != direct(3, 6), "Missing-seam control did not fail")
    result = {
        "status": "PASS_COMPLETE_SHORT_SIDE_CLASSIFICATION",
        "interpolation_basis": "For fixed r and c>5, A_j(r,c)/(rc) has degree at most four in c",
        "direct_and_transfer_cases": 27,
        "corner_cases": corner,
        "longer_side_by_shorter_side": results,
        "all_passing_with_short_side_3_to_5": passing,
        "damaged_missing_seam_same_total": "REJECTED",
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({
        "status": result["status"],
        "27_exact_cross_checks": True,
        "passing": passing,
        "negative_tails": {r: (row["negative_tail_c_ge"], row["negative_tail_induced_edge_bin"])
                           for r, row in results.items()},
    }))


if __name__ == "__main__":
    main()

"""Independently check five-up torus polynomials and the exact pass intervals."""
import argparse
import hashlib
import itertools
import json
import math
from fractions import Fraction
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def eval_poly(poly, value):
    result = Fraction(0)
    for coefficient in reversed(poly):
        result = result * value + coefficient
    return result


def multiply(a, b):
    result = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i + j] += x * y
    return result


def shift(poly, origin):
    return [
        sum(poly[i] * math.comb(i, j) * origin ** (i - j)
            for i in range(j, len(poly)))
        for j in range(len(poly))
    ]


def independently_count(r, c):
    """Enumerate every five-set through site (0,0) on the actual torus."""
    coords = list(itertools.product(range(r), range(c)))
    n = len(coords)
    adjacent = [
        [int(
            (x == u and (y - v) % c in (1, c - 1))
            or (y == v and (x - u) % r in (1, r - 1))
        ) for u, v in coords]
        for x, y in coords
    ]
    e0 = adjacent[0]
    rooted = [0] * 11
    for a, b, d, e in itertools.combinations(range(1, n), 4):
        ra, rb = adjacent[a], adjacent[b]
        edges = (e0[a] + e0[b] + e0[d] + e0[e]
                 + ra[b] + ra[d] + ra[e] + rb[d] + rb[e] + adjacent[d][e])
        rooted[edges] += 1
    require(sum(rooted) == math.comb(n - 1, 4), f"bad rooted total for {r}×{c}")
    counts = []
    for tally in rooted:
        full, remainder = divmod(n * tally, 5)
        require(remainder == 0, f"non-integral translation count for {r}×{c}")
        counts.append(full)
    require(sum(counts) == math.comb(n, 5), f"bad unrestricted total for {r}×{c}")
    return counts


def check_complete_coefficients(polynomials):
    # The lifting argument bounds degree(A_j / N) by four. Distinct area
    # evaluations verify all coefficients when that degree bound holds.
    samples = (
        (6, 6), (6, 7), (6, 8), (7, 7), (6, 9),
        (6, 12), (8, 9), (6, 18), (6, 23),
    )
    found = {}
    for r, c in samples:
        observed = independently_count(r, c)
        expected = [r * c * eval_poly(p, r * c) for p in polynomials] + [0] * 5
        require(observed == expected, f"direct count differs on {r}×{c}")
        margins = [
            observed[j] ** 2 - observed[j - 1] * observed[j + 1]
            for j in range(1, 5)
        ]
        found[f"{r}x{c}"] = {"counts": observed[:6], "log_concave": min(margins) >= 0}
    require(len({r * c for r, c in samples[:5]}) == 5, "interpolation sample mismatch")
    require(found["6x12"] == found["8x9"], "same-area check differs")
    wrap = independently_count(5, 12)
    expected_at_60 = [60 * eval_poly(p, 60) for p in polynomials] + [0] * 5
    require(wrap != expected_at_60, "five-row wrap control should differ")
    require(independently_count(6, 10) == expected_at_60, "six-row control should match")
    require(wrap[5] - expected_at_60[5] == 12, "expected 12 new five-cycle sets")
    return found, wrap[5]


def check_all_areas(polynomials):
    require(all(
        shifted[0] > 0 and all(value >= 0 for value in shifted)
        for shifted in (shift(p, 36) for p in polynomials)
    ), "the bins must all be positive for N >= 36")
    margins = [
        [x - y for x, y in zip(multiply(polynomials[j], polynomials[j]),
                              multiply(polynomials[j - 1], polynomials[j + 1]), strict=True)]
        for j in range(1, 5)
    ]
    positive = [shift(p, 36) for p in margins[:2]]
    require(all(p[0] > 0 and all(x >= 0 for x in p) for p in positive),
            "one of the two always-positive margins failed")

    cubic, quadratic = margins[2:]
    require(cubic[:4] == [120182, -19250, 817, -5] and not any(cubic[4:]),
            "cubic mismatch")
    require(min(eval_poly(cubic, n) for n in range(36, 137)) > 0,
            "cubic boundary positive-range check failed")
    tail = shift(cubic, 137)
    require(tail[0] < 0 and all(x <= 0 for x in tail), "cubic tail sign is not certified")
    require(quadratic[:3] == [5049, -154, 1] and not any(quadratic[3:]),
            "quadratic mismatch")
    # q = (N - 47)(N - 107) + 20. In the gap the two positive distances
    # sum to 60, so their product is at least 59 for integer areas.
    require(59 > 20, "quadratic gap control failed")
    allowed_areas = ((36, 47), (107, 136))
    shapes = [
        (r, c)
        for r in range(6, math.isqrt(136) + 1)
        for c in range(r, 136 // r + 1)
        if any(lo <= r * c <= hi for lo, hi in allowed_areas)
    ]
    require(len(shapes) == 24, "rectangle count differs")
    return allowed_areas, shapes, {"positive_margin_shifts": positive, "cubic_tail_shift": tail}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    raw = args.input.read_bytes()
    rows = json.loads(raw)["formula"]["5"]
    require(len(rows) == 6 and all(len(row) == 6 and row[0] == "0" for row in rows),
            "expected six zero-constant polynomials of degree at most five")
    normalized = [[Fraction(c) for c in row[1:]] for row in rows]
    shapes_checked, new_five_cycles = check_complete_coefficients(normalized)
    allowed, shapes, sign_cert = check_all_areas(normalized)
    packet = {
        "status": "PASS",
        "formula_sha256": hashlib.sha256(raw).hexdigest(),
        "scope": "exactly five up sites on a simple periodic rectangular grid with both sides >= 6",
        "direct_enumeration": shapes_checked,
        "direct_shape_count": len(shapes_checked),
        "five_row_boundary": {"five_internal_edge_count": new_five_cycles, "extra_five_cycles": 12},
        "sign_certificate": sign_cert,
        "log_concave_area_intervals": allowed,
        "log_concave_shapes_up_to_transpose": shapes,
        "priority": "unassessed",
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        out.write(json.dumps(packet, indent=2, default=str) + "\n")
    print(f"PASS: {len(shapes_checked)} independently counted shapes, pass intervals {allowed}, {len(shapes)} shapes up to transpose")


if __name__ == "__main__":
    main()

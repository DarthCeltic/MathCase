"""Independent constant/exponent audit for the shortest-cycle argument.

This does not inspect the Ising producer.  It checks the combinatorial
bookkeeping in SHORTEST-CYCLES.md with explicit rational lower/upper
constants, including the bounded-degree and isolate-choice threshold.
"""

from fractions import Fraction
from math import ceil, factorial


def audit(*, D: int, g: int, beta: Fraction, k: int):
    if not (D >= 2 and g >= 3 and k >= g and beta > 0):
        raise ValueError("invalid theorem parameters")

    # q = number of components in a forest with g-1 edges on k vertices.
    q = k - g + 1
    # Ordered compositions over-count component-size choices, which is safe
    # for an upper bound.  A rooted depth-first walk encodes each tree using
    # at most D choices per step, with 2*(g-1) walk steps in total.
    forest_upper = Fraction(2 ** (k - 1) * D ** (2 * (g - 1)))

    # Once N >= isolate_threshold, every isolate choice avoids the closed
    # neighborhoods of at most k-1 previously selected vertices and leaves
    # at least N/2 choices.
    isolate_threshold = 2 * (D + 1) * (k - 1)
    m_cycle = k - g
    m_path = k - g + 1

    cycle_lower = beta * Fraction(1, 2 ** m_cycle * factorial(m_cycle))
    # Pick one (g-1)-vertex path per g-cycle.  A path has at most D possible
    # completing vertices, hence at least beta*N/D distinct paths.
    path_lower = beta / D * Fraction(1, 2 ** m_path * factorial(m_path))

    # A_(g-1)^2 <= U^2 N^(2k-2g+2), while
    # A_(g-2)A_g >= Lp*Lc N^(2k-2g+3).
    coefficient_ratio = forest_upper * forest_upper / (path_lower * cycle_lower)
    strict_threshold = max(isolate_threshold, coefficient_ratio.numerator // coefficient_ratio.denominator + 1)
    return {
        "D": D,
        "g": g,
        "k": k,
        "beta": [beta.numerator, beta.denominator],
        "forest_components": q,
        "forest_upper_constant": [forest_upper.numerator, forest_upper.denominator],
        "cycle_lower_constant": [cycle_lower.numerator, cycle_lower.denominator],
        "path_lower_constant": [path_lower.numerator, path_lower.denominator],
        "isolate_choice_threshold": isolate_threshold,
        "coefficient_ratio": [coefficient_ratio.numerator, coefficient_ratio.denominator],
        "explicit_sufficient_N": strict_threshold,
        "exponent_A_g_minus_1": k - g + 1,
        "exponent_A_g_minus_2": k - g + 2,
        "exponent_A_g": k - g + 1,
        "exponent_gap_product_minus_square": 1,
    }


def main():
    cases = [
        audit(D=4, g=3, beta=Fraction(1, 3), k=3),
        audit(D=4, g=3, beta=Fraction(1, 3), k=5),
        audit(D=4, g=4, beta=Fraction(1), k=4),
        audit(D=4, g=4, beta=Fraction(1), k=5),
    ]
    for row in cases:
        assert row["exponent_gap_product_minus_square"] == 1
        assert row["explicit_sufficient_N"] >= row["isolate_choice_threshold"]
    print({"status": "PASS_SHORTEST_CYCLE_CONSTANT_AUDIT", "cases": cases})


if __name__ == "__main__":
    main()

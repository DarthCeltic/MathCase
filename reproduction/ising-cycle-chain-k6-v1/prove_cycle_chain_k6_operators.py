"""Two exact operator certificates for six marked sites.

The family is a path of g-cycles joined by bridges between one distinguished
root in each cycle, for g=3 and g=4.  The operator is finite and exact; the
claims are only for these transfer-defined families.
"""

from collections import defaultdict
from fractions import Fraction
from itertools import combinations
from math import comb
import json


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def patterns(g):
    result = []
    for mask in range(1 << g):
        bits = [(mask >> index) & 1 for index in range(g)]
        result.append((bits[0], sum(bits), sum(bits[index] * bits[(index + 1) % g] for index in range(g))))
    return result


def build_operator(g):
    states = [(root, selected, edges) for root in (0, 1) for selected in range(7) for edges in range(g + 1)]
    index = {state: position for position, state in enumerate(states)}
    size = len(states)
    transition = [[0] * size for _ in range(size)]
    for column, (previous_root, used, edges) in enumerate(states):
        for root, selected, internal_edges in patterns(g):
            total_selected = used + selected
            total_edges = edges + internal_edges + previous_root * root
            if total_selected <= 6 and total_edges <= g:
                transition[index[(root, total_selected, total_edges)]][column] += 1
    initial = [0] * size
    for root, selected, edges in patterns(g):
        initial[index[(root, selected, edges)]] += 1
    return states, transition, initial


def matvec(matrix, vector):
    return [sum(matrix[row][column] * vector[column] for column in range(len(vector))) for row in range(len(matrix))]


def observed(states, vector, edge_count):
    return sum(value for (_root, selected, edges), value in zip(states, vector) if selected == 6 and edges == edge_count)


def evaluate(coefficients, value):
    return sum(coefficient * value**degree for degree, coefficient in enumerate(coefficients))


def multiply(left, right):
    result = [Fraction(0)] * (len(left) + len(right) - 1)
    for left_index, left_value in enumerate(left):
        for right_index, right_value in enumerate(right):
            result[left_index + right_index] += left_value * right_value
    return result


def shift(coefficients, amount):
    result = [Fraction(0)] * len(coefficients)
    for degree, coefficient in enumerate(coefficients):
        for power in range(degree + 1):
            result[power] += coefficient * comb(degree, power) * amount ** (degree - power)
    return result


def serialize(coefficients):
    return [[value.numerator, value.denominator] for value in coefficients]


def direct_histogram(g, m):
    edges = set()
    for component in range(m):
        root = g * component
        cycle = tuple(root + offset for offset in range(g))
        for index in range(g):
            edges.add(tuple(sorted((cycle[index], cycle[(index + 1) % g]))))
    for component in range(m - 1):
        edges.add((g * component, g * (component + 1)))
    result = [0] * 7
    for subset in combinations(range(g * m), 6):
        selected = set(subset)
        induced = sum(left in selected and right in selected for left, right in edges)
        if induced <= g:
            result[induced] += 1
    return result


def run_case(g, coefficients, formula_start, tail_start):
    states, transition, initial = build_operator(g)
    size = len(states)
    require(size == 2 * 7 * (g + 1), f"unexpected dimension for g={g}: {size}")
    identity = [[1 if row == column else 0 for column in range(size)] for row in range(size)]
    nilpotent_part = [[transition[row][column] - identity[row][column] for column in range(size)] for row in range(size)]

    direct_cross_checks = 0
    for m in range(2, 7):
        direct = direct_histogram(g, m)
        state = initial[:]
        for _ in range(m - 1):
            state = matvec(transition, state)
        transfer = [observed(states, state, edge) for edge in range(g + 1)]
        require(direct[: g + 1] == transfer, f"direct/transfer mismatch g={g}, m={m}")
        direct_cross_checks += 1

    state_start = initial[:]
    for _ in range(formula_start - 1):
        state_start = matvec(transition, state_start)

    edges = (g - 2, g - 1, g)
    powers = [len(coefficients[0]), len(coefficients[1]), len(coefficients[2])]
    operator_checks = []
    for edge_count, coeff, power in zip(edges, coefficients, powers):
        residual = state_start[:]
        for _ in range(power):
            residual = matvec(nilpotent_part, residual)
        prefix = []
        for _ in range(size):
            prefix.append(observed(states, residual, edge_count))
            residual = matvec(transition, residual)
        require(all(value == 0 for value in prefix), f"observable annihilator failed g={g}, A{edge_count}")
        operator_checks.append({"edge_count": edge_count, "power": power, "zero_prefix_length": size})

    formula_checks = 0
    state = initial[:]
    for m in range(1, 101):
        if m >= formula_start:
            for edge_count, coeff in zip(edges, coefficients):
                require(observed(states, state, edge_count) == evaluate(coeff, m), f"formula mismatch g={g}, m={m}, A{edge_count}")
            formula_checks += 1
        state = matvec(transition, state)

    margin = multiply(coefficients[0], coefficients[2])
    square = multiply(coefficients[1], coefficients[1])
    if len(square) < len(margin):
        square += [Fraction(0)] * (len(margin) - len(square))
    margin = [left - right for left, right in zip(margin, square)]
    shifted = shift(margin, tail_start)
    require(all(coefficient > 0 for coefficient in shifted), f"nonpositive shifted coefficient g={g}")

    early = []
    state = initial[:]
    for m in range(1, tail_start):
        if m >= 2:
            values = [observed(states, state, edge) for edge in edges]
            early.append({"m": m, "N": g * m, "margin": values[0] * values[2] - values[1] ** 2})
        state = matvec(transition, state)
    require(all(row["margin"] <= 0 for row in early), f"unexpected early margin g={g}")

    damaged = coefficients[2][:]
    damaged[0] += 1
    state_tail = initial[:]
    for _ in range(formula_start - 1):
        state_tail = matvec(transition, state_tail)
    require(evaluate(damaged, formula_start) != observed(states, state_tail, g), f"damaged formula accepted g={g}")

    return {
        "g": g,
        "operator_dimension": size,
        "direct_transfer_cross_checks": direct_cross_checks,
        "operator_checks": operator_checks,
        "formula_checks": formula_checks,
        "formulas_low_to_high": [serialize(coeff) for coeff in coefficients],
        "margin_shifted_at_m_low_to_high": serialize(shifted),
        "first_positive_m": tail_start,
        "early_margins": early,
        "damaged_formula_rejected": True,
    }


def main():
    triangle = run_case(
        3,
        (
            [Fraction(-6218), Fraction(30503, 4), Fraction(-32825, 8), Fraction(4871, 4), Fraction(-1575, 8), Fraction(27, 2)],
            [Fraction(8223), Fraction(-16917, 2), Fraction(7053, 2), Fraction(-1423, 2), Fraction(117, 2)],
            [Fraction(-4873), Fraction(23171, 6), Fraction(-2083, 2), Fraction(487, 6), Fraction(9, 2)],
        ),
        formula_start=5,
        tail_start=29,
    )
    square = run_case(
        4,
        (
            [Fraction(10350), Fraction(-25327, 2), Fraction(6642), Fraction(-3535, 2), Fraction(196)],
            [Fraction(-6970), Fraction(40645, 6), Fraction(-2465), Fraction(2021, 6)],
            [Fraction(2170), Fraction(-2981, 2), Fraction(525, 2), Fraction(8)],
        ),
        formula_start=5,
        tail_start=34,
    )
    print(
        json.dumps(
            {
                "schema": "mathcase-cycle-chain-k6-operator-certificates-v1",
                "status": "PASS_OPERATOR_CERTIFICATES",
                "cases": [triangle, square],
                "scope": "connected paths of g-cycles joined at distinguished roots; six marked sites",
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()

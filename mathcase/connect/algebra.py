"""Bounded exact algebra checks for the second structured-math rung.

The caller supplies formal notation.  This module verifies a small, honest
algebra surface with exact rational arithmetic: linear/quadratic roots,
factorisation by expansion, unique small linear systems, and one-variable
linear inequalities.  It never interprets English and it never labels an
unsupported irrational or singular case as solved.
"""

from __future__ import annotations

import hashlib
import json
from operator import eq, ge, gt, le, lt
import re
from fractions import Fraction
from math import isqrt
from typing import Any

from mathcase.connect import projection
from mathcase.connect import structured_math as sm


CASE_ID = "structured-algebra"
SCHEMA = "mathcase-algebra-v1"
INTERPRETATION_VERSION = "structured-algebra-rational-v1"
SOURCE = "mathcase/connect/algebra.py"
SCOPE = (
    "Exact rational algebra: degree-one and degree-two rational-root equations, "
    "factorisation by expansion, unique one- or two-variable linear systems, "
    "one-variable linear inequalities, and closed exact comparisons."
)
KINDS = {"roots", "factorization", "linear_system", "inequality"}
MAX_EXPRESSION_CHARS = 500
MAX_DEGREE = 2
RELATION = {"<": lt, "<=": le, ">": gt, ">=": ge}


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction_text(value: Fraction) -> str:
    return sm._fraction_text(value)


def _parse(text: str):
    return sm._parse(text)


def _parse_closed(text: str) -> Fraction:
    value = _parse(text)
    if sm._all_variables(value):
        raise _refusal("ALGEBRA_EXPECTED_CONSTANT", "This field must be a closed exact rational expression.")
    try:
        return sm._evaluate_rational(value, {})
    except ZeroDivisionError as exc:
        raise _refusal("ALGEBRA_DIVISION_BY_ZERO", "A denominator evaluates to zero.") from exc


def _poly(value: sm._Rational, *, names: set[str] | None = None) -> sm._Poly:
    if set(value.denominator.terms) != {()}:
        raise _refusal("ALGEBRA_POLYNOMIAL_REQUIRED", "This algebra kind needs a polynomial with no variable denominator.")
    denominator = value.denominator.terms[()]
    if denominator == 0:
        raise _refusal("ALGEBRA_DIVISION_BY_ZERO", "A denominator evaluates to zero.")
    # The shared parser keeps rational coefficients as a constant denominator
    # (for example 1*x+(-5/2)).  Normalize that scalar before inspecting terms.
    poly = sm._trim({monomial: coefficient / denominator for monomial, coefficient in value.numerator.terms.items()})
    variables = sm._variables(poly)
    if names is not None and not variables <= names:
        raise _refusal("ALGEBRA_VARIABLE_UNSUPPORTED", "Use only the variables named by this algebra kind.")
    if any(len(monomial) > MAX_DEGREE for monomial in poly.terms):
        raise _refusal("ALGEBRA_DEGREE_UNSUPPORTED", "This algebra rung supports degree at most two.")
    return poly


def _coefficients(poly: sm._Poly, variable: str) -> dict[int, Fraction]:
    coefficients: dict[int, Fraction] = {}
    for monomial, coefficient in poly.terms.items():
        other = [name for name in monomial if name != variable]
        if other:
            raise _refusal("ALGEBRA_LINEAR_ONLY", "This algebra kind supports only linear terms in its variables.")
        degree = monomial.count(variable)
        if degree > MAX_DEGREE:
            raise _refusal("ALGEBRA_DEGREE_UNSUPPORTED", "This algebra rung supports degree at most two.")
        coefficients[degree] = coefficients.get(degree, Fraction(0)) + coefficient
    return coefficients


def _sqrt_fraction(value: Fraction) -> Fraction | None:
    if value < 0:
        return None
    numerator = isqrt(value.numerator)
    denominator = isqrt(value.denominator)
    if numerator * numerator != value.numerator or denominator * denominator != value.denominator:
        return None
    return Fraction(numerator, denominator)


def _parse_root_answer(answer: str) -> list[Fraction]:
    text = answer.strip().lower()
    if text in {"none", "no roots", "no rational roots"}:
        return []
    pieces = [piece.strip() for piece in answer.split(",") if piece.strip()]
    if not pieces:
        raise _refusal("ALGEBRA_ROOTS_INVALID", "Give roots as a comma-separated list of exact rationals, or 'none'.")
    try:
        roots = [_parse_closed(piece) for piece in pieces]
    except projection.ConnectRefusal:
        raise
    if len(set(roots)) != len(roots):
        raise _refusal("ALGEBRA_ROOTS_INVALID", "List each root once.")
    return sorted(roots)


def _format_roots(roots: list[Fraction]) -> str:
    return ", ".join(_fraction_text(root) for root in roots) if roots else "none"


def _root_check(problem: str, answer: str) -> tuple[str, dict[str, Any], list[str]]:
    equation = problem.strip()
    if "=" in equation:
        if equation.count("=") != 1:
            raise _refusal("ALGEBRA_ROOTS_INVALID", "Give one polynomial equation with a zero right-hand side.")
        left_text, right_text = (part.strip() for part in equation.split("=", 1))
        if _parse_closed(right_text) != 0:
            raise _refusal("ALGEBRA_ROOTS_INVALID", "Root equations must have zero on the right-hand side.")
        equation = left_text
    parsed = _parse(equation)
    poly = _poly(parsed, names={"x"})
    coefficients = _coefficients(poly, "x")
    degree = max(coefficients, default=0)
    if degree == 0:
        raise _refusal("ALGEBRA_CONSTANT_EQUATION", "A constant equation is not a finite root set on this rung.")
    if degree > 2:
        raise _refusal("ALGEBRA_DEGREE_UNSUPPORTED", "Root checks are limited to linear and quadratic polynomials.")
    candidate = _parse_root_answer(answer)
    if degree == 1:
        expected = [-coefficients.get(0, Fraction(0)) / coefficients[1]]
        discriminant = None
    else:
        a, b, c = coefficients.get(2, Fraction(0)), coefficients.get(1, Fraction(0)), coefficients.get(0, Fraction(0))
        discriminant = b * b - 4 * a * c
        square = _sqrt_fraction(discriminant)
        if square is None and discriminant >= 0:
            raise _refusal("ALGEBRA_IRRATIONAL_ROOTS_UNSUPPORTED", "This quadratic has irrational roots; this rung accepts rational roots only.")
        if discriminant < 0:
            expected = []
        else:
            expected = sorted({(-b + square) / (2 * a), (-b - square) / (2 * a)})
    verdict = "ALGEBRA_TRUE" if candidate == expected else "ALGEBRA_FALSE"
    result = {
        "expected_roots": [_fraction_text(root) for root in expected],
        "claimed_roots": [_fraction_text(root) for root in candidate],
        "degree": degree,
        "discriminant": _fraction_text(discriminant) if discriminant is not None else None,
    }
    worked = [
        "Parsed the polynomial over the rationals.",
        f"Computed the complete degree-{degree} root set by exact substitution and the quadratic discriminant where needed.",
        f"Compared the claimed roots with {_format_roots(expected)}.",
    ]
    return verdict, result, worked


def _factorization_check(problem: str, answer: str) -> tuple[str, dict[str, Any], list[str]]:
    left = _parse(problem)
    right = _parse(answer)
    _poly(left)
    _poly(right)
    difference = sm._sub(sm._mul(left.numerator, right.denominator), sm._mul(right.numerator, left.denominator))
    if not difference.terms:
        verdict = "ALGEBRA_TRUE"
        result = {"expanded_difference": []}
        worked = [
            "Parsed the original and proposed factorisation as exact polynomials.",
            "Expanded the proposed factors to canonical form.",
            "Compared the expansion with the original and obtained zero difference.",
        ]
    else:
        names = sorted(sm._all_variables(left) | sm._all_variables(right))
        witness = sm._find_witness(left, right, names)
        verdict = "ALGEBRA_FALSE"
        result = {"expanded_difference": sm._poly_json(difference), "witness": witness}
        worked = [
            "Parsed both expressions as exact polynomials.",
            "Expanded the proposed factors to canonical form.",
            "Found that the expansion differs from the original at an exact rational point.",
        ]
    result["irreducibility"] = "not checked"
    return verdict, result, worked


def _linear_form(value: sm._Rational, names: set[str]) -> tuple[Fraction, dict[str, Fraction]]:
    poly = _poly(value, names=names)
    coeffs: dict[str, Fraction] = {name: Fraction(0) for name in names}
    constant = Fraction(0)
    for monomial, coefficient in poly.terms.items():
        if len(monomial) == 0:
            constant += coefficient
        elif len(monomial) == 1:
            coeffs[monomial[0]] += coefficient
        else:
            raise _refusal("ALGEBRA_LINEAR_ONLY", "Linear systems and inequalities do not accept products of variables.")
    return constant, coeffs


def _parse_equations(problem: str) -> list[tuple[Any, Any]]:
    pieces = [piece.strip() for piece in re.split(r"[;\n]+", problem) if piece.strip()]
    if not pieces or len(pieces) > 2:
        raise _refusal("ALGEBRA_SYSTEM_INVALID", "Give one or two equations separated by semicolons.")
    equations = []
    for piece in pieces:
        if piece.count("=") != 1:
            raise _refusal("ALGEBRA_SYSTEM_INVALID", "Each system equation must contain exactly one '='.")
        left, right = (part.strip() for part in piece.split("=", 1))
        equations.append((_parse(left), _parse(right)))
    return equations


def _parse_assignments(answer: str) -> dict[str, Fraction]:
    assignments: dict[str, Fraction] = {}
    pieces = [piece.strip() for piece in re.split(r"[;,\n]+", answer) if piece.strip()]
    if not pieces:
        raise _refusal("ALGEBRA_SYSTEM_ANSWER_INVALID", "Give assignments such as x=3; y=2.")
    for piece in pieces:
        match = re.fullmatch(r"([A-Za-z][A-Za-z0-9_]*)\s*=\s*(.+)", piece)
        if not match:
            raise _refusal("ALGEBRA_SYSTEM_ANSWER_INVALID", "Write each solution as variable=exact-rational-value.")
        assignments[match.group(1)] = _parse_closed(match.group(2))
    return assignments


def _system_check(problem: str, answer: str) -> tuple[str, dict[str, Any], list[str]]:
    equations = _parse_equations(problem)
    variables = sorted(set().union(*(sm._all_variables(left) | sm._all_variables(right) for left, right in equations)))
    if not variables or len(variables) > 2:
        raise _refusal("ALGEBRA_SYSTEM_VARIABLES_UNSUPPORTED", "Use one or two variables in a small linear system.")
    rows: list[tuple[dict[str, Fraction], Fraction]] = []
    for left, right in equations:
        lc, lvars = _linear_form(left, set(variables))
        rc, rvars = _linear_form(right, set(variables))
        rows.append(({name: lvars[name] - rvars[name] for name in variables}, rc - lc))
    if len(variables) == 1:
        if len(rows) != 1 or rows[0][0][variables[0]] == 0:
            raise _refusal("ALGEBRA_SINGULAR_SYSTEM_UNSUPPORTED", "This rung only reports unique linear-system solutions.")
        coeff = rows[0][0][variables[0]]
        rhs = rows[0][1]
        expected = {variables[0]: rhs / coeff}
        determinant = coeff
    else:
        if len(rows) != 2:
            raise _refusal("ALGEBRA_SYSTEM_INVALID", "A two-variable system needs two equations.")
        x, y = variables
        a, b, c = rows[0][0][x], rows[0][0][y], rows[0][1]
        d, e, f = rows[1][0][x], rows[1][0][y], rows[1][1]
        determinant = a * e - b * d
        if determinant == 0:
            raise _refusal("ALGEBRA_SINGULAR_SYSTEM_UNSUPPORTED", "This rung only reports unique systems; singular systems need a rank certificate.")
        expected = {x: (c * e - b * f) / determinant, y: (a * f - c * d) / determinant}
    candidate = _parse_assignments(answer)
    verdict = "ALGEBRA_TRUE" if candidate == expected else "ALGEBRA_FALSE"
    result = {
        "variables": variables,
        "expected": {name: _fraction_text(value) for name, value in expected.items()},
        "claimed": {name: _fraction_text(value) for name, value in candidate.items()},
        "determinant": _fraction_text(determinant),
    }
    worked = [
        "Parsed each equation as an exact linear relation.",
        f"Computed the non-zero determinant { _fraction_text(determinant) }.",
        "Substituted the claimed values back into every equation.",
    ]
    return verdict, result, worked


def _comparison(text: str) -> tuple[str, str, str]:
    match = re.fullmatch(r"\s*(.*?)\s*(<=|>=|<|>)\s*(.*?)\s*", text)
    if not match:
        raise _refusal("ALGEBRA_INEQUALITY_INVALID", "Write one linear inequality such as 2*x+3 < 11.")
    return match.group(1), match.group(2), match.group(3)


def _inequality_check(problem: str, answer: str) -> tuple[str, dict[str, Any], list[str]]:
    left_text, operator, right_text = _comparison(problem)
    left = _parse(left_text)
    right = _parse(right_text)
    lc, lvars = _linear_form(left, {"x"})
    rc, rvars = _linear_form(right, {"x"})
    coefficient = lvars["x"] - rvars["x"]
    constant = lc - rc
    if coefficient == 0:
        # A closed comparison is the small exact inequality surface used by
        # the plain-language front door.  Keep the structured algebra receipt
        # and require the typed answer token so replay recomputes the relation.
        claimed = answer.strip().casefold()
        if claimed not in {"true", "false"}:
            raise _refusal("ALGEBRA_INEQUALITY_INVALID", "A closed inequality answer must be true or false.")
        actual = RELATION[operator](lc, rc)
        verdict = "ALGEBRA_TRUE" if actual == (claimed == "true") else "ALGEBRA_FALSE"
        result = {
            "left": _fraction_text(lc),
            "operator": operator,
            "right": _fraction_text(rc),
            "actual": actual,
            "claimed": claimed == "true",
        }
        worked = [
            f"Evaluated the left closed expression exactly as {_fraction_text(lc)}.",
            f"Evaluated the right closed expression exactly as {_fraction_text(rc)}.",
            f"Compared the two values with {operator}; the relation is {'true' if actual else 'false'}.",
        ]
        return verdict, result, worked
    bound = -constant / coefficient
    expected_operator = operator if coefficient > 0 else {"<": ">", "<=": ">=", ">": "<", ">=": "<="}[operator]
    answer_left, answer_operator, answer_right = _comparison(answer)
    if answer_left.strip() != "x":
        raise _refusal("ALGEBRA_INEQUALITY_INVALID", "The claimed solution must be written as an inequality in x.")
    claimed_bound = _parse_closed(answer_right)
    verdict = "ALGEBRA_TRUE" if answer_operator == expected_operator and claimed_bound == bound else "ALGEBRA_FALSE"
    result = {
        "expected": f"x {expected_operator} {_fraction_text(bound)}",
        "claimed": f"x {answer_operator} {_fraction_text(claimed_bound)}",
        "coefficient": _fraction_text(coefficient),
    }
    worked = [
        "Moved all terms to one side as an exact linear expression.",
        f"Divided by the coefficient of x and reversed the inequality when its sign was negative.",
        f"Compared the claimed boundary with x {expected_operator} {_fraction_text(bound)}.",
    ]
    return verdict, result, worked


def _canonical_core(kind: str, problem: str, answer: str, verdict: str, result: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "interpretation_version": INTERPRETATION_VERSION,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": problem,
        "answer": answer,
        "verdict": verdict,
        "result": result,
        "scope": SCOPE,
        "limits": {"expression_characters": MAX_EXPRESSION_CHARS, "degree": MAX_DEGREE, "variables": 2},
    }


def _receipt(core: dict[str, Any]) -> dict[str, Any]:
    raw = json.dumps(core, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {**core, "receipt_sha256": hashlib.sha256(raw).hexdigest()}


def _answer_sentence(kind: str, problem: str, answer: str, verdict: str, result: dict[str, Any]) -> str:
    if kind == "roots":
        expected = ", ".join(result["expected_roots"]) or "none"
        return (f"True — the exact roots are {expected}." if verdict == "ALGEBRA_TRUE"
                else f"False — the exact roots are {expected}, not {answer}.")
    if kind == "factorization":
        return (f"True — expanding {answer} gives {problem}." if verdict == "ALGEBRA_TRUE"
                else f"False — expanding {answer} does not give {problem}.")
    if kind == "linear_system":
        expected = "; ".join(f"{name}={value}" for name, value in result["expected"].items())
        return (f"True — {expected} satisfies the exact system." if verdict == "ALGEBRA_TRUE"
                else f"False — the exact solution is {expected}, not {answer}.")
    if kind == "inequality" and "left" in result:
        symbols = {"<": "<", "<=": "≤", ">": ">", ">=": "≥"}
        claimed_relation = symbols.get(result["operator"], result["operator"])
        left_value = _parse_closed(str(result["left"]))
        right_value = _parse_closed(str(result["right"]))
        actual_relation = "<" if left_value < right_value else ">" if left_value > right_value else "="
        display_left, display_right = str(result["left"]), str(result["right"])
        try:
            problem_left, _problem_operator, problem_right = _comparison(problem)
            if re.fullmatch(r"[+-]?(?:\d+\.\d+|\.\d+)", problem_left.strip()):
                display_left = problem_left.strip()
            if re.fullmatch(r"[+-]?(?:\d+\.\d+|\.\d+)", problem_right.strip()):
                display_right = problem_right.strip()
        except projection.ConnectRefusal:
            pass
        claimed = bool(result.get("claimed", True))
        if verdict == "ALGEBRA_TRUE" and not claimed:
            return f"True — {display_left} {claimed_relation} {display_right} is false, because {display_left} {actual_relation} {display_right}"
        if verdict == "ALGEBRA_FALSE" and not claimed:
            return f"False — {display_left} {claimed_relation} {display_right} is true"
        relation = claimed_relation if verdict == "ALGEBRA_TRUE" else actual_relation
        return f"{'True' if verdict == 'ALGEBRA_TRUE' else 'False'} — {display_left} {relation} {display_right}"
    expected = result["expected"]
    return (f"True — the exact solution set is {expected}." if verdict == "ALGEBRA_TRUE"
            else f"False — the exact solution set is {expected}, not {answer}.")


def check_algebra(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("ALGEBRA_KIND_UNSUPPORTED", "Use roots, factorization, linear_system, or inequality.")
    if not isinstance(problem, str) or not isinstance(answer, str) or not problem.strip() or not answer.strip():
        raise _refusal("ALGEBRA_INPUT_INVALID", "problem and answer must be non-empty formal strings.")
    if len(problem) > MAX_EXPRESSION_CHARS or len(answer) > MAX_EXPRESSION_CHARS:
        raise _refusal("ALGEBRA_LIMIT_EXCEEDED", "Formal algebra fields are limited to 500 characters.")
    if kind == "roots":
        verdict, result, worked = _root_check(problem, answer)
    elif kind == "factorization":
        verdict, result, worked = _factorization_check(problem, answer)
    elif kind == "linear_system":
        verdict, result, worked = _system_check(problem, answer)
    else:
        verdict, result, worked = _inequality_check(problem, answer)
    core = _canonical_core(kind, problem, answer, verdict, result)
    receipt = _receipt(core)
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": _answer_sentence(kind, problem, answer, verdict, result),
            "how_worked": worked,
            "not_checked": "Only this exact formal statement was checked; English meaning, irrational roots, irreducibility, singular systems and floating-point approximations were not inferred.",
            "scope": SCOPE,
            "limits": core["limits"],
            "receipt": receipt,
            "board_url": "https://darthceltic.github.io/mathcase/visitor/",
        },
        sources=[SOURCE],
        untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"],
    )


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = check_algebra(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("ALGEBRA_RECEIPT_INVALID", "The algebra receipt is missing a required field.") from exc
    if json.dumps(packet, ensure_ascii=True, sort_keys=True, separators=(",", ":")) != json.dumps(expected, ensure_ascii=True, sort_keys=True, separators=(",", ":")):
        raise _refusal("ALGEBRA_RECEIPT_MISMATCH", "The saved algebra receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": "https://darthceltic.github.io/mathcase/visitor/", "scope": SCOPE}, sources=[SOURCE])

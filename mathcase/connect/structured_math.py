"""Exact structured mathematics for the Rung 1 MCP door.

The caller supplies a small formal notation.  This module intentionally does
not interpret English: the trusted path is tokenisation, exact rational
arithmetic and canonical polynomial/rational-function comparison.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import itertools
import json
import math
import re
from typing import Any

from mathcase.connect import projection


CASE_ID = "structured-math"
SCHEMA = "mathcase-structured-math-v1"
INTERPRETATION_VERSION = "structured-rational-polynomial-v1"
SOURCE = "mathcase/connect/structured_math.py"
SCOPE = (
    "Exact fractions, polynomials and rational functions over the rationals; "
    "evaluate is closed-expression arithmetic, while identity and simplify "
    "compare formal expressions without an English interpretation."
)
MAX_EXPRESSION_CHARS = 500
MAX_TOKENS = 200
MAX_VARIABLES = 6
MAX_DEGREE = 12
MAX_COMPONENT = 10**30
MAX_WITNESS_VALUES = 10


@dataclass(frozen=True)
class _Token:
    kind: str
    value: str


@dataclass(frozen=True)
class _Poly:
    terms: dict[tuple[str, ...], Fraction]


@dataclass(frozen=True)
class _Rational:
    numerator: _Poly
    denominator: _Poly


_TOKEN = re.compile(r"\s*(?:(?P<number>(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))|(?P<name>[A-Za-z][A-Za-z0-9_]*)|(?P<op>[+\-*/^()]))")
_VALUES = (
    Fraction(-2), Fraction(-1), Fraction(0), Fraction(1), Fraction(2),
    Fraction(3), Fraction(-1, 2), Fraction(1, 2), Fraction(-3, 2), Fraction(3, 2),
)


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _check_fraction_size(value: Fraction) -> Fraction:
    if abs(value.numerator) > MAX_COMPONENT or value.denominator > MAX_COMPONENT:
        raise _refusal("STRUCTURED_LIMIT_EXCEEDED", "Exact coefficients must stay within the declared rational size limit.")
    return value


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _zero() -> _Poly:
    return _Poly({})


def _constant(value: Fraction | int) -> _Poly:
    fraction = _check_fraction_size(Fraction(value))
    return _Poly({(): fraction}) if fraction else _zero()


def _variable(name: str) -> _Poly:
    return _Poly({(name,): Fraction(1)})


def _trim(terms: dict[tuple[str, ...], Fraction]) -> _Poly:
    result: dict[tuple[str, ...], Fraction] = {}
    for monomial, coefficient in terms.items():
        coefficient = _check_fraction_size(coefficient)
        if coefficient:
            if len(monomial) > MAX_DEGREE:
                raise _refusal("STRUCTURED_LIMIT_EXCEEDED", "Polynomial degree must be at most 12.")
            result[tuple(sorted(monomial))] = coefficient
    return _Poly(result)


def _add(left: _Poly, right: _Poly) -> _Poly:
    terms = dict(left.terms)
    for monomial, coefficient in right.terms.items():
        terms[monomial] = terms.get(monomial, Fraction(0)) + coefficient
    return _trim(terms)


def _neg(value: _Poly) -> _Poly:
    return _trim({monomial: -coefficient for monomial, coefficient in value.terms.items()})


def _sub(left: _Poly, right: _Poly) -> _Poly:
    return _add(left, _neg(right))


def _mul(left: _Poly, right: _Poly) -> _Poly:
    terms: dict[tuple[str, ...], Fraction] = {}
    for left_monomial, left_coefficient in left.terms.items():
        for right_monomial, right_coefficient in right.terms.items():
            monomial = tuple(sorted((*left_monomial, *right_monomial)))
            if len(monomial) > MAX_DEGREE:
                raise _refusal("STRUCTURED_LIMIT_EXCEEDED", "Polynomial degree must be at most 12.")
            terms[monomial] = terms.get(monomial, Fraction(0)) + left_coefficient * right_coefficient
    return _trim(terms)


def _pow(value: _Poly, exponent: int) -> _Poly:
    if exponent < 0 or exponent > MAX_DEGREE:
        raise _refusal("STRUCTURED_LIMIT_EXCEEDED", "Polynomial exponents must be between 0 and 12.")
    result = _constant(1)
    for _ in range(exponent):
        result = _mul(result, value)
    return result


# While a typed expression is being parsed, every divisor that contains a variable
# is kept here, as typed.  The parser cancels nothing, but the typed form is what
# says where the expression has a value: x/x is not defined at 0 although it equals 1.
_DIVISORS: ContextVar[list[_Poly] | None] = ContextVar("mathcase_structured_divisors", default=None)


def _divide(left: _Rational, right: _Rational) -> _Rational:
    if not right.numerator.terms:
        raise _refusal("STRUCTURED_DIVISION_BY_ZERO", "Division by zero is undefined in the structured notation.")
    divisors = _DIVISORS.get()
    if divisors is not None and any(monomial for monomial in right.numerator.terms):
        divisors.append(right.numerator)
    return _Rational(_mul(left.numerator, right.denominator), _mul(left.denominator, right.numerator))


class _Parser:
    def __init__(self, text: str):
        if not isinstance(text, str) or not text.strip():
            raise _refusal("STRUCTURED_NOTATION_INVALID", "Give one non-empty formal expression.")
        if len(text) > MAX_EXPRESSION_CHARS:
            raise _refusal("STRUCTURED_LIMIT_EXCEEDED", "Each formal expression is limited to 500 characters.")
        self.tokens = self._tokenize(text)
        self.index = 0

    @staticmethod
    def _tokenize(text: str) -> list[_Token]:
        tokens: list[_Token] = []
        position = 0
        while position < len(text):
            if not text[position:].strip():
                break
            match = _TOKEN.match(text, position)
            if not match:
                raise _refusal("STRUCTURED_NOTATION_INVALID", "Use integers, fractions, variables, parentheses and + - * / ^.")
            tokens.append(_Token("number" if match.group("number") else "name" if match.group("name") else "op", match.group(0).strip()))
            position = match.end()
        if len(tokens) > MAX_TOKENS:
            raise _refusal("STRUCTURED_LIMIT_EXCEEDED", "A formal expression may contain at most 200 tokens.")
        tokens.append(_Token("end", ""))
        return tokens

    def _peek(self, value: str | None = None) -> _Token:
        token = self.tokens[self.index]
        if value is not None and token.value != value:
            raise _refusal("STRUCTURED_NOTATION_INVALID", f"Expected '{value}' in the formal expression.")
        return token

    def _take(self, value: str | None = None) -> _Token:
        token = self._peek(value)
        self.index += 1
        return token

    def parse(self) -> _Rational:
        result = self._parse_expression()
        if self._peek().kind != "end":
            raise _refusal("STRUCTURED_NOTATION_INVALID", "Implicit multiplication is not allowed; write '*' explicitly.")
        return result

    def _parse_expression(self) -> _Rational:
        result = self._parse_term()
        while self._peek().value in {"+", "-"}:
            operator = self._take().value
            right = self._parse_term()
            if operator == "+":
                result = _Rational(_add(_mul(result.numerator, right.denominator), _mul(right.numerator, result.denominator)), _mul(result.denominator, right.denominator))
            else:
                result = _Rational(_sub(_mul(result.numerator, right.denominator), _mul(right.numerator, result.denominator)), _mul(result.denominator, right.denominator))
        return result

    def _parse_term(self) -> _Rational:
        result = self._parse_unary()
        while self._peek().value in {"*", "/"}:
            operator = self._take().value
            right = self._parse_unary()
            if operator == "*":
                result = _Rational(_mul(result.numerator, right.numerator), _mul(result.denominator, right.denominator))
            else:
                result = _divide(result, right)
        return result

    def _parse_unary(self) -> _Rational:
        if self._peek().value in {"+", "-"}:
            negative = self._take().value == "-"
            result = self._parse_unary()
            return _Rational(_neg(result.numerator) if negative else result.numerator, result.denominator)
        return self._parse_power()

    def _parse_power(self) -> _Rational:
        result = self._parse_primary()
        if self._peek().value == "^":
            self._take("^")
            sign = -1 if self._peek().value == "-" else 1
            if self._peek().value in {"+", "-"}:
                self._take()
            token = self._take()
            if token.kind != "number" or not re.fullmatch(r"[0-9]+", token.value):
                raise _refusal("STRUCTURED_NOTATION_INVALID", "Exponents must be integer literals.")
            exponent = sign * int(token.value)
            if exponent < 0:
                raise _refusal("STRUCTURED_NOTATION_INVALID", "Negative polynomial exponents are not supported; use division.")
            result = _Rational(_pow(result.numerator, exponent), _pow(result.denominator, exponent))
            if self._peek().value == "^":
                raise _refusal("STRUCTURED_NOTATION_INVALID", "Only one exponent may follow a factor.")
        return result

    def _parse_primary(self) -> _Rational:
        token = self._take()
        if token.kind == "number":
            try:
                value = _check_fraction_size(Fraction(token.value))
            except (ValueError, ZeroDivisionError) as exc:
                raise _refusal("STRUCTURED_NOTATION_INVALID", "The numeric literal is not an exact fraction.") from exc
            return _Rational(_constant(value), _constant(1))
        if token.kind == "name":
            return _Rational(_variable(token.value), _constant(1))
        if token.value == "(":
            result = self._parse_expression()
            self._take(")")
            return result
        raise _refusal("STRUCTURED_NOTATION_INVALID", "Expected a number, variable or parenthesized expression.")


def _parse(text: str) -> _Rational:
    return _Parser(text).parse()


def _parse_with_divisors(text: str) -> tuple[_Rational, list[_Poly]]:
    divisors: list[_Poly] = []
    token = _DIVISORS.set(divisors)
    try:
        return _Parser(text).parse(), divisors
    finally:
        _DIVISORS.reset(token)


_ROOT_SEARCH_LIMIT = 10**9
_ROOT_SEARCH_PAIRS = 20000  # candidate roots tried at most; beyond it the divisor is stated as a polynomial


def _divisors_of(number: int) -> list[int]:
    found: set[int] = set()
    for candidate in range(1, math.isqrt(number) + 1):
        if number % candidate == 0:
            found.update((candidate, number // candidate))
    return sorted(found)


def _poly_text(poly: _Poly) -> str:
    pieces: list[tuple[bool, str]] = []
    for monomial, coefficient in sorted(poly.terms.items(), key=lambda item: (-len(item[0]), item[0])):
        powers: dict[str, int] = {}
        for name in monomial:
            powers[name] = powers.get(name, 0) + 1
        body = "*".join(name if power == 1 else f"{name}^{power}" for name, power in sorted(powers.items()))
        magnitude = abs(coefficient)
        if not body:
            text = _fraction_text(magnitude)
        else:
            text = body if magnitude == 1 else f"{_fraction_text(magnitude)}*{body}"
        pieces.append((coefficient < 0, text))
    if not pieces:
        return "0"
    out = ("-" if pieces[0][0] else "") + pieces[0][1]
    for negative, text in pieces[1:]:
        out += (" - " if negative else " + ") + text
    return out


def _has_no_real_root(divisor: _Poly) -> bool:
    """True for a one-variable divisor that is never 0 for a real value, such as x^2 + 1."""
    from mathcase.connect import calculus_structured

    coefficients: dict[int, Fraction] = {}
    for monomial, coefficient in divisor.terms.items():
        coefficients[len(monomial)] = coefficients.get(len(monomial), Fraction(0)) + coefficient
    coefficients = {degree: value for degree, value in coefficients.items() if value}
    return bool(coefficients) and calculus_structured._no_real_roots(coefficients)


def _excluded_values(divisors: list[_Poly]) -> list[str]:
    """Plain statements such as ``x ≠ 0`` for every typed divisor, without repeats."""
    statements: list[str] = []
    seen: set[str] = set()

    def add(text: str) -> None:
        if text not in seen:
            seen.add(text)
            statements.append(text)

    for divisor in divisors:
        names = sorted(_variables(divisor))
        degrees: dict[int, Fraction] | None = {} if len(names) == 1 else None
        if degrees is not None and _has_no_real_root(divisor):
            continue  # such as x^2 + 1: it excludes nothing, so it is not a restriction
        if degrees is not None:
            for monomial, coefficient in divisor.terms.items():
                degrees[len(monomial)] = degrees.get(len(monomial), Fraction(0)) + coefficient
        if degrees is None:
            add(f"{_poly_text(divisor)} ≠ 0")
            continue
        name = names[0]
        lowest = min(degrees)
        if lowest > 0:
            add(f"{name} ≠ 0")
        shifted = {degree - lowest: coefficient for degree, coefficient in degrees.items()}
        top = max(shifted)
        scale = math.lcm(*(coefficient.denominator for coefficient in shifted.values()))
        integers = {degree: int(coefficient * scale) for degree, coefficient in shifted.items()}
        constant, leading = abs(integers[0]), abs(integers[top])
        roots: list[Fraction] = []
        if top >= 1 and constant <= _ROOT_SEARCH_LIMIT and leading <= _ROOT_SEARCH_LIMIT:
            tops, bottoms = _divisors_of(constant), _divisors_of(leading)
            if len(tops) * len(bottoms) <= _ROOT_SEARCH_PAIRS:
                for p in tops:
                    for q in bottoms:
                        for candidate in (Fraction(p, q), Fraction(-p, q)):
                            if candidate not in roots and sum(Fraction(c) * candidate**d for d, c in integers.items()) == 0:
                                roots.append(candidate)
        remainder = {degree: Fraction(coefficient) for degree, coefficient in integers.items()}
        for root in sorted(roots):
            add(f"{name} ≠ {_fraction_text(root)}")
            while len(remainder) > 1 or remainder.get(0, 0) != 0:
                high = max(remainder)
                if high == 0:
                    break
                quotient = {}
                carry = Fraction(0)
                for degree in range(high, -1, -1):
                    carry = remainder.get(degree, Fraction(0)) + carry * root
                    if degree > 0:
                        quotient[degree - 1] = carry
                if carry != 0:
                    break
                remainder = {degree: value for degree, value in quotient.items()}
        high = max(remainder) if remainder else 0
        if high >= 1:
            if high == 2:
                a, b, c = remainder.get(2, Fraction(0)), remainder.get(1, Fraction(0)), remainder.get(0, Fraction(0))
                if b * b - 4 * a * c < 0:
                    continue  # no real value makes it zero
            rest = _Poly({tuple([name] * degree): value for degree, value in remainder.items() if value})
            add(f"{_poly_text(rest)} ≠ 0")
    return statements


def _variables(value: _Poly) -> set[str]:
    return {name for monomial in value.terms for name in monomial}


def _all_variables(value: _Rational) -> set[str]:
    return _variables(value.numerator) | _variables(value.denominator)


def _evaluate_poly(poly: _Poly, assignment: dict[str, Fraction]) -> Fraction:
    total = Fraction(0)
    for monomial, coefficient in poly.terms.items():
        term = coefficient
        for variable in monomial:
            term *= assignment[variable]
        total += term
    return total


def _evaluate_rational(value: _Rational, assignment: dict[str, Fraction]) -> Fraction:
    denominator = _evaluate_poly(value.denominator, assignment)
    if denominator == 0:
        raise ZeroDivisionError
    return _check_fraction_size(_evaluate_poly(value.numerator, assignment) / denominator)


def _poly_json(poly: _Poly) -> list[dict[str, Any]]:
    return [
        {"monomial": list(monomial), "coefficient": _fraction_text(coefficient)}
        for monomial, coefficient in sorted(poly.terms.items(), key=lambda item: (len(item[0]), item[0]))
    ]


def _rational_json(value: _Rational) -> dict[str, Any]:
    return {"numerator": _poly_json(value.numerator), "denominator": _poly_json(value.denominator)}


def _format_assignment(assignment: dict[str, Fraction]) -> str:
    return ", ".join(f"{name} = {_fraction_text(value)}" for name, value in assignment.items())


def _find_witness(left: _Rational, right: _Rational, names: list[str]) -> dict[str, Any] | None:
    for values in itertools.product(_VALUES, repeat=len(names)):
        assignment = dict(zip(names, values))
        try:
            left_value = _evaluate_rational(left, assignment)
            right_value = _evaluate_rational(right, assignment)
        except ZeroDivisionError:
            continue
        if left_value != right_value:
            return {
                "assignment": {name: _fraction_text(value) for name, value in assignment.items()},
                "left": _fraction_text(left_value),
                "right": _fraction_text(right_value),
            }
    return None


def _canonical_core(kind: str, problem: str, answer: str, left: _Rational, right: _Rational, verdict: str, result: dict[str, Any]) -> dict[str, Any]:
    variables = sorted(_all_variables(left) | _all_variables(right))
    return {
        "schema": SCHEMA,
        "interpretation_version": INTERPRETATION_VERSION,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": problem,
        "answer": answer,
        "variables": variables,
        "canonical_problem": _rational_json(left),
        "canonical_answer": _rational_json(right),
        "verdict": verdict,
        "result": result,
        "scope": SCOPE,
        "limits": {
            "expression_characters": MAX_EXPRESSION_CHARS,
            "tokens": MAX_TOKENS,
            "variables": MAX_VARIABLES,
            "degree": MAX_DEGREE,
            "witness_values": MAX_WITNESS_VALUES,
        },
    }


def _receipt(core: dict[str, Any]) -> dict[str, Any]:
    canonical = json.dumps(core, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {**core, "receipt_sha256": hashlib.sha256(canonical).hexdigest()}


def _answer_sentence(kind: str, problem: str, answer: str, verdict: str, result: dict[str, Any], excluded: list[str] | None = None) -> str:
    if kind == "evaluate":
        computed = result["computed"]
        return f"True — {problem} = {answer}" if verdict == "STRUCTURED_TRUE" else f"False — {problem} = {computed}, not {answer}"
    if verdict == "STRUCTURED_TRUE_ON_SMALLER_DOMAIN":
        where = ", ".join(result.get("restriction", []))
        return f"True for {where} only — {problem} = {answer} wherever both sides are defined, but the two sides are not defined for the same values of the variable"
    if verdict == "STRUCTURED_TRUE":
        if excluded:
            return f"True — {problem} = {answer} wherever both sides are defined ({', '.join(excluded)})"
        return f"True — {problem} = {answer} for all rational variables"
    witness = result.get("witness")
    if witness:
        assignment = ", ".join(f"{key} = {value}" for key, value in witness["assignment"].items())
        return f"False — {problem} ≠ {answer} at {assignment} ({witness['left']} ≠ {witness['right']})"
    return f"I could not find a bounded rational witness that distinguishes {problem} and {answer}."


_LINEAR_KINDS = {"linear_system", "linear_systems", "linear_solve"}
_LINEAR_ALIAS_NOTE = (
    "{alias} is an alias, kept for one release, for linear_system, the one kind to ask a linear system with; "
    "the checker and the receipt are unchanged."
)


def _linear_target(problem: str) -> str:
    """Which exact checker a linear_system problem belongs to, from its written form."""
    text = problem.strip() if isinstance(problem, str) else ""
    if not text.startswith("{"):
        return "linear_system"
    try:
        shape = json.loads(text)
    except ValueError:
        shape = None
    if isinstance(shape, dict) and "matrix" in shape:
        return "linear_systems"
    if isinstance(shape, dict) and "A" in shape:
        return "linear_solve"
    raise _refusal(
        "STRUCTURED_INPUT_INVALID",
        'A linear_system problem is either equations such as "x+y=5; x-y=1", or JSON with "matrix" and "rhs", or JSON with "A" and "b".',
    )


def _check_linear(kind: str, problem: str, answer: str) -> dict[str, Any]:
    target = _linear_target(problem) if kind == "linear_system" else kind
    if target == "linear_system":
        from mathcase.connect import algebra
        result = algebra.check_algebra("linear_system", problem, answer)
    elif target == "linear_systems":
        from mathcase.connect import linear_systems
        result = linear_systems.check_linear_systems("linear_systems", problem, answer)
    else:
        from mathcase.connect import matrices
        result = matrices.check_matrices("linear_solve", problem, answer)
    data = result["data"]
    data["canonical_kind"] = "linear_system"
    if kind != "linear_system":
        data["kind_note"] = _LINEAR_ALIAS_NOTE.format(alias=kind)
    elif target != "linear_system":
        data["checked_by_kind"] = target
    return result


def check_math(kind: str, problem: str, answer: str) -> dict[str, Any]:
    """Check evaluate, identity or simplify in the structured exact grammar."""
    if kind in _LINEAR_KINDS:
        return _check_linear(kind, problem, answer)
    if kind in {"roots", "factorization", "inequality"}:
        # Lazy import keeps the Rung 1 parser independent while letting the
        # shared MCP door carry the Rung 2 receipt schema.
        from mathcase.connect import algebra
        return algebra.check_algebra(kind, problem, answer)
    if kind in {
        "gcd", "lcm", "modular", "modular_inverse", "congruences", "divisibility",
        "primality", "integer_factorization", "base_conversion", "factorial",
        "choose", "permutations", "sequence_sum", "sequence_term", "idoneal", "robin", "prime_count",
    }:
        from mathcase.connect import number_theory
        return number_theory.check_number_theory(kind, problem, answer)
    if kind in {"recurrence_term", "recurrence_sum"}:
        from mathcase.connect import sequences_series
        return sequences_series.check_sequences(kind, problem, answer)
    if kind in {"derivative", "antiderivative", "definite_integral", "limit", "tangent_line"}:
        from mathcase.connect import calculus_structured
        return calculus_structured.check_calculus(kind, problem, answer)
    if kind in {"matrix_sum", "matrix_product", "determinant", "matrix_inverse", "linear_solve", "matrix_rank", "eigenpair"}:
        from mathcase.connect import matrices
        return matrices.check_matrices(kind, problem, answer)
    from mathcase.connect import statistics_probability
    if kind in statistics_probability.KINDS:
        return statistics_probability.check_statistics(kind, problem, answer)
    if kind in {
        "circle_area", "circle_circumference", "rectangle_area", "rectangle_perimeter",
        "triangle_area", "cube_volume", "pythagoras", "distance", "slope", "midpoint",
        "line_through_points", "unit_conversion",
    }:
        from mathcase.connect import geometry_units
        return geometry_units.check_geometry(kind, problem, answer)
    if kind in {"ratio_simplify", "ratio_equal", "proportion", "unit_rate", "percent_change", "simple_interest"}:
        from mathcase.connect import ratios_rates
        return ratios_rates.check_ratios(kind, problem, answer)
    if kind == "linear_systems":
        from mathcase.connect import linear_systems
        return linear_systems.check_linear_systems(kind, problem, answer)
    if kind in {"power", "root", "log", "power_identity"}:
        from mathcase.connect import exponents_roots
        return exponents_roots.check_exponents(kind, problem, answer)
    if kind in {"sin", "cos", "tan"}:
        from mathcase.connect import trigonometry
        return trigonometry.check_trigonometry(kind, problem, answer)
    if kind in {
        "complex_add", "complex_subtract", "complex_multiply", "complex_divide",
        "complex_conjugate", "complex_modulus_squared",
    }:
        from mathcase.connect import complex_numbers
        return complex_numbers.check_complex(kind, problem, answer)
    if kind == "finite_claim":
        from mathcase.connect import finite_claims
        return finite_claims.check_finite(kind, problem, answer)
    if kind not in {"evaluate", "identity", "simplify"}:
        raise _refusal("STRUCTURED_KIND_UNSUPPORTED", "Use one of the documented exact algebra, number, calculus, trigonometry or complex kinds.")
    if not isinstance(problem, str) or not isinstance(answer, str):
        raise _refusal("STRUCTURED_INPUT_INVALID", "problem and answer must be formal-expression strings.")
    left, left_divisors = _parse_with_divisors(problem)
    right, right_divisors = _parse_with_divisors(answer)
    # Each divisor list is built once: the same statements serve the verdict, the receipt and the sentence.
    left_excluded = _excluded_values(left_divisors) if kind != "evaluate" else []
    right_excluded = _excluded_values(right_divisors) if kind != "evaluate" else []
    excluded_all = list(dict.fromkeys(left_excluded + right_excluded))
    variables = sorted(_all_variables(left) | _all_variables(right))
    if len(variables) > MAX_VARIABLES:
        raise _refusal("STRUCTURED_LIMIT_EXCEEDED", "A check supports at most six variables.")
    if kind == "evaluate" and variables:
        raise _refusal("STRUCTURED_EVALUATE_VARIABLES_UNSUPPORTED", "evaluate requires closed expressions; use identity or simplify for variables.")

    if kind == "evaluate":
        try:
            computed = _evaluate_rational(left, {})
            claimed = _evaluate_rational(right, {})
        except ZeroDivisionError as exc:
            raise _refusal("STRUCTURED_DIVISION_BY_ZERO", "A denominator evaluates to zero.") from exc
        verdict = "STRUCTURED_TRUE" if computed == claimed else "STRUCTURED_FALSE"
        result = {"computed": _fraction_text(computed), "claimed": _fraction_text(claimed)}
        worked = [
            "Parsed both closed expressions as exact rational arithmetic.",
            f"Computed the problem as {_fraction_text(computed)}.",
            f"Compared it with the claimed value {_fraction_text(claimed)}.",
        ]
    else:
        cross_difference = _sub(_mul(left.numerator, right.denominator), _mul(right.numerator, left.denominator))
        if not cross_difference.terms:
            verdict = "STRUCTURED_TRUE"
            result = {"canonical_difference": _poly_json(cross_difference)}
            if set(left_excluded) != set(right_excluded):
                # One side is defined where the other is not: the sides agree only where both are defined.
                verdict = "STRUCTURED_TRUE_ON_SMALLER_DOMAIN"
                result["restriction"] = excluded_all
            worked = [
                "Parsed both expressions over the rationals.",
                "Expanded them to canonical numerator/denominator forms.",
                "Cross-multiplied denominators and obtained zero difference.",
            ]
        else:
            witness = _find_witness(left, right, variables)
            if witness is None:
                raise _refusal("STRUCTURED_IDENTITY_INCONCLUSIVE", "The bounded rational witness search found no distinguishing point; the checker declines.")
            verdict = "STRUCTURED_FALSE"
            result = {"witness": witness, "canonical_difference": _poly_json(cross_difference)}
            worked = [
                "Parsed both expressions over the rationals.",
                "Expanded them and cross-multiplied denominators.",
                f"Found the exact rational witness {_format_assignment({name: Fraction(value) for name, value in witness['assignment'].items()})}.",
            ]

    core = _canonical_core(kind, problem, answer, left, right, verdict, result)
    receipt = _receipt(core)
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": _answer_sentence(kind, problem, answer, verdict, result, excluded_all if kind != "evaluate" else None),
            "how_worked": worked,
            "not_checked": "Only this exact formal statement was checked; no English meaning, floating-point approximation, or broader theorem was inferred.",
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
        expected = projection.replay_receipt(
            packet,
            lambda: check_math(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"],
            "STRUCTURED_RECEIPT_MISMATCH",
            "The saved structured receipt differs from exact recomputation.",
        )
    except KeyError as exc:
        raise _refusal("STRUCTURED_RECEIPT_INVALID", "The structured receipt is missing a required field.") from exc
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": "https://darthceltic.github.io/mathcase/visitor/", "scope": SCOPE}, sources=[SOURCE])



def excluded_values_for_x(polys: list[dict[int, Fraction]]) -> list[str]:
    """The same plain statements (``x ≠ 0``) for divisors given as ascending coefficient maps in x."""
    return _excluded_values([
        _Poly({tuple("x" for _ in range(degree)): coefficient for degree, coefficient in poly.items() if coefficient})
        for poly in polys
    ])

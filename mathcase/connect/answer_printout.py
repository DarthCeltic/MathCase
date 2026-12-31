"""MCP chat printouts and the safe answer card shared by MathCase tools."""

from __future__ import annotations

import json
from collections.abc import Callable
from functools import wraps
from pathlib import Path
import re
from fractions import Fraction
from math import gcd, isqrt
from typing import Any

from mathcase.connect import (
    calculus_structured, guided_loop, integer_factors, number_theory, prime_sqrt2, projection, registered_replay, registry,
)
from mathcase.connect.exponents_roots import _power_base_text
from mathcase.connect.number_theory import checked_line

import pydantic_core
from mcp.types import CallToolResult, TextContent


ANSWER_APP_URI = "ui://mathcase/answer-printout-v1.html"
ANSWER_APP_HTML_PATH = Path(__file__).with_name("answer_app.html")
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
EVIDENCE_INDEX_URL = "https://darthceltic.github.io/mathcase/results-index.html"
ANSWER_TOOL_NAMES = {"mathcase_plain_question", "mathcase_check_math", "mathcase_check_case", "mathcase_check_fraction"}
_CONCRETE_VERDICTS = {"CONCRETE_COMPUTED", "CONCRETE_TRUE", "CONCRETE_FALSE"}
# Printed only when nothing was verified or computed: refused, not checked, or a value not known here.
_NOT_CERTIFIED = "MathCase did not certify an answer."
_COMPUTED_PREFIX = "Computed; no claimed value was compared. "
_REPLAY_PREFIX = "The receipt was replayed and matched. "
_REPLAY_STATUSES = {"REPLAY_MATCH", "ADAPTER_REPLAY_MATCH", "REGISTERED_REPLAY_MATCH"}
# What each verdict a receipt can record means. A verdict that is not listed is never described.
_CHECKED_FAMILIES = (
    "ALGEBRA", "ARITHMETIC", "CALCULUS", "COMPLEX", "CONCRETE", "EXPONENT", "FINITE", "GEOMETRY",
    "LINEAR_SYSTEM", "MATRIX", "NUMBER", "RATIO", "SEQUENCE", "STATISTICS", "STRUCTURED", "TRIG",
)
_VERDICT_WORDS = {
    **{f"{family}_TRUE": "the claim was found true" for family in _CHECKED_FAMILIES},
    **{f"{family}_FALSE": "the claim was found false" for family in _CHECKED_FAMILIES},
    **{name: "the claim was verified" for name in (
        "DERIVATIVE_VERIFIED", "PROBABILITY_VERIFIED", "MODEL_RELATION_VERIFIED", "IDENTITY_VERIFIED", "PARITY_VERIFIED")},
    **{name: "the claim was found false" for name in (
        "DERIVATIVE_FALSE", "PROBABILITY_FALSE", "MODEL_RELATION_FALSE", "IDENTITY_FALSE", "PARITY_CLAIM_FALSE", "FALSE")},
    **{name: "a value was computed" for name in (
        "SYMBOLIC_DERIVATIVE_VERIFIED", "KIT_ORDER_VERIFIED", "FINITE_COUNTS_VERIFIED", "MOTION_COMPUTED")},
    "TRUE": "the claim was found true",
    "CALCULUS_TRUE_ON_SMALLER_DOMAIN": "the claim was found true on a smaller domain",
    "STRUCTURED_TRUE_ON_SMALLER_DOMAIN": "the claim was found true on a smaller domain",
    "CONCRETE_COMPUTED": "computed; no claimed value was compared",
    "UNKNOWN": "the solver ran and did not decide",
    "MOTION_NO_MEETING": "no meeting was found under the stated reading",
    "PRIME": "the number was found prime",
    "COMPOSITE": "the number was found composite",
    "EXACT_RATIONAL_SOLUTIONS": "exact rational roots were found",
    "ONLY_ZERO_INTEGER_SOLUTION": "only the zero integer solution exists",
    "INCONCLUSIVE_MODULUS": "the modular test did not decide the equation",
    "VACUOUS_PREMISES_UNSAT": "the premises cannot all hold, so the conclusion was not tested",
    "RIGHT_ANGLE_EQUAL_DISTANCES": "a right angle with equal distances",
    "NOT_RIGHT_ANGLE": "not a right angle, so the theorem does not apply",
}


def _smallest_factorization(n: int) -> str:
    """Return a compact exact factorization for a bounded positive integer."""
    if n < 2:
        return str(n)
    factors: list[str] = []
    remainder = n
    divisor = 2
    while divisor * divisor <= remainder:
        while remainder % divisor == 0:
            factors.append(str(divisor))
            remainder //= divisor
        divisor += 1 if divisor == 2 else 2
    if remainder > 1:
        factors.append(str(remainder))
    return " × ".join(factors)


def _data(result: dict[str, Any]) -> dict[str, Any]:
    value = result.get("data")
    return value if isinstance(value, dict) else result


def _receipt(data: dict[str, Any]) -> dict[str, Any] | None:
    value = data.get("receipt")
    return value if isinstance(value, dict) else None


def answer_board_url(data: dict[str, Any]) -> str:
    """Link to supported evidence, or share only a question for a fresh check."""
    receipt = _receipt(data) or {}
    if receipt.get("schema") == registered_replay.SCHEMA:
        package_id = receipt.get("package_id")
        package = registry.get(package_id)
        if package is not None:
            readme = package.get("pointers", {}).get("readme", "")
            revision = registry.summary()["source_revision"]
            if isinstance(readme, str) and re.fullmatch(r"reproduction/[A-Za-z0-9_./-]+/README\.md", readme) and ".." not in readme.split("/") and re.fullmatch(r"[0-9a-f]{40}", revision):
                return f"https://github.com/DarthCeltic/MathCase/blob/{revision}/{readme}"
        return EVIDENCE_INDEX_URL
    existing = data.get("board_url")
    suffix = existing[len(BOARD_URL):] if isinstance(existing, str) and existing.startswith(BOARD_URL) else ""
    if suffix.startswith(("#pipeline=", "#fraction-receipt=", "?question=")) or re.fullmatch(r"[a-z0-9_-]+\.html(?:[?#].*)?", suffix):
        return existing
    if existing == BOARD_URL and _claim_too_long_for_a_link(data):
        return BOARD_URL
    question = _question_for_printout(data)
    if data.get("case_id") == "structured-number-theory" and data.get("kind") == "primality" and receipt.get("answer") in {"prime", "composite"}:
        question = f"Is {receipt.get('problem')} {receipt['answer']}?"
    if not question.strip() or len(question) > 4000:
        return EVIDENCE_INDEX_URL
    # This is the existing browser's question-only share protocol. No answer,
    # verdict, source target or receipt fingerprint is accepted from this URL.
    return projection.claim_share_url(BOARD_URL, question) or EVIDENCE_INDEX_URL


def _claim_too_long_for_a_link(data: dict[str, Any]) -> bool:
    claim = (data.get("pipeline") or {}).get("claim")
    return isinstance(claim, str) and projection.claim_share_url(BOARD_URL, claim) is None


def _answer_link_label(url: str) -> str:
    return "Open the MathCase board" if url.startswith(BOARD_URL) else "Open the package source and evidence"


def attach_answer_board_url(result: dict[str, Any]) -> dict[str, Any]:
    """Return a result with a supported evidence or question-recheck link."""
    data = result.get("data")
    if isinstance(data, dict):
        if projection.private_session():
            # Legacy typed tools require a string here. No URL is generated.
            data["board_url"] = ""
        else:
            data["board_url"] = answer_board_url(data)
    return result


def _pretty_expression(value: str) -> str:
    return (
        value.replace(" * ", " × ")
        .replace("*", " × ")
        .replace(" / ", " / ")
    ).replace("  ", " ").strip()


def _engine_expr(value: Any) -> tuple[Any, ...]:
    """Normalize the calculus engine's JSON-ish AST without parsing text."""
    if not isinstance(value, (list, tuple)) or not value:
        raise ValueError("missing engine expression")
    kind = value[0]
    if kind == "const":
        return ("const", value[1], value[2])
    if kind in {"var", "symbol"}:
        return (kind, value[1])
    if kind == "func":
        return ("func", value[1], _engine_expr(value[2]))
    if kind == "pow":
        return ("pow", _engine_expr(value[1]), int(value[2]))
    if kind in {"add", "mul"}:
        children = value[1] if len(value) == 2 and isinstance(value[1], (list, tuple)) else value[1:]
        return (kind, tuple(_engine_expr(item) for item in children))
    if kind == "div":
        return ("div", _engine_expr(value[1]), _engine_expr(value[2]))
    raise ValueError(f"unsupported engine expression kind: {kind!r}")


def _engine_expression_text(value: Any, fallback: str) -> str:
    try:
        formatted = calculus_structured._format(_engine_expr(value))
        # Keep every multiplication explicit in a rational/non-polynomial
        # fallback.  Removing stars would turn ``x * x`` into ``xx`` and can
        # glue a factor onto a power.  Normalize only additive negative
        # constants to a readable minus sign.
        formatted = re.sub(r"\+\s+-", "− ", formatted)
        formatted = re.sub(r"(?<![A-Za-z0-9])-(?=\d)", "−", formatted)
        return formatted
    except (TypeError, ValueError, IndexError, KeyError):
        return fallback


def _fraction_from_engine(expr: tuple[Any, ...]) -> Fraction | None:
    if expr[0] != "const":
        return None
    try:
        return Fraction(int(expr[1]), int(expr[2]))
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _monomial_from_engine(expr: tuple[Any, ...]) -> tuple[Fraction, int] | None:
    """Return (coefficient, power) for a single engine monomial."""
    if expr[0] == "const":
        value = _fraction_from_engine(expr)
        return (value, 0) if value is not None else None
    if expr[0] == "var" and expr[1] == "x":
        return Fraction(1), 1
    if expr[0] == "pow" and expr[1][0] == "var" and expr[1][1] == "x":
        exponent = int(expr[2])
        return (Fraction(1), exponent) if exponent >= 0 else None
    if expr[0] != "mul":
        return None
    coefficient = Fraction(1)
    power = 0
    for factor in expr[1]:
        part = _monomial_from_engine(factor)
        if part is None:
            return None
        factor_coefficient, factor_power = part
        if factor_power and power:
            return None
        coefficient *= factor_coefficient
        power += factor_power
    return coefficient, power


def _signed_fraction(value: Fraction) -> str:
    text = str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"
    return text.replace("-", "−")


def _monomial_text(coefficient: Fraction, power: int) -> str:
    magnitude = abs(coefficient)
    coefficient_text = _signed_fraction(magnitude)
    if power == 0:
        body = coefficient_text
    elif power == 1:
        body = "x" if magnitude == 1 else f"{coefficient_text}x"
    else:
        body = f"x^{power}" if magnitude == 1 else f"{coefficient_text}x^{power}"
    return ("−" if coefficient < 0 else "") + body


def _polynomial_monomial_text(coefficient: Fraction, power: int) -> str:
    """Render a collected polynomial term without ambiguous juxtaposition."""
    magnitude = abs(coefficient)
    coefficient_text = _signed_fraction(magnitude)
    if magnitude.denominator != 1:
        coefficient_text = f"({coefficient_text})"
    if power == 0:
        body = _signed_fraction(magnitude)
    elif power == 1:
        body = "x" if magnitude == 1 else f"{coefficient_text}x"
    else:
        body = f"x^{power}" if magnitude == 1 else f"{coefficient_text}x^{power}"
    return ("−" if coefficient < 0 else "") + body


def _polynomial_text(coefficients: dict[int, Fraction]) -> str:
    """Render an engine polynomial highest-power first with real minus signs."""
    pieces: list[str] = []
    for power in sorted(coefficients, reverse=True):
        coefficient = coefficients[power]
        if not coefficient:
            continue
        term = _polynomial_monomial_text(coefficient, power)
        if pieces and term.startswith("−"):
            pieces.append("− " + term[1:])
        elif pieces:
            pieces.append("+ " + term)
        else:
            pieces.append(term)
    return " ".join(pieces) or "0"


def _polynomial_power_rule_factor(coefficient: Fraction) -> str:
    """Format the coefficient factor in a power-rule line."""
    if coefficient == 1:
        return ""
    if coefficient.denominator == 1 and coefficient > 0:
        return str(coefficient.numerator)
    return f"({_signed_fraction(coefficient)})"


def _polynomial_working(parsed_problem: Any, derivative: Any) -> tuple[str, list[str]] | None:
    """Collect a polynomial from engine ASTs and explain each exact term."""
    try:
        expression = _engine_expr(parsed_problem)
        derivative_expr = _engine_expr(derivative)
        coefficients = calculus_structured._poly_exact(expression)
        derivative_coefficients = calculus_structured._poly_exact(derivative_expr)
    except Exception:
        return None
    lines: list[str] = []
    for power in sorted(coefficients, reverse=True):
        coefficient = coefficients[power]
        if not coefficient:
            continue
        original = _polynomial_monomial_text(coefficient, power)
        if power == 0:
            lines.append(f"d/dx ({original}) = 0.")
            continue
        derivative_coefficient = coefficient * power
        derivative_term = _polynomial_monomial_text(derivative_coefficient, power - 1)
        if power == 1:
            lines.append(f"d/dx ({original}) = {_signed_fraction(derivative_coefficient)}.")
        else:
            factor = _polynomial_power_rule_factor(coefficient)
            rule = f"{power}·x^({power}−1)" if not factor else f"{power}·{factor}·x^({power}−1)"
            lines.append(
                f"Power rule: d/dx ({original}) = {rule} = {derivative_term}."
            )
    return _polynomial_text(derivative_coefficients), lines


def _engine_working(parsed_problem: Any, derivative: Any, computed: str) -> list[str]:
    """Explain safe monomials; fall back to the engine's exact derivative."""
    try:
        expression = _engine_expr(parsed_problem)
        derivative_expr = _engine_expr(derivative)
        polynomial = _polynomial_working(expression, derivative_expr)
        if polynomial is not None:
            derivative_text, lines = polynomial
            lines.append(f"Combined exact derivative: {derivative_text}.")
            return lines
        terms = expression[1] if expression[0] == "add" else (expression,)
        lines: list[str] = []
        for term in terms:
            monomial = _monomial_from_engine(term)
            if monomial is None:
                return [f"Combined exact derivative: {_engine_expression_text(derivative, computed)}."]
            coefficient, power = monomial
            original = _monomial_text(coefficient, power)
            if power == 0:
                lines.append(f"d/dx ({original}) = 0.")
                continue
            derivative_coefficient = coefficient * power
            derivative_text = _monomial_text(derivative_coefficient, power - 1)
            if power == 1:
                lines.append(f"d/dx ({original}) = {_signed_fraction(derivative_coefficient)}.")
            else:
                derivative_text = _signed_fraction(derivative_coefficient) if power - 1 == 0 else (
                    ("x" if abs(derivative_coefficient) == 1 else _signed_fraction(derivative_coefficient) + "x")
                    if power - 1 == 1
                    else _monomial_text(derivative_coefficient, power - 1)
                )
                # Keep the explicit x^1 in a power-rule line: it shows the
                # exponent subtraction even when the combined result is x.
                if power - 1 == 1:
                    coefficient_text = "" if abs(derivative_coefficient) == 1 else _signed_fraction(derivative_coefficient)
                    derivative_text = ("−" if derivative_coefficient < 0 else "") + coefficient_text.replace("−", "") + "x^1"
                lines.append(
                    f"Power rule: d/dx ({original}) = {_signed_fraction(derivative_coefficient)}·x^({power}−1) = {derivative_text}."
                )
        if not lines:
            return [f"Combined exact derivative: {_engine_expression_text(derivative_expr, computed)}."]
        lines.append(f"Combined exact derivative: {_engine_expression_text(derivative_expr, computed)}.")
        return lines
    except (TypeError, ValueError, IndexError, KeyError, ZeroDivisionError):
        return [f"Combined exact derivative: {_engine_expression_text(derivative, computed)}."]


def _coefficient_working(coefficients: Any, derivative_coefficients: Any, computed: str) -> list[str]:
    """Explain the legacy coefficient receipt without parsing its question."""
    try:
        if not isinstance(coefficients, list) or not isinstance(derivative_coefficients, list):
            raise ValueError("missing coefficient lists")
        lines: list[str] = []
        for power, raw in enumerate(coefficients):
            coefficient = Fraction(int(raw))
            if coefficient == 0:
                continue
            original = _monomial_text(coefficient, power)
            if power == 0:
                lines.append(f"d/dx ({original}) = 0.")
                continue
            derivative_coefficient = coefficient * power
            if power == 1:
                lines.append(f"d/dx ({original}) = {_signed_fraction(derivative_coefficient)}.")
            else:
                coefficient_text = "" if abs(derivative_coefficient) == 1 else _signed_fraction(derivative_coefficient)
                derivative_text = ("−" if derivative_coefficient < 0 else "") + coefficient_text.replace("−", "") + f"x^{power - 1}"
                lines.append(
                    f"Power rule: d/dx ({original}) = {_signed_fraction(derivative_coefficient)}·x^({power}−1) = {derivative_text}."
                )
        lines.append(f"Combined exact derivative: {computed}.")
        return lines
    except (TypeError, ValueError, IndexError, KeyError, ZeroDivisionError):
        return [f"Combined exact derivative: {computed}."]


def _coefficient_expression(coefficients: Any, fallback: str) -> str:
    """Render the polynomial represented by a coefficient receipt."""
    try:
        if not isinstance(coefficients, list):
            raise ValueError("missing coefficient list")
        pieces: list[str] = []
        for power, raw in reversed(list(enumerate(coefficients))):
            coefficient = Fraction(int(raw))
            if coefficient == 0:
                continue
            term = _monomial_text(coefficient, power)
            if pieces and not term.startswith("−"):
                pieces.append("+ " + term)
            elif pieces and term.startswith("−"):
                pieces.append("− " + term[1:])
            else:
                pieces.append(term)
        return " ".join(pieces) or "0"
    except (TypeError, ValueError, IndexError, KeyError, ZeroDivisionError):
        return fallback


def _is_what_is_question(question: str) -> bool:
    stripped = question.strip().rstrip(" ?.! ")
    if re.match(r"^(?:what|how\s+much|calculate|compute|find)\b", stripped, re.IGNORECASE):
        return True
    # A bare numeric expression is an implicit “what is?” request.  Keep
    # yes/no and prose questions out of this path so they retain a verdict.
    if not stripped or re.match(r"^(?:is|are|does|do|can|will|should)\b", stripped, re.IGNORECASE):
        return False
    if not re.search(r"\d", stripped) or re.search(r"=|\b(?:equals?|equal\s+to)\b", stripped, re.IGNORECASE):
        return False
    return bool(re.fullmatch(r"[+\-0-9A-Za-z.,()*/^×x\s]+", stripped, re.IGNORECASE))


def _safe_claim_text(value: Any) -> str:
    """Make a caller claim readable without reinterpreting its mathematics."""
    text = str(value)
    text = re.sub(r"\+\s*-", "− ", text)
    return text


def _fraction_text(value: Any) -> str:
    if isinstance(value, dict) and {"numerator", "denominator"} <= set(value):
        numerator = str(value["numerator"])
        denominator = str(value["denominator"])
        return numerator if denominator == "1" else f"{numerator}/{denominator}"
    if isinstance(value, str) and re.fullmatch(r"[+-]?\d+\s*/\s*\d+", value.strip()):
        numerator, denominator = (part.strip() for part in value.split("/", 1))
        return numerator if denominator == "1" else f"{numerator}/{denominator}"
    return str(value)


def _integer_factorization_sentence(n: int, evidence: Any = None) -> str:
    if n <= 1:
        return "Primes are whole numbers greater than 1."
    if n > number_theory.MAX_ABS:
        # Beyond trial division: the working is the Miller certificate in the
        # receipt, never a divisor search.
        return number_theory.primality_work(n, evidence) if isinstance(evidence, dict) and "prime" in evidence else "This number was decided by Miller's test; see the receipt."
    factors = _smallest_factorization(n)
    if factors != str(n):
        return f"{n} = {factors}."
    return _trial_prime_sentence(n)


def _trial_prime_sentence(n: int) -> str:
    limit = isqrt(n)
    if limit < 2:
        return f"{n} has no divisor other than 1 and itself, so {n} is prime."
    return f"{n} has no divisor from 2 to {limit}, and {limit + 1} × {limit + 1} is more than {n}, so {n} is prime."


def _primality_process(evidence: Any = None) -> list[str]:
    """Describe the method recorded by this receipt, including legacy evidence."""
    if not isinstance(evidence, dict) or not evidence.get("method"):
        return ["Factored the integer by exact trial division.", "Ran the bounded primality checker."]
    method = evidence["method"]
    if method == number_theory.MERSENNE_METHOD:
        return ["Ran the exact Lucas–Lehmer test for the recorded Mersenne exponent."]
    if method == "algebraic factor":
        return ["Checked the composite exponent and its exact algebraic factor."]
    if method == "direct":
        return ["Checked the recorded small Mersenne value directly."]
    if method == "miller-strong-probable-prime-test":
        count = evidence["bases_tested"]
        steps = [f"Ran Miller's modular test for {count} recorded prime {'base' if count == 1 else 'bases'}."]
        if "witness" in evidence:
            steps.append(f"The recorded compositeness witness is base {evidence['witness']}; no hypothesis is needed.")
        elif "theorem" in evidence:
            steps.append(f"Used the finite bound in {number_theory.SORENSON_WEBSTER_CITATION}; no hypothesis is needed.")
        else:
            steps.append(f"Used the recorded base cutoff {evidence['base_bound']}. The test is exact if the generalized Riemann hypothesis for "
                         f"Dirichlet L-functions (Dirichlet-GRH) holds. {number_theory.GRH_RELEASE} "
                         f"The step from the hypothesis to the test is {number_theory.PRIMALITY_STEP}.")
            steps.append("The Riemann source audit checks pinned source identity; it does not replay any proof.")
        return steps
    return ["The receipt records the primality method; no trial-division run is claimed."]


def _concrete_working(operation: str, arguments: Any, result: Any, expected: Any, evidence: Any = None) -> list[str]:
    args = arguments if isinstance(arguments, dict) else {}
    result_text = _fraction_text(result)
    if operation == "percent":
        percent, amount = args.get("percent"), args.get("amount")
        return [f"{percent}% of {amount} = {percent}/100 × {amount} = {result_text}."]
    if operation == "mean":
        values = [str(item) for item in args.get("values", [])]
        if values:
            total = sum((Fraction(value) for value in values), Fraction(0))
            total_text = _fraction_text({"numerator": str(total.numerator), "denominator": str(total.denominator)})
            return [f"({' + '.join(values)}) ÷ {len(values)} = {total_text} ÷ {len(values)} = {result_text}."]
    if operation == "circle_area":
        radius = str(args.get("radius"))
        coefficient = _fraction_text(result.get("coefficient", result) if isinstance(result, dict) else result)
        return [f"Area = π × r² = π × {radius}² = {coefficient}π."]
    if operation == "rectangle_area":
        return [f"Area = {args.get('width')} × {args.get('height')} = {result_text}."]
    if operation == "triangle_area":
        return [f"Area = ½ × {args.get('base')} × {args.get('height')} = {result_text}."]
    if operation == "ratio_simplify":
        a, b = int(args.get("a")), int(args.get("b"))
        divisor = gcd(abs(a), abs(b))
        return [f"{a} ÷ {divisor} = {a // divisor} and {b} ÷ {divisor} = {b // divisor}, so {a}:{b} = {result.get('a')}:{result.get('b')}."]
    if operation == "gcd":
        a, b = abs(int(args.get("a"))), abs(int(args.get("b")))
        left, right = max(a, b), min(a, b)
        steps: list[str] = []
        while right:
            quotient, remainder = divmod(left, right)
            steps.append(f"{left} = {quotient} × {right} + {remainder}")
            left, right = right, remainder
        return ["; ".join(steps) + f"; so the gcd is {result}."]
    if operation == "lcm":
        a, b = int(args.get("a")), int(args.get("b"))
        divisor = gcd(abs(a), abs(b))
        return [f"{a} × {b} ÷ gcd({a}, {b}) = {a * b} ÷ {divisor} = {result}."]
    if operation == "factorial":
        n = int(args.get("n"))
        product = " × ".join(str(item) for item in range(n, 0, -1)) or "1"
        return [f"{product} = {result_text}."]
    if operation == "integer_sqrt":
        n = int(args.get("n"))
        return [f"{result_text} × {result_text} = {n}."]
    if operation == "is_divisible":
        n, divisor = int(args.get("n", args.get("a"))), int(args.get("divisor", args.get("b")))
        if n % divisor == 0:
            return [f"{n} = {divisor} × {n // divisor}."]
        return [f"{n} ÷ {divisor} has remainder {n % divisor}."]
    if operation in {"is_prime", "is_composite"}:
        return [_integer_factorization_sentence(int(args.get("n")), evidence)]
    if operation == "is_mersenne_prime" and isinstance(evidence, dict):
        return number_theory.mersenne_working(int(args["p"]), evidence)
    if operation == "prime_count" and isinstance(evidence, dict):
        return number_theory.prime_count_working(evidence, shown=number_theory._count_number_text(int(args["limit"])))
    if operation == "is_idoneal" and isinstance(evidence, dict):
        return number_theory.idoneal_working(int(args["n"]), evidence)
    if operation == "robin_inequality" and isinstance(evidence, dict):
        return number_theory.robin_working(int(args["n"]), evidence)
    return [f"{operation} was evaluated exactly, giving {result_text}."]


def _is_case_check(data: dict[str, Any]) -> bool:
    """A registered concrete check: it carries a verdict and receipt, and no answer sentence."""
    receipt = _receipt(data) or {}
    return (str(receipt.get("schema", "")).startswith("mathcase-bounded-concrete-math-")
            and data.get("verdict") in _CONCRETE_VERDICTS and "answer_sentence" not in data)


def _computed_value(operation: str, arguments: dict[str, Any], result: Any, receipt: dict[str, Any]) -> str:
    """What was computed, in the plain-question path's words where it has them."""
    evidence = receipt.get("evidence")
    if operation in {"is_prime", "is_composite"}:
        n = int(arguments["n"])
        if number_theory.rests_basis(receipt) == "cited":
            return number_theory.primality_sentence(n, evidence)
        return f"{n} is {'' if result else 'not '}{operation[3:]}."
    if operation == "is_mersenne_prime" and isinstance(evidence, dict):
        return number_theory.mersenne_sentence(int(arguments["p"]), evidence)
    if operation == "prime_count" and isinstance(evidence, dict):
        shown = number_theory._count_number_text(int(arguments["limit"]))
        return number_theory.prime_count_sentence(evidence, shown=shown, inclusive=arguments["inclusive"])
    if operation in {"gcd", "lcm"}:
        return f"{operation}({arguments['a']}, {arguments['b']}) = {result}."
    if operation == "choose":
        return f"{arguments['n']} choose {arguments['k']} = {result}."
    if operation == "circle_area":
        return f"{operation} = {_fraction_text(result['coefficient'])}π."
    if operation == "ratio_simplify":
        return f"{operation} = {result['a']}:{result['b']}."
    return f"{operation} = {_fraction_text(result)}."


_WHOLE = re.compile(r"-?[0-9]+")
_EXACT_NUMBER = re.compile(r"(?P<number>-?[0-9]+(?:\.[0-9]+|\s*/\s*[0-9]+)?)\s*(?P<pi>π|pi)?")
_EXACT_RATIO = re.compile(r"(-?[0-9]+)\s*:\s*(-?[0-9]+)")
_SAME_VALUE = (". The claimed value is the same value written another way; this check compares the written form, "
               "so it is marked false.")


def _is_whole(value: Any) -> bool:
    return type(value) is int or (isinstance(value, str) and _WHOLE.fullmatch(value) is not None)


def _is_fraction_record(value: Any) -> bool:
    return (isinstance(value, dict) and set(value) == {"numerator", "denominator"}
            and all(_is_whole(part) for part in value.values()) and str(value["denominator"]).strip("-0") != "")


def _literal(value: Any) -> str:
    """The recorded value as it stands."""
    if isinstance(value, str) and value.isprintable():
        return value
    if isinstance(value, (bool, int)):
        return str(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _plain_value(value: Any) -> str:
    """A fraction, ratio or coefficient-and-symbol record as the number it stands for.

    Only a structure understood completely is rewritten; anything else prints as recorded.
    """
    if _is_fraction_record(value):
        return _fraction_text(value)
    if isinstance(value, dict) and set(value) == {"a", "b"} and all(map(_is_whole, value.values())):
        return f"{value['a']}:{value['b']}"
    if isinstance(value, dict) and set(value) == {"coefficient", "symbol"}:
        coefficient, symbol = value["coefficient"], value["symbol"]
        if (_is_fraction_record(coefficient) or _is_whole(coefficient)) and isinstance(symbol, str) and symbol.isalpha():
            return f"{_fraction_text(coefficient)}{'π' if symbol == 'pi' else symbol}"
    return _literal(value)


def _exact_value(value: Any) -> tuple | None:
    """What a recorded value is exactly, for comparing two ways of writing it; None when that is not clear."""
    try:
        if type(value) is bool:
            return ("truth", value)
        if type(value) is int:
            return ("number", Fraction(value))
        if isinstance(value, str):
            text = value.strip()
            if text.casefold() in {"true", "false"}:
                return ("truth", text.casefold() == "true")
            ratio = _EXACT_RATIO.fullmatch(text)
            if ratio:
                return ("ratio", int(ratio[1]), int(ratio[2]))
            found = _EXACT_NUMBER.fullmatch(text)
            if not found:
                return None
            number = Fraction("".join(found["number"].split()))
            return ("symbol", "π", number) if found["pi"] else ("number", number)
        if _is_fraction_record(value):
            return ("number", Fraction(int(value["numerator"]), int(value["denominator"])))
        if isinstance(value, dict) and set(value) == {"a", "b"} and all(map(_is_whole, value.values())):
            return ("ratio", int(value["a"]), int(value["b"]))
        if isinstance(value, dict) and set(value) == {"coefficient", "symbol"} and isinstance(value["symbol"], str):
            coefficient = _exact_value(value["coefficient"])
            if coefficient and coefficient[0] == "number":
                return ("symbol", "π" if value["symbol"] == "pi" else value["symbol"], coefficient[1])
    except (ValueError, ZeroDivisionError):
        pass
    return None


def _same_value(result: Any, expected: Any) -> bool:
    exact = _exact_value(result)
    return exact is not None and exact == _exact_value(expected)


def _false_line(statement: str, result: Any, expected: Any) -> str:
    """"False — S = R, not C", never with R and C reading alike."""
    shown, claimed = _plain_value(result), _plain_value(expected)
    if _same_value(result, expected):
        other = "" if shown == claimed else f", not {claimed}"
        return f"False — {statement} = {shown}{other}{_SAME_VALUE}"
    if shown == claimed:
        recorded = [json.dumps(value, ensure_ascii=False, sort_keys=True) for value in (result, expected)]
        return f"False — {statement}: the result is recorded as {recorded[0]}, and the claim as {recorded[1]}."
    return f"False — {statement} = {shown}, not {claimed}"


def _saved_record_only(receipt: Any) -> bool:
    """Whether a replay of this receipt only reads saved fields and runs no checker."""
    if not isinstance(receipt, dict):
        return False
    if receipt.get("replay_mode") == "saved-native-receipt" or receipt.get("schema") == prime_sqrt2.SCHEMA:
        return True
    package = receipt.get("package_id")
    # The package table decides: an envelope that dropped its own mark still runs nothing.
    return (receipt.get("schema") == registered_replay.SCHEMA and isinstance(package, str)
            and bool(registered_replay.FLAGSHIPS.get(package, {}).get("saved_native_receipt")))


def _guided_answer(data: dict[str, Any], receipt: dict[str, Any]) -> str:
    sentence = "The receipt's fingerprints match its contents."
    if not receipt.get("linked_receipts"):
        return sentence + " It links no check, so nothing was run again."
    runs = data.get("linked_runs") or {}
    recomputed, checked_only = runs.get("recomputed", 0), runs.get("checked_only", 0)
    if recomputed:
        sentence += f" Linked checks recomputed: {recomputed}."
    if checked_only:
        sentence += f" Linked checks whose fingerprint or fields were checked only, not run again: {checked_only}."
    if not recomputed and not checked_only:
        sentence += " No linked check was run again."
    return sentence


def _replayed(data: dict[str, Any]) -> bool:
    return data.get("verdict") == "RECEIPT_VERIFIED" or data.get("status") in _REPLAY_STATUSES


def _recorded_verdict(receipt: dict[str, Any]) -> Any:
    """The verdict a receipt records. The Ising recount records it as a status."""
    verdict = receipt.get("verdict") or receipt.get("status")
    return "FINITE_COUNTS_VERIFIED" if verdict == "PASS_EXACT_FINITE_RECOUNT" else verdict


def _replayed_value(receipt: dict[str, Any]) -> str:
    """The value a concrete receipt records when no claim was compared with it."""
    try:
        operation, arguments, result = receipt["operation"], receipt["arguments"], receipt["result"]
        if number_theory.rests_basis(receipt) == "cited":
            if operation in {"is_prime", "is_composite"}:
                return f" {arguments['n']} is {'' if result else 'not '}{operation[3:]}."
            where = "up to" if arguments["inclusive"] else "below"
            return f" The number of primes {where} {arguments['limit']} is between {result['lower']} and {result['upper']}."
        return " " + _computed_value(operation, arguments, result, receipt)
    except (KeyError, TypeError, ValueError):
        return ""


def _replay_answer(data: dict[str, Any], receipt: dict[str, Any] | None, answer: str) -> str | None:
    """What a replay did. It never presents more than the replay recomputed."""
    if data.get("replay_mode") == "saved-native-receipt" or _saved_record_only(receipt):
        if receipt is not None and receipt.get("schema") == registered_replay.SCHEMA:
            return answer
        status = (receipt or {}).get("status")
        recorded = f"Recorded status: {status}." if status else "It records no status."
        return f"The saved record's fields were validated; nothing was run again. {recorded}"
    if data.get("status") == "REGISTERED_REPLAY_MATCH":
        # A failure reproduced is still a failure, so the outcome comes first.
        record = registered_replay.BRIDGE_RECORDS.get((receipt or {}).get("package_id"))
        if record and receipt.get("status") == "FAIL":
            return (f"The recorded result is a failed check for {record['title']}, and running the package checker "
                    "again reproduced that failure. No result was verified.")
        if record and receipt.get("status") == "TIMEOUT":
            return (f"The recorded result is a timed-out check for {record['title']}, and running the package checker "
                    "again timed out too. No result was verified.")
        return _REPLAY_PREFIX + answer
    if receipt is None:
        return None
    if receipt.get("schema") == guided_loop.LEGACY_RECEIPT_SCHEMA:
        return "The receipt's fingerprint matches its contents; nothing was recomputed."
    if receipt.get("schema") == guided_loop.RECEIPT_SCHEMA:
        return _guided_answer(data, receipt)
    verdict = _recorded_verdict(receipt)
    if not isinstance(verdict, str):
        return _REPLAY_PREFIX + "It records no single verdict."
    words = _VERDICT_WORDS.get(verdict)
    sentence = f"{_REPLAY_PREFIX}Recorded verdict: {verdict} ({words or 'not a verdict this version recognises'})."
    if verdict == "CONCRETE_COMPUTED":
        sentence += _replayed_value(receipt)
    # These answers are built from the receipt's own fields, so a replay can still show them.
    if receipt.get("schema") in {"mathcase-rational-polynomial-roots-v2", "mathcase-polynomial-symbolic-derivative-v1",
                                 "mathcase-exponents-roots-v1"} and answer != _NOT_CERTIFIED and answer != "x = .":
        sentence += " " + answer
    if number_theory.rests_caveat(receipt):
        sentence += " " + checked_line(receipt, replayed=True)
        rests = number_theory.stored_rests_on(receipt)
        current = number_theory.current_reading(receipt)
        if rests == number_theory.EARLIER_REST_RIEMANN:
            sentence += f' Recorded value: "{rests}", an older label this version has replaced.'
        elif rests == number_theory.REST_GRH:
            # The stored value speaks of a reported proof, which the source audit does not record for this hypothesis.
            sentence += f' Recorded value: "{rests}". {number_theory.GRH_UNCHECKED}'
        elif rests:
            sentence += f" Rests on: {rests}."
        if current == number_theory.REST_GRH:
            sentence += f" Current reading: the {_GRH_NAMED}. {number_theory.GRH_UNCHECKED}"
        elif current:
            sentence += f" Current reading: {current}."
    return sentence


_GRH_NAMED = "generalized Riemann hypothesis for Dirichlet L-functions"


def _check_answer(data: dict[str, Any], receipt: dict[str, Any] | None) -> str | None:
    """The answer of a check that carries a verdict and no sentence, built from the receipt's own fields."""
    verdict = data.get("verdict") or data.get("status")
    if verdict == "LEGACY_RECEIPT_SUPERSEDED":
        current = (data.get("corrected_check") or {}).get("verdict")
        now = f"The current check gives {current}." if current else "No current verdict is recorded."
        return ("This receipt is superseded: the current checker reads the claim differently, so its recorded "
                f"verdict is not current. {now}")
    # Only a verdict the receipt itself records, and one this code knows, is described.
    if receipt is None or _recorded_verdict(receipt) != verdict or verdict not in _VERDICT_WORDS:
        return None
    try:
        given = receipt.get("input") or {}
        lead = "Verified" if _VERDICT_WORDS[verdict] == "the claim was verified" else "False"
        if verdict.startswith("DERIVATIVE_"):
            found = _fraction_text(receipt["computed_derivative"])
            tail = "as claimed" if lead == "Verified" else f"not {_fraction_text(given['expected'])}"
            return f"{lead}: the derivative at x = {_fraction_text(given['x'])} is {found}, {tail}."
        if verdict.startswith("PROBABILITY_"):
            found = _fraction_text(receipt["exact_probability"])
            tail = "as claimed" if lead == "Verified" else f"not {_fraction_text(receipt['expected_probability'])}"
            return f"{lead}: the probability of exactly {given['k']} successes in {given['n']} fair trials is {found}, {tail}."
        if verdict.startswith("MODEL_RELATION_"):
            found = _fraction_text(receipt["computed_v_squared_m2_s2"])
            tail = "as claimed" if lead == "Verified" else f"not {_fraction_text(receipt['expected_v_squared_m2_s2'])}"
            return f"{lead}: in the stated point-mass model the escape speed squared is {found} m^2/s^2, {tail}."
        if verdict == "KIT_ORDER_VERIFIED":
            result = receipt["result"]
            return (f"{_COMPUTED_PREFIX}Minimum packs: {result['minimum_packs']}. Total usable kits: "
                    f"{result['total_usable_kits']}. Surplus kits: {result['surplus_kits']}.")
        if verdict == "PRIME":
            return f"{_COMPUTED_PREFIX}{given['n']} is prime."
        if verdict == "COMPOSITE":
            factors = " × ".join(
                part["prime"] + (f"^{part['exponent']}" if part["exponent"] > 1 else "") for part in receipt["factors"])
            return f"{_COMPUTED_PREFIX}{given['n']} = {factors}, so it is composite."
        if verdict == "PARITY_VERIFIED":
            return "Verified: the sum of two odd integers is even."
        if verdict == "PARITY_CLAIM_FALSE":
            return "False: the sum of two odd integers is not odd; it is even (1 + 1 = 2)."
        if verdict in {"ONLY_ZERO_INTEGER_SOLUTION", "INCONCLUSIVE_MODULUS"}:
            a, b, c = given["coefficients"]
            equation = f"({a})x^2 + ({b})y^2 + ({c})z^2 = 0"
            if verdict == "ONLY_ZERO_INTEGER_SOLUTION":
                return f"Verified: the only integer solution of {equation} is x = y = z = 0."
            return f"Undecided: this modular test leaves integer solutions of {equation} open."
        if verdict == "FINITE_COUNTS_VERIFIED":
            counts = ", ".join(f"{cut}: {count}" for cut, count in sorted(receipt["cut_counts"].items()))
            return f"{_COMPUTED_PREFIX}Cut counts on the half-filled 8x8 torus: {counts}."
        if verdict == "UNKNOWN":
            return "Undecided: the solver ran and did not decide whether the conclusion follows from the premises."
        if verdict == "TRUE":
            return "Verified: the conclusion follows from the premises for every integer within the stated bounds."
        if verdict == "FALSE":
            example = ", ".join(f"{name} = {value}" for name, value in receipt["counterexample"].items())
            return f"False: the conclusion does not follow from the premises; counterexample {example}."
        if verdict == "VACUOUS_PREMISES_UNSAT":
            return "No values within the bounds satisfy all premises, so the conclusion was not tested."
        if verdict in {"RIGHT_ANGLE_EQUAL_DISTANCES", "NOT_RIGHT_ANGLE"}:
            return _COMPUTED_PREFIX + str(data["message"])
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    return f"Recorded verdict: {verdict} ({_VERDICT_WORDS[verdict]})."


def _answer_and_working(data: dict[str, Any]) -> tuple[str, list[str], list[str]]:
    """Project a human answer and mathematical steps from receipt-backed data."""
    receipt = _receipt(data)
    verdict = str(data.get("verdict") or (receipt or {}).get("verdict", ""))
    answer = data.get("answer_sentence")
    answer = answer if isinstance(answer, str) else _NOT_CERTIFIED
    working: list[str] = []
    process: list[str] = []

    if receipt and receipt.get("schema") == registered_replay.SCHEMA:
        package_id = receipt.get("package_id")
        record = registered_replay.BRIDGE_RECORDS.get(package_id) if isinstance(package_id, str) else None
        if record is None:
            return "This registered receipt is unsupported; no result was verified.", ["No registered checker matched this package."], ["No verification is claimed."]
        title = record["title"]
        status = receipt.get("status")
        try:
            registered_replay.validate_envelope(receipt)
            complete = (receipt.get("adapter_version") == registered_replay.VERSION
                        and isinstance(receipt.get("source_revision"), str)
                        and re.fullmatch(r"[0-9a-f]{40}", receipt["source_revision"]) is not None
                        and receipt.get("command") == record["command"]
                        and type(receipt.get("exit_code")) is int
                        and isinstance(receipt.get("output_files"), list)
                        and all(isinstance(receipt.get(key), str) and re.fullmatch(r"[0-9a-f]{64}", receipt[key]) for key in ("stdout_sha256", "stderr_sha256"))
                        and isinstance(receipt.get("evidence_class"), list)
                        and receipt.get("claim_boundary") == record["claim_boundary"]
                        and "elapsed_seconds" in receipt
                        and data.get("status") in (None, status, "REGISTERED_REPLAY_MATCH"))
        except projection.ConnectRefusal:
            complete = False
        if not complete:
            return f"The check report for {title} is incomplete; no passed check is claimed.", ["The recorded envelope is incomplete or its fingerprint does not match."], ["No replay was performed by this display."]
        saved = _saved_record_only(receipt)
        if saved and status == "PASS":
            answer = f"The saved record's fields were validated for {title}; nothing was run again. Recorded status: {status}."
        elif status == "PASS" and receipt.get("exit_code") == 0:
            answer = f"The recorded package check passed for {title}."
        elif status == "FAIL":
            answer = f"The recorded package check failed for {title}; no passed check is claimed."
        elif status == "TIMEOUT":
            answer = f"The package check timed out for {title}; no result was verified."
        else:
            answer = f"The check report for {title} is incomplete; no passed check is claimed."
        working = [record["input_schema"].get("description") or "Checked only the package's declared inputs.", f"Recorded checker status: {status}; exit code: {receipt.get('exit_code')}."]
        command = receipt.get("command")
        if isinstance(command, list) and all(isinstance(item, str) for item in command):
            process = ["Recorded checker specification: " + " ".join(" ".join(item.split()) for item in command) + ".", "Replay compares this registered check's output hashes."]
        if saved:
            working = [working[0], f"Recorded status in the saved record: {status}."]
            process = process[:1] + ["No checker was run: the saved record's fields were validated."]
    elif receipt and receipt.get("schema") in {
        "mathcase-decimal-rational-equality-v1",
        "mathcase-decimal-rational-equality-v2",
        "mathcase-rational-equality-v1",
    }:
        claim = str(receipt.get("normalized_claim") or receipt.get("claim", ""))
        left, _, right = claim.partition("=")
        left = _pretty_expression(left.strip())
        right = right.strip()
        computed = str(receipt.get("left", ""))
        claimed = str(receipt.get("right", right))
        what_is = _is_what_is_question(str(data.get("question", "")))
        if what_is:
            answer = str(data.get("answer_sentence") or f"{left} = {computed}.")
            working = [f"{left} = {computed}."]
        elif verdict == "ARITHMETIC_TRUE":
            answer = f"True — {left} = {_pretty_expression(right)}"
            working = [f"{left} = {computed}", f"Both sides equal {computed}."]
        elif verdict == "ARITHMETIC_FALSE":
            answer = f"False — {left} = {computed}, not {_pretty_expression(right)}"
            working = [f"{left} = {computed}", f"{computed} ≠ {claimed}"]
        process = ["Parsed the typed inputs as exact rational arithmetic.", "Ran the bounded arithmetic checker."]
    elif receipt and receipt.get("schema") == "mathcase-polynomial-symbolic-derivative-v1":
        question = str(data.get("question", ""))
        coefficients = (receipt.get("input") or {}).get("coefficients")
        problem = _coefficient_expression(coefficients, question)
        computed = str(receipt.get("computed_polynomial", data.get("computed", "the exact derivative")))
        answer = f"The derivative of {problem} is {computed}."
        working = _coefficient_working(
            coefficients,
            receipt.get("computed_coefficients"),
            computed,
        )
        process = ["Read the caller's expression through the engine parser.", "Applied the exact derivative rules represented in the receipt.", "Ran the exact symbolic derivative checker."]
    elif data.get("case_id") == "structured-calculus" and data.get("kind") == "derivative":
        # The receipt owns the original problem and the engine owns the
        # parsed AST.  Keep the caller's problem verbatim as a label; never
        # reinterpret it here to manufacture a prettier (and possibly wrong)
        # sentence.
        problem = str(receipt.get("problem", data.get("problem", "the expression"))) if receipt else str(data.get("problem", "the expression"))
        computed = str(receipt.get("computed", data.get("computed", "the exact derivative"))) if receipt else str(data.get("computed", "the exact derivative"))
        derivative_ast = (receipt or {}).get("details", {}).get("derivative")
        polynomial = _polynomial_working(data.get("parsed_problem"), derivative_ast)
        computed_display = polynomial[0] if polynomial is not None else _engine_expression_text(derivative_ast, computed)
        claimed = str((receipt or {}).get("answer", data.get("answer", "")))
        where_match = re.search(r"wherever it is defined(?: \([^)]*\))?", str(data.get("answer_sentence") or ""))
        where = f" {where_match.group(0)}" if where_match else ""
        if verdict == "CALCULUS_TRUE":
            answer = f"True — the derivative of {problem} is {computed_display}{where}."
        elif verdict == "CALCULUS_FALSE":
            claimed_display = _safe_claim_text(claimed)
            answer = f"False — the derivative of {problem} is {computed_display}{where}, not {claimed_display}."
        working = _engine_working(data.get("parsed_problem"), derivative_ast, computed_display)
        process = ["Read the caller's expression through the engine parser.", "Applied the exact derivative rules represented in the receipt.", "Ran the exact symbolic derivative checker."]
    elif data.get("case_id") == "structured-number-theory" and data.get("kind") == "primality":
        receipt_result = (receipt or {}).get("result", {})
        problem = str((receipt or {}).get("problem", data.get("problem", "the integer")))
        claimed = str((receipt or {}).get("answer", data.get("answer", "prime")))
        result_kind = str(receipt_result.get("expected", "prime")) if isinstance(receipt_result, dict) else "prime"
        factors = str(receipt_result.get("factors", "")) if isinstance(receipt_result, dict) else ""
        factor_display = re.sub(r"\s*\*\s*", " × ", factors)
        answer = data.get("answer_sentence") if isinstance(data.get("answer_sentence"), str) else answer
        if verdict == "NUMBER_TRUE":
            answer = f"True — {problem} is {result_kind}."
        elif verdict == "NUMBER_FALSE":
            answer = f"False — {problem} is {result_kind}, not {claimed}."
        evidence = {"prime": result_kind == "prime", **receipt_result}
        if "method" in evidence:
            answer = str(data.get("answer_sentence") or answer)
        if "exponent" in evidence:
            working = number_theory.mersenne_working(int(evidence["exponent"]), evidence)
        else:
            working = [_integer_factorization_sentence(int(evidence.get("n", problem)), evidence)]
        process = _primality_process(evidence)
    elif receipt and receipt.get("schema") == "mathcase-rational-polynomial-roots-v2":
        roots = receipt.get("roots", [])
        question = str(data.get("question", ""))
        equation = re.sub(r"^\s*solve\s+", "", question, flags=re.IGNORECASE).rstrip(" ?.!" )
        if len(roots) == 1 and re.search(r"x", equation, re.IGNORECASE):
            root = str(roots[0])
            match = re.search(r"(?P<a>[+-]?\d+)\s*x\s*([+-])\s*(?P<b>\d+)\s*=\s*(?P<c>[+-]?\d+)", equation, re.IGNORECASE)
            if match:
                a = int(match.group("a")); b = int(match.group("b")); c = int(match.group("c"))
                signed_b = b if match.group(2) == "+" else -b
                right = c - signed_b
                working = [f"{equation}; {a}x = {right}; x = {root}."]
            else:
                working = [f"{equation}; x = {root}."]
        else:
            working = [f"Solved {equation} exactly; roots are {', '.join(str(root) for root in roots)}."]
        answer = f"x = {', '.join(str(root) for root in roots)}."
        process = ["Parsed the polynomial equation exactly.", "Isolated the exact rational roots.", "Ran the bounded equation checker."]
    elif receipt and receipt.get("schema") == "mathcase-exponents-roots-v1":
        kind = str(receipt.get("kind", ""))
        if kind == "power":
            try:
                problem = json.loads(str(receipt.get("problem", "{}")))
            except json.JSONDecodeError:
                problem = {}
            base, exponent = str(problem.get("base", "?")), int(problem.get("exponent", 0))
            try:
                base = _power_base_text(Fraction(base))  # the check line's rendering
            except (ValueError, ZeroDivisionError):
                pass
            if 0 <= exponent <= 12:
                expression = " × ".join([base] * exponent) or "1"
                working = [f"{expression} = {receipt.get('computed', data.get('computed', 'the exact value'))}."]
            else:
                working = [f"{base}^{exponent} = {receipt.get('computed', data.get('computed', 'the exact value'))}."]
            answer = str(data.get("answer_sentence") or f"{base}^{exponent} = {receipt.get('computed', data.get('computed', 'the exact value'))}.")
            process = ["Parsed the exact integer power.", "Evaluated the bounded exponent checker."]
    elif receipt and receipt.get("schema") in {
        "mathcase-bounded-concrete-math-v1",
        "mathcase-bounded-concrete-math-v2",
    }:
        operation = str(receipt.get("operation", data.get("operation", "the operation")))
        arguments = receipt.get("arguments", data.get("arguments", {}))
        result = receipt.get("result", data.get("result", ""))
        expected = receipt.get("expected", data.get("expected"))
        if operation in {"gcd", "lcm"} and isinstance(arguments, dict):
            statement = f"{operation}({arguments.get('a')}, {arguments.get('b')})"
        elif operation == "choose" and isinstance(arguments, dict):
            statement = f"{arguments.get('n')} choose {arguments.get('k')}"
        else:
            statement = operation
        what_is = _is_what_is_question(str(data.get("question", "")))
        if what_is:
            answer = str(data.get("answer_sentence") or f"{statement} = {result}.")
        elif verdict == "CONCRETE_TRUE":
            answer = f"True — {statement} = {_plain_value(result)}"
        elif verdict == "CONCRETE_FALSE":
            answer = _false_line(statement, result, expected)
        else:
            answer = data.get("answer_sentence") or answer
        if operation == "choose" and verdict == "CONCRETE_COMPUTED":
            answer = f"{statement} = {result}."
            working = [f"{statement} = {result}."]
            process = ["Parsed the counting inputs exactly.", "Ran the bounded exact arithmetic checker."]
        elif operation == "is_prime" and isinstance(arguments, dict) and isinstance(arguments.get("n"), int):
            n = int(arguments["n"])
            if result is False:
                # A case check that verified the claim "not prime" is not itself false.
                verified = verdict == "CONCRETE_TRUE" and _is_case_check(data)
                answer = f"{'True' if verified else 'False'} — {n} is not prime"
                if verdict == "CONCRETE_FALSE" and _same_value(result, expected):
                    answer += _SAME_VALUE
            working = [_integer_factorization_sentence(n, receipt.get("evidence"))]
        else:
            working = _concrete_working(operation, arguments, result, expected, receipt.get("evidence"))
            if what_is and operation in {"gcd", "lcm", "is_prime", "is_composite", "is_divisible"}:
                answer = str(data.get("answer_sentence") or answer)
        if _is_case_check(data):
            if verdict == "CONCRETE_COMPUTED" and operation != "choose":
                answer = _COMPUTED_PREFIX + _computed_value(operation, arguments, result, receipt)
            elif operation in {"is_prime", "is_composite"} and number_theory.rests_basis(receipt) == "cited":
                answer = f"{answer.rstrip('.')}. {number_theory.primality_sentence(int(arguments['n']), receipt['evidence'])}"
            if operation == "is_idoneal" and not _replayed(data):
                answer = f"{answer.rstrip('.')}. {checked_line(receipt)}"
        if expected is not None and verdict == "CONCRETE_FALSE":
            working.append(f"The claimed value was {_plain_value(expected)}.")
        if operation in {"is_prime", "is_composite", "is_mersenne_prime"}:
            process = _primality_process(receipt.get("evidence"))
        else:
            process = ["Parsed the typed operation and arguments.", "Ran the bounded exact arithmetic checker."]
    elif data.get("verdict") in {"IDENTITY_VERIFIED", "IDENTITY_FALSE"} and isinstance(data.get("cross_products"), dict):
        statement = str(data.get("statement", "the supplied identity"))
        cross = data["cross_products"]
        left, _, right = statement.partition("=")
        if verdict == "IDENTITY_FALSE":
            answer = f"False — {left.strip()} ≠ {right.strip()}"
            working = [f"{left.strip()} ≠ {right.strip()}", f"Cross products differ: {cross.get('left', '')} ≠ {cross.get('right', '')}."]
        else:
            answer = f"True — {statement}"
            working = [statement, f"Both cross products equal {cross.get('left', '')}."]
        process = ["Parsed the denominators as exact integers.", "Ran the exact cross-product checker."]
    elif isinstance(data.get("how_worked"), list):
        working = [str(step) for step in data["how_worked"] if isinstance(step, str)]
        process = [step for step in working if step.startswith(("Parsed ", "Ran ", "Attached ", "Read the question"))]
        working = [step for step in working if step not in process]

    # The plain factorization route can supply only process notes in how_worked.
    if (not working and receipt and receipt.get("schema") == integer_factors.SCHEMA
            and verdict in (receipt.get("verdict"), "RECEIPT_VERIFIED")):
        n = int(receipt["input"]["n"])
        if receipt["verdict"] == "PRIME":
            working = [_trial_prime_sentence(n)]
        elif receipt["verdict"] == "COMPOSITE":
            divisor = int(receipt["factors"][0]["prime"])
            quotient, remainder = divmod(n, divisor)
            if remainder == 0 and 1 < divisor < n:
                working = [f"{n} ÷ {divisor} = {quotient}. Both factors are greater than 1."]
        process = _primality_process()

    open_problem_name = data.get("open_problem_name")
    if not open_problem_name:
        sentence = str(data.get("answer_sentence", ""))
        match = re.match(r"(?P<name>.+?) remains open;", sentence, re.IGNORECASE)
        open_problem_name = match.group("name") if match else None
    if not receipt and open_problem_name:
        working = ["No checker ran: this is an open problem."]
        process = ["Read the engine's open-problem classification."]

    if not working and receipt is None:
        working = ["No checker ran for this question."]
    if not process:
        process = ["The result is tied to the receipt shown above."] if receipt else ["No checker ran."]
    if _replayed(data):
        answer = _replay_answer(data, receipt, answer) or _NOT_CERTIFIED
    elif answer == _NOT_CERTIFIED:
        answer = _check_answer(data, receipt) or _NOT_CERTIFIED
    return answer, working, process


def _question_for_printout(data: dict[str, Any]) -> str:
    def one_line(value: Any) -> str:
        return " ".join(str(value).split())

    receipt = _receipt(data)
    if receipt and receipt.get("schema") == registered_replay.SCHEMA:
        package_id = receipt.get("package_id")
        record = registered_replay.BRIDGE_RECORDS.get(package_id) if isinstance(package_id, str) else None
        return one_line(f"Run the registered check for {record['title']} ({package_id})") if record else "Read an unsupported registered receipt"
    if receipt and receipt.get("schema") == integer_factors.SCHEMA and isinstance(receipt.get("input"), dict):
        n = receipt["input"].get("n")
        if isinstance(n, str) and re.fullmatch(r"[1-9][0-9]{0,12}", n):
            return one_line(data.get("question") or data.get("claim") or data.get("statement") or f"Is {n} prime?")
    if not (data.get("question") or data.get("claim") or data.get("statement")) and receipt and isinstance(receipt.get("arguments"), dict):
        arguments = receipt["arguments"]
        operation = receipt.get("operation", "operation")
        if operation in {"gcd", "lcm"}:
            return one_line(f"What is {operation}({arguments.get('a')}, {arguments.get('b')})?")
        if operation == "choose":
            return one_line(f"What is {arguments.get('n')} choose {arguments.get('k')}?")
        return one_line(f"Check {operation} with inputs {json.dumps(arguments, ensure_ascii=False, sort_keys=True)}")
    if data.get("case_id") == "structured-calculus" and data.get("kind") == "derivative":
        problem = str((receipt or {}).get("problem", data.get("problem", "the expression")))
        claimed = str((receipt or {}).get("answer", data.get("answer", "the claimed derivative")))
        return one_line(f"Derivative of {problem} (claimed answer: {_safe_claim_text(claimed)})")
    if data.get("case_id") == "structured-number-theory" and data.get("kind") == "primality":
        problem = str((receipt or {}).get("problem", data.get("problem", "the integer")))
        claimed = str((receipt or {}).get("answer", data.get("answer", "prime")))
        return one_line(f"Is {problem} prime? (claimed answer: {claimed})")
    recorded_claim = next((receipt[key] for key in ("normalized_claim", "claim") if receipt and isinstance(receipt.get(key), str)), "")
    return one_line(data.get("question") or data.get("claim") or data.get("statement") or (receipt or {}).get("problem") or recorded_claim)


def render_printout(result: dict[str, Any], *, private: bool = False) -> str:
    """Render the first MCP content block without executing or trusting HTML."""
    if result.get("refused"):
        reason = str(result.get("why") or result.get("reason") or result.get("code") or "The checker declined this input.")
        if private:
            reason = "Check the local refusal code and input format."
        return "\n".join(("# MathCase", "", f"**Answer:** {_NOT_CERTIFIED}", f"**Why:** {reason}"))
    data = _data(result)
    try:
        answer, working, process = _answer_and_working(data)
    except Exception:
        # A printout is presentation.  It must never turn a valid checked
        # result into a tool error.  Fall back to the engine's sentence and
        # keep the receipt-backed result visible.
        answer = str(data.get("answer_sentence") or _NOT_CERTIFIED)
        working = ["The exact checked result is shown in the engine answer above."]
        process = ["Displayed the engine result without reinterpreting the question."]
    receipt = _receipt(data)
    question = _question_for_printout(data)
    not_checked = str(data.get("not_checked") or data.get("scope") or "The broader question was not checked.")
    if receipt and receipt.get("schema") == registered_replay.SCHEMA:
        package_id = receipt.get("package_id")
        record = registered_replay.BRIDGE_RECORDS.get(package_id) if isinstance(package_id, str) else None
        not_checked = record["claim_boundary"] if record else "The package and its mathematical scope were not verified."
    if receipt and receipt.get("schema") == "mathcase-polynomial-symbolic-derivative-v1":
        not_checked = "Checked with exact symbolic algebra."
    if (_is_case_check(data) or _replayed(data)) and number_theory.rests_caveat(receipt):
        not_checked = f"{not_checked} {checked_line(receipt, replayed=_replayed(data))}"
    open_problem_name = data.get("open_problem_name")
    if not open_problem_name:
        sentence = str(data.get("answer_sentence", ""))
        match = re.match(r"(?P<name>.+?) remains open;", sentence, re.IGNORECASE)
        open_problem_name = match.group("name") if match else None
    if not receipt and open_problem_name:
        not_checked = f"{open_problem_name} is open; no finite search proves it."
    digest = str(data.get("receipt_sha256") or (receipt or {}).get("receipt_sha256") or "")
    board_url = None if private else answer_board_url(data)
    link_label = _answer_link_label(board_url) if board_url else ""
    link_kind = "Board" if board_url and board_url.startswith(BOARD_URL) else "Evidence"
    lines = ["# MathCase", "", f"**Question:** {question}", f"**Answer:** {answer}", "**Working:**"]
    lines.extend(f"- {step}" for step in working)
    lines.extend([
        f"**Not checked:** {not_checked}",
        ((f"**Receipt:** `{digest[:12]}` (display prefix) — forward the full receipt object to `mathcase_replay`"
          if private else f"**Receipt:** `{digest[:12]}` — replay with `mathcase_replay`")
         if digest else "**Receipt:** No receipt was produced."),
        *([f"**{link_kind}:** [{link_label}]({board_url})"
           + (" — the question was too long to carry in a link." if board_url == BOARD_URL and _claim_too_long_for_a_link(data) else "")]
          if board_url else []),
        f"**How MathCase checked it:** {' '.join(process)}",
    ])
    output = "\n".join(lines)
    if private:
        # A user-supplied question or explanation may itself contain a link.
        output = re.sub(r"https?://[^\s<>\)\]]+", "[link withheld]", output, flags=re.IGNORECASE)
    return output


def as_call_tool_result(result: dict[str, Any]) -> CallToolResult:
    """Keep structuredContent while putting the human printout first."""
    private = projection.private_session()
    if private and isinstance(result.get("data"), dict) and "board_url" in result["data"]:
        result = {**result, "data": {**result["data"], "board_url": ""}}
    content = [TextContent(type="text", text=render_printout(result, private=private))]
    if not private:
        content.append(TextContent(type="text", text=json.dumps(result, ensure_ascii=False, sort_keys=True)))
    return CallToolResult(
        content=content,
        structuredContent=result,
    )


def compact_tool_result(function: Callable[..., Any]) -> Callable[..., Any]:
    """Send a tool's JSON once as structuredContent and once as unindented text.

    The SDK's own text copy is indented, which adds about a fifth to every reply
    on the wire. The data is unchanged and the declared output schema is kept.
    """
    @wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        result = function(*args, **kwargs)
        if isinstance(result, dict):
            text = pydantic_core.to_json(result, fallback=str).decode()
            return CallToolResult(
                content=[TextContent(type="text", text=text)],
                structuredContent=json.loads(text),
            )
        return result

    return wrapped


def wrap_answer_tool(function: Callable[..., Any]) -> Callable[..., Any]:
    """Adapt one public tool to the two-block chat contract."""
    @wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        result = function(*args, **kwargs)
        if isinstance(result, dict):
            return as_call_tool_result(result)
        return result

    wrapped.__annotations__ = dict(getattr(function, "__annotations__", {}))
    wrapped.__annotations__["return"] = Any
    return wrapped

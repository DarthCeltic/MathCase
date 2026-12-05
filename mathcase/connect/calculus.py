"""A bounded exact derivative case for rational points and polynomials."""

from __future__ import annotations

import hashlib
import json
import math
import re
from fractions import Fraction
from typing import Any

from mathcase.connect import projection


CASE_ID = "polynomial-derivative"
SCHEMA = "mathcase-polynomial-derivative-v1"
SYMBOLIC_SCHEMA = "mathcase-polynomial-symbolic-derivative-v1"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact derivative of a finite polynomial with integer coefficients at a supplied rational point. "
    "The domain is Q and the result is an exact local calculation, not a general symbolic calculus engine."
)
ASSUMPTIONS = [
    "coefficients[i] is the coefficient of x^i.",
    "The input point is a rational number with a nonzero denominator.",
    "A polynomial is differentiable everywhere over Q; no numerical approximation is used.",
]


def _integer(value: Any, name: str, *, minimum: int | None = None, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise projection.ConnectRefusal("CALCULUS_INPUT_INVALID", f"{name} must be an integer.")
    if minimum is not None and value < minimum or maximum is not None and value > maximum:
        raise projection.ConnectRefusal("CALCULUS_INPUT_INVALID", f"{name} is outside the supported bound.")
    return value


def _fraction(value: Any, name: str) -> Fraction:
    if not isinstance(value, dict) or set(value) != {"numerator", "denominator"}:
        raise projection.ConnectRefusal("CALCULUS_INPUT_INVALID", f"{name} must contain numerator and denominator.")
    numerator = _integer(value["numerator"], f"{name}.numerator", minimum=-10**18, maximum=10**18)
    denominator = _integer(value["denominator"], f"{name}.denominator", minimum=1, maximum=10**12)
    return Fraction(numerator, denominator)


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _checked_coefficients(value: Any) -> list[int]:
    if not isinstance(value, list) or not 1 <= len(value) <= 21:
        raise projection.ConnectRefusal("CALCULUS_INPUT_INVALID", "coefficients must contain 1 to 21 integers.")
    return [
        _integer(coefficient, f"coefficients[{index}]", minimum=-10**9, maximum=10**9)
        for index, coefficient in enumerate(value)
    ]


def parse_symbolic_expression(expression: str) -> tuple[list[int], str] | None:
    """Parse a small polynomial in x without evaluating arbitrary code.

    The grammar is deliberately finite: signed integer coefficients, ``x``
    terms, optional ``^`` powers, and integer constants.  Anything else stays
    on the interpretation-review path.
    """
    if not isinstance(expression, str):
        return None
    text = re.sub(r"\s+", "", expression)
    if not text or len(text) > 160 or text[0] not in "+-" and not text[0].isdigit() and text[0] != "x":
        return None
    coefficients: dict[int, int] = {}
    index = 0
    while index < len(text):
        if index and text[index] not in "+-":
            return None
        sign = 1
        if text[index] in "+-":
            sign = -1 if text[index] == "-" else 1
            index += 1
            if index >= len(text):
                return None
        number_match = re.match(r"\d+", text[index:])
        coefficient = int(number_match.group(0)) if number_match else 1
        if number_match:
            index += len(number_match.group(0))
        if coefficient > 10**9:
            return None
        if index < len(text) and text[index] == "x":
            index += 1
            power = 1
            if index < len(text) and text[index] == "^":
                index += 1
                power_match = re.match(r"\d+", text[index:])
                if not power_match:
                    return None
                power = int(power_match.group(0))
                index += len(power_match.group(0))
            if power > 20:
                return None
        elif number_match:
            power = 0
        else:
            return None
        coefficients[power] = coefficients.get(power, 0) + sign * coefficient
    highest = max(coefficients, default=0)
    result = [coefficients.get(power, 0) for power in range(highest + 1)]
    if any(abs(value) > 10**9 for value in result):
        return None
    return result, format_polynomial(result)


def format_polynomial(coefficients: list[int]) -> str:
    terms: list[str] = []
    for power in range(len(coefficients) - 1, -1, -1):
        coefficient = coefficients[power]
        if coefficient == 0:
            continue
        magnitude = abs(coefficient)
        if power == 0:
            body = str(magnitude)
        elif power == 1:
            body = ("" if magnitude == 1 else str(magnitude)) + "x"
        else:
            body = ("" if magnitude == 1 else str(magnitude)) + f"x^{power}"
        if not terms:
            terms.append(("-" if coefficient < 0 else "") + body)
        else:
            terms.append((" - " if coefficient < 0 else " + ") + body)
    return "".join(terms) if terms else "0"


def _symbolic_receipt(inputs: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(inputs, dict) or set(inputs) != {"coefficients"}:
        raise projection.ConnectRefusal("CALCULUS_INPUT_INVALID", "Supply polynomial coefficients for a symbolic derivative.")
    coefficients = _checked_coefficients(inputs["coefficients"])
    derivative = [index * coefficient for index, coefficient in enumerate(coefficients)][1:] or [0]
    core = {
        "schema": SYMBOLIC_SCHEMA,
        "case_id": CASE_ID,
        "input": {"coefficients": coefficients},
        "computed_coefficients": derivative,
        "computed_polynomial": format_polynomial(derivative),
        "verdict": "SYMBOLIC_DERIVATIVE_VERIFIED",
        "assumptions": ["The input is a finite polynomial in x with integer coefficients."],
        "scope": "Formal differentiation of a bounded finite polynomial; no domain-specific evaluation is inferred.",
        "verification_kind": "exact symbolic coefficient differentiation",
    }
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def find_case(question: str) -> dict[str, Any]:
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use a question of 1 to 500 characters.")
    lowered = question.casefold()
    matches: list[dict[str, str]] = []
    if CASE_ID in lowered or any(word in lowered for word in ("derivative", "differentiate", "polynomial", "calculus")):
        matches.append({"case_id": CASE_ID, "title": "Exact derivative of a polynomial", "tool": "mathcase_check_case"})
    return projection.envelope({"matches": matches}, sources=["mathcase/connect/calculus.py"])


def get_evidence(case_id: str) -> dict[str, Any]:
    if case_id != CASE_ID:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", f"Use the public case ID {CASE_ID}.")
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "claim": "For p(x)=sum_i coefficients[i] x^i, compute p'(x) at a rational point.",
            "scope": SCOPE,
            "assumptions": ASSUMPTIONS,
            "domain": "rational polynomial evaluation over Q",
            "example_input": {"coefficients": [1, 0, 1], "x": {"numerator": 2, "denominator": 1}, "expected": {"numerator": 4, "denominator": 1}},
            "citation": "https://en.wikipedia.org/w/index.php?oldid=1382704127",
            "board_url": BOARD_URL,
        },
        sources=["mathcase/connect/calculus.py"],
    )


def _evaluate(inputs: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(inputs, dict) or set(inputs) != {"coefficients", "x", "expected"}:
        raise projection.ConnectRefusal("CALCULUS_INPUT_INVALID", "Supply coefficients, x, and expected.")
    coefficients = inputs["coefficients"]
    if not isinstance(coefficients, list) or not 1 <= len(coefficients) <= 51:
        raise projection.ConnectRefusal("CALCULUS_INPUT_INVALID", "coefficients must contain 1 to 51 integers.")
    checked_coefficients = []
    for index, value in enumerate(coefficients):
        checked_coefficients.append(_integer(value, f"coefficients[{index}]", minimum=-10**9, maximum=10**9))
    x = _fraction(inputs["x"], "x")
    expected = _fraction(inputs["expected"], "expected")
    derivative = sum((index * coefficient * x ** (index - 1) for index, coefficient in enumerate(checked_coefficients) if index), Fraction(0))
    verdict = "DERIVATIVE_VERIFIED" if derivative == expected else "DERIVATIVE_FALSE"
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "input": {"coefficients": checked_coefficients, "x": {"numerator": x.numerator, "denominator": x.denominator}, "expected": {"numerator": expected.numerator, "denominator": expected.denominator}},
        "computed_derivative": {"numerator": derivative.numerator, "denominator": derivative.denominator},
        "verdict": verdict,
        "assumptions": ASSUMPTIONS,
        "scope": SCOPE,
        "verification_kind": "exact rational polynomial differentiation and evaluation",
    }
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def check(inputs: dict[str, Any]) -> dict[str, Any]:
    if isinstance(inputs, dict) and set(inputs) == {"coefficients"}:
        receipt = _symbolic_receipt(inputs)
        return projection.envelope(
            {
                "case_id": CASE_ID,
                "verdict": receipt["verdict"],
                "statement": "Differentiate the supplied finite polynomial symbolically.",
                "scope": receipt["scope"],
                "assumptions": receipt["assumptions"],
                "computed_coefficients": receipt["computed_coefficients"],
                "computed_polynomial": receipt["computed_polynomial"],
                "receipt": receipt,
                "board_url": BOARD_URL,
                "model_note": "This is an exact coefficient calculation; it does not infer a domain or prove a new calculus theorem.",
            },
            sources=["mathcase/connect/calculus.py"],
        )
    receipt = _evaluate(inputs)
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "verdict": receipt["verdict"],
            "statement": "The derivative of sum_i c_i x^i is sum_i i*c_i*x^(i-1) at the supplied rational x.",
            "scope": SCOPE,
            "assumptions": ASSUMPTIONS,
            "computed_derivative": receipt["computed_derivative"],
            "receipt": receipt,
            "board_url": BOARD_URL,
            "model_note": "This exact calculation does not prove a new calculus theorem; it evaluates a finite polynomial under the stated domain.",
        },
        sources=["mathcase/connect/calculus.py"],
    )


def replay(packet: object) -> dict[str, Any]:
    if isinstance(packet, dict) and packet.get("schema") == SYMBOLIC_SCHEMA:
        expected = _symbolic_receipt(packet.get("input"))
        if _canonical(packet) != _canonical(expected):
            raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved symbolic calculus receipt differs from exact recomputation.")
        return projection.envelope(
            {"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": expected["scope"]},
            sources=["mathcase/connect/calculus.py"],
        )
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    expected = _evaluate(packet.get("input"))
    if _canonical(packet) != _canonical(expected):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved calculus receipt differs from exact recomputation.")
    return projection.envelope(
        {"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE},
        sources=["mathcase/connect/calculus.py"],
    )

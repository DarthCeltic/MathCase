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


def find_case(question: str) -> dict[str, Any]:
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use a question of 1 to 500 characters.")
    lowered = question.casefold()
    matches: list[dict[str, str]] = []
    pointwise = "derivative" in lowered and bool(re.search(r"(?:at|when)\s+x\s*=|x\s*=\s*[-+0-9]", lowered))
    if CASE_ID in lowered or "differentiate" in lowered or pointwise:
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
            "citation": "https://en.wikipedia.org/wiki/Derivative",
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
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    expected = _evaluate(packet.get("input"))
    if _canonical(packet) != _canonical(expected):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved calculus receipt differs from exact recomputation.")
    return projection.envelope(
        {"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE},
        sources=["mathcase/connect/calculus.py"],
    )

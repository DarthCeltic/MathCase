"""Exact rational roots of one bounded integer linear or quadratic equation."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import re
from math import isqrt
from typing import Any

from mathcase.connect import projection


CASE_ID = "quadratic-rational-roots"
SCHEMA = "mathcase-rational-polynomial-roots-v1"
SOURCE = "mathcase/connect/quadratic_roots.py"
MAX_COEFFICIENT = 10**12


def find_case(question: str) -> dict[str, Any]:
    query = question.casefold()
    equation_intent = re.search(r"\b(solve|root|roots|factor|factorise|factorize|quadratic equation)\b", query)
    has_variable = re.search(r"\bx\b|x[²^]", query)
    other_variable = re.search(r"\b([a-wyz])\b", query)
    unsupported_shape = other_variable or re.search(
        r"x\s*(?:\^\s*(?:[3-9]|[1-9][0-9]+)|\*\*\s*[3-9]|[³⁴⁵⁶⁷⁸⁹])|"
        r"\b(cubic|quartic|sin|cos|tan|exp|log|sqrt|radical|irrational|complex|nonpolynomial|trigonometric|exponential|prove|proof|theorem|forall|every)\b",
        query,
    )
    if CASE_ID in query or equation_intent and has_variable and not unsupported_shape:
        return projection.envelope({"matches": [{
            "case_id": CASE_ID,
            "title": "Solve one linear or quadratic equation over the rationals",
            "tool": "mathcase_check_case",
            "reason": "Supply coefficients [a,b,c] for a*x^2+b*x+c=0. This returns rational roots only; it does not format general polynomial factors.",
        }]}, sources=[SOURCE])
    return projection.envelope({"matches": []}, sources=[SOURCE])


def get_evidence(case_id: str) -> dict[str, Any]:
    if case_id != CASE_ID:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", f"Use the public case ID {CASE_ID}.")
    return projection.envelope({
        "case_id": CASE_ID,
        "scope": "One equation a*x^2 + b*x + c = 0 with integer coefficients; linear cases use a=0. Returns roots only when they are rational.",
        "example_input": {"coefficients": [1, -5, 6]},
        "assumptions": "Coefficients are integers with magnitude at most 10^12. Degree above two, non-rational roots, complex roots and the zero polynomial are refused.",
        "source": SOURCE,
    }, sources=[SOURCE])


def _coefficients(inputs: Any) -> tuple[int, int, int]:
    if not isinstance(inputs, dict) or set(inputs) != {"coefficients"}:
        raise projection.ConnectRefusal("EQUATION_INPUT_INVALID", "Supply exactly one field named coefficients.")
    values = inputs["coefficients"]
    if not isinstance(values, list) or len(values) != 3:
        raise projection.ConnectRefusal("EQUATION_INPUT_INVALID", "Use exactly three integer coefficients [a,b,c] for a*x^2+b*x+c=0.")
    if any(type(value) is not int or abs(value) > MAX_COEFFICIENT for value in values):
        raise projection.ConnectRefusal("EQUATION_INPUT_INVALID", "Each coefficient must be an integer with magnitude at most 10^12.")
    a, b, c = values
    if a == 0 and b == 0:
        raise projection.ConnectRefusal("EQUATION_DEGREE_UNSUPPORTED", "The zero or constant polynomial is outside this equation solver.")
    return a, b, c


def _same_json_shape(left: Any, right: Any) -> bool:
    try:
        return json.dumps(left, sort_keys=True, separators=(",", ":"), allow_nan=False) == json.dumps(
            right, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
    except (TypeError, ValueError):
        return False


def check(inputs: dict[str, Any]) -> dict[str, Any]:
    a, b, c = _coefficients(inputs)
    if a == 0:
        roots = [str(Fraction(-c, b))]
    else:
        discriminant = b * b - 4 * a * c
        if discriminant < 0:
            raise projection.ConnectRefusal("EQUATION_COMPLEX_ROOTS_UNSUPPORTED", "The equation has no real roots; complex-root output is outside this case.")
        square_root = isqrt(discriminant)
        if square_root * square_root != discriminant:
            raise projection.ConnectRefusal("EQUATION_IRRATIONAL_ROOTS_UNSUPPORTED", "The discriminant is not a square, so this case does not return irrational roots.")
        roots = sorted({str(Fraction(-b + sign * square_root, 2 * a)) for sign in (-1, 1)}, key=Fraction)
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "input": {"coefficients": [a, b, c]},
        "verdict": "EXACT_RATIONAL_SOLUTIONS",
        "roots": roots,
    }
    digest = hashlib.sha256((json.dumps(core, sort_keys=True, separators=(",", ":")) + "\n").encode()).hexdigest()
    receipt = {**core, "receipt_sha256": digest}
    return projection.envelope({"case_id": CASE_ID, "verdict": core["verdict"], "receipt": receipt}, sources=[SOURCE])


def replay(receipt: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(receipt, dict) or receipt.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("EQUATION_RECEIPT_MISMATCH", "Supply the complete rational-root receipt.")
    try:
        fresh = check(receipt.get("input"))["data"]["receipt"]
    except projection.ConnectRefusal:
        fresh = None
    if fresh is None or not _same_json_shape(receipt, fresh):
        raise projection.ConnectRefusal("EQUATION_RECEIPT_MISMATCH", "The receipt differs from exact equation recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": fresh}, sources=[SOURCE])

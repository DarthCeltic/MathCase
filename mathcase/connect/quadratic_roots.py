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
LEGACY_SCHEMA = "mathcase-rational-polynomial-roots-v1"
SCHEMA = "mathcase-rational-polynomial-roots-v2"
RECEIPT_SCHEMAS = (LEGACY_SCHEMA, SCHEMA)
SOURCE = "mathcase/connect/quadratic_roots.py"
MAX_COEFFICIENT = 10**12


def find_case(question: str) -> dict[str, Any]:
    query = question.casefold()
    equation_intent = re.search(r"\b(solve|root|roots|quadratic equation)\b", query)
    has_variable = re.search(r"\bx\b|x[²^]", query)
    other_variable = re.search(r"\b([a-wyz])\b", query)
    complex_quadratic = bool(
        re.search(r"\b(complex roots?|roots? over (?:the )?complex numbers?)\b", query)
        and has_variable and re.search(r"x\s*(?:\^\s*2|\*\*\s*2|²)", query)
    )
    unsupported_shape = other_variable or re.search(
        r"x\s*(?:\^\s*(?:[3-9]|[1-9][0-9]+)|\*\*\s*[3-9]|[³⁴⁵⁶⁷⁸⁹])|"
        r"\b(cubic|quartic|sin|cos|tan|exp|log|sqrt|square root|radical|irrational|complex|nonpolynomial|trigonometric|exponential|prove|proof|theorem|forall|every)\b",
        query,
    )
    if complex_quadratic:
        return projection.envelope({"matches": [{
            "case_id": CASE_ID,
            "title": "Quadratic equation family (complex roots refused)",
            "tool": "mathcase_check_case",
            "availability": "typed-refusal",
            "reason": "The quadratic input shape is recognized, but this checker returns rational roots only and explicitly refuses complex-root output.",
        }]}, sources=[SOURCE])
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
        "receipt_schema": SCHEMA,
        "witness": "The receipt seals the exact linear or quadratic formula values, root multiplicities and substitutions. Replay recomputes each value.",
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


def _receipt(inputs: Any, schema: str) -> dict[str, Any]:
    a, b, c = _coefficients(inputs)
    if a == 0:
        candidates = [Fraction(-c, b)]
        witness = {"method": "linear_isolation", "numerator": str(-c), "denominator": str(b)}
    else:
        discriminant = b * b - 4 * a * c
        if discriminant < 0:
            raise projection.ConnectRefusal("EQUATION_COMPLEX_ROOTS_UNSUPPORTED", "The equation has no real roots; complex-root output is outside this case.")
        square_root = isqrt(discriminant)
        if square_root * square_root != discriminant:
            raise projection.ConnectRefusal("EQUATION_IRRATIONAL_ROOTS_UNSUPPORTED", "The discriminant is not a square, so this case does not return irrational roots.")
        numerators = (-b - square_root, -b + square_root)
        denominator = 2 * a
        candidates = [Fraction(numerator, denominator) for numerator in numerators]
        witness = {
            "method": "quadratic_formula",
            "discriminant": str(discriminant),
            "discriminant_square_root": str(square_root),
            "numerators": [str(numerator) for numerator in numerators],
            "denominator": str(denominator),
        }
    roots = sorted(set(candidates))
    core = {
        "schema": schema,
        "case_id": CASE_ID,
        "input": {"coefficients": [a, b, c]},
        "verdict": "EXACT_RATIONAL_SOLUTIONS",
        "roots": [str(root) for root in roots],
    }
    if schema == SCHEMA:
        core["witness"] = {
            **witness,
            "substitutions": [
                {"root": str(root), "polynomial_value": str((a * root + b) * root + c),
                 "multiplicity": candidates.count(root)}
                for root in roots
            ],
        }
    digest = hashlib.sha256((json.dumps(core, sort_keys=True, separators=(",", ":")) + "\n").encode()).hexdigest()
    return {**core, "receipt_sha256": digest}


def _explanation(receipt: dict[str, Any]) -> dict[str, Any]:
    witness = receipt["witness"]
    if witness["method"] == "linear_isolation":
        steps = [f"Isolate x as -c/b to get {witness['numerator']}/{witness['denominator']}."]
    else:
        steps = [
            f"Compute b^2 - 4ac to get {witness['discriminant']}, whose square root is {witness['discriminant_square_root']}.",
            f"The quadratic formula gives numerators {witness['numerators'][0]} and {witness['numerators'][1]} over {witness['denominator']}.",
        ]
    for row in witness["substitutions"]:
        multiplicity = " This is a double root." if row["multiplicity"] == 2 else ""
        steps.append(f"At x = {row['root']}, the polynomial equals {row['polynomial_value']}.{multiplicity}")
    return {"status": "RECOMPUTED_WITNESS", "receipt_sha256": receipt["receipt_sha256"], "steps": steps}


def check(inputs: dict[str, Any]) -> dict[str, Any]:
    receipt = _receipt(inputs, SCHEMA)
    return projection.envelope({"case_id": CASE_ID, "verdict": receipt["verdict"], "receipt": receipt,
                                "explanation": _explanation(receipt)}, sources=[SOURCE])


def replay(receipt: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(receipt, dict) or not isinstance(receipt.get("schema"), str) or receipt["schema"] not in RECEIPT_SCHEMAS:
        raise projection.ConnectRefusal("EQUATION_RECEIPT_MISMATCH", "Supply the complete rational-root receipt.")
    try:
        fresh = _receipt(receipt.get("input"), receipt["schema"])
    except projection.ConnectRefusal:
        fresh = None
    if fresh is None or not _same_json_shape(receipt, fresh):
        raise projection.ConnectRefusal("EQUATION_RECEIPT_MISMATCH", "The receipt differs from exact equation recomputation.")
    data = {"verdict": "RECEIPT_VERIFIED", "receipt": fresh}
    if fresh["schema"] == SCHEMA:
        data["explanation"] = _explanation(fresh)
    return projection.envelope(data, sources=[SOURCE])

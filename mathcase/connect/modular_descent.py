"""Prove a diagonal ternary quadratic has only its zero integer solution by descent."""

from __future__ import annotations

import hashlib
import json
import re
from itertools import product
from typing import Any

from mathcase.connect import projection


CASE_ID = "diagonal-quadratic-modular-descent"
SCHEMA = "mathcase-diagonal-quadratic-modular-descent-v1"
SOURCE = "mathcase/connect/modular_descent.py"
PRIMES = (2, 3, 5, 7)
MAX_COEFFICIENT = 10**12
PROVED = "ONLY_ZERO_INTEGER_SOLUTION"
INCONCLUSIVE = "INCONCLUSIVE_MODULUS"

_EQUATION = r"5\s*\*?\s*y\s*\^\s*2\s*-\s*4\s*\*?\s*x\s*\^\s*2\s*=\s*2\s*\*?\s*z\s*\^\s*2"
_ASSERTION = re.compile(
    r"(?:(?:prove|show) (?:that )?)?(?:the equation )?" + _EQUATION
    + r" has no non[- ]?zero integer solutions"
)
_EXISTENCE_QUESTION = re.compile(r"does (?:the equation )?" + _EQUATION + r" have a non[- ]?zero integer solution")


def parse_question(question: Any) -> dict[str, Any] | None:
    if not isinstance(question, str) or len(question) > 500:
        return None
    text = question.casefold().replace("−", "-").replace("²", "^2").replace("**", "^")
    text = " ".join(text.strip().rstrip(".?!").split())
    if _ASSERTION.fullmatch(text) or _EXISTENCE_QUESTION.fullmatch(text):
        return {"coefficients": [-4, 5, -2], "prime": 5}
    return None


def evidence() -> dict[str, Any]:
    return projection.envelope({
        "case_id": CASE_ID,
        "receipt_schema": SCHEMA,
        "scope": "One equation a*x^2 + b*y^2 + c*z^2 = 0 over all integers at one chosen prime.",
        "example_input": {"coefficients": [-4, 5, -2], "prime": 5},
        "supported_primes": list(PRIMES),
        "max_abs_coefficient": MAX_COEFFICIENT,
        "method": "Test every residue triple modulo p^2. A primitive residue has at least one coordinate indivisible by p.",
        "inconclusive_when": "A primitive solution residue survives the chosen modulus. Its lift to an integer solution is unknown.",
    }, sources=[SOURCE])


def _receipt(inputs: Any) -> dict[str, Any]:
    if not isinstance(inputs, dict) or inputs.keys() != {"coefficients", "prime"}:
        raise projection.ConnectRefusal("DESCENT_INPUT_INVALID", "Supply exactly coefficients and prime.")
    coefficients, prime = inputs["coefficients"], inputs["prime"]
    if (not isinstance(coefficients, list) or len(coefficients) != 3
            or any(type(v) is not int or abs(v) > MAX_COEFFICIENT for v in coefficients)
            or not any(coefficients)):
        raise projection.ConnectRefusal(
            "DESCENT_INPUT_INVALID", "Supply three integer coefficients of magnitude at most 10^12, with at least one nonzero."
        )
    if type(prime) is not int or prime not in PRIMES:
        raise projection.ConnectRefusal("DESCENT_INPUT_INVALID", "Choose the prime 2, 3, 5, or 7.")

    a, b, c = coefficients
    modulus = prime**2
    squares = [i * i % modulus for i in range(modulus)]
    roots = primitive = 0
    first_primitive = None
    for x, y, z in product(range(modulus), repeat=3):
        if (a * squares[x] + b * squares[y] + c * squares[z]) % modulus:
            continue
        roots += 1
        if x % prime or y % prime or z % prime:
            primitive += 1
            if first_primitive is None:
                first_primitive = [x, y, z]

    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "input": {"coefficients": [a, b, c], "prime": prime},
        "modulus": modulus,
        "residue_triples_checked": modulus**3,
        "solution_residues": roots,
        "primitive_solution_residues": primitive,
        "primitive_residue": first_primitive,
        "verdict": INCONCLUSIVE if primitive else PROVED,
    }
    canonical = (json.dumps(core, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    return {**core, "receipt_sha256": hashlib.sha256(canonical).hexdigest()}


def check(inputs: Any) -> dict[str, Any]:
    receipt = _receipt(inputs)
    p = receipt["input"]["prime"]
    if receipt["verdict"] == PROVED:
        explanation = (
            f"Every solution modulo {receipt['modulus']} has all three coordinates divisible by {p}. "
            f"Any nonzero integer solution would therefore be divisible by {p} in every coordinate. "
            f"Dividing every coordinate by {p} preserves the equation by homogeneity and strictly decreases "
            "the largest absolute coordinate. Infinite descent leaves only (0, 0, 0)."
        )
    else:
        explanation = (
            f"The residue {receipt['primitive_residue']} solves the congruence modulo {receipt['modulus']} "
            f"with at least one coordinate indivisible by {p}. This test leaves integer solvability undecided."
        )
    return projection.envelope({
        "case_id": CASE_ID, "verdict": receipt["verdict"], "explanation": explanation, "receipt": receipt,
    }, sources=[SOURCE])


def replay(packet: Any) -> dict[str, Any]:
    refusal = projection.ConnectRefusal("DESCENT_REPLAY_MISMATCH", "Supply the complete, unaltered modular descent receipt.")
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise refusal
    try:
        fresh = _receipt(packet.get("input"))
    except projection.ConnectRefusal as exc:
        raise refusal from exc
    if packet.keys() != fresh.keys() or any(
        type(packet[key]) is not type(value) or packet[key] != value for key, value in fresh.items()
    ):
        raise refusal
    residue = packet["primitive_residue"]
    if residue is not None and any(type(coordinate) is not int for coordinate in residue):
        raise refusal
    return projection.envelope({
        "case_id": CASE_ID, "verdict": "RECEIPT_VERIFIED", "receipt": fresh,
    }, sources=[SOURCE])

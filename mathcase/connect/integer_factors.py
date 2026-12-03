"""Exact primality and factorization for bounded positive integers."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from mathcase.connect import projection


CASE_ID = "integer-primality-factorization"
SCHEMA = "mathcase-integer-factorization-v1"
SOURCE = "mathcase/connect/integer_factors.py"
MAX_N = 10**12


def _input(value: Any) -> int:
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,12}", value):
        raise projection.ConnectRefusal("INTEGER_FACTOR_INPUT_INVALID", "n must be a positive decimal string from 2 through 10^12.")
    result = int(value)
    if not 2 <= result <= MAX_N:
        raise projection.ConnectRefusal("INTEGER_FACTOR_INPUT_INVALID", "n must be from 2 through 10^12.")
    return result


def _same_json_shape(left: Any, right: Any) -> bool:
    try:
        return json.dumps(left, sort_keys=True, separators=(",", ":"), allow_nan=False) == json.dumps(
            right, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
    except (TypeError, ValueError):
        return False


def find_case(question: str) -> dict[str, Any]:
    query = question.casefold()
    theorem_or_symbolic = re.search(r"\b(theorem|every|all|conjecture|goldbach|sum of two primes)\b|\bx\b|x[²^]", query)
    has_integer_operand = re.search(r"(?<![a-z0-9^])[0-9]+(?![a-z0-9])", query)
    has_number_intent = re.search(r"\b(prime|primality|factor|factorization|factorisation)\b", query)
    if CASE_ID in query or (has_number_intent and has_integer_operand and not theorem_or_symbolic):
        return projection.envelope({"matches": [{
            "case_id": CASE_ID,
            "title": "Exact primality and factorization for a bounded integer",
            "tool": "mathcase_check_case",
        }]}, sources=[SOURCE])
    return projection.envelope({"matches": []}, sources=[SOURCE])


def get_evidence(case_id: str) -> dict[str, Any]:
    if case_id != CASE_ID:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", f"Use the public case ID {CASE_ID}.")
    return projection.envelope({
        "case_id": CASE_ID,
        "scope": "Exact trial-division primality and prime factorization for one integer n from 2 through 10^12.",
        "example_input": {"n": "360"},
        "assumptions": "Input is a base-10 positive integer string. This is not a test of primality for arbitrary-sized integers.",
        "source": SOURCE,
    }, sources=[SOURCE])


def check(inputs: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(inputs, dict) or set(inputs) != {"n"}:
        raise projection.ConnectRefusal("INTEGER_FACTOR_INPUT_INVALID", "Supply exactly one field named n as a decimal string.")
    original = inputs["n"]
    remaining = _input(original)
    factors = []
    divisor = 2
    while divisor * divisor <= remaining:
        if remaining % divisor == 0:
            exponent = 0
            while remaining % divisor == 0:
                remaining //= divisor
                exponent += 1
            factors.append({"prime": str(divisor), "exponent": exponent})
        divisor = 3 if divisor == 2 else divisor + 2
    if remaining > 1:
        factors.append({"prime": str(remaining), "exponent": 1})
    prime = len(factors) == 1 and factors[0] == {"prime": original, "exponent": 1}
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "input": {"n": original},
        "verdict": "PRIME" if prime else "COMPOSITE",
        "factors": factors,
    }
    digest = hashlib.sha256((json.dumps(core, sort_keys=True, separators=(",", ":")) + "\n").encode()).hexdigest()
    receipt = {**core, "receipt_sha256": digest}
    return projection.envelope({"case_id": CASE_ID, "verdict": core["verdict"], "receipt": receipt}, sources=[SOURCE])


def replay(receipt: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(receipt, dict) or receipt.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("INTEGER_FACTOR_RECEIPT_MISMATCH", "Supply the complete integer factorization receipt.")
    try:
        fresh = check(receipt.get("input"))["data"]["receipt"]
    except projection.ConnectRefusal:
        fresh = None
    if fresh is None or not _same_json_shape(receipt, fresh):
        raise projection.ConnectRefusal("INTEGER_FACTOR_RECEIPT_MISMATCH", "The receipt differs from exact trial-division recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": fresh}, sources=[SOURCE])

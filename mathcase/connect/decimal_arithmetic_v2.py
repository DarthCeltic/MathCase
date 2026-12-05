"""Versioned exact arithmetic receipts with fail-closed legacy handling."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from mathcase.connect import decimal_arithmetic, projection

SCHEMA = "mathcase-decimal-rational-equality-v2"
INTERPRETATION_VERSION = "decimal-rational-equality-v2"
SOURCE = "mathcase/connect/decimal_arithmetic_v2.py"
LEGACY_SCHEMA = decimal_arithmetic.SCHEMA
_LEADING_DOT = re.compile(r"(?<![\w.])\.(?=[0-9])")


def normalize_claim(claim: str) -> str:
    if not isinstance(claim, str):
        raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Give one equality of exact finite expressions.")
    expression = claim.strip()
    if expression.endswith("?") or (expression.endswith(".") and not expression.endswith("..")):
        expression = expression[:-1].rstrip()
    expression = re.sub(r"^(?:is|does|check(?:\s+whether)?|verify|evaluate)\s+", "", expression, flags=re.IGNORECASE)
    expression = re.sub(r"\s+(?:true|correct|an equality)$", "", expression, flags=re.IGNORECASE)
    return expression


def _expression(text: str):
    # The legacy evaluator already enforces depth, exponent and component
    # bounds.  Normalize only the unambiguous leading-dot spelling first.
    return decimal_arithmetic._expression(_LEADING_DOT.sub("0.", text.strip()))


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as error:
        raise projection.ConnectRefusal("ARITHMETIC_RECEIPT_INVALID", "Use a finite JSON receipt.") from error


def check_arithmetic(claim: str) -> dict[str, Any]:
    expression = normalize_claim(claim)
    if len(expression) > 2 * decimal_arithmetic.MAX_SIDE + 1 or expression.count("=") != 1:
        raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Give one equality of at most 481 characters.")
    left_text, right_text = expression.split("=", 1)
    left, right = _expression(left_text), _expression(right_text)
    core = {
        "schema": SCHEMA,
        "interpretation_version": INTERPRETATION_VERSION,
        "claim": claim,
        "normalized_claim": expression,
        "left": str(left),
        "right": str(right),
        "verdict": "ARITHMETIC_TRUE" if left == right else "ARITHMETIC_FALSE",
    }
    receipt = {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}
    return projection.envelope({"verdict": core["verdict"], "receipt": receipt}, sources=[SOURCE])


def verify_arithmetic_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(receipt, dict) or receipt.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("ARITHMETIC_RECEIPT_MISMATCH", "The receipt is not a v2 arithmetic receipt.")
    try:
        expected = check_arithmetic(receipt.get("claim"))["data"]["receipt"]
    except projection.ConnectRefusal:
        expected = None
    if expected is not None and _canonical(receipt) == _canonical(expected):
        return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": expected}, sources=[SOURCE])
    raise projection.ConnectRefusal("ARITHMETIC_RECEIPT_MISMATCH", "The receipt differs from exact v2 recomputation.")


def _same_json_shape(left: Any, right: Any) -> bool:
    try:
        return _canonical(left) == _canonical(right)
    except (TypeError, ValueError):
        return False


def replay_legacy_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Preserve byte-exact legacy receipts while flagging changed semantics."""
    try:
        expected_legacy = decimal_arithmetic.check_arithmetic(receipt.get("claim"))["data"]["receipt"]
    except (projection.ConnectRefusal, TypeError):
        expected_legacy = None
    if not _same_json_shape(receipt, expected_legacy):
        raise projection.ConnectRefusal(
            "ARITHMETIC_RECEIPT_MISMATCH",
            "The legacy receipt differs from its exact historical recomputation.",
        )
    try:
        corrected = check_arithmetic(receipt.get("claim"))
    except projection.ConnectRefusal as error:
        return projection.envelope({
            "verdict": "LEGACY_RECEIPT_REVIEW_REQUIRED",
            "status": "REVIEW_REQUIRED",
            "code": error.code,
            "reason": error.why,
            "legacy_receipt": receipt,
        }, sources=[SOURCE, decimal_arithmetic.SOURCE])
    corrected_receipt = corrected["data"]["receipt"]
    if (receipt.get("left"), receipt.get("right"), receipt.get("verdict")) == (
        corrected_receipt.get("left"), corrected_receipt.get("right"), corrected_receipt.get("verdict")
    ):
        return projection.envelope({
            "verdict": "RECEIPT_VERIFIED",
            "status": "LEGACY_UNCHANGED",
            "receipt": receipt,
            "interpretation_version": INTERPRETATION_VERSION,
        }, sources=[SOURCE, decimal_arithmetic.SOURCE])
    return projection.envelope({
        "verdict": "LEGACY_RECEIPT_SUPERSEDED",
        "status": "SUPERSEDED",
        "legacy_receipt": receipt,
        "corrected_check": corrected["data"],
    }, sources=[SOURCE, decimal_arithmetic.SOURCE])

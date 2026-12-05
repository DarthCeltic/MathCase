"""Versioned, exact checks for closed rational equalities.

This parser deliberately keeps punctuation outside numeric tokens.  The old
decimal receipt schema remains replayable through the compatibility path below,
but a receipt produced by this module records the interpretation version so a
future parser change cannot silently reuse an old reading.
"""

from __future__ import annotations

import ast
from fractions import Fraction
import hashlib
import json
import operator
import re
from typing import Any

from mathcase.connect import decimal_arithmetic as legacy
from mathcase.connect import projection

SCHEMA = "mathcase-decimal-rational-equality-v2"
LEGACY_SCHEMA = legacy.SCHEMA
INTERPRETATION_VERSION = "decimal-rational-equality-v2"
SOURCE = "mathcase/connect/decimal_arithmetic_v2.py"
MAX_SIDE = 240
MAX_DEPTH = 32
MAX_EXPONENT = 100
MAX_COMPONENT = 10**100
BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
DECIMAL_LITERAL = re.compile(r"(?<![\w.])(?:[0-9]+\.[0-9]+|\.[0-9]+)(?![\w.])")


def _strip_sentence_suffix(claim: str) -> str:
    """Remove only an unambiguous sentence suffix, never factorial/ellipsis."""
    text = claim.strip()
    if text.endswith("?"):
        return text[:-1].rstrip()
    if text.endswith("...") or text.endswith("!"):
        return text
    if text.endswith(".") and not text.endswith(".."):
        return text[:-1].rstrip()
    return text


def normalize_claim(claim: str) -> str:
    if not isinstance(claim, str):
        raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Give one equality as text.")
    expression = _strip_sentence_suffix(claim)
    expression = re.sub(
        r"^(?:is|does|check(?:\s+whether)?|verify|evaluate)\s+",
        "",
        expression,
        flags=re.IGNORECASE,
    )
    expression = re.sub(r"\s+(?:true|correct|an equality)$", "", expression, flags=re.IGNORECASE)
    return expression.strip()


def _exact_decimal_literals(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        value = Fraction(match.group(0))
        return f"({value.numerator}/{value.denominator})"

    return DECIMAL_LITERAL.sub(replace, text)


def _expression(text: str) -> Fraction:
    text = text.strip()
    if len(text) > MAX_SIDE:
        raise projection.ConnectRefusal("ARITHMETIC_LIMIT_EXCEEDED", "Each side supports up to 240 characters.")
    if "..." in text or "!" in text:
        raise projection.ConnectRefusal(
            "ARITHMETIC_UNSUPPORTED_NOTATION",
            "Recurring decimals and factorial notation need a clarified checker; this exact route declines them.",
        )
    text = _exact_decimal_literals(text)
    if not re.fullmatch(r"[0-9()+*/^ .\t-]+", text) or "**" in text or "//" in text or "." in text:
        raise projection.ConnectRefusal(
            "ARITHMETIC_INPUT_INVALID",
            "Use integers, finite decimal literals, parentheses, +, -, *, /, and ^.",
        )
    try:
        tree = ast.parse(text.replace("^", "**"), mode="eval")
    except SyntaxError as exc:
        raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "The expression is not well formed.") from exc

    def value(node: ast.expr, depth: int = 0) -> Fraction:
        if depth > MAX_DEPTH:
            raise projection.ConnectRefusal("ARITHMETIC_LIMIT_EXCEEDED", "Expressions support at most 32 nested operations.")
        if isinstance(node, ast.Constant) and type(node.value) is int:
            result = Fraction(node.value)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            result = value(node.operand, depth + 1)
            if isinstance(node.op, ast.USub):
                result = -result
        elif isinstance(node, ast.BinOp) and (type(node.op) in BINARY or isinstance(node.op, ast.Pow)):
            left, right = value(node.left, depth + 1), value(node.right, depth + 1)
            if isinstance(node.op, ast.Pow):
                if right.denominator != 1:
                    raise projection.ConnectRefusal("ARITHMETIC_NONINTEGER_EXPONENT", "Powers require an integer exponent.")
                if abs(right) > MAX_EXPONENT:
                    raise projection.ConnectRefusal("ARITHMETIC_LIMIT_EXCEEDED", "Exponent magnitude must be at most 100.")
                if left == 0 and right < 0:
                    raise projection.ConnectRefusal("ARITHMETIC_DIVISION_BY_ZERO", "Zero cannot have a negative exponent.")
                result = left ** int(right)
            else:
                if isinstance(node.op, ast.Div) and right == 0:
                    raise projection.ConnectRefusal("ARITHMETIC_DIVISION_BY_ZERO", "Division by zero is undefined.")
                result = BINARY[type(node.op)](left, right)
        else:
            raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Only exact rational arithmetic is supported.")
        if abs(result.numerator) > MAX_COMPONENT or result.denominator > MAX_COMPONENT:
            raise projection.ConnectRefusal(
                "ARITHMETIC_LIMIT_EXCEEDED", "Numerators and denominators must be at most 10^100 in magnitude."
            )
        return result

    return value(tree.body)


def check_arithmetic(claim: str) -> dict[str, Any]:
    """Evaluate both sides under the v2 exact finite-decimal grammar."""
    if not isinstance(claim, str) or len(claim) > 2 * MAX_SIDE + 1:
        raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Give one equality of at most 481 characters.")
    expression = normalize_claim(claim)
    if expression.count("=") != 1:
        raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Give one equality of at most 481 characters.")
    left, right = (_expression(side) for side in expression.split("="))
    core = {
        "schema": SCHEMA,
        "interpretation_version": INTERPRETATION_VERSION,
        "claim": claim,
        "normalized_claim": expression,
        "left": str(left),
        "right": str(right),
        "verdict": "ARITHMETIC_TRUE" if left == right else "ARITHMETIC_FALSE",
    }
    canonical = json.dumps(core, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    receipt = {**core, "receipt_sha256": hashlib.sha256(canonical).hexdigest()}
    return projection.envelope({"verdict": core["verdict"], "receipt": receipt}, sources=[SOURCE])


def _same_json_shape(left: Any, right: Any) -> bool:
    try:
        return json.dumps(left, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False) == json.dumps(
            right, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
    except (TypeError, ValueError):
        return False


def _legacy_outcome(receipt: dict[str, Any]) -> dict[str, Any]:
    """Replay a v1 byte-exact receipt, then compare it with today's parser."""
    try:
        expected_legacy = legacy.check_arithmetic(receipt.get("claim"))["data"]["receipt"]
    except (projection.ConnectRefusal, TypeError):
        expected_legacy = None
    if not _same_json_shape(receipt, expected_legacy):
        raise projection.ConnectRefusal(
            "ARITHMETIC_RECEIPT_MISMATCH", "The legacy receipt differs from its exact historical recomputation."
        )
    try:
        corrected = check_arithmetic(receipt.get("claim"))["data"]["receipt"]
    except projection.ConnectRefusal as exc:
        return projection.envelope(
            {
                "verdict": "LEGACY_RECEIPT_REVIEW_REQUIRED",
                "status": "REVIEW_REQUIRED",
                "reason": "The legacy notation is unsupported by the current exact grammar.",
                "code": exc.code,
                "legacy_receipt": receipt,
                "corrected_check": {"status": "NOT_RUN", "code": exc.code, "why": str(exc)},
            },
            sources=[SOURCE, legacy.SOURCE],
        )
    if (receipt.get("left"), receipt.get("right"), receipt.get("verdict")) != (
        corrected.get("left"), corrected.get("right"), corrected.get("verdict")
    ):
        return projection.envelope(
            {
                "verdict": "LEGACY_RECEIPT_SUPERSEDED",
                "status": "SUPERSEDED",
                "reason": "The old parser interpreted this claim differently.",
                "legacy_receipt": receipt,
                "corrected_check": corrected,
            },
            sources=[SOURCE, legacy.SOURCE],
        )
    return projection.envelope(
        {
            "verdict": "RECEIPT_VERIFIED",
            "status": "LEGACY_UNCHANGED",
            "receipt": receipt,
            "interpretation_version": INTERPRETATION_VERSION,
        },
        sources=[SOURCE, legacy.SOURCE],
    )


def verify_arithmetic_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Replay v2 receipts and classify old v1 receipts without upgrading them."""
    if isinstance(receipt, dict) and receipt.get("schema") == SCHEMA:
        try:
            expected = check_arithmetic(receipt.get("claim"))["data"]["receipt"]
        except projection.ConnectRefusal:
            expected = None
        if _same_json_shape(receipt, expected):
            return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": expected}, sources=[SOURCE])
        raise projection.ConnectRefusal(
            "ARITHMETIC_RECEIPT_MISMATCH", "The receipt differs from the exact v2 recomputation for its claim."
        )
    if isinstance(receipt, dict) and receipt.get("schema") == LEGACY_SCHEMA:
        return _legacy_outcome(receipt)
    raise projection.ConnectRefusal("ARITHMETIC_RECEIPT_MISMATCH", "The receipt schema is not a supported arithmetic version.")

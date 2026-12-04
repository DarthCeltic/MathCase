"""Replayable exact checks of closed rational-number equalities."""

from __future__ import annotations

import argparse
import ast
from fractions import Fraction
import hashlib
import json
import operator
from pathlib import Path
import re
from typing import Any

from mathcase.connect import projection

SCHEMA = "mathcase-decimal-rational-equality-v1"
SOURCE = "mathcase/connect/decimal_arithmetic.py"
MAX_SIDE = 240
MAX_DEPTH = 32
MAX_EXPONENT = 100
MAX_COMPONENT = 10**100
BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
DECIMAL_LITERAL = re.compile(r"(?<![\w.])([0-9]+\.[0-9]+)(?![\w.])")


def _exact_decimal_literals(text: str) -> str:
    """Rewrite decimal literals as rational syntax before Python parses them."""
    def replace(match: re.Match[str]) -> str:
        value = Fraction(match.group(1))
        return f"({value.numerator}/{value.denominator})"

    return DECIMAL_LITERAL.sub(replace, text)


def normalize_claim(claim: str) -> str:
    expression = claim.strip().strip("?!. ")
    expression = re.sub(
        r"^(?:is|does|check(?:\s+whether)?|verify|evaluate)\s+",
        "",
        expression,
        flags=re.IGNORECASE,
    )
    expression = re.sub(r"\s+(?:true|correct|an equality)$", "", expression, flags=re.IGNORECASE)
    return expression


def _expression(text: str) -> Fraction:
    text = text.strip()
    if len(text) > MAX_SIDE:
        raise projection.ConnectRefusal("ARITHMETIC_LIMIT_EXCEEDED", "Each side supports up to 240 characters.")
    text = _exact_decimal_literals(text)
    if not re.fullmatch(r"[0-9()+*/^ \t-]+", text) or "**" in text or "//" in text:
        raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Use integers, exact decimal literals, parentheses, +, -, *, /, and ^.")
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
            raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Only rational arithmetic expressions are supported.")
        if abs(result.numerator) > MAX_COMPONENT or result.denominator > MAX_COMPONENT:
            raise projection.ConnectRefusal("ARITHMETIC_LIMIT_EXCEEDED", "Numerators and denominators must be at most 10^100 in magnitude.")
        return result

    return value(tree.body)


def check_arithmetic(claim: str) -> dict[str, Any]:
    """Evaluate both sides, returning exact reduced rationals."""
    if not isinstance(claim, str) or len(claim) > 2 * MAX_SIDE + 1:
        raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Give one equality of at most 481 characters.")
    expression = normalize_claim(claim)
    if expression.count("=") != 1:
        raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Give one equality of at most 481 characters.")
    left, right = (_expression(side) for side in expression.split("="))
    core = {
        "schema": SCHEMA,
        "claim": claim,
        "left": str(left),
        "right": str(right),
        "verdict": "ARITHMETIC_TRUE" if left == right else "ARITHMETIC_FALSE",
    }
    canonical = json.dumps(core, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    receipt = {**core, "receipt_sha256": hashlib.sha256(canonical).hexdigest()}
    return projection.envelope({"verdict": core["verdict"], "receipt": receipt}, sources=[SOURCE])


def verify_arithmetic_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Replay both expressions and require every field and digest to agree."""
    if isinstance(receipt, dict) and receipt.get("schema") == SCHEMA:
        try:
            expected = check_arithmetic(receipt.get("claim"))["data"]["receipt"]
        except projection.ConnectRefusal:
            expected = None
        if _same_json_shape(receipt, expected):
            return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": expected}, sources=[SOURCE])
    raise projection.ConnectRefusal(
        "ARITHMETIC_RECEIPT_MISMATCH", "The receipt differs from the exact recomputation for its claim."
    )


def _same_json_shape(left: Any, right: Any) -> bool:
    try:
        return json.dumps(left, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False) == json.dumps(
            right, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
    except (TypeError, ValueError):
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay the data.receipt JSON from mathcase_check_arithmetic.")
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    try:
        result = verify_arithmetic_receipt(json.loads(args.receipt.read_text(encoding="utf-8")))
    except projection.ConnectRefusal as exc:
        print(json.dumps({"contract": projection.CONTRACT, **exc.as_dict()}))
        return 1
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

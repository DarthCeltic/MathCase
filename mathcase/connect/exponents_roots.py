"""Exact exponent, root and integral-log checks.

The interface is deliberately typed JSON.  Integer powers use exact
``Fraction`` arithmetic; roots are accepted when they are perfect rational
roots or as an exact symbolic square root; logarithms are accepted only when
the answer is an integer exponent.  No floating-point approximation is used.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from fractions import Fraction
from typing import Any

from mathcase.connect import projection


CASE_ID = "structured-exponents-roots-logs"
SCHEMA = "mathcase-exponents-roots-v1"
SOURCE = "mathcase/connect/exponents_roots.py"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact integer and rational powers, perfect rational roots, symbolic square roots, "
    "and integral logarithms under bounded typed inputs; no floating-point approximation."
)
KINDS = {"power", "root", "log", "power_identity"}
MAX_ABS = 10**30
MAX_EXPONENT = 1000


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _power_base_text(value: Fraction) -> str:
    text = _fraction_text(value)
    return f"({text})" if value < 0 or value.denominator != 1 else text


def _fraction(value: Any, field: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise _refusal("EXPONENT_INPUT_INVALID", f"{field} must be an exact integer, decimal or fraction string.")
    text = str(value).strip()
    if not text or len(text) > 80:
        raise _refusal("EXPONENT_INPUT_INVALID", f"{field} must be a short exact number.")
    try:
        result = Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise _refusal("EXPONENT_INPUT_INVALID", f"{field} is not an exact rational number.") from exc
    if abs(result.numerator) > MAX_ABS or result.denominator > MAX_ABS:
        raise _refusal("EXPONENT_LIMIT_EXCEEDED", "Exact values exceed the declared rational size limit.")
    return result


def _json(text: str, field: str) -> dict[str, Any]:
    if not isinstance(text, str) or not text.strip() or len(text) > 3000:
        raise _refusal("EXPONENT_INPUT_INVALID", f"{field} must be a non-empty JSON object.")
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _refusal("EXPONENT_INPUT_INVALID", f"{field} must be valid JSON.") from exc
    if not isinstance(value, dict):
        raise _refusal("EXPONENT_INPUT_INVALID", f"{field} must be a JSON object.")
    return value


def _integer(value: Any, field: str, *, minimum: int | None = None, maximum: int = MAX_EXPONENT) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _refusal("EXPONENT_INPUT_INVALID", f"{field} must be an integer.")
    if value < (minimum if minimum is not None else -maximum) or value > maximum:
        raise _refusal("EXPONENT_LIMIT_EXCEEDED", f"{field} must be within the declared bound.")
    return value


def _parse_answer(value: str, *, symbolic: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _refusal("EXPONENT_INPUT_INVALID", "answer must be an exact value.")
    text = value.strip().lower().replace("√", "sqrt")
    if symbolic:
        text = re.sub(r"\s+", "", text)
        if re.fullmatch(r"sqrt\([+-]?\d+(?:/\d+)?\)", text):
            radicand = text[text.index("(") + 1 : -1]
            return _sqrt_symbol(_fraction(radicand, "answer"))
        if re.fullmatch(r"[+-]?\d+(?:/\d+)?(?:\*sqrt\([+-]?\d+(?:/\d+)?\))?", text):
            if "*sqrt(" in text:
                coefficient, inner = text.split("*sqrt(", 1)
                return f"{_fraction_text(_fraction(coefficient, 'answer'))}*{_sqrt_symbol(_fraction(inner[:-1], 'answer'))}"
            return _fraction_text(_fraction(text, "answer"))
    return _fraction_text(_fraction(text, "answer"))


def _sqrt_symbol(value: Fraction) -> str:
    if value < 0:
        raise _refusal("ROOT_DOMAIN_INVALID", "A real root requires a non-negative radicand.")
    if value == 0:
        return "0"
    n, d = value.numerator, value.denominator
    nr, dr = math.isqrt(n), math.isqrt(d)
    if nr * nr == n and dr * dr == d:
        return _fraction_text(Fraction(nr, dr))
    # Pull out square factors for a compact exact symbolic form.
    outside_n = outside_d = 1
    factor = 2
    while factor * factor <= n:
        while n % (factor * factor) == 0:
            n //= factor * factor
            outside_n *= factor
        factor += 1
    factor = 2
    while factor * factor <= d:
        while d % (factor * factor) == 0:
            d //= factor * factor
            outside_d *= factor
        factor += 1
    outside = Fraction(outside_n, outside_d)
    inner = Fraction(n, d)
    radical = f"sqrt({_fraction_text(inner)})"
    if outside == 1:
        return radical
    return f"{_fraction_text(outside)}*{radical}"


def _nth_perfect_root(value: Fraction, index: int) -> Fraction | None:
    if value < 0 and index % 2 == 0:
        return None
    sign = -1 if value < 0 else 1
    n, d = abs(value.numerator), value.denominator
    def integer_root(value: int) -> int | None:
        if value == 0:
            return 0
        low, high = 0, 1
        while high**index <= value:
            high *= 2
        while low + 1 < high:
            middle = (low + high) // 2
            if middle**index <= value:
                low = middle
            else:
                high = middle
        return low if low**index == value else None

    nroot = integer_root(n)
    droot = integer_root(d)
    if nroot is None or droot is None or droot == 0:
        return None
    return Fraction(sign * nroot, droot)


def _canonical_problem(kind: str, raw: dict[str, Any]) -> str:
    if kind == "power":
        return json.dumps({"base": _fraction_text(_fraction(raw["base"], "base")), "exponent": _integer(raw["exponent"], "exponent")}, sort_keys=True, separators=(",", ":"))
    if kind == "root":
        return json.dumps({"radicand": _fraction_text(_fraction(raw["radicand"], "radicand")), "index": _integer(raw["index"], "index", minimum=2, maximum=12)}, sort_keys=True, separators=(",", ":"))
    if kind == "log":
        return json.dumps({"base": _fraction_text(_fraction(raw["base"], "base")), "argument": _fraction_text(_fraction(raw["argument"], "argument"))}, sort_keys=True, separators=(",", ":"))
    return json.dumps({"base": _fraction_text(_fraction(raw["base"], "base")), "left_exponent": _integer(raw["left_exponent"], "left_exponent"), "right_exponent": _integer(raw["right_exponent"], "right_exponent"), "operator": raw["operator"]}, sort_keys=True, separators=(",", ":"))


def _compute(kind: str, raw: dict[str, Any]) -> tuple[str, str, list[str], str, bool]:
    if kind == "power":
        base = _fraction(raw.get("base"), "base")
        exponent = _integer(raw.get("exponent"), "exponent")
        if base == 0 and exponent < 0:
            raise _refusal("POWER_UNDEFINED", "Zero to a negative power is undefined.")
        computed = _fraction_text(base**exponent)
        return computed, f"{_power_base_text(base)}^{exponent}", [f"Read base {_fraction_text(base)} and exponent {exponent}.", "Applied exact integer power arithmetic."], _canonical_problem(kind, raw), False
    if kind == "root":
        radicand = _fraction(raw.get("radicand"), "radicand")
        index = _integer(raw.get("index"), "index", minimum=2, maximum=12)
        perfect = _nth_perfect_root(radicand, index)
        if perfect is not None:
            computed = _fraction_text(perfect)
        elif index == 2:
            computed = _sqrt_symbol(radicand)
        else:
            raise _refusal("ROOT_NOT_EXACT", "Only perfect rational roots are accepted for indices above 2.")
        symbol = "√" if index == 2 else f"root_{index}"
        return computed, f"{symbol}({_fraction_text(radicand)})", [f"Read radicand {_fraction_text(radicand)} and index {index}.", f"Computed the exact root as {computed}."], _canonical_problem(kind, raw), True
    if kind == "log":
        base = _fraction(raw.get("base"), "base")
        argument = _fraction(raw.get("argument"), "argument")
        if base <= 1 or argument <= 0:
            raise _refusal("LOG_DOMAIN_INVALID", "A logarithm needs base greater than 1 and a positive argument.")
        for denominator in range(1, 13):
            root = _nth_perfect_root(base, denominator)
            if root is None or root <= 0:
                continue
            for numerator in range(-MAX_EXPONENT, MAX_EXPONENT + 1):
                if root ** numerator == argument:
                    exponent = Fraction(numerator, denominator)
                    computed = _fraction_text(exponent)
                    return computed, f"log_{_fraction_text(base)}({_fraction_text(argument)})", [f"Read base {_fraction_text(base)} and argument {_fraction_text(argument)}.", f"Checked base^{computed} = {_fraction_text(argument)} exactly."], _canonical_problem(kind, raw), False
        raise _refusal("LOG_NOT_INTEGRAL", "The supplied logarithm is not an exact rational exponent in the bounded exact domain.")
    base = _fraction(raw.get("base"), "base")
    left = _integer(raw.get("left_exponent"), "left_exponent")
    right = _integer(raw.get("right_exponent"), "right_exponent")
    operator = raw.get("operator")
    if operator not in {"+", "-", "*", "/"}:
        raise _refusal("POWER_INPUT_INVALID", "operator must be one of +, -, *, /." )
    if base == 0 and (left < 0 or right < 0 or (operator in {"-", "/"} and (right != 0 or left < right))):
        raise _refusal("POWER_UNDEFINED", "The supplied zero-base exponent identity is undefined.")
    if operator == "+":
        expected = base ** (left + right)
        claimed = base**left * base**right
    elif operator == "-":
        if base == 0 and right > left:
            raise _refusal("POWER_UNDEFINED", "Zero to a negative power is undefined.")
        expected = base ** (left - right)
        claimed = base**left / base**right
    elif operator == "*":
        expected = base ** (left * right)
        claimed = (base**left) ** right
    else:
        if base == 0 and (left < 0 or right < 0):
            raise _refusal("POWER_UNDEFINED", "Zero to a negative power is undefined.")
        try:
            expected = base ** (left - right)
            claimed = base**left / base**right
        except ZeroDivisionError as exc:
            raise _refusal("POWER_UNDEFINED", "This exponent quotient is undefined for the supplied base.") from exc
    computed = "true" if claimed == expected else "false"
    base_text = _power_base_text(base)
    if operator == "+":
        label = f"{base_text}^{left} * {base_text}^{right} = {base_text}^{left + right}"
    elif operator == "-":
        label = f"{base_text}^{left} / {base_text}^{right} = {base_text}^{left - right}"
    elif operator == "*":
        label = f"({base_text}^{left})^{right} = {base_text}^{left * right}"
    else:
        label = f"{base_text}^{left} / {base_text}^{right} = {base_text}^{left - right}"
    return computed, label, ["Evaluated both sides with exact powers.", f"Compared the checked identity {label}."], _canonical_problem(kind, raw), False


def check_exponents(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("EXPONENT_KIND_UNSUPPORTED", "Use one of power, root, log or power_identity.")
    raw = _json(problem, "problem")
    computed, label, worked, canonical_problem, symbolic = _compute(kind, raw)
    claimed = _parse_answer(answer, symbolic=symbolic) if kind != "power_identity" else str(answer).strip().lower()
    if kind == "power_identity" and claimed not in {"true", "false"}:
        raise _refusal("EXPONENT_INPUT_INVALID", "power_identity answer must be true or false.")
    verdict = "EXPONENT_TRUE" if claimed == computed else "EXPONENT_FALSE"
    if kind == "power_identity":
        if verdict == "EXPONENT_TRUE":
            sentence = f"True — {label}"
        elif computed == "true":
            sentence = "False — the identity holds; the claim said it does not."
        else:
            sentence = "False — the identity does not hold; the claim said it does."
    else:
        sentence = f"True — {label} = {computed}" if verdict == "EXPONENT_TRUE" else f"False — {label} = {computed}, not {claimed}"
    core = {"schema": SCHEMA, "case_id": CASE_ID, "kind": kind, "problem": canonical_problem, "answer": claimed, "computed": computed, "verdict": verdict, "scope": SCOPE, "limits": {"maximum_exponent": MAX_EXPONENT, "maximum_absolute_value": MAX_ABS}}
    if kind == "power" and _fraction(raw.get("base"), "base") == 0 and _integer(raw.get("exponent"), "exponent") == 0:
        # The plain-language 0^0 route is an explicit product convention.  It
        # is receipt-bound so removing or changing this field invalidates the
        # replay; caret arithmetic receipts use their historical schema and
        # remain byte-for-byte unchanged.
        core["convention"] = "0^0 = 1"
    digest = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
    receipt = {**core, "receipt_sha256": digest}
    return projection.envelope({"case_id": CASE_ID, "kind": kind, "verdict": verdict, "answer_sentence": sentence, "how_worked": worked, "not_checked": "Only this typed exact power, root or integral logarithm was checked; no approximation or broader identity was inferred.", "scope": SCOPE, "limits": core["limits"], "receipt": receipt, "board_url": BOARD_URL}, sources=[SOURCE], untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"])


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = check_exponents(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("EXPONENT_RECEIPT_INVALID", "The exponent receipt is missing a required field.") from exc
    if json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True) != json.dumps(expected, sort_keys=True, separators=(",", ":"), ensure_ascii=True):
        raise _refusal("EXPONENT_REPLAY_MISMATCH", "The saved exponent receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE}, sources=[SOURCE])

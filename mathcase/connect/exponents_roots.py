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
from typing import Any, NamedTuple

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


class Surd(NamedTuple):
    """A real number of the form sign * sqrt(square), compared by value, not by spelling.

    ``square`` is the exact square of the number; ``sign`` is -1, 0 or 1.  Every
    spelling the reader accepts (``sqrt(1/2)``, ``1/2*sqrt(2)``, ``sqrt(2)/2``,
    ``1/sqrt(2)``, ``0.5*sqrt(2)``, plain rationals, decimals) lands on one value.
    """

    sign: int
    square: Fraction


class SurdProblem(ValueError):
    """The text is not a surd the shared reader accepts.

    ``kind`` is ``unreadable``, ``negative`` (a negative radicand) or ``large``.
    Each door maps it onto its own refusal code.
    """

    def __init__(self, kind: str, detail: str) -> None:
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


_SURD_NUMBER = r"(?:\d{1,30}(?:\.\d{1,30})?|\.\d{1,30})"
_SURD_RATIONAL = rf"{_SURD_NUMBER}(?:/\d{{1,30}})?"
_SURD_TIMES = re.compile(rf"([+-])?(?:({_SURD_RATIONAL})\*)?sqrt\(([+-]?{_SURD_RATIONAL})\)(?:/({_SURD_NUMBER}))?")
_SURD_OVER = re.compile(rf"([+-])?({_SURD_RATIONAL})/sqrt\(([+-]?{_SURD_RATIONAL})\)")
_SURD_PLAIN = re.compile(rf"[+-]?{_SURD_RATIONAL}")
_SURD_RADICAL_NUMBER = re.compile(r"√\s*(\d{1,30}(?:\.\d{1,30})?|\.\d{1,30})")
_FACTOR_LIMIT = 10**6


def _surd_fraction(text: str) -> Fraction:
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise SurdProblem("unreadable", "not an exact number") from exc


def _surd_of_rational(value: Fraction) -> Surd:
    if abs(value.numerator) > MAX_ABS or value.denominator > MAX_ABS:
        raise SurdProblem("large", "exact values exceed the declared rational size limit")
    return Surd((value > 0) - (value < 0), value * value)


def read_surd(value: Any) -> Surd:
    """Read an exact real value written as a rational or with one square root.

    Accepted: ``q``, ``sqrt(a)``, ``c*sqrt(a)``, ``sqrt(a)/d``, ``c*sqrt(a)/d`` and
    ``c/sqrt(a)`` with an optional leading sign; ``q``, ``a`` and ``c`` are
    integers, terminating decimals or fractions and ``d`` is an integer or
    decimal.  The radical sign may stand for ``sqrt`` (``√2``, ``√(2)``).
    Spaces between tokens are ignored; a space between two digits is not one number.
    Anything else raises ``SurdProblem``.  Every door reads its answers here.
    """
    if not isinstance(value, str) or not value.strip() or len(value) > 120:
        raise SurdProblem("unreadable", "an exact value is required")
    text = value.strip().lower()
    if re.search(r"[\d.]\s+[\d.]", text):
        raise SurdProblem("unreadable", "a space inside a number")
    text = re.sub(r"\s+", "", text)
    text = _SURD_RADICAL_NUMBER.sub(r"sqrt(\1)", text).replace("√", "sqrt")
    if "sqrt" not in text:
        if not _SURD_PLAIN.fullmatch(text):
            raise SurdProblem("unreadable", "it is not a number or a single square root")
        return _surd_of_rational(_surd_fraction(text))
    sign: str | None
    match = _SURD_TIMES.fullmatch(text)
    if match:
        sign, coefficient, radicand, divisor = match.groups()
        scale = _surd_fraction(coefficient) if coefficient else Fraction(1)
        if divisor is not None:
            divisor_value = _surd_fraction(divisor)
            if divisor_value == 0:
                raise SurdProblem("unreadable", "division by zero")
            scale /= divisor_value
    else:
        match = _SURD_OVER.fullmatch(text)
        if not match:
            raise SurdProblem("unreadable", "it is not a number or a single square root")
        sign, numerator, radicand, _unused = (*match.groups(), None)
        radicand_value = _surd_fraction(radicand)
        if radicand_value < 0:
            raise SurdProblem("negative", "a real root requires a non-negative radicand")
        if radicand_value == 0:
            raise SurdProblem("unreadable", "division by zero")
        # c/sqrt(a) = (c/a) * sqrt(a)
        scale = _surd_fraction(numerator) / radicand_value
    radicand_value = _surd_fraction(radicand)
    if radicand_value < 0:
        raise SurdProblem("negative", "a real root requires a non-negative radicand")
    square = scale * scale * radicand_value
    if square.numerator > MAX_ABS**4 or square.denominator > MAX_ABS**4:
        raise SurdProblem("large", "exact values exceed the declared rational size limit")
    if square == 0:
        return Surd(0, Fraction(0))
    return Surd(-1 if sign == "-" else 1, square)


def _perfect_square_root(value: Fraction) -> Fraction | None:
    numerator_root, denominator_root = math.isqrt(value.numerator), math.isqrt(value.denominator)
    if numerator_root * numerator_root == value.numerator and denominator_root * denominator_root == value.denominator:
        return Fraction(numerator_root, denominator_root)
    return None


def _split_square(number: int) -> tuple[int, int]:
    """Return (outside, inside) with number == outside**2 * inside, by bounded trial division."""
    outside = 1
    factor = 2
    while factor * factor <= number and factor <= _FACTOR_LIMIT:
        while number % (factor * factor) == 0:
            number //= factor * factor
            outside *= factor
        factor += 1 if factor == 2 else 2
    return outside, number


def surd_receipt_text(value: Surd) -> str:
    """The text a receipt keeps for a value: ``3``, ``sqrt(1/2)``, ``4*sqrt(2)``, ``-2*sqrt(3)``.

    It is the historical canonical spelling, so verdicts that stand keep their receipts.
    """
    if value.sign == 0:
        return "0"
    exact = _perfect_square_root(value.square)
    if exact is not None:
        return _fraction_text(exact * value.sign)
    outside_n, inside_n = _split_square(value.square.numerator)
    outside_d, inside_d = _split_square(value.square.denominator)
    outside = Fraction(outside_n, outside_d)
    radical = f"sqrt({_fraction_text(Fraction(inside_n, inside_d))})"
    text = radical if outside == 1 else f"{_fraction_text(outside)}*{radical}"
    return text if value.sign > 0 else f"-{text}"


def surd_display_text(value: Surd) -> str:
    """The one rationalized spelling every door shows: ``3``, ``sqrt(2)/2``, ``4*sqrt(2)``, ``2*sqrt(2)/3``."""
    if value.sign == 0:
        return "0"
    exact = _perfect_square_root(value.square)
    if exact is not None:
        return _fraction_text(exact * value.sign)
    # sqrt(n/d) = sqrt(n*d)/d
    outside, inside = _split_square(value.square.numerator * value.square.denominator)
    scale = Fraction(outside, value.square.denominator)
    radical = f"sqrt({inside})"
    top = radical if scale.numerator == 1 else f"{scale.numerator}*{radical}"
    text = top if scale.denominator == 1 else f"{top}/{scale.denominator}"
    return text if value.sign > 0 else f"-{text}"


def surd_refusal_text(problem: SurdProblem) -> str:
    """The one sentence every door gives for an answer the shared reader cannot read."""
    return f"The answer is not in a form this checker reads ({problem.detail}); use a number, a fraction or a square root such as sqrt(2)/2 or 3*sqrt(2)."


def _surd_refusal(problem: SurdProblem) -> projection.ConnectRefusal:
    if problem.kind == "negative":
        return _refusal("ROOT_DOMAIN_INVALID", "A real root requires a non-negative radicand.")
    if problem.kind == "large":
        return _refusal("EXPONENT_LIMIT_EXCEEDED", "Exact values exceed the declared rational size limit.")
    return _refusal("EXPONENT_INPUT_INVALID", surd_refusal_text(problem))


def _parse_answer(value: str, *, symbolic: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _refusal("EXPONENT_INPUT_INVALID", "answer must be an exact value.")
    if symbolic:
        try:
            return surd_receipt_text(read_surd(value))
        except SurdProblem as problem:
            raise _surd_refusal(problem) from problem
    return _fraction_text(_fraction(value.strip().lower().replace("√", "sqrt"), "answer"))


def _sqrt_symbol(value: Fraction) -> str:
    if value < 0:
        raise _refusal("ROOT_DOMAIN_INVALID", "A real root requires a non-negative radicand.")
    return surd_receipt_text(Surd(1 if value else 0, value))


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
    computed_shown, claimed_shown = computed, claimed
    if symbolic:
        # Roots are numbers, so equal values are equal whatever the spelling; the
        # receipt keeps the historical canonical text, the sentence one rationalized form.
        computed_value, claimed_value = read_surd(computed), read_surd(claimed)
        computed_shown, claimed_shown = surd_display_text(computed_value), surd_display_text(claimed_value)
        verdict = "EXPONENT_TRUE" if claimed_value == computed_value else "EXPONENT_FALSE"
    else:
        verdict = "EXPONENT_TRUE" if claimed == computed else "EXPONENT_FALSE"
    if kind == "power_identity":
        if verdict == "EXPONENT_TRUE":
            sentence = f"True — {label}"
        elif computed == "true":
            sentence = "False — the identity holds; the claim said it does not."
        else:
            sentence = "False — the identity does not hold; the claim said it does."
    else:
        sentence = f"True — {label} = {computed_shown}" if verdict == "EXPONENT_TRUE" else f"False — {label} = {computed_shown}, not {claimed_shown}"
    core = {"schema": SCHEMA, "case_id": CASE_ID, "kind": kind, "problem": canonical_problem, "answer": claimed, "computed": computed, "verdict": verdict, "scope": SCOPE, "limits": {"maximum_exponent": MAX_EXPONENT, "maximum_absolute_value": str(MAX_ABS)}}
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
        expected = projection.replay_receipt(
            packet,
            lambda: check_exponents(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"],
            "EXPONENT_REPLAY_MISMATCH",
            "The saved exponent receipt differs from exact recomputation.",
        )
    except KeyError as exc:
        raise _refusal("EXPONENT_RECEIPT_INVALID", "The exponent receipt is missing a required field.") from exc
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE}, sources=[SOURCE])

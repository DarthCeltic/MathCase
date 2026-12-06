"""Bounded exact arithmetic for rectangular complex numbers.

This connector deliberately stays on the rectangular, rational boundary.  A
complex number is supplied as ``{"real":"a","imag":"b"}``, where both
components are exact rational strings.  The checker never converts through
Python's floating-point ``complex`` type, and it does not infer polar forms,
roots, logarithms, or trigonometric identities.
"""

from __future__ import annotations

import hashlib
import json
import re
from fractions import Fraction
from typing import Any

from mathcase.connect import projection


CASE_ID = "exact-complex-arithmetic"
SCHEMA = "mathcase-complex-arithmetic-v1"
INTERPRETATION_VERSION = "complex-rectangular-rational-v1"
SOURCE = "mathcase/connect/complex_numbers.py"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact rectangular complex arithmetic with rational real and imaginary "
    "components: addition, subtraction, multiplication, division by a "
    "nonzero rational complex number, conjugation and modulus squared."
)
KINDS = {
    "complex_add",
    "complex_subtract",
    "complex_multiply",
    "complex_divide",
    "complex_conjugate",
    "complex_modulus_squared",
}
MAX_INPUT = 600
MAX_ABS = 10**12
_RATIONAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:/[0-9]+)?\Z")


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _fraction(value: Any, field: str) -> Fraction:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 80:
        raise _refusal("COMPLEX_INPUT_INVALID", f"{field} must be a short exact rational string.")
    text = value.strip()
    if not _RATIONAL.fullmatch(text):
        raise _refusal("COMPLEX_INPUT_INVALID", f"{field} must be an exact integer, decimal or fraction.")
    try:
        parsed = Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise _refusal("COMPLEX_INPUT_INVALID", f"{field} must be an exact integer, decimal or fraction.") from exc
    if abs(parsed.numerator) > MAX_ABS or parsed.denominator > MAX_ABS:
        raise _refusal("COMPLEX_LIMIT_EXCEEDED", "A rational component exceeds the declared exact-size limit.")
    return parsed


def _component(raw: Any, field: str) -> Fraction:
    return _fraction(raw, field)


def _complex(raw: Any, field: str) -> tuple[Fraction, Fraction]:
    if not isinstance(raw, dict) or set(raw) != {"real", "imag"}:
        raise _refusal("COMPLEX_INPUT_INVALID", f"{field} must contain exactly real and imag rational strings.")
    return _component(raw["real"], f"{field}.real"), _component(raw["imag"], f"{field}.imag")


def _check_size(value: Fraction) -> Fraction:
    if abs(value.numerator) > MAX_ABS or value.denominator > MAX_ABS:
        raise _refusal("COMPLEX_LIMIT_EXCEEDED", "The exact result exceeds the declared rational-size limit.")
    return value


def _canonical_complex(value: tuple[Fraction, Fraction]) -> dict[str, str]:
    return {"imag": _fraction_text(_check_size(value[1])), "real": _fraction_text(_check_size(value[0]))}


def _canonical_problem(kind: str, raw: dict[str, Any]) -> tuple[dict[str, str] | dict[str, dict[str, str]], str, tuple[Fraction, Fraction], tuple[Fraction, Fraction] | None]:
    binary = kind in {"complex_add", "complex_subtract", "complex_multiply", "complex_divide"}
    if binary:
        if set(raw) != {"left", "right"}:
            raise _refusal("COMPLEX_INPUT_INVALID", "Binary operations require exactly left and right values.")
        left = _complex(raw["left"], "left")
        right = _complex(raw["right"], "right")
        canonical = {"left": _canonical_complex(left), "right": _canonical_complex(right)}
        return canonical, json.dumps(canonical, sort_keys=True, separators=(",", ":")), left, right
    if set(raw) != {"value"}:
        raise _refusal("COMPLEX_INPUT_INVALID", "Unary operations require exactly one value field.")
    value = _complex(raw["value"], "value")
    canonical = {"value": _canonical_complex(value)}
    return canonical, json.dumps(canonical, sort_keys=True, separators=(",", ":")), value, None


def _problem(problem: str) -> dict[str, Any]:
    if not isinstance(problem, str) or not problem.strip() or len(problem) > MAX_INPUT:
        raise _refusal("COMPLEX_INPUT_INVALID", f"problem must be a non-empty JSON object of at most {MAX_INPUT} characters.")
    try:
        raw = json.loads(problem)
    except json.JSONDecodeError as exc:
        raise _refusal("COMPLEX_INPUT_INVALID", "problem must be valid JSON; floating-point values are not accepted.") from exc
    if not isinstance(raw, dict):
        raise _refusal("COMPLEX_INPUT_INVALID", "problem must be a JSON object.")
    return raw


def _answer_complex(answer: str) -> tuple[Fraction, Fraction]:
    if not isinstance(answer, str) or not answer.strip() or len(answer) > MAX_INPUT:
        raise _refusal("COMPLEX_INPUT_INVALID", "answer must be a JSON object with exact real and imag strings.")
    try:
        raw = json.loads(answer)
    except json.JSONDecodeError as exc:
        raise _refusal("COMPLEX_INPUT_INVALID", "complex answers must be a JSON object.") from exc
    return _complex(raw, "answer")


def _answer_fraction(answer: str) -> Fraction:
    return _fraction(answer, "answer")


def _answer_json(value: tuple[Fraction, Fraction]) -> str:
    return json.dumps(_canonical_complex(value), sort_keys=True, separators=(",", ":"))


def _component_text(value: Fraction, *, imaginary: bool = False) -> str:
    text = _fraction_text(abs(value))
    if imaginary and abs(value) == 1:
        return "i"
    if imaginary:
        return f"{text}i"
    return text


def _complex_text(value: tuple[Fraction, Fraction]) -> str:
    real, imag = value
    if real == 0 and imag == 0:
        return "0"
    if real == 0:
        sign = "-" if imag < 0 else ""
        return sign + _component_text(imag, imaginary=True)
    if imag == 0:
        return _fraction_text(real)
    sign = "+" if imag > 0 else "-"
    return f"{_fraction_text(real)} {sign} {_component_text(imag, imaginary=True)}"


def _operation_text(kind: str, left: tuple[Fraction, Fraction], right: tuple[Fraction, Fraction] | None) -> str:
    if kind == "complex_conjugate":
        return f"conjugate({_complex_text(left)})"
    if kind == "complex_modulus_squared":
        return f"|{_complex_text(left)}|²"
    symbols = {
        "complex_add": "+",
        "complex_subtract": "−",
        "complex_multiply": "×",
        "complex_divide": "÷",
    }
    assert right is not None
    return f"({_complex_text(left)}) {symbols[kind]} ({_complex_text(right)})"


def _parse_answer(kind: str, answer: str) -> tuple[tuple[Fraction, Fraction] | None, Fraction | None, str]:
    if kind == "complex_modulus_squared":
        value = _answer_fraction(answer)
        return None, value, _fraction_text(value)
    value = _answer_complex(answer)
    return value, None, _answer_json(value)


def check_complex(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("COMPLEX_KIND_UNSUPPORTED", "Use one of the six documented rectangular complex operations.")
    raw = _problem(problem)
    _, canonical_problem, left, right = _canonical_problem(kind, raw)
    claimed_complex, claimed_fraction, canonical_answer = _parse_answer(kind, answer)
    a, b = left
    if kind == "complex_add":
        assert right is not None
        expected_complex = (a + right[0], b + right[1])
    elif kind == "complex_subtract":
        assert right is not None
        expected_complex = (a - right[0], b - right[1])
    elif kind == "complex_multiply":
        assert right is not None
        c, d = right
        expected_complex = (a * c - b * d, a * d + b * c)
    elif kind == "complex_divide":
        assert right is not None
        c, d = right
        denominator = c * c + d * d
        if denominator == 0:
            raise _refusal("COMPLEX_DIVISION_BY_ZERO", "A complex divisor must be nonzero.")
        expected_complex = ((a * c + b * d) / denominator, (b * c - a * d) / denominator)
    elif kind == "complex_conjugate":
        expected_complex = (a, -b)
    else:
        expected_fraction = a * a + b * b
        _check_size(expected_fraction)
        assert claimed_fraction is not None
        verdict = "COMPLEX_TRUE" if claimed_fraction == expected_fraction else "COMPLEX_FALSE"
        operation = _operation_text(kind, left, None)
        expected_text = _fraction_text(expected_fraction)
        claimed_text = _fraction_text(claimed_fraction)
        sentence = f"True — {operation} = {expected_text}" if verdict == "COMPLEX_TRUE" else f"False — {operation} = {expected_text}, not {claimed_text}"
        worked = [
            f"Used |a + bi|² = a² + b² for {_complex_text(left)}.",
            f"Computed {_fraction_text(a)}² + {_fraction_text(b)}² exactly.",
            f"Obtained {_operation_text(kind, left, None)} = {expected_text}.",
        ]
        result = {"computed": expected_text, "claimed": claimed_text, "components": _canonical_complex(left)}
        core = {
            "schema": SCHEMA,
            "interpretation_version": INTERPRETATION_VERSION,
            "case_id": CASE_ID,
            "kind": kind,
            "problem": canonical_problem,
            "answer": canonical_answer,
            "computed": expected_text,
            "verdict": verdict,
            "result": result,
            "scope": SCOPE,
            "limits": {"maximum_component_abs": MAX_ABS, "maximum_input_chars": MAX_INPUT},
        }
        raw_digest = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
        receipt = {**core, "receipt_sha256": hashlib.sha256(raw_digest).hexdigest()}
        return projection.envelope({
            "case_id": CASE_ID, "kind": kind, "verdict": verdict, "answer_sentence": sentence,
            "how_worked": worked,
            "not_checked": "Only this exact rational rectangular calculation was checked; polar forms, roots, logarithms, trigonometry and floating-point approximations were not inferred.",
            "scope": SCOPE, "limits": core["limits"], "receipt": receipt, "board_url": BOARD_URL,
        }, sources=[SOURCE], untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"])

    assert claimed_complex is not None
    expected_complex = (_check_size(expected_complex[0]), _check_size(expected_complex[1]))
    verdict = "COMPLEX_TRUE" if claimed_complex == expected_complex else "COMPLEX_FALSE"
    operation = _operation_text(kind, left, right)
    expected_text = _complex_text(expected_complex)
    claimed_text = _complex_text(claimed_complex)
    sentence = f"True — {operation} = {expected_text}" if verdict == "COMPLEX_TRUE" else f"False — {operation} = {expected_text}, not {claimed_text}"
    if kind == "complex_add":
        worked = ["Added the real components exactly.", "Added the imaginary components exactly.", f"Obtained {expected_text}."]
    elif kind == "complex_subtract":
        worked = ["Subtracted the real components exactly.", "Subtracted the imaginary components exactly.", f"Obtained {expected_text}."]
    elif kind == "complex_multiply":
        worked = ["Applied (a+bi)(c+di) = (ac−bd) + (ad+bc)i.", "Computed the real and imaginary components with Fraction arithmetic.", f"Obtained {expected_text}."]
    elif kind == "complex_divide":
        c, d = right  # type: ignore[misc]
        denominator = c * c + d * d
        worked = ["Multiplied numerator and denominator by the conjugate of the divisor.", f"The divisor norm squared is {_fraction_text(denominator)}.", f"Obtained {expected_text}."]
    else:
        worked = ["Changed the sign of the imaginary component and kept the real component.", f"Obtained {expected_text}."]
    result = {"computed": _canonical_complex(expected_complex), "claimed": _canonical_complex(claimed_complex)}
    core = {
        "schema": SCHEMA,
        "interpretation_version": INTERPRETATION_VERSION,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": canonical_problem,
        "answer": canonical_answer,
        "computed": _answer_json(expected_complex),
        "verdict": verdict,
        "result": result,
        "scope": SCOPE,
        "limits": {"maximum_component_abs": MAX_ABS, "maximum_input_chars": MAX_INPUT},
    }
    raw_digest = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    receipt = {**core, "receipt_sha256": hashlib.sha256(raw_digest).hexdigest()}
    return projection.envelope({
        "case_id": CASE_ID, "kind": kind, "verdict": verdict, "answer_sentence": sentence,
        "how_worked": worked,
        "not_checked": "Only this exact rational rectangular calculation was checked; polar forms, roots, logarithms, trigonometry and floating-point approximations were not inferred.",
        "scope": SCOPE, "limits": core["limits"], "receipt": receipt, "board_url": BOARD_URL,
    }, sources=[SOURCE], untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"])


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        fresh = check_complex(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("COMPLEX_RECEIPT_INVALID", "The complex receipt is missing a required field.") from exc
    if json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True) != json.dumps(fresh, sort_keys=True, separators=(",", ":"), ensure_ascii=True):
        raise _refusal("COMPLEX_REPLAY_MISMATCH", "The saved complex receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": fresh, "board_url": BOARD_URL, "scope": SCOPE}, sources=[SOURCE])

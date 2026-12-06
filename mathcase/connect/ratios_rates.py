"""Exact ratio, proportion and rate checks.

The structured door accepts JSON-shaped formal inputs and keeps all values as
``Fraction`` instances.  Unit words are labels supplied by the caller; this
module does not infer physical conversions or make a measurement claim.
"""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from typing import Any

from mathcase.connect import projection


CASE_ID = "structured-ratios-rates"
SCHEMA = "mathcase-ratios-rates-v1"
SOURCE = "mathcase/connect/ratios_rates.py"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact finite ratios, proportions, rates and percentage changes from the supplied values; "
    "unit words are labels and no physical conversion or population claim is inferred."
)
KINDS = {"ratio_simplify", "ratio_equal", "proportion", "unit_rate", "percent_change", "simple_interest"}
MAX_ABS = 10**30
MAX_TEXT = 4000


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _parse_fraction(value: Any, field: str, *, percent: bool = False) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise _refusal("RATIO_INPUT_INVALID", f"{field} must be an exact integer, decimal or fraction string.")
    text = str(value).strip()
    if percent and text.endswith("%"):
        text = text[:-1].strip()
        if not text:
            raise _refusal("RATIO_INPUT_INVALID", f"{field} must contain a percentage value.")
        parsed = _parse_fraction(text, field) / 100
    else:
        try:
            parsed = Fraction(text)
        except (ValueError, ZeroDivisionError) as exc:
            raise _refusal("RATIO_INPUT_INVALID", f"{field} is not an exact rational number.") from exc
    if abs(parsed.numerator) > MAX_ABS or parsed.denominator > MAX_ABS:
        raise _refusal("RATIO_LIMIT_EXCEEDED", "Exact values exceed the declared rational size limit.")
    return parsed


def _parse_problem(problem: str) -> Any:
    if not isinstance(problem, str) or not problem.strip() or len(problem) > MAX_TEXT:
        raise _refusal("RATIO_INPUT_INVALID", "problem must be a non-empty JSON object.")
    try:
        value = json.loads(problem)
    except json.JSONDecodeError as exc:
        raise _refusal("RATIO_INPUT_INVALID", "Use a JSON object with exact numeric fields.") from exc
    if not isinstance(value, dict):
        raise _refusal("RATIO_INPUT_INVALID", "problem must be a JSON object.")
    return value


def _ratio_text(value: Fraction) -> str:
    if value.denominator == 1:
        return f"{value.numerator}:1"
    return f"{value.numerator}:{value.denominator}"


def _parse_ratio(value: Any, field: str) -> Fraction:
    if not isinstance(value, str) or value.count(":") != 1:
        raise _refusal("RATIO_INPUT_INVALID", f"{field} must be written as a:b.")
    left_text, right_text = (part.strip() for part in value.split(":", 1))
    left = _parse_fraction(left_text, f"{field}.left")
    right = _parse_fraction(right_text, f"{field}.right")
    if right == 0:
        raise _refusal("RATIO_DOMAIN_INVALID", f"{field} has a zero second term.")
    return left / right


def _parse_ratio_pair(value: Any, field: str) -> tuple[int, int]:
    if not isinstance(value, str) or value.count(":") != 1:
        raise _refusal("RATIO_INPUT_INVALID", f"{field} must be written as a:b.")
    left_text, right_text = (part.strip() for part in value.split(":", 1))
    left = _parse_fraction(left_text, f"{field}.left")
    right = _parse_fraction(right_text, f"{field}.right")
    if left.denominator != 1 or right.denominator != 1 or right == 0:
        raise _refusal("RATIO_INPUT_INVALID", f"{field} must use non-zero whole-number parts.")
    return int(left), int(right)


def _require_fields(raw: dict[str, Any], fields: tuple[str, ...]) -> None:
    missing = [field for field in fields if field not in raw]
    if missing:
        raise _refusal("RATIO_INPUT_INVALID", f"Supply JSON fields: {', '.join(fields)}.")


def _parse_answer(value: str, kind: str) -> Fraction | bool:
    if not isinstance(value, str) or not value.strip() or len(value) > 1000:
        raise _refusal("RATIO_INPUT_INVALID", "answer must be an exact result string.")
    if kind == "ratio_equal":
        text = value.strip().lower()
        if text not in {"true", "false"}:
            raise _refusal("RATIO_INPUT_INVALID", "ratio_equal answers must be true or false.")
        return text == "true"
    if kind == "ratio_simplify":
        return _parse_ratio_pair(value, "answer")
    if kind == "percent_change" and not value.strip().endswith("%"):
        raise _refusal("RATIO_INPUT_INVALID", "percent_change answers must include the '%' sign.")
    return _parse_fraction(value, "answer", percent=kind == "percent_change")


def _canonical_problem(kind: str, raw: dict[str, Any]) -> dict[str, Any]:
    if kind == "ratio_simplify":
        _require_fields(raw, ("left", "right"))
        left = _parse_fraction(raw["left"], "left"); right = _parse_fraction(raw["right"], "right")
        if right == 0:
            raise _refusal("RATIO_DOMAIN_INVALID", "A ratio cannot have a zero second term.")
        return {"left": _fraction_text(left), "right": _fraction_text(right)}
    if kind == "ratio_equal":
        _require_fields(raw, ("left", "right"))
        _parse_ratio(raw["left"], "left"); _parse_ratio(raw["right"], "right")
        return {"left": raw["left"].strip(), "right": raw["right"].strip()}
    if kind == "proportion":
        _require_fields(raw, ("a", "b", "c"))
        a = _parse_fraction(raw["a"], "a"); b = _parse_fraction(raw["b"], "b"); c = _parse_fraction(raw["c"], "c")
        if a == 0:
            raise _refusal("RATIO_DOMAIN_INVALID", "The first proportion term cannot be zero.")
        return {"a": _fraction_text(a), "b": _fraction_text(b), "c": _fraction_text(c)}
    if kind == "unit_rate":
        _require_fields(raw, ("total", "count", "total_unit", "count_unit"))
        total = _parse_fraction(raw["total"], "total"); count = _parse_fraction(raw["count"], "count")
        if count == 0:
            raise _refusal("RATIO_DOMAIN_INVALID", "A unit rate cannot divide by zero.")
        units = {key: raw[key].strip() if isinstance(raw[key], str) else "" for key in ("total_unit", "count_unit")}
        if not all(units.values()) or any(len(unit) > 80 for unit in units.values()):
            raise _refusal("RATIO_INPUT_INVALID", "Unit labels must be non-empty short strings.")
        return {"total": _fraction_text(total), "count": _fraction_text(count), **units}
    if kind == "percent_change":
        _require_fields(raw, ("old", "new"))
        old = _parse_fraction(raw["old"], "old"); new = _parse_fraction(raw["new"], "new")
        if old == 0:
            raise _refusal("RATIO_DOMAIN_INVALID", "Percentage change needs a non-zero starting value.")
        return {"old": _fraction_text(old), "new": _fraction_text(new)}
    if kind == "simple_interest":
        _require_fields(raw, ("principal", "rate", "periods"))
        principal = _parse_fraction(raw["principal"], "principal")
        rate = _parse_fraction(raw["rate"], "rate", percent=True)
        periods = _parse_fraction(raw["periods"], "periods")
        if periods < 0:
            raise _refusal("RATIO_DOMAIN_INVALID", "The number of periods cannot be negative.")
        return {"principal": _fraction_text(principal), "rate": _fraction_text(rate), "periods": _fraction_text(periods)}
    raise _refusal("RATIO_KIND_UNSUPPORTED", "Use one of the documented ratio or rate kinds.")


def _compute(kind: str, canonical: dict[str, Any]) -> tuple[Fraction | bool, str, list[str]]:
    if kind == "ratio_simplify":
        left = _parse_fraction(canonical["left"], "left")
        right = _parse_fraction(canonical["right"], "right")
        value = left / right
        pair = (value.numerator, value.denominator)
        return pair, f"{pair[0]}:{pair[1]}", [f"Read the ratio {canonical['left']}:{canonical['right']}.", f"Reduced the exact quotient to {pair[0]}:{pair[1]}."]
    if kind == "ratio_equal":
        left = _parse_ratio(canonical["left"], "left"); right = _parse_ratio(canonical["right"], "right")
        return left == right, f"{canonical['left']} and {canonical['right']}", [f"Compared {canonical['left']} as {left} and {canonical['right']} as {right}."]
    if kind == "proportion":
        a = _parse_fraction(canonical["a"], "a"); b = _parse_fraction(canonical["b"], "b"); c = _parse_fraction(canonical["c"], "c")
        value = b * c / a
        return value, _fraction_text(value), [f"Read a:b = {canonical['a']}:{canonical['b']} and c={canonical['c']}.", f"Solved d = b·c/a = {_fraction_text(value)}."]
    if kind == "unit_rate":
        total = _parse_fraction(canonical["total"], "total"); count = _parse_fraction(canonical["count"], "count")
        value = total / count
        label = f"{canonical['total_unit']} per {canonical['count_unit']}"
        return value, label, [f"Read {canonical['total']} {canonical['total_unit']} over {canonical['count']} {canonical['count_unit']}.", f"Divided total by count to get {_fraction_text(value)} {label}."]
    if kind == "percent_change":
        old = _parse_fraction(canonical["old"], "old"); new = _parse_fraction(canonical["new"], "new")
        value = (new - old) / old
        return value, f"{_fraction_text(value * 100)}%", [f"Subtracted old from new: {_fraction_text(new - old)}.", f"Divided by old value to get {_fraction_text(value)} = {_fraction_text(value * 100)}%."]
    principal = _parse_fraction(canonical["principal"], "principal")
    rate = _parse_fraction(canonical["rate"], "rate")
    periods = _parse_fraction(canonical["periods"], "periods")
    value = principal * rate * periods
    return value, _fraction_text(value), [f"Read principal {canonical['principal']}, rate {canonical['rate']} and periods {canonical['periods']}.", f"Applied simple interest I = P·r·t = {_fraction_text(value)}."]


def _answer_text(kind: str, result: Fraction | bool) -> str:
    if isinstance(result, bool):
        return "true" if result else "false"
    if kind == "percent_change":
        return f"{_fraction_text(result * 100)}%"
    return _fraction_text(result)


def check_ratios(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("RATIO_KIND_UNSUPPORTED", "Use one of the documented ratio or rate kinds.")
    raw = _parse_problem(problem)
    canonical = _canonical_problem(kind, raw)
    result, label, worked = _compute(kind, canonical)
    claimed = _parse_answer(answer, kind)
    if kind == "ratio_simplify":
        verdict = "RATIO_TRUE" if result == claimed else "RATIO_FALSE"
        computed_text = f"{result[0]}:{result[1]}"
        claimed_text = f"{claimed[0]}:{claimed[1]}"
        sentence = (
            f"True — {canonical['left']}:{canonical['right']} in simplest form is {computed_text}"
            if verdict == "RATIO_TRUE"
            else f"False — {canonical['left']}:{canonical['right']} in simplest form is {computed_text}, not {claimed_text}"
        )
    else:
        verdict = "RATIO_TRUE" if result == claimed else "RATIO_FALSE"
        computed_text = _answer_text(kind, result)
        claimed_text = _answer_text(kind, claimed)
        sentence = None
    if kind != "ratio_simplify" and isinstance(result, bool):
        if result == claimed:
            sentence = f"True — the ratio equality {label} is {str(result).lower()}"
        else:
            sentence = f"False — the ratio equality {label} is {str(result).lower()}"
    elif kind != "ratio_simplify" and verdict == "RATIO_TRUE":
        if kind == "percent_change":
            sentence = f"True — the change from {canonical['old']} to {canonical['new']} is {_answer_text(kind, result)}"
        elif kind == "proportion":
            sentence = f"True — solving the proportion gives {_answer_text(kind, result)}"
        elif kind == "simple_interest":
            sentence = f"True — the simple interest is {_answer_text(kind, result)}"
        else:
            sentence = f"True — {label} = {_answer_text(kind, result)}"
    elif kind != "ratio_simplify":
        if kind == "percent_change":
            sentence = f"False — the change from {canonical['old']} to {canonical['new']} is {_answer_text(kind, result)}, not {_answer_text(kind, claimed)}"
        elif kind == "proportion":
            sentence = f"False — solving the proportion gives {_answer_text(kind, result)}, not {_answer_text(kind, claimed)}"
        elif kind == "simple_interest":
            sentence = f"False — the simple interest is {_answer_text(kind, result)}, not {_answer_text(kind, claimed)}"
        else:
            sentence = f"False — {label} = {_answer_text(kind, result)}, not {_answer_text(kind, claimed)}"
    core = {
        "schema": SCHEMA, "case_id": CASE_ID, "kind": kind, "problem": canonical,
        "answer": claimed_text, "computed": computed_text,
        "verdict": verdict, "scope": SCOPE,
        "limits": {"rational_absolute_value": MAX_ABS, "kinds": sorted(KINDS)},
    }
    digest = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
    receipt = {**core, "receipt_sha256": digest}
    return projection.envelope({
        "case_id": CASE_ID, "kind": kind, "verdict": verdict,
        "answer_sentence": sentence, "how_worked": worked,
        "not_checked": "Only the supplied exact values and ratio/rate formula were checked; unit labels were not converted and no population or measurement claim was inferred.",
        "scope": SCOPE, "limits": core["limits"], "receipt": receipt, "board_url": BOARD_URL,
    }, sources=[SOURCE], untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"])


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = check_ratios(packet["kind"], json.dumps(packet["problem"], separators=(",", ":"), sort_keys=True), packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("RATIO_RECEIPT_INVALID", "The ratio receipt is missing a required field.") from exc
    if json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True) != json.dumps(expected, sort_keys=True, separators=(",", ":"), ensure_ascii=True):
        raise _refusal("REPLAY_MISMATCH", "The saved ratio receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE}, sources=[SOURCE])

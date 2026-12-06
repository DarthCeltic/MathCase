"""Bounded exact affine recurrence terms and finite series.

This is a typed formal door, not an English sequence solver.  The caller
supplies ``a_0`` and the affine recurrence

    a_n = multiplier * a_(n-1) + increment

and asks either for one zero-based term or for the finite sum of the first
``terms`` terms.  All arithmetic is exact ``Fraction`` arithmetic.  The
finite bound is part of the receipt; no infinite-series convergence or
asymptotic claim is inferred.
"""

from __future__ import annotations

import hashlib
import json
import re
from fractions import Fraction
from typing import Any

from mathcase.connect import projection


CASE_ID = "exact-sequences-series"
SCHEMA = "mathcase-sequences-series-v1"
INTERPRETATION_VERSION = "sequences-series-exact-v1"
SOURCE = "mathcase/connect/sequences_series.py"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact finite affine recurrences and finite sums: a_0 is supplied and "
    "a_n = multiplier*a_(n-1) + increment is iterated for the requested "
    "bounded index or term count. No infinite-series or convergence claim is made."
)
KINDS = {"recurrence_term", "recurrence_sum"}
MAX_TERMS = 1000
MAX_ABS = 10**18
MAX_INPUT = 500


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _fraction(value: Any, field: str) -> Fraction:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 80:
        raise _refusal("SEQUENCE_INPUT_INVALID", f"{field} must be a short exact rational string.")
    try:
        result = Fraction(value.strip())
    except (ValueError, ZeroDivisionError) as exc:
        raise _refusal("SEQUENCE_INPUT_INVALID", f"{field} must be an exact integer, decimal or fraction.") from exc
    if abs(result.numerator) > MAX_ABS or result.denominator > MAX_ABS:
        raise _refusal("SEQUENCE_LIMIT_EXCEEDED", "Exact recurrence values exceed the declared rational size limit.")
    return result


def _count(value: str, field: str) -> int:
    if not re.fullmatch(r"[0-9]+", value):
        raise _refusal("SEQUENCE_INPUT_INVALID", f"{field} must be a non-negative integer.")
    count = int(value)
    if count > MAX_TERMS:
        raise _refusal("SEQUENCE_LIMIT_EXCEEDED", f"{field} must be at most {MAX_TERMS}.")
    return count


def _parse_problem(kind: str, problem: str) -> tuple[dict[str, Fraction | int], str]:
    if not isinstance(problem, str) or not problem.strip() or len(problem) > MAX_INPUT:
        raise _refusal("SEQUENCE_INPUT_INVALID", f"problem must be a non-empty formal string of at most {MAX_INPUT} characters.")
    fields: dict[str, str] = {}
    for part in problem.split(";"):
        if "=" not in part:
            raise _refusal("SEQUENCE_INPUT_INVALID", "Use first=...; multiplier=...; increment=...; index=... or terms=....")
        key, value = (piece.strip().lower() for piece in part.split("=", 1))
        if key in fields or not key or not value:
            raise _refusal("SEQUENCE_INPUT_INVALID", "Each recurrence field must appear once with a value.")
        fields[key] = value
    required = {"first", "multiplier", "increment", "index" if kind == "recurrence_term" else "terms"}
    if set(fields) != required:
        raise _refusal(
            "SEQUENCE_INPUT_INVALID",
            "Supply exactly first, multiplier, increment and the requested index or terms.",
        )
    parsed: dict[str, Fraction | int] = {
        "first": _fraction(fields["first"], "first"),
        "multiplier": _fraction(fields["multiplier"], "multiplier"),
        "increment": _fraction(fields["increment"], "increment"),
        "index" if kind == "recurrence_term" else "terms": _count(
            fields["index" if kind == "recurrence_term" else "terms"],
            "index" if kind == "recurrence_term" else "terms",
        ),
    }
    count_key = "index" if kind == "recurrence_term" else "terms"
    canonical = (
        f"first={_fraction_text(parsed['first'])}; "
        f"multiplier={_fraction_text(parsed['multiplier'])}; "
        f"increment={_fraction_text(parsed['increment'])}; "
        f"{count_key}={parsed[count_key]}"
    )
    return parsed, canonical


def _check_size(value: Fraction, label: str) -> Fraction:
    if abs(value.numerator) > MAX_ABS or value.denominator > MAX_ABS:
        raise _refusal("SEQUENCE_LIMIT_EXCEEDED", f"The {label} exceeds the declared rational size limit.")
    return value


def _sequence(parsed: dict[str, Fraction | int], count: int) -> list[Fraction]:
    values = [Fraction(parsed["first"])]
    multiplier = Fraction(parsed["multiplier"])
    increment = Fraction(parsed["increment"])
    for _ in range(count):
        values.append(_check_size(multiplier * values[-1] + increment, "recurrence term"))
    return values


def _answer(value: str) -> Fraction:
    if not isinstance(value, str) or not value.strip():
        raise _refusal("SEQUENCE_INPUT_INVALID", "answer must be an exact rational value.")
    return _fraction(value, "answer")


def _core(
    kind: str,
    problem: str,
    answer: str,
    verdict: str,
    result: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "interpretation_version": INTERPRETATION_VERSION,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": problem,
        "answer": answer,
        "verdict": verdict,
        "result": result,
        "scope": SCOPE,
        "limits": {"maximum_index_or_terms": MAX_TERMS, "maximum_absolute_value": MAX_ABS},
    }


def _receipt(core: dict[str, Any]) -> dict[str, Any]:
    raw = json.dumps(core, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {**core, "receipt_sha256": hashlib.sha256(raw).hexdigest()}


def check_sequences(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("SEQUENCE_KIND_UNSUPPORTED", "Use recurrence_term or recurrence_sum.")
    parsed, canonical_problem = _parse_problem(kind, problem)
    claimed = _answer(answer)
    count_key = "index" if kind == "recurrence_term" else "terms"
    count = int(parsed[count_key])
    if kind == "recurrence_term":
        values = _sequence(parsed, count)
    else:
        values = [] if count == 0 else _sequence(parsed, count - 1)
    if kind == "recurrence_term":
        expected = values[count]
        result = {
            "index": count,
            "expected": _fraction_text(expected),
            "claimed": _fraction_text(claimed),
            "initial": _fraction_text(values[0]),
        }
        worked = [
            f"Set a_0 = {_fraction_text(values[0])}.",
            f"Iterated a_n = {_fraction_text(parsed['multiplier'])}*a_(n-1) + {_fraction_text(parsed['increment'])} exactly through n = {count}.",
            f"Obtained a_{count} = {_fraction_text(expected)}.",
        ]
        label = f"a_{count}"
    else:
        expected = sum(values, Fraction(0))
        _check_size(expected, "finite series sum")
        result = {
            "terms": count,
            "expected": _fraction_text(expected),
            "claimed": _fraction_text(claimed),
            "initial": _fraction_text(values[0]) if values else "0",
        }
        worked = [
            f"Generated the first {count} terms from a_0 = {_fraction_text(parsed['first'])} using the exact recurrence.",
            f"Added the finite terms a_0 through a_{max(0, count - 1)} with Fraction arithmetic.",
            f"Obtained the finite sum {_fraction_text(expected)}.",
        ]
        label = f"sum of first {count} terms"
    verdict = "SEQUENCE_TRUE" if claimed == expected else "SEQUENCE_FALSE"
    sentence = (
        f"True — {label} = {_fraction_text(expected)}"
        if verdict == "SEQUENCE_TRUE"
        else f"False — {label} = {_fraction_text(expected)}, not {_fraction_text(claimed)}"
    )
    receipt = _receipt(_core(kind, canonical_problem, _fraction_text(claimed), verdict, result))
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": sentence,
            "how_worked": worked,
            "not_checked": "Only this finite exact recurrence instance was checked; no infinite sequence behavior, convergence, or general theorem was inferred.",
            "scope": SCOPE,
            "limits": receipt["limits"],
            "receipt": receipt,
            "board_url": BOARD_URL,
        },
        sources=[SOURCE],
        untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"],
    )


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        fresh = check_sequences(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("SEQUENCE_RECEIPT_INVALID", "The sequence receipt is missing a required field.") from exc
    if json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True) != json.dumps(fresh, sort_keys=True, separators=(",", ":"), ensure_ascii=True):
        raise _refusal("SEQUENCE_REPLAY_MISMATCH", "The saved sequence receipt differs from exact recomputation.")
    return projection.envelope(
        {"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": fresh, "board_url": BOARD_URL, "scope": SCOPE},
        sources=[SOURCE],
    )

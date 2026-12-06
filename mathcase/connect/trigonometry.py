"""Finite exact trigonometric values for standard angles.

This is a typed formal door.  It accepts only a small allow-list of standard
angles in degrees or exact multiples of pi in radians, and returns symbolic
values (including square roots) without floating-point approximation.
"""

from __future__ import annotations

import hashlib
import json
import re
from fractions import Fraction
from typing import Any

from mathcase.connect import projection


CASE_ID = "exact-trigonometry"
SCHEMA = "mathcase-trigonometry-v1"
INTERPRETATION_VERSION = "trigonometry-standard-angles-v1"
SOURCE = "mathcase/connect/trigonometry.py"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact sine, cosine and tangent values for an allow-list of standard angles "
    "in degrees or exact multiples of pi; no decimal approximation or general "
    "trigonometric simplification is inferred."
)
KINDS = {"sin", "cos", "tan"}
_ANGLES = (0, 30, 45, 60, 90, 120, 135, 150, 180, 210, 225, 240, 270, 300, 315, 330)


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _angle_table() -> dict[int, dict[str, str]]:
    values = {
        0: {"sin": "0", "cos": "1", "tan": "0"},
        30: {"sin": "1/2", "cos": "sqrt(3)/2", "tan": "sqrt(3)/3"},
        45: {"sin": "sqrt(2)/2", "cos": "sqrt(2)/2", "tan": "1"},
        60: {"sin": "sqrt(3)/2", "cos": "1/2", "tan": "sqrt(3)"},
        90: {"sin": "1", "cos": "0"},
        120: {"sin": "sqrt(3)/2", "cos": "-1/2", "tan": "-sqrt(3)"},
        135: {"sin": "sqrt(2)/2", "cos": "-sqrt(2)/2", "tan": "-1"},
        150: {"sin": "1/2", "cos": "-sqrt(3)/2", "tan": "-sqrt(3)/3"},
        180: {"sin": "0", "cos": "-1", "tan": "0"},
        210: {"sin": "-1/2", "cos": "-sqrt(3)/2", "tan": "sqrt(3)/3"},
        225: {"sin": "-sqrt(2)/2", "cos": "-sqrt(2)/2", "tan": "1"},
        240: {"sin": "-sqrt(3)/2", "cos": "-1/2", "tan": "sqrt(3)"},
        270: {"sin": "-1", "cos": "0"},
        300: {"sin": "-sqrt(3)/2", "cos": "1/2", "tan": "-sqrt(3)"},
        315: {"sin": "-sqrt(2)/2", "cos": "sqrt(2)/2", "tan": "-1"},
        330: {"sin": "-1/2", "cos": "sqrt(3)/2", "tan": "-sqrt(3)/3"},
    }
    return values


_VALUES = _angle_table()
_RADIAN_NAMES = {
    0: "0",
    30: "pi/6",
    45: "pi/4",
    60: "pi/3",
    90: "pi/2",
    120: "2*pi/3",
    135: "3*pi/4",
    150: "5*pi/6",
    180: "pi",
    210: "7*pi/6",
    225: "5*pi/4",
    240: "4*pi/3",
    270: "3*pi/2",
    300: "5*pi/3",
    315: "7*pi/4",
    330: "11*pi/6",
}


def _json_problem(problem: str) -> dict[str, Any]:
    if not isinstance(problem, str) or not problem.strip() or len(problem) > 400:
        raise _refusal("TRIG_INPUT_INVALID", "problem must be a short JSON object.")
    try:
        value = json.loads(problem)
    except json.JSONDecodeError as exc:
        raise _refusal("TRIG_INPUT_INVALID", "problem must be valid JSON.") from exc
    if not isinstance(value, dict) or set(value) != {"angle", "unit"}:
        raise _refusal("TRIG_INPUT_INVALID", "Supply exactly angle and unit fields.")
    if not isinstance(value["angle"], str) or not isinstance(value["unit"], str):
        raise _refusal("TRIG_INPUT_INVALID", "angle and unit must be strings.")
    return value


def _degree_from_problem(raw: dict[str, Any]) -> tuple[int, str]:
    unit = raw["unit"].strip().lower()
    angle = raw["angle"].strip().lower().replace("π", "pi")
    if unit in {"degree", "degrees", "deg"}:
        try:
            value = Fraction(angle)
        except (ValueError, ZeroDivisionError) as exc:
            raise _refusal("TRIG_INPUT_INVALID", "degree angles must be exact integer literals.") from exc
        if value.denominator != 1:
            raise _refusal("TRIG_ANGLE_UNSUPPORTED", "Use one of the standard integer degree angles.")
        degree = int(value) % 360
        if degree not in _ANGLES:
            raise _refusal("TRIG_ANGLE_UNSUPPORTED", "Only standard angles such as 30, 45 and 90 degrees are checked.")
        return degree, "degrees"
    if unit not in {"radian", "radians", "rad"}:
        raise _refusal("TRIG_INPUT_INVALID", "unit must be degrees or radians.")
    compact = re.sub(r"\s+|\*", "", angle)
    if compact == "0":
        return 0, "radians"
    match = re.fullmatch(r"([+-]?\d+)?pi(?:/(\d+))?", compact)
    if not match:
        raise _refusal("TRIG_INPUT_INVALID", "radians must be an exact multiple such as pi/6 or 3*pi/4.")
    numerator = int(match.group(1) or "1")
    denominator = int(match.group(2) or "1")
    if denominator <= 0:
        raise _refusal("TRIG_INPUT_INVALID", "The pi denominator must be positive.")
    degrees = Fraction(180 * numerator, denominator)
    if degrees.denominator != 1 or int(degrees) % 360 not in _ANGLES:
        raise _refusal("TRIG_ANGLE_UNSUPPORTED", "Only standard exact pi multiples are checked.")
    return int(degrees) % 360, "radians"


def _canonical_answer(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 80:
        raise _refusal("TRIG_INPUT_INVALID", "answer must be an exact symbolic value.")
    text = value.strip().lower().replace("√", "sqrt")
    text = re.sub(r"\s+", "", text)
    aliases = {
        "0": "0", "1": "1", "+1": "1", "-1": "-1", "-0": "0",
        "1/2": "1/2", "-1/2": "-1/2", "sqrt(2)/2": "sqrt(2)/2", "-sqrt(2)/2": "-sqrt(2)/2",
        "sqrt(3)/2": "sqrt(3)/2", "-sqrt(3)/2": "-sqrt(3)/2", "sqrt(3)/3": "sqrt(3)/3",
        "-sqrt(3)/3": "-sqrt(3)/3", "sqrt(3)": "sqrt(3)", "-sqrt(3)": "-sqrt(3)",
        "1/sqrt(2)": "sqrt(2)/2", "-1/sqrt(2)": "-sqrt(2)/2",
        "1/sqrt(3)": "sqrt(3)/3", "-1/sqrt(3)": "-sqrt(3)/3",
    }
    if text not in aliases:
        raise _refusal("TRIG_ANSWER_INVALID", "Use the exact standard value, such as 1/2 or sqrt(3)/2.")
    return aliases[text]


def _canonical_problem(degree: int, unit: str) -> str:
    angle = str(degree) if unit == "degrees" else _RADIAN_NAMES[degree]
    return json.dumps({"angle": angle, "unit": unit}, sort_keys=True, separators=(",", ":"))


def check_trigonometry(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("TRIG_KIND_UNSUPPORTED", "Use one of sin, cos or tan.")
    raw = _json_problem(problem)
    degree, unit = _degree_from_problem(raw)
    expected = _VALUES[degree].get(kind)
    if expected is None:
        raise _refusal("TRIG_UNDEFINED", f"{kind} is undefined at this angle.")
    claimed = _canonical_answer(answer)
    canonical_problem = _canonical_problem(degree, unit)
    verdict = "TRIG_TRUE" if claimed == expected else "TRIG_FALSE"
    angle_text = f"{degree}°" if unit == "degrees" else _RADIAN_NAMES[degree]
    label = f"{kind}({angle_text})"
    sentence = f"True — {label} = {expected}" if verdict == "TRIG_TRUE" else f"False — {label} = {expected}, not {claimed}"
    worked = [
        f"Read the exact standard angle {angle_text} in {unit}.",
        f"Used the standard-angle table for {kind} without decimal approximation.",
        f"Obtained {label} = {expected}.",
    ]
    core = {
        "schema": SCHEMA,
        "interpretation_version": INTERPRETATION_VERSION,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": canonical_problem,
        "answer": claimed,
        "computed": expected,
        "verdict": verdict,
        "scope": SCOPE,
        "limits": {"angles_degrees": list(_ANGLES), "units": ["degrees", "radians"]},
    }
    digest = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
    receipt = {**core, "receipt_sha256": digest}
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": sentence,
            "how_worked": worked,
            "not_checked": "Only this standard-angle value was checked; no decimal approximation, identity simplification or general trigonometric proof was inferred.",
            "scope": SCOPE,
            "limits": core["limits"],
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
        fresh = check_trigonometry(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("TRIG_RECEIPT_INVALID", "The trigonometric receipt is missing a required field.") from exc
    if json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True) != json.dumps(fresh, sort_keys=True, separators=(",", ":"), ensure_ascii=True):
        raise _refusal("TRIG_REPLAY_MISMATCH", "The saved trigonometric receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": fresh, "board_url": BOARD_URL, "scope": SCOPE}, sources=[SOURCE])

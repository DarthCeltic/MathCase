"""A units-aware exact two-body escape-speed-squared model check."""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from mathcase.connect import projection


CASE_ID = "orbital-escape-speed-squared"
SCHEMA = "mathcase-orbital-escape-speed-squared-v1"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Checks v_escape^2 = 2 mu / r for a point-mass two-body model. "
    "Inputs use SI units (mu in m^3/s^2 and r in m); the exact rational result is a model prediction, not an observation."
)
ASSUMPTIONS = [
    "The central body is treated as a point mass with gravitational parameter mu.",
    "The test particle is in a two-body Newtonian model and atmospheric effects are ignored.",
    "Radius is positive and measured in metres; mu is positive and measured in m^3/s^2.",
    "The checker computes v^2 exactly; no claim is made about a real trajectory or measurement error.",
]
_DECIMAL = re.compile(r"[1-9][0-9]{0,79}\Z")


def _positive(value: Any, name: str) -> int:
    if not isinstance(value, str) or not _DECIMAL.fullmatch(value):
        raise projection.ConnectRefusal("ORBITAL_INPUT_INVALID", f"{name} must be a positive decimal string.")
    return int(value)


def _fraction(numerator: int, denominator: int) -> tuple[int, int]:
    divisor = math.gcd(numerator, denominator)
    return numerator // divisor, denominator // divisor


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def find_case(question: str) -> dict[str, Any]:
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use a question of 1 to 500 characters.")
    lowered = question.casefold()
    matches: list[dict[str, str]] = []
    if CASE_ID in lowered or any(word in lowered for word in ("orbit", "orbital", "escape velocity", "gravitational parameter")):
        matches.append({"case_id": CASE_ID, "title": "Exact orbital escape-speed model", "tool": "mathcase_check_case"})
    return projection.envelope({"matches": matches}, sources=["mathcase/connect/orbital.py"])


def get_evidence(case_id: str) -> dict[str, Any]:
    if case_id != CASE_ID:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", f"Use the public case ID {CASE_ID}.")
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "claim": "Under the stated two-body model, v_escape^2 = 2 mu / r.",
            "scope": SCOPE,
            "assumptions": ASSUMPTIONS,
            "domain": "positive SI quantities with an exact rational model output",
            "example_input": {"mu_m3_s2": "398600441800000", "radius_m": "7000000", "expected_numerator": "3986004418", "expected_denominator": "35"},
            "citation": "https://en.wikipedia.org/w/index.php?oldid=1388675619",
            "board_url": BOARD_URL,
        },
        sources=["mathcase/connect/orbital.py"],
    )


def _evaluate(inputs: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(inputs, dict) or set(inputs) != {"mu_m3_s2", "radius_m", "expected_numerator", "expected_denominator"}:
        raise projection.ConnectRefusal("ORBITAL_INPUT_INVALID", "Supply mu_m3_s2, radius_m, expected_numerator, and expected_denominator.")
    mu = _positive(inputs["mu_m3_s2"], "mu_m3_s2")
    radius = _positive(inputs["radius_m"], "radius_m")
    expected_num = _positive(inputs["expected_numerator"], "expected_numerator")
    expected_den = _positive(inputs["expected_denominator"], "expected_denominator")
    numerator, denominator = _fraction(2 * mu, radius)
    expected = _fraction(expected_num, expected_den)
    verdict = "MODEL_RELATION_VERIFIED" if (numerator, denominator) == expected else "MODEL_RELATION_FALSE"
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "input": {"mu_m3_s2": str(mu), "radius_m": str(radius), "expected_numerator": str(expected_num), "expected_denominator": str(expected_den)},
        "computed_v_squared_m2_s2": {"numerator": str(numerator), "denominator": str(denominator)},
        "expected_v_squared_m2_s2": {"numerator": str(expected[0]), "denominator": str(expected[1])},
        "verdict": verdict,
        "assumptions": ASSUMPTIONS,
        "scope": SCOPE,
        "verification_kind": "exact rational arithmetic for a stated physical model",
    }
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def check(inputs: dict[str, Any]) -> dict[str, Any]:
    receipt = _evaluate(inputs)
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "verdict": receipt["verdict"],
            "statement": "Under the stated point-mass two-body model, v_escape^2 = 2*mu/r.",
            "scope": SCOPE,
            "assumptions": ASSUMPTIONS,
            "computed_v_squared_m2_s2": receipt["computed_v_squared_m2_s2"],
            "receipt": receipt,
            "board_url": BOARD_URL,
            "model_note": "The exact arithmetic checks the model relation; it does not certify a real-world orbit or measurement.",
        },
        sources=["mathcase/connect/orbital.py"],
    )


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    expected = _evaluate(packet.get("input"))
    if _canonical(packet) != _canonical(expected):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved orbital receipt differs from exact recomputation.")
    return projection.envelope(
        {"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE},
        sources=["mathcase/connect/orbital.py"],
    )

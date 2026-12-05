"""Exact symbolic identity for the sum of two odd integers."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from mathcase.connect import projection

CASE_ID = "odd-sum-parity"
SCHEMA = "mathcase-symbolic-odd-sum-parity-v1"
SOURCE = "mathcase/connect/integer_parity.py"
FIELDS = {"left_parity", "right_parity", "conclusion_parity"}


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _receipt(inputs: Any) -> dict[str, Any]:
    if not isinstance(inputs, dict) or set(inputs) != FIELDS:
        raise projection.ConnectRefusal("PARITY_INPUT_INVALID", "Supply left_parity, right_parity, and conclusion_parity.")
    if inputs["left_parity"] != "odd" or inputs["right_parity"] != "odd":
        raise projection.ConnectRefusal("PARITY_INPUT_UNSUPPORTED", "This symbolic checker covers two odd integer inputs.")
    conclusion = inputs["conclusion_parity"]
    if not isinstance(conclusion, str) or conclusion not in {"even", "odd"}:
        raise projection.ConnectRefusal("PARITY_INPUT_INVALID", "conclusion_parity must be even or odd.")
    normalized = {"left_parity": "odd", "right_parity": "odd", "conclusion_parity": conclusion}
    identity = {
        "left_odd_definition": "left = 2a + 1",
        "right_odd_definition": "right = 2b + 1",
        "sum_expansion": "(2a + 1) + (2b + 1)",
        "factorization": "(2a + 1) + (2b + 1) = 2(a + b + 1)",
        "remainder_mod_2": 0,
    }
    body: dict[str, Any] = {
        "schema": SCHEMA,
        "normalized_claim": normalized,
        "identity": identity,
        "verdict": "PARITY_VERIFIED" if conclusion == "even" else "PARITY_CLAIM_FALSE",
    }
    if conclusion == "odd":
        body["counterexample"] = {"left": 1, "right": 1, "sum": 2, "actual_parity": "even"}
    body["receipt_sha256"] = hashlib.sha256(_canonical(body)).hexdigest()
    return body


def evidence() -> dict[str, Any]:
    return projection.envelope({
        "case_id": CASE_ID,
        "scope": "For arbitrary integers a and b, the odd numbers 2a+1 and 2b+1 sum to 2(a+b+1).",
        "example_input": {"left_parity": "odd", "right_parity": "odd", "conclusion_parity": "even"},
        "false_control_input": {"left_parity": "odd", "right_parity": "odd", "conclusion_parity": "odd"},
        "receipt_schema": SCHEMA,
        "boundary": "This is a fixed symbolic parity identity checker, not Lean and not a general theorem prover.",
    }, sources=[SOURCE])


def parse_question(question: Any) -> dict[str, str] | None:
    import re

    if not isinstance(question, str) or len(question) > 500:
        return None
    text = " ".join(question.casefold().strip().rstrip("?.! ").split())
    templates = (
        r"(?:the )?sum of two odd (?:integers|numbers) (?:is always|must be|have to be|always be|is|be) (even|odd)",
        r"(?:the )?sum of two odd (?:integers|numbers) always (even|odd)",
        r"is (?:the )?sum of two odd (?:integers|numbers) always (even|odd)",
        r"does (?:the )?sum of two odd (?:integers|numbers) (?:always )?(?:have to be|stay|be) (even|odd)",
        r"if [a-z][a-z0-9_]* and [a-z][a-z0-9_]* are odd,? is (?:their )?sum (even|odd)",
        r"odd\s*\+\s*odd (?:is|=)\s*(even|odd)",
    )
    for template in templates:
        match = re.fullmatch(template, text)
        if match:
            return {"left_parity": "odd", "right_parity": "odd", "conclusion_parity": match.group(1)}
    return None


def check(inputs: Any) -> dict[str, Any]:
    receipt = _receipt(inputs)
    plain_answer = (
        "True — the sum of two odd numbers is always even (1 + 1 = 2)"
        if receipt["verdict"] == "PARITY_VERIFIED"
        else "False — the sum of two odd numbers is always even (1 + 1 = 2)"
    )
    return projection.envelope({"verdict": receipt["verdict"], "plain_answer": plain_answer, "receipt": receipt}, sources=[SOURCE])


def replay(packet: Any) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("PARITY_REPLAY_MISMATCH", "Supply a complete odd-sum parity receipt.")
    fresh = _receipt(packet.get("normalized_claim"))
    if _canonical(packet) != _canonical(fresh):
        raise projection.ConnectRefusal("PARITY_REPLAY_MISMATCH", "The receipt differs from the exact symbolic recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": packet}, sources=[SOURCE])

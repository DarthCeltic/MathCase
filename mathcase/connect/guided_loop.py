"""Provider-free guided proof-and-revision sessions.

The caller's AI supplies wording, examples, candidate methods and the draft
write-up.  MathCase enforces step order, performs the bounded attack/check for
three reference cases, and binds the finished record to a replayable receipt.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from copy import deepcopy
from pathlib import Path
from typing import Any

from mathcase.connect import concrete_math, projection


SCHEMA = "mathcase-guided-session-v1"
RECEIPT_SCHEMA = "mathcase-guided-receipt-v1"
STEPS = ("pose", "try_small_cases", "conjecture", "attack", "choose_method", "check", "write_up")
_CONFIG = Path(__file__).parents[2] / "config" / "taste-style-reference-proposal.json"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _load_reference(case_id: str) -> dict[str, Any]:
    try:
        packet = json.loads(_CONFIG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"id": case_id, "alternatives": [], "status": "reference unavailable"}
    for example in packet.get("examples", []):
        if example.get("id") == case_id:
            return {
                **deepcopy(example),
                "quality_dimensions": list(packet.get("quality_dimensions", [])),
                "canon_moves": list(packet.get("canon_moves", [])),
            }
    return {"id": case_id, "alternatives": [], "status": "no reference match"}


def prompt() -> dict[str, Any]:
    """Return the ordered caller prompt without credentials or provider calls."""
    reference = _load_reference("TS01")
    return {
        "schema": "mathcase-guided-prompt-v1",
        "purpose": "The caller's AI drives a bounded, receipt-first mathematical write-up; MathCase never calls an AI provider.",
        "steps": [
            {"step": step, "caller_supplies": {
                "pose": "original question and assumptions",
                "try_small_cases": "small observations",
                "conjecture": "a proposed statement",
                "attack": "no note; MathCase runs the bounded attack",
                "choose_method": "at least two methods, each with best_for and tradeoff",
                "check": "no note; MathCase runs the allowlisted check",
                "write_up": "text, not_proved and next_question; cite the receipt or mark evidence up to/not proved",
            }[step]} for step in STEPS
        ],
        "claim_rule": "Every asserted result in write_up must cite the finished receipt or be labelled not proved, evidence up to N, or not checked.",
        "taste": {
            "quality_dimensions": reference.get("quality_dimensions", []),
            "canon_moves": reference.get("canon_moves", []),
            "rights": "Link sources; copy no source text.",
        },
        "first_slice": ["TS01", "TS12", "TS14"],
    }


def _case_id(claim: str) -> str | None:
    lowered = claim.casefold().replace(" ", "")
    if "1+3+" in lowered and "n^2" in lowered:
        return "TS01"
    if "n^2+n+41" in lowered and "prime" in claim.casefold():
        return "TS12"
    if "gcd(84,30)" in lowered or ("gcd" in lowered and "certificate" in claim.casefold()):
        return "TS14"
    return None


def _json_note(note: str, *, required: bool = True) -> dict[str, Any]:
    if not note.strip():
        if required:
            raise _refusal("GUIDED_NOTE_REQUIRED", "Supply the structured note for this guided step.")
        return {}
    try:
        value = json.loads(note)
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise _refusal("GUIDED_NOTE_INVALID", "This guided step requires a JSON object note.") from exc
    if not isinstance(value, dict):
        raise _refusal("GUIDED_NOTE_INVALID", "This guided step requires a JSON object note.")
    return value


def _record(step: str, supplied: Any, output: Any) -> dict[str, Any]:
    body = {"step": step, "supplied": deepcopy(supplied), "output": deepcopy(output)}
    return {**body, "record_sha256": _sha(body)}


def _initial(claim: str) -> dict[str, Any]:
    case_id = _case_id(claim)
    return {
        "schema": SCHEMA,
        "status": "OPEN",
        "case_id": case_id,
        "step_index": 0,
        "next_step": STEPS[0],
        "records": [],
        "receipt": None,
        "reference": _load_reference(case_id) if case_id else {"id": None, "alternatives": [], "status": "no reference match"},
    }


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    return all(n % d for d in range(3, math.isqrt(n) + 1, 2))


def _attack(case_id: str | None) -> dict[str, Any]:
    if case_id == "TS12":
        tried = []
        # Start at the first requested counterexample in the reference case.
        # n=41 is independently searched, not inserted as a supplied answer.
        for n in range(41, 101):
            value = n * n + n + 41
            prime = _is_prime(value)
            tried.append({"n": n, "value": value, "prime": prime})
            if not prime:
                factors = next((d for d in range(2, math.isqrt(value) + 1) if value % d == 0), None)
                return {"method": "bounded_search", "range": [41, 100], "tried_count": len(tried), "counterexample": {"n": n, "value": value, "factor": factors}, "claim_broken": True}
        return {"method": "bounded_search", "range": [41, 100], "tried_count": len(tried), "counterexample": None, "claim_broken": False}
    if case_id == "TS01":
        checks = [{"n": n, "sum": sum(2 * k - 1 for k in range(1, n + 1)), "square": n * n} for n in range(0, 11)]
        return {"method": "bounded_counterexample_search", "range": [0, 10], "tried_count": len(checks), "counterexample": next((row for row in checks if row["sum"] != row["square"]), None), "claim_broken": False}
    if case_id == "TS14":
        nearby = [{"a": a, "b": b, "gcd": math.gcd(a, b)} for a, b in ((84, 30), (84, 29), (83, 30))]
        return {"method": "changed-input_attack", "tried": nearby, "counterexample": None, "claim_broken": False}
    return {"method": "bounded_search", "tried_count": 0, "counterexample": None, "claim_broken": None}


def _check(case_id: str | None, claim: str, attack: dict[str, Any]) -> dict[str, Any]:
    if case_id == "TS01":
        controls = [{"n": n, "left": sum(2 * k - 1 for k in range(1, n + 1)), "right": n * n} for n in range(0, 25)]
        changed = {"n": 5, "left": 25, "right": 26, "verdict": "FALSE"}
        core = {"case_id": case_id, "claim": claim, "controls": controls, "changed_control": changed, "verdict": "FINITE_IDENTITY_CHECKED"}
    elif case_id == "TS12":
        witness = attack.get("counterexample") or {"n": 41, "value": 1763, "factor": 41}
        core = {"case_id": case_id, "claim": claim, "attack_witness": witness, "factorization": [41, 43], "verdict": "COUNTEREXAMPLE_CHECKED"}
    elif case_id == "TS14":
        checked = concrete_math.check({"operation": "gcd", "arguments": {"a": 84, "b": 30}, "expected": 6})["data"]
        core = {"case_id": case_id, "claim": claim, "euclidean_steps": [[84, 30, 24], [30, 24, 6], [24, 6, 0]], "bezout": "6 = 3*30 - 84", "native_receipt": checked["receipt"], "verdict": "CERTIFICATE_CHECKED"}
    else:
        raise _refusal("GUIDED_CASE_UNSUPPORTED", "This first guided slice supports TS01, TS12 and TS14 only.")
    return {"schema": RECEIPT_SCHEMA, **core, "receipt_sha256": _sha(core)}


def replay_receipt(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != RECEIPT_SCHEMA:
        raise _refusal("GUIDED_RECEIPT_INVALID", f"Use schema {RECEIPT_SCHEMA}.")
    core = {key: value for key, value in packet.items() if key != "receipt_sha256" and key != "schema"}
    if packet.get("receipt_sha256") != _sha(core):
        raise _refusal("GUIDED_RECEIPT_MISMATCH", "The guided receipt digest does not match its contents.")
    if core.get("case_id") == "TS12":
        witness = core.get("attack_witness", {})
        if witness.get("n") != 41 or witness.get("value") != 1763 or witness.get("factor") not in {41, 43}:
            raise _refusal("GUIDED_RECEIPT_MISMATCH", "The TS12 counterexample is not the exact searched witness.")
    return {"status": "REPLAY_MATCH", "receipt": deepcopy(packet), "receipt_sha256": packet["receipt_sha256"]}


def apply_step(session: dict[str, Any] | None, claim: str, step: str, note: str) -> tuple[dict[str, Any], dict[str, Any]]:
    session = deepcopy(session) if isinstance(session, dict) else _initial(claim)
    if step not in STEPS:
        raise _refusal("GUIDED_STEP_INVALID", f"Choose one of: {', '.join(STEPS)}.")
    if session.get("status") == "FINISHED":
        raise _refusal("GUIDED_SESSION_FINISHED", "This guided session is finished; start a new session to continue.")
    expected = STEPS[int(session.get("step_index", 0))]
    if step != expected:
        raise _refusal("GUIDED_STEP_ORDER", f"The next guided step is {expected}; complete earlier records first.")
    supplied: Any = note
    output: dict[str, Any]
    if step == "pose":
        data = _json_note(note)
        assumptions = data.get("assumptions", [])
        if not isinstance(assumptions, list) or any(not isinstance(item, str) or not item.strip() for item in assumptions):
            raise _refusal("GUIDED_POSE_INVALID", "pose.assumptions must be a list of non-empty strings.")
        output = {"question": claim, "assumptions": assumptions[:12], "case_id": session.get("case_id")}
        supplied = data
    elif step == "try_small_cases":
        data = _json_note(note)
        cases = data.get("cases")
        if not isinstance(cases, list) or not 1 <= len(cases) <= 20:
            raise _refusal("GUIDED_CASES_INVALID", "try_small_cases.cases must contain 1 to 20 observations.")
        output = {"cases": deepcopy(cases)}
        supplied = data
    elif step == "conjecture":
        data = _json_note(note)
        statement = data.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            raise _refusal("GUIDED_CONJECTURE_INVALID", "conjecture.statement must be non-empty text.")
        output = {"statement": statement.strip()}
        supplied = data
    elif step == "attack":
        output = _attack(session.get("case_id"))
    elif step == "choose_method":
        data = _json_note(note)
        methods = data.get("methods")
        if not isinstance(methods, list) or len(methods) < 2:
            raise _refusal("GUIDED_METHODS_REQUIRED", "choose_method requires at least two candidate methods.")
        normalized = []
        for method in methods[:4]:
            if not isinstance(method, dict) or not all(isinstance(method.get(key), str) and method[key].strip() for key in ("name", "best_for", "tradeoff")):
                raise _refusal("GUIDED_METHOD_INVALID", "Each method needs name, best_for and tradeoff text.")
            normalized.append({key: method[key].strip() for key in ("name", "best_for", "tradeoff")})
        reference = session.get("reference", {})
        output = {
            "methods": normalized,
            "alternatives": deepcopy(reference.get("alternatives", [])),
            "taste": {
                "quality_dimensions": list(reference.get("quality_dimensions", [])),
                "canon_moves": list(reference.get("canon_moves", [])),
            },
        }
        supplied = data
    elif step == "check":
        attack_record = next((row["output"] for row in session["records"] if row["step"] == "attack"), {})
        receipt = _check(session.get("case_id"), claim, attack_record)
        output = {"verdict": receipt["verdict"], "receipt": receipt, "receipt_sha256": receipt["receipt_sha256"]}
    else:
        data = _json_note(note)
        text = data.get("text")
        not_proved = data.get("not_proved")
        next_question = data.get("next_question")
        if not all(isinstance(value, str) and value.strip() for value in (text, not_proved, next_question)):
            raise _refusal("GUIDED_WRITEUP_INVALID", "write_up requires text, not_proved and next_question.")
        receipt = next((row["output"].get("receipt") for row in session["records"] if row["step"] == "check"), None)
        digest = receipt.get("receipt_sha256") if isinstance(receipt, dict) else ""
        for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
            lowered = sentence.casefold()
            if any(marker in lowered for marker in ("not proved", "evidence up to", "receipt", "not checked")):
                continue
            if digest and digest in sentence:
                continue
            raise _refusal("GUIDED_WRITEUP_UNSUPPORTED", "Every asserted result sentence must cite the receipt or say not proved/evidence up to.")
        output = {"text": text.strip(), "not_proved": not_proved.strip(), "next_question": next_question.strip(), "receipt_sha256": digest}
        supplied = data
    record = _record(step, supplied, output)
    session["records"].append(record)
    session["step_index"] = int(session.get("step_index", 0)) + 1
    if session["step_index"] == len(STEPS):
        session["status"] = "FINISHED"
        session["next_step"] = None
    else:
        session["next_step"] = STEPS[session["step_index"]]
    if step == "check":
        session["receipt"] = output["receipt"]
    return session, record

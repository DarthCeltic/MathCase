"""Provider-free guided sessions that link existing MathCase checkers.

The guided loop owns ordering, records and claim boundaries. It deliberately
does not parse mathematical substrings or implement a second copy of a
checker. Receipts supplied by the caller are replayed through the catalog.
"""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any

from mathcase.connect import projection


SCHEMA = "mathcase-guided-session-v1"
LEGACY_RECEIPT_SCHEMA = "mathcase-guided-receipt-v1"
RECEIPT_SCHEMA = "mathcase-guided-receipt-v2"
STEPS = ("pose", "try_small_cases", "conjecture", "attack", "choose_method", "check", "write_up")
_CONFIG = Path(__file__).parents[2] / "config" / "taste-style-reference-proposal.json"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _load_reference(case_id: str | None) -> dict[str, Any]:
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
        "purpose": "The caller's AI drives a receipt-first write-up; MathCase enforces order and replay but never calls an AI provider.",
        "steps": [
            {"step": step, "caller_supplies": {
                "pose": "original question, assumptions and the registered checker case_id",
                "try_small_cases": "small observations",
                "conjecture": "a proposed statement",
                "attack": "JSON witness_receipts from registered checkers, the caller's witness, and refutes=true only when that witness contradicts the conjecture",
                "choose_method": "at least two methods, each with best_for and tradeoff",
                "check": "JSON receipts from registered checkers",
                "write_up": "text, not_proved and next_question; quote a linked statement or mark it not proved/evidence up to/not checked",
            }[step]} for step in STEPS
        ],
        "claim_rule": "The caller wording is not checked. Every asserted result in write_up must quote a linked checker statement or its receipt digest, or be labelled not proved, evidence up to N, or not checked.",
        "taste": {
            "quality_dimensions": reference.get("quality_dimensions", []),
            "canon_moves": reference.get("canon_moves", []),
            "rights": "Link sources; copy no source text.",
        },
        "first_slice": ["TS01", "TS12", "TS14"],
    }


def _json_note(note: str, *, required: bool = True) -> dict[str, Any]:
    if not note.strip():
        if required:
            raise _refusal("GUIDED_NOTE_REQUIRED", "Supply the structured JSON note for this guided step.")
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
    return {
        "schema": SCHEMA,
        "status": "OPEN",
        "case_id": None,
        "claim": claim,
        "claim_status": "caller wording, not checked",
        "step_index": 0,
        "next_step": STEPS[0],
        "records": [],
        "linked_receipts": [],
        "refuted": False,
        "receipt": None,
        "reference": _load_reference(None),
    }


def _catalog_case_ids() -> set[str]:
    from mathcase.connect import catalog
    return set(catalog.TITLES)


_VERIFIED_REPLAY_STATUSES = {"RECEIPT_VERIFIED", "REGISTERED_REPLAY_MATCH"}


def _replay_linked_receipt(receipt: object, report: dict[str, int] | None = None) -> dict[str, Any]:
    if not isinstance(receipt, dict):
        raise _refusal("GUIDED_RECEIPT_INVALID", "Each linked receipt must be a JSON object.")
    from mathcase.connect import catalog
    try:
        replayed = catalog.replay(receipt, report)
    except projection.ConnectRefusal as exc:
        raise _refusal("GUIDED_RECEIPT_REJECTED", f"A linked receipt could not be replayed: {exc.why}") from exc
    data = replayed.get("data") if isinstance(replayed, dict) else None
    if not isinstance(data, dict):
        raise _refusal("GUIDED_RECEIPT_REJECTED", "A linked receipt did not return a verified replay.")
    verdict = data.get("verdict")
    status = data.get("status")
    if verdict not in _VERIFIED_REPLAY_STATUSES and status not in _VERIFIED_REPLAY_STATUSES:
        raise _refusal("GUIDED_RECEIPT_REJECTED", "A linked receipt did not return a verified replay.")
    return replayed


def _statement_body_from_receipt(receipt: dict[str, Any], replay_data: dict[str, Any] | None = None) -> str:
    for key in ("statement", "claim"):
        value = receipt.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    normalized = receipt.get("normalized_claim")
    if isinstance(normalized, str) and normalized.strip():
        return normalized.strip()
    if isinstance(normalized, dict):
        if normalized.get("left_parity") == "odd" and normalized.get("right_parity") == "odd":
            return f"odd + odd is {normalized.get('conclusion_parity')}"
        return json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    operation = receipt.get("operation")
    arguments = receipt.get("arguments")
    if isinstance(operation, str) and isinstance(arguments, dict):
        args = ", ".join(str(arguments[key]) for key in sorted(arguments))
        expected = receipt.get("expected")
        result = receipt.get("result")
        suffix = f" = {result}" if expected is None else f" = {expected} (computed {result})"
        return f"{operation}({args}){suffix}"
    input_value = receipt.get("input")
    if isinstance(input_value, dict) and "n" in input_value:
        verdict = str(receipt.get("verdict", "")).casefold()
        if verdict in {"prime", "composite"}:
            return f"{input_value['n']} is {verdict}"
    if isinstance(replay_data, dict):
        boundary = replay_data.get("claim_boundary")
        if isinstance(boundary, str) and boundary.strip():
            return boundary.strip()
    digest = receipt.get("receipt_sha256", "")
    return f"linked receipt {digest}"


def _verdict_label(verdict: Any) -> str:
    """Use a short human label while preserving the checker statement text."""
    token = str(verdict or "").upper()
    if token.endswith("_FALSE") or token in {"FALSE", "COMPOSITE", "COUNTEREXAMPLE"}:
        return "false" if token != "COMPOSITE" else "composite"
    if token.endswith("_TRUE") or token in {"TRUE", "PRIME"}:
        return "true" if token != "PRIME" else "prime"
    if token.endswith(("_VERIFIED", "_PASS", "_MATCH")):
        return "verified"
    return token.casefold() or "unchecked"


def _statement_from_receipt(receipt: dict[str, Any], replay_data: dict[str, Any] | None = None) -> str:
    body = _statement_body_from_receipt(receipt, replay_data)
    label = _verdict_label(receipt.get("verdict"))
    # Factor receipts already spell out “1681 is composite/prime”.  Keep one
    # verdict-bearing prefix, without producing the misleading
    # “composite: 1681 is composite” duplication.
    suffix = f" is {label}"
    if label in {"prime", "composite"} and body.casefold().endswith(suffix):
        body = body[: -len(suffix)].rstrip()
    return f"{label}: {body}"


def _link_receipts(raw: object, *, field: str) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not raw:
        raise _refusal("GUIDED_RECEIPTS_REQUIRED", f"{field} must contain at least one checker receipt.")
    linked: list[dict[str, Any]] = []
    for item in raw:
        statement_override = None
        receipt = item
        if isinstance(item, dict) and set(item) <= {"receipt", "statement"}:
            receipt = item.get("receipt")
            statement_override = item.get("statement")
            if statement_override is not None and not isinstance(statement_override, str):
                raise _refusal("GUIDED_RECEIPT_INVALID", "A linked statement override must be text copied from the checker receipt.")
        replayed = _replay_linked_receipt(receipt)
        assert isinstance(receipt, dict)
        data = replayed["data"]
        verdict = receipt.get("verdict") or data.get("verdict") or data.get("status")
        case_id = receipt.get("case_id") or data.get("case_id") or receipt.get("package_id")
        if not isinstance(case_id, str) or not case_id:
            case_id = {
                "mathcase-decimal-rational-equality-v2": "rational-arithmetic",
                "mathcase-integer-parity-v1": "odd-sum-parity",
                "mathcase-symbolic-odd-sum-parity-v1": "odd-sum-parity",
                "mathcase-integer-factorization-v1": "integer-primality-factorization",
                "mathcase-bounded-concrete-math-v1": "bounded-concrete-math",
            }.get(str(receipt.get("schema")))
        if not isinstance(case_id, str) or not case_id:
            raise _refusal("GUIDED_RECEIPT_INVALID", "Each linked receipt must identify a registered checker case.")
        digest = receipt.get("receipt_sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise _refusal("GUIDED_RECEIPT_INVALID", "Each linked receipt needs its lowercase receipt_sha256.")
        statement = _statement_from_receipt(receipt, data)
        if statement_override is not None and statement_override.strip() != statement:
            raise _refusal("GUIDED_RECEIPT_INVALID", "The linked statement must be copied verbatim from the checker receipt.")
        linked.append({
            "case_id": case_id,
            "verdict": verdict,
            "statement": statement,
            "receipt_sha256": digest,
            "receipt": deepcopy(receipt),
        })
    return linked


def _validate_witness_binding(linked: list[dict[str, Any]], witness: dict[str, Any]) -> None:
    """Ensure caller-supplied witness coordinates belong to the linked receipt.

    This is deliberately structural: the guided loop does not decide whether a
    witness disproves a theorem. It only prevents a receipt for one input from
    being presented as evidence about another input.
    """
    for item in linked:
        receipt = item.get("receipt")
        if not isinstance(receipt, dict):
            continue
        arguments = receipt.get("arguments")
        if isinstance(arguments, dict):
            for witness_key, argument_key in (("a", "a"), ("b", "b"), ("claimed", "expected")):
                if witness_key in witness and argument_key in arguments:
                    if str(witness[witness_key]) != str(arguments[argument_key]):
                        raise _refusal(
                            "GUIDED_WITNESS_MISMATCH",
                            "The linked receipt checks different witness inputs than the caller supplied.",
                        )
        input_value = receipt.get("input")
        if isinstance(input_value, dict) and "value" in witness and "n" in input_value:
            if str(witness["value"]) != str(input_value["n"]):
                raise _refusal(
                    "GUIDED_WITNESS_MISMATCH",
                    "The linked receipt checks a different witness value than the caller supplied.",
                )
        factors = receipt.get("factors")
        if isinstance(factors, list) and "factorization" in witness:
            expanded: list[str] = []
            for factor in factors:
                if isinstance(factor, dict) and "prime" in factor and isinstance(factor.get("exponent"), int):
                    expanded.extend([str(factor["prime"])] * factor["exponent"])
            supplied = [str(value) for value in witness.get("factorization", [])] if isinstance(witness.get("factorization"), list) else []
            if expanded and supplied != expanded:
                raise _refusal(
                    "GUIDED_WITNESS_MISMATCH",
                    "The linked receipt's factorization differs from the caller-supplied witness.",
                )


def _universal_claim(claim: str) -> bool:
    return bool(re.search(r"\b(?:for every|for all|always|universal)\b", claim.casefold()))


def _linked_status(claim: str, linked: list[dict[str, Any]], *, refuted: bool = False) -> str:
    statements = "; ".join(item["statement"] for item in linked)
    if refuted:
        return f"caller reports a counterexample; checked fact: {statements}. Caller wording remains not checked."
    if _universal_claim(claim):
        return f"checked instances: {statements}. Not proved for all n."
    return f"checked statement: {statements}. Caller wording remains not checked."


def _build_receipt(session: dict[str, Any]) -> dict[str, Any]:
    core = {
        "claim": session["claim"],
        "case_id": session.get("case_id"),
        "claim_status": "caller wording, not checked",
        "records": deepcopy(session["records"]),
        "linked_receipts": deepcopy(session.get("linked_receipts", [])),
        "linked_receipt_sha256": [item["receipt_sha256"] for item in session.get("linked_receipts", [])],
    }
    return {"schema": RECEIPT_SCHEMA, **core, "receipt_sha256": _sha(core)}


def replay_receipt(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") not in {LEGACY_RECEIPT_SCHEMA, RECEIPT_SCHEMA}:
        raise _refusal("GUIDED_RECEIPT_INVALID", f"Use schema {RECEIPT_SCHEMA}.")
    if packet.get("schema") == LEGACY_RECEIPT_SCHEMA:
        core = {key: value for key, value in packet.items() if key not in {"schema", "receipt_sha256"}}
        if packet.get("receipt_sha256") != _sha(core):
            raise _refusal("GUIDED_RECEIPT_MISMATCH", "The legacy guided receipt digest does not match its contents.")
        return {"status": "REPLAY_MATCH", "receipt": deepcopy(packet), "receipt_sha256": packet["receipt_sha256"],
                "linked_runs": {"recomputed": 0, "checked_only": 1}}
    core = {key: value for key, value in packet.items() if key not in {"schema", "receipt_sha256"}}
    if packet.get("receipt_sha256") != _sha(core):
        raise _refusal("GUIDED_RECEIPT_MISMATCH", "The guided receipt digest does not match its contents.")
    linked = core.get("linked_receipts")
    if not isinstance(linked, list) or [item.get("receipt_sha256") for item in linked if isinstance(item, dict)] != core.get("linked_receipt_sha256"):
        raise _refusal("GUIDED_RECEIPT_MISMATCH", "The guided receipt linked-digest list is inconsistent.")
    records = core.get("records")
    if not isinstance(records, list) or [record.get("step") for record in records if isinstance(record, dict)] != list(STEPS):
        raise _refusal("GUIDED_RECEIPT_MISMATCH", "The guided receipt does not contain the ordered guided records.")
    for record in records:
        if not isinstance(record, dict):
            raise _refusal("GUIDED_RECEIPT_MISMATCH", "The guided receipt contains a malformed record.")
        body = {key: record.get(key) for key in ("step", "supplied", "output")}
        if record.get("record_sha256") != _sha(body):
            raise _refusal("GUIDED_RECEIPT_MISMATCH", "A guided record digest does not match its contents.")
    runs = {"recomputed": 0, "checked_only": 0}
    for item in linked:
        if not isinstance(item, dict):
            raise _refusal("GUIDED_RECEIPT_MISMATCH", "The guided receipt contains a malformed linked record.")
        report: dict[str, int] = {}
        replayed = _replay_linked_receipt(item.get("receipt"), report)
        # A link whose replay reports nothing was not run again.
        for key, count in (report or {"checked_only": 1}).items():
            runs[key] += count
        receipt = item.get("receipt")
        if not isinstance(receipt, dict):
            raise _refusal("GUIDED_RECEIPT_MISMATCH", "The guided receipt contains a malformed linked receipt.")
        data = replayed["data"]
        expected_case = receipt.get("case_id") or data.get("case_id") or receipt.get("package_id")
        if not isinstance(expected_case, str) or not expected_case:
            expected_case = {
                "mathcase-decimal-rational-equality-v2": "rational-arithmetic",
                "mathcase-integer-parity-v1": "odd-sum-parity",
                "mathcase-symbolic-odd-sum-parity-v1": "odd-sum-parity",
                "mathcase-integer-factorization-v1": "integer-primality-factorization",
                "mathcase-bounded-concrete-math-v1": "bounded-concrete-math",
            }.get(str(receipt.get("schema")))
        expected = {
            "case_id": expected_case,
            "verdict": receipt.get("verdict") or data.get("verdict") or data.get("status"),
            "statement": _statement_from_receipt(receipt, data),
            "receipt_sha256": receipt.get("receipt_sha256"),
        }
        actual = {key: item.get(key) for key in expected}
        if actual != expected:
            raise _refusal("GUIDED_RECEIPT_MISMATCH", "The guided receipt summary does not match its replayed checker receipt.")
    return {"status": "REPLAY_MATCH", "receipt": deepcopy(packet), "receipt_sha256": packet["receipt_sha256"],
            "linked_runs": runs}


def apply_step(session: dict[str, Any] | None, claim: str, step: str, note: str) -> tuple[dict[str, Any], dict[str, Any]]:
    session = deepcopy(session) if isinstance(session, dict) else _initial(claim)
    if step not in STEPS:
        raise _refusal("GUIDED_STEP_INVALID", f"Choose one of: {', '.join(STEPS)}.")
    if session.get("status") == "FINISHED":
        raise _refusal("GUIDED_SESSION_FINISHED", "This guided session is finished; start a new session to continue.")
    index = int(session.get("step_index", 0))
    if index < 0 or index >= len(STEPS):
        raise _refusal("GUIDED_SESSION_INVALID", "The guided session step index is invalid.")
    expected = STEPS[index]
    if step != expected:
        raise _refusal("GUIDED_STEP_ORDER", f"The next guided step is {expected}; complete earlier records first.")
    supplied: Any = note
    if step == "pose":
        data = _json_note(note)
        assumptions = data.get("assumptions", [])
        case_id = data.get("case_id") or data.get("checker_case_id")
        if not isinstance(assumptions, list) or any(not isinstance(item, str) or not item.strip() for item in assumptions):
            raise _refusal("GUIDED_POSE_INVALID", "pose.assumptions must be a list of non-empty strings.")
        if not isinstance(case_id, str) or case_id not in _catalog_case_ids():
            raise _refusal("GUIDED_CASE_UNSUPPORTED", "Pose must name an existing registered checker case_id; the caller wording is not checked.")
        session["case_id"] = case_id
        session["reference"] = _load_reference(data.get("reference_case_id"))
        output = {"caller_wording": claim, "claim_status": "caller wording, not checked", "assumptions": assumptions[:12], "case_id": case_id}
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
        data = _json_note(note)
        if "refutes" in data and not isinstance(data["refutes"], bool):
            raise _refusal("GUIDED_ATTACK_INVALID", "attack.refutes must be a JSON boolean.")
        linked = _link_receipts(data.get("witness_receipts"), field="witness_receipts")
        witness = data.get("witness")
        if data.get("refutes") and not isinstance(witness, dict):
            raise _refusal("GUIDED_WITNESS_REQUIRED", "A refutation must include the caller's structured witness.")
        refuted = bool(data.get("refutes"))
        if refuted:
            _validate_witness_binding(linked, witness)
        # MathCase does not interpret the caller's prose or decide whether a
        # witness is mathematically contradictory. The caller declares that
        # relationship; MathCase only checks that its receipt and coordinates
        # refer to the same input.
        output = {"linked_receipts": [{key: item[key] for key in ("case_id", "verdict", "statement", "receipt_sha256")} for item in linked], "witness": deepcopy(witness), "caller_reported_refutation": refuted, "status_text": _linked_status(claim, linked, refuted=refuted)}
        session["linked_receipts"].extend(linked)
        session["refuted"] = session.get("refuted", False) or refuted
        supplied = data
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
        output = {"methods": normalized, "alternatives": deepcopy(reference.get("alternatives", [])), "taste": {"quality_dimensions": list(reference.get("quality_dimensions", [])), "canon_moves": list(reference.get("canon_moves", []))}}
        supplied = data
    elif step == "check":
        data = _json_note(note)
        linked = _link_receipts(data.get("receipts"), field="receipts")
        refuted = bool(session.get("refuted", False))
        output = {"linked_receipts": [{key: item[key] for key in ("case_id", "verdict", "statement", "receipt_sha256")} for item in linked], "status_text": _linked_status(claim, linked, refuted=refuted), "caller_reported_refutation": refuted}
        session["linked_receipts"].extend(linked)
        supplied = data
    else:
        data = _json_note(note)
        text = data.get("text")
        not_proved = data.get("not_proved")
        next_question = data.get("next_question")
        if not all(isinstance(value, str) and value.strip() for value in (text, not_proved, next_question)):
            raise _refusal("GUIDED_WRITEUP_INVALID", "write_up requires text, not_proved and next_question.")
        statements = [item["statement"] for item in session.get("linked_receipts", [])]
        digests = [item["receipt_sha256"] for item in session.get("linked_receipts", [])]
        for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
            lowered = sentence.casefold()
            if any(marker in lowered for marker in ("not proved", "evidence up to", "not checked", "caller wording")):
                continue
            if any(statement and statement in sentence for statement in statements) or any(digest in sentence for digest in digests):
                continue
            raise _refusal("GUIDED_WRITEUP_UNSUPPORTED", "Result sentences must quote a linked checker statement or receipt digest; otherwise label them not proved/evidence up to/not checked.")
        output = {"text": text.strip(), "not_proved": not_proved.strip(), "next_question": next_question.strip(), "receipt_sha256": digests[-1] if digests else "", "claim_rule": "This is a receipt-labeling rule, not a semantic claim checker."}
        supplied = data
    record = _record(step, supplied, output)
    session["records"].append(record)
    session["step_index"] = index + 1
    if session["step_index"] == len(STEPS):
        session["status"] = "FINISHED"
        session["next_step"] = None
        session["receipt"] = _build_receipt(session)
    else:
        session["next_step"] = STEPS[session["step_index"]]
    return session, record

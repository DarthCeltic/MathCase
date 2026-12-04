"""A bounded, model-neutral plain-text to Lean pipeline.

This module is intentionally conservative.  It can formalize a small, exact
arithmetic language locally (numerals, ``+``, ``*``, ``^`` and equality).  Any
other sentence becomes a reviewable interpretation request instead of being
silently translated into a proposition. ID-only continuations use a bounded
process-local cache. A caller can instead carry the checkpoint between calls.
"""

from __future__ import annotations

import ast
import base64
import hashlib
import json
import re
import uuid
from copy import deepcopy
from threading import RLock
from typing import Any

from mathcase.connect import projection


SCHEMA = "mathcase-plain-pipeline-v1"
MAX_CLAIM_CHARS = 4_000
MAX_EVENT_CHARS = 4_000
MAX_SESSIONS = 256
CHECKPOINT_SCHEMA = "mathcase-pipeline-checkpoint-v1"
MAX_TRANSITIONS = 32
MAX_CHECKPOINT_BYTES = 64 * 1024
_SESSION_LOCK = RLock()
_ACTIONS = ("accept_formalization", "run_check", "add_result", "report_issue",
            "revise_claim", "request_explanation")
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SOURCE_URL = "https://github.com/DarthCeltic/MathCase/blob/main/mathcase/connect/pipeline.py"
LEAN_IMPORT = "import Mathlib"
_EQUALITY = re.compile(
    r"^\s*(?P<lhs>[0-9][0-9\s()+*^]*)\s*(?:=|equals|is\s+equal\s+to)\s*"
    r"(?P<rhs>[0-9][0-9\s()+*^]*)\s*[.!?]?\s*$",
    re.IGNORECASE,
)
_EXPRESSION_QUESTION = re.compile(r"^\s*(?:what\s+is|calculate|compute|evaluate)\s+(?P<expr>[0-9][0-9\s()+*^]*)\s*[?!.]?\s*$", re.IGNORECASE)
_SESSIONS: dict[str, dict[str, Any]] = {}


def _decorate(claim: str, formalization: dict[str, Any]) -> dict[str, Any]:
    """Attach a small, model-neutral teaching and routing plan."""
    lowered = claim.casefold()
    if formalization.get("kind") == "arithmetic":
        category, subcategory = "arithmetic", "closed exact arithmetic"
    elif re.search(r"\b(?:integral|module) lattices?\b|\blattice[- ]based\b", lowered):
        category, subcategory = "lattice mathematics", "lattice family, parameters, and hypotheses"
    elif "riemann zeta" in lowered or "riemann hypothesis" in lowered:
        category, subcategory = "number theory", "analytic functions and their zeros"
    elif any(word in lowered for word in ("prime", "divides", "divisor", "integer", "number")):
        category, subcategory = "number theory", "definitions and divisibility"
    elif any(word in lowered for word in ("triangle", "angle", "circle", "distance", "geometry")):
        category, subcategory = "geometry", "diagram, quantities, and invariants"
    elif any(word in lowered for word in ("probability", "chance", "random", "expected")):
        category, subcategory = "probability", "sample space and event"
    elif any(word in lowered for word in ("graph", "vertex", "edge", "coloring", "path")):
        category, subcategory = "discrete mathematics", "objects, constraints, and finite search"
    elif any(word in lowered for word in ("derivative", "integral", "limit", "continuous")):
        category, subcategory = "calculus", "domain, hypotheses, and quantified conclusion"
    else:
        category, subcategory = "open formalization", "objects, assumptions, and conclusion"
    exact_stage = "Run the pinned Lean checker and save a receipt" if formalization.get("formal_target") else "Choose an exact proposition before running Lean"
    return {
        **formalization,
        "problem_category": category,
        "problem_subcategory": subcategory,
        "breakdown": [
            "Capture the question in the user's own words",
            f"Classify it as {category} ({subcategory})",
            "List objects, domains, assumptions, and the requested conclusion",
            "Preserve the wording while proposing an exact target only when safe",
            exact_stage,
            "Record a result, explanation request, or debugging issue and iterate",
        ],
        "ai_guidance": {
            "role": "bounded proposer and teacher, never an authority",
            "must_preserve": ["the original claim", "all assumptions", "the category label", "the user's corrections"],
            "may_do": ["ask clarifying questions", "suggest a candidate target", "explain a checker result", "propose a next experiment"],
            "must_not_do": ["silently invent variables", "claim a Lean proof before a receipt", "call a provider through MathCase", "spend paid credits"],
        },
    }


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _refusal(code: str, why: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, why)


def _validate_text(value: Any, *, name: str, limit: int) -> str:
    if not isinstance(value, str):
        raise _refusal("PIPELINE_INPUT_INVALID", f"{name} must be text.")
    normalized = value.strip()
    if not normalized:
        raise _refusal("PIPELINE_INPUT_INVALID", f"{name} must not be empty.")
    if len(normalized) > limit:
        raise _refusal("PIPELINE_INPUT_INVALID", f"{name} is limited to {limit} characters.")
    if any(ord(char) < 32 and char not in "\n\t" for char in normalized):
        raise _refusal("PIPELINE_INPUT_INVALID", f"{name} contains an unsupported control character.")
    return normalized


def _safe_integer_expression(text: str) -> tuple[str, int] | None:
    """Parse and evaluate the deliberately tiny arithmetic grammar."""
    compact = re.sub(r"\s+", "", text)
    if not compact or len(compact) > 240 or not re.fullmatch(r"[0-9()+*^]+", compact):
        return None
    python_text = compact.replace("^", "**")
    try:
        tree = ast.parse(python_text, mode="eval")
    except SyntaxError:
        return None

    def visit(node: ast.AST) -> int:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            if node.value < 0 or node.value > 10**100:
                raise ValueError("number-limit")
            return node.value
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mult, ast.Pow)):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                result = left + right
            elif isinstance(node.op, ast.Mult):
                result = left * right
            else:
                if right > 100 or (left not in (0, 1) and len(str(left)) * max(right, 1) > 100):
                    raise ValueError("power-limit")
                result = left**right
            if result > 10**100:
                raise ValueError("result-limit")
            return result
        raise ValueError("unsupported-expression")

    try:
        value = visit(tree)
    except ValueError:
        return None
    lean = compact.replace("^", " ^ ")
    lean = re.sub(r"\s*([+*])\s*", r" \1 ", lean)
    return lean, value


def _decode_claim(claim: str) -> dict[str, Any]:
    cleaned = re.sub(r"^\s*(?:what\s+is|show\s+that|prove\s+that|check\s+whether)\s+", "", claim, flags=re.IGNORECASE)
    match = _EQUALITY.fullmatch(cleaned)
    if not match:
        question = _EXPRESSION_QUESTION.fullmatch(claim)
        if question:
            expression = _safe_integer_expression(question.group("expr"))
            if expression is not None:
                match = _EQUALITY.fullmatch(f"{question.group('expr')} = {expression[1]}")
    if not match:
        return {
            "kind": "review",
            "formalization_status": "NEEDS_REVIEW",
            "deterministic_verdict": "NOT_INTERPRETED",
            "formal_target": "",
            "lean_source": "",
            "teaching": (
                "I did not find a unique safe proposition in this sentence. "
                "Before Lean can check it, decide what the objects are, state the "
                "assumptions, and say exactly what should be proved."
            ),
            "questions": [
                "What are the variables and their domains?",
                "Which assumptions are required?",
                "What exact conclusion should Lean check?",
            ],
        }
    left = _safe_integer_expression(match.group("lhs"))
    right = _safe_integer_expression(match.group("rhs"))
    if left is None or right is None:
        return {
            "kind": "review",
            "formalization_status": "NEEDS_REVIEW",
            "deterministic_verdict": "NOT_INTERPRETED",
            "formal_target": "",
            "lean_source": "",
            "teaching": (
                "I recognized an equality shape, but one side is outside the "
                "small exact arithmetic language. I left it untouched so a model "
                "or person cannot silently change its meaning."
            ),
            "questions": ["Rewrite the claim with explicit definitions and assumptions."],
        }
    left_lean, left_value = left
    right_lean, right_value = right
    target = f"({left_lean} : Nat) = {right_lean}"
    verdict = "DETERMINISTIC_CHECKED_TRUE" if left_value == right_value else "DETERMINISTIC_CHECKED_FALSE"
    proof_hint = "norm_num" if verdict.endswith("TRUE") else "-- norm_num should reject this false target"
    source = f"{LEAN_IMPORT}\n\ntheorem mathcase_pipeline_claim : {target} := by\n  {proof_hint}\n"
    teaching = (
        f"I parsed both sides as natural-number arithmetic and evaluated them exactly: "
        f"left = {left_value}, right = {right_value}. "
        "That is a deterministic pre-check, not yet a Lean kernel receipt. "
        "The generated source is a candidate for the pinned Lean checker."
    )
    return {
        "kind": "arithmetic",
        "formalization_status": "READY_FOR_LEAN_CHECK",
        "deterministic_verdict": verdict,
        "formal_target": target,
        "lean_source": source,
        "teaching": teaching,
        "questions": [
            "Does the natural-number interpretation match what you meant?",
            "If it is true, run the generated source in the pinned Lean environment.",
        ],
    }


def _receipt(state: dict[str, Any]) -> dict[str, Any]:
    core = {
        "schema": SCHEMA,
        "pipeline_id": state["pipeline_id"],
        "iteration": state["iteration"],
        "claim_sha256": _sha(state["claim"]),
        "status": state["status"],
        "formalization_status": state["formalization"]["formalization_status"],
        "deterministic_verdict": state["formalization"]["deterministic_verdict"],
    }
    if state["formalization"]["formal_target"]:
        core["formal_target_sha256"] = _sha(state["formalization"]["formal_target"])
        core["lean_source_sha256"] = _sha(state["formalization"]["lean_source"])
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def _board_url(state: dict[str, Any]) -> str:
    # The browser restores these six fields. The complete teaching plan and
    # session history stay in the MCP response, outside the share URL.
    formalization = state["formalization"]
    board_fields = ("formalization_status", "deterministic_verdict", "formal_target", "lean_source", "teaching", "questions")
    compact = {
        "pipeline_id": state["pipeline_id"],
        "claim": state["claim"],
        "formalization": {key: formalization[key] for key in board_fields if key in formalization},
    }
    token = base64.urlsafe_b64encode(_canonical(compact)).rstrip(b"=").decode("ascii")
    if len(token) > 7_000:
        return f"{BOARD_URL}?pipeline-id={state['pipeline_id']}#pipeline"
    return f"{BOARD_URL}#pipeline={token}"


def _bounded_check_projection(claim: str) -> dict[str, Any] | None:
    """Expose exact arithmetic as response data, outside checkpoint and receipt state."""
    from mathcase.connect import catalog

    if not catalog._closed_numeric_equality(claim):
        return None
    try:
        checked = catalog.check_case(catalog.ARITHMETIC, {"claim": claim})["data"]
    except projection.ConnectRefusal as error:
        return {"case_id": catalog.ARITHMETIC, "status": "INPUT_REFUSED", **error.as_dict()}
    receipt = checked["receipt"]
    return {
        "case_id": catalog.ARITHMETIC,
        "status": "EXACT_RATIONAL_EQUALITY_CHECKED",
        "verdict": checked["verdict"],
        "explanation": (
            f"Exact rational comparison: left = {receipt['left']}, right = {receipt['right']}. "
            "This receipt checks only the stated equality; it is not a Lean proof."
        ),
        "receipt": receipt,
    }


def _question_guidance_projection(claim: str) -> dict[str, Any]:
    """Expose current discovery guidance without storing it in the pipeline checkpoint."""
    from mathcase.connect import catalog

    try:
        data = catalog.find_case(claim)["data"]
    except projection.ConnectRefusal:
        return {
            "discovery_tool": "mathcase_find_case",
            "status": "QUESTION_OUTSIDE_DISCOVERY_LIMIT",
            "next_step": "Use a focused query of at most 500 characters; no checker ran.",
            "matches": [],
        }
    matches = []
    for row in data.get("matches", []):
        if isinstance(row, dict):
            matches.append({key: row[key] for key in (
                "case_id", "title", "tool", "availability", "reason", "routing_note"
            ) if key in row})
    if data.get("question_routing"):
        return {"discovery_tool": "mathcase_find_case", **data["question_routing"], "matches": matches}
    return {
        "discovery_tool": "mathcase_find_case",
        "status": "CANDIDATE_ROUTES" if matches else "NO_MATCH",
        "next_step": "Review the route and assumptions, then call its declared tool; no checker ran." if matches
        else "No supported checker matched; clarify the target or keep it open for review.",
        "matches": matches,
    }


def _typed_question_checks(claim: str) -> dict[str, Any]:
    """Add exact closed-family checks to the response, never to checkpoint state."""
    from mathcase.connect import concrete_math, integer_parity, modular_descent, unbounded_linear

    checks: dict[str, Any] = {}
    concrete_inputs = concrete_math.parse_question(claim)
    if concrete_inputs is not None:
        checked = concrete_math.check(concrete_inputs)["data"]
        checks["bounded_concrete_math"] = {
            "case_id": concrete_math.CASE_ID,
            "status": "EXACT_MODEL_SUBTASK_CHECKED",
            "verdict": checked["verdict"],
            "result": checked["result"],
            "detail": checked["receipt"]["detail"],
            "receipt": checked["receipt"],
            "lean_status": "NOT_RUN",
        }
    affine = unbounded_linear.parse_question(claim)
    if affine is not None:
        checked = unbounded_linear.check(affine)["data"]
        checks["unbounded_affine_integer"] = {
            "case_id": unbounded_linear.CASE_ID,
            "status": "EXACT_UNBOUNDED_INT_CHECKED",
            "verdict": checked["verdict"],
            "scope": "All integer assignments satisfying the stated premises; no lower or upper bounds were added.",
            "receipt": checked["receipt"],
            "lean_status": "NOT_RUN",
        }
    parity = integer_parity.parse_question(claim)
    if parity is not None:
        checked = integer_parity.check(parity)["data"]
        checks["odd_sum_parity"] = {
            "case_id": integer_parity.CASE_ID,
            "status": "EXACT_SYMBOLIC_IDENTITY_CHECKED",
            "verdict": checked["verdict"],
            "explanation": "(2a + 1) + (2b + 1) = 2(a + b + 1). This fixed symbolic check is not a Lean proof.",
            "receipt": checked["receipt"],
            "lean_status": "NOT_RUN",
        }
    descent = modular_descent.parse_question(claim)
    if descent is not None:
        checked = modular_descent.check(descent)["data"]
        checks["diagonal_quadratic_modular_descent"] = {
            "case_id": modular_descent.CASE_ID,
            "status": "EXACT_MODULAR_DESCENT_CHECKED" if checked["verdict"] == modular_descent.PROVED else "MODULAR_TEST_INCONCLUSIVE",
            "verdict": checked["verdict"],
            "explanation": checked["explanation"],
            "receipt": checked["receipt"],
            "lean_status": "NOT_RUN",
        }
    return checks


def _public_state(state: dict[str, Any]) -> dict[str, Any]:
    state["receipt"] = _receipt(state)
    checkpoint = _checkpoint(state)
    result = {
        "pipeline": state,
        "checkpoint": checkpoint,
        "next_actions": list(_ACTIONS) if len(state["events"]) <= MAX_TRANSITIONS else [],
        "cost_policy": {
            "provider_calls": 0,
            "paid_credits_used": 0,
            "network_calls": 0,
            "note": "This public pipeline is local and model-neutral. A connected AI may propose text, but MathCase does not call a provider or spend credits here.",
        },
        "board_url": _board_url(state),
        "sharing": "The board restores the claim and formalization. Save data.checkpoint to resume this history after a restart; it contains your claim, revisions and notes.",
        "source": SOURCE_URL,
    }
    guidance = _question_guidance_projection(state["claim"])
    result["question_guidance"] = guidance
    typed_checks = _typed_question_checks(state["claim"])
    if typed_checks:
        result["typed_checks"] = typed_checks
        result["question_guidance"] = {
            **guidance,
            "status": "EXACT_TYPED_CHECKS_COMPLETED",
            "next_step": "Review the returned exact receipts and replay them with mathcase_replay. Lean was not run.",
        }
    bounded = _bounded_check_projection(state["claim"])
    if bounded is not None:
        result["bounded_check"] = bounded
    explanation = projection.pipeline_explanation(result)
    result["verification"] = {
        "checker_status": explanation["status"],
        "lean_status": "NOT_RUN",
        "checks": explanation["evidence"],
    }
    if state["status"] == "EXPLANATION_READY":
        if not explanation["evidence"]:
            for row in guidance["matches"]:
                if row.get("availability") == "saved-lean-goal-trace":
                    explanation = {
                        "status": "SAVED_LEAN_TRACE_AVAILABLE",
                        "evidence": [row],
                        "guidance": "Use mathcase_get_evidence to read the recorded theorem and its Lean goal states. Compare the recorded theorem with this question before explaining it.",
                    }
                    break
        result["explanation_evidence"] = explanation
    return result


def _envelope(state: dict[str, Any]) -> dict[str, Any]:
    return projection.envelope(
        _public_state(state),
        sources=[SOURCE_URL],
        untrusted=["pipeline.claim", "pipeline.events", "pipeline.formalization.lean_source", "checkpoint"],
    )


def _initial_state(pipeline_id: str, claim: str, title: str) -> dict[str, Any]:
    claim = _validate_text(claim, name="claim", limit=MAX_CLAIM_CHARS)
    if title:
        title = _validate_text(title, name="title", limit=200)
    formalization = _decorate(claim, _decode_claim(claim))
    return {
        "schema": SCHEMA,
        "pipeline_id": pipeline_id,
        "title": title or "MathCase pipeline",
        "claim": claim,
        "iteration": 0,
        "status": "READY_FOR_LEAN_CHECK" if formalization["kind"] == "arithmetic" else "NEEDS_FORMALIZATION_REVIEW",
        "formalization": formalization,
        "events": [
            {
                "type": "intake",
                "iteration": 0,
                "claim": claim,
                "claim_sha256": _sha(claim),
            }
        ],
        "issues": [],
        "results": [],
        "receipt": None,
    }


def _apply_action(
    state: dict[str, Any],
    action: str,
    note: str = "",
    revision: str = "",
) -> None:
    if len(state["events"]) > MAX_TRANSITIONS:
        raise _refusal("PIPELINE_HISTORY_LIMIT", f"Each pipeline supports up to {MAX_TRANSITIONS} transitions.")
    if action not in _ACTIONS:
        raise _refusal("PIPELINE_ACTION_INVALID", f"Choose one of: {', '.join(_ACTIONS)}.")
    if note:
        note = _validate_text(note, name="note", limit=MAX_EVENT_CHARS)
    if revision:
        revision = _validate_text(revision, name="revision", limit=MAX_CLAIM_CHARS)
    event: dict[str, Any] = {"type": action, "iteration": state["iteration"]}
    if note:
        event["note"] = note
        event["note_sha256"] = _sha(note)
    if action == "revise_claim":
        if not revision:
            raise _refusal("PIPELINE_REVISION_REQUIRED", "Provide revision text when revising a claim.")
        state["iteration"] += 1
        state["claim"] = revision
        state["formalization"] = _decorate(revision, _decode_claim(revision))
        state["status"] = "READY_FOR_LEAN_CHECK" if state["formalization"]["kind"] == "arithmetic" else "NEEDS_FORMALIZATION_REVIEW"
        event["iteration"] = state["iteration"]
        event["claim"] = revision
        event["claim_sha256"] = _sha(revision)
    elif action == "accept_formalization":
        if state["formalization"]["formalization_status"] != "READY_FOR_LEAN_CHECK":
            raise _refusal("PIPELINE_FORMALIZATION_UNAVAILABLE", "There is no conservative formalization to accept yet.")
        state["status"] = "FORMALIZATION_ACCEPTED"
    elif action == "run_check":
        state["status"] = "CHECK_READY_LOCAL_ONLY" if state["formalization"]["kind"] == "arithmetic" else "NEEDS_FORMALIZATION_REVIEW"
        event["check_boundary"] = "The deterministic pre-check ran locally; no Lean process or provider was started by MCP."
    elif action == "add_result":
        if not note:
            raise _refusal("PIPELINE_RESULT_REQUIRED", "Provide a short result or observation in note.")
        state["results"].append({"text": note, "sha256": _sha(note), "iteration": state["iteration"]})
        state["status"] = "USER_RESULT_ATTACHED"
    elif action == "report_issue":
        if not note:
            raise _refusal("PIPELINE_ISSUE_REQUIRED", "Describe the issue in note.")
        state["issues"].append({"text": note, "sha256": _sha(note), "iteration": state["iteration"]})
        state["status"] = "DEBUG_REVIEW"
    elif action == "request_explanation":
        state["status"] = "EXPLANATION_READY"
    state["events"].append(event)


def _checkpoint(state: dict[str, Any]) -> dict[str, Any]:
    actions = []
    for event in state["events"][1:]:
        item = {"action": event["type"]}
        if "note" in event:
            item["note"] = event["note"]
        if event["type"] == "revise_claim":
            item["revision"] = event["claim"]
        actions.append(item)
    body = {
        "schema": CHECKPOINT_SCHEMA,
        "pipeline_id": state["pipeline_id"],
        "title": state["title"],
        "original_claim": state["events"][0]["claim"],
        "actions": actions,
        "state_sha256": _sha({"title": state["title"], "events": state["events"],
                              "receipt": _receipt(state)}),
    }
    packet = {**body, "checkpoint_sha256": _sha(body)}
    if len(_canonical(packet)) > MAX_CHECKPOINT_BYTES:
        raise _refusal("PIPELINE_CHECKPOINT_LIMIT", "This history exceeds the 64 KiB portable checkpoint limit. Your previous checkpoint remains valid.")
    return packet


def _restore(packet: dict[str, Any]) -> dict[str, Any]:
    invalid = "PIPELINE_CHECKPOINT_INVALID"
    keys = {"schema", "pipeline_id", "title", "original_claim", "actions", "state_sha256", "checkpoint_sha256"}
    if not isinstance(packet, dict) or packet.keys() != keys or packet["schema"] != CHECKPOINT_SCHEMA:
        raise _refusal(invalid, "Expected a version 1 pipeline checkpoint.")
    pipeline_id = packet["pipeline_id"]
    if not isinstance(pipeline_id, str) or not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", pipeline_id):
        raise _refusal(invalid, "Invalid checkpoint pipeline_id.")
    for name, limit in (("original_claim", MAX_CLAIM_CHARS), ("title", 200)):
        if not isinstance(packet[name], str) or not 1 <= len(packet[name]) <= limit:
            raise _refusal(invalid, f"Invalid checkpoint {name}.")
    for name in ("state_sha256", "checkpoint_sha256"):
        if not isinstance(packet[name], str) or not re.fullmatch(r"[0-9a-f]{64}", packet[name]):
            raise _refusal(invalid, f"Invalid checkpoint {name}.")
    actions = packet["actions"]
    if not isinstance(actions, list) or len(actions) > MAX_TRANSITIONS:
        raise _refusal(invalid, "Invalid checkpoint transition list.")
    for item in actions:
        if not isinstance(item, dict) or not item.keys() <= {"action", "note", "revision"} or item.get("action") not in _ACTIONS:
            raise _refusal(invalid, "Invalid checkpoint action.")
        for name in item.keys() - {"action"}:
            if not isinstance(item[name], str) or not 1 <= len(item[name]) <= MAX_EVENT_CHARS:
                raise _refusal(invalid, f"Invalid checkpoint action {name}.")
    if len(_canonical(packet)) > MAX_CHECKPOINT_BYTES:
        raise _refusal("PIPELINE_CHECKPOINT_LIMIT", "Checkpoint exceeds the 64 KiB limit.")
    if _sha({k: v for k, v in packet.items() if k != "checkpoint_sha256"}) != packet["checkpoint_sha256"]:
        raise _refusal("PIPELINE_CHECKPOINT_MISMATCH", "Checkpoint fingerprint differs from its contents.")
    state = _initial_state(pipeline_id, packet["original_claim"], packet["title"])
    for item in actions:
        _apply_action(state, **item)
    if _checkpoint(state) != packet:
        raise _refusal("PIPELINE_CHECKPOINT_MISMATCH", "Replaying the inputs did not regenerate this checkpoint.")
    return state


def _load(pipeline_id: str, checkpoint: dict[str, Any] | None) -> dict[str, Any]:
    if checkpoint is not None:
        state = _restore(checkpoint)
        if pipeline_id and pipeline_id != state["pipeline_id"]:
            raise _refusal("PIPELINE_CHECKPOINT_MISMATCH", "The supplied pipeline_id and checkpoint belong to different runs.")
        return state
    if not isinstance(pipeline_id, str) or not re.fullmatch(r"[0-9a-f-]{36}", pipeline_id):
        raise _refusal("PIPELINE_ID_INVALID", "Supply the pipeline_id or the checkpoint returned by start_pipeline.")
    state = _SESSIONS.get(pipeline_id)
    if state is None:
        raise _refusal("PIPELINE_NOT_FOUND", "This server no longer has that run. Pass its saved checkpoint to resume.")
    # Failed actions or abandoned copies must never mutate a committed cache entry.
    return deepcopy(state)


def start_pipeline(claim: str, title: str = "") -> dict[str, Any]:
    state = _initial_state(str(uuid.uuid4()), claim, title)
    result = _envelope(state)
    with _SESSION_LOCK:
        if len(_SESSIONS) >= MAX_SESSIONS:
            _SESSIONS.pop(next(iter(_SESSIONS)))
        _SESSIONS[state["pipeline_id"]] = deepcopy(state)
    return result


def pipeline_status(pipeline_id: str = "", checkpoint: dict[str, Any] | None = None) -> dict[str, Any]:
    with _SESSION_LOCK:
        return _envelope(_load(pipeline_id, checkpoint))


def continue_pipeline(pipeline_id: str = "", action: str = "", note: str = "", revision: str = "",
                      checkpoint: dict[str, Any] | None = None) -> dict[str, Any]:
    with _SESSION_LOCK:
        state = _load(pipeline_id, checkpoint)
        _apply_action(state, action, note, revision)
        result = _envelope(state)
        if checkpoint is None:
            _SESSIONS[pipeline_id] = deepcopy(state)
        return result


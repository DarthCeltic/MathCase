"""Immutable record builders and the rules that govern what may be written.

Every builder returns a plain dict made only of hashed content: a schema tag,
a kind, and the fields. There is no clock reading, host name or path in any
record. Each builder runs the same `check_record` that the ledger runs on
append, so a record that is built is a record that would be accepted.

Ids used inside records are ledger entry ids (what `append` returns), except
candidate ids, which are content ids from the contract. A ledger passed to a
builder must offer `entries(kind=None)`, a list of dicts with `id`, `seq`,
`kind` and `record`.

Standard library only.
"""
from __future__ import annotations

import math
import re
from typing import Any, Collection, Iterable, Mapping, Sequence

from .contract import (
    MAX_PUBLIC_FAILURE_CHARS,
    MAX_PUBLIC_FAILURES,
    SCHEMA,
    Candidate,
    CriticReport,
    Decision,
    DecisionKind,
    Outcome,
    Proposal,
    Status,
    Verdict,
    digest,
)

KINDS = (
    "proposal",
    "candidate",
    "evaluation_request",
    "evaluation_result",
    "critic_report",
    "decision",
    "promotion",
    "note",
    "goal",
    "direction",
    "claim",
)

# Exact key set of each kind. A record with more or fewer keys is refused.
SHAPES: dict[str, frozenset[str]] = {
    "proposal": frozenset({"proposer_id", "round", "temperature", "seed", "text", "error", "cost_units"}),
    "candidate": frozenset({"candidate_id", "problem_id", "body", "proposer_id", "round", "parent_ids"}),
    "evaluation_request": frozenset({"candidate_id", "problem_id", "oracle_id"}),
    "evaluation_result": frozenset({"request_id", "candidate_id", "oracle_id", "outcome", "score",
                                    "failures", "evidence", "has_private"}),
    "critic_report": frozenset({"critic_id", "candidate_id", "refuted", "objections", "evidence"}),
    "decision": frozenset({"candidate_id", "decision_kind", "authority", "reason", "evaluation_ids"}),
    "promotion": frozenset({"candidate_id", "decision_id", "target"}),
    "note": frozenset({"text", "problem_id"}),
    "goal": frozenset({"problem_id", "statement"}),
    "direction": frozenset({"problem_id", "text", "round"}),
    "claim": frozenset({"problem_id", "statement", "status", "evidence_digest", "decision_id",
                        "candidate_ids"}),
}

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_RESULT_WORDS = re.compile(r"\b(solved|proved|verified)\b", re.IGNORECASE)


# ---------------------------------------------------------------- helpers

def _fail(message: str) -> None:
    raise ValueError(message)


def _text(name: str, value: Any, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        _fail(f"{name} must be a string")
    if not allow_empty and not value.strip():
        _fail(f"{name} must not be empty")
    return value


def _int(name: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        _fail(f"{name} must be a non-negative integer")
    return value


def _number(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        _fail(f"{name} must be a finite number")
    return value


def _digest_map(name: str, value: Any) -> dict[str, str]:
    if not isinstance(value, Mapping):
        _fail(f"{name} must be a mapping of names to digests")
    out: dict[str, str] = {}
    for key, val in value.items():
        if not isinstance(key, str) or not key:
            _fail(f"{name} has a bad key")
        if not isinstance(val, str) or not _HEX64.match(val):
            _fail(f"{name} value for {key!r} is not a SHA-256 hex digest")
        out[key] = val
    return out


def _str_list(name: str, value: Any) -> list[str]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Iterable):
        _fail(f"{name} must be a list of strings")
    out = list(value)
    for item in out:
        if not isinstance(item, str):
            _fail(f"{name} must hold strings only")
    return out


def _no_result_words(name: str, text: str) -> None:
    if _RESULT_WORDS.search(text):
        _fail(f"{name} uses a result word (solved, proved, verified); "
              "only an accepted decision may say that")


def _entries(ledger: Any, kind: str | None = None) -> list[dict[str, Any]]:
    fn = getattr(ledger, "entries", None)
    if not callable(fn):
        _fail("ledger must provide entries()")
    return list(fn(kind))


def _by_id(ledger: Any, entry_id: str, kind: str) -> dict[str, Any] | None:
    for entry in _entries(ledger, kind):
        if entry["id"] == entry_id:
            return entry
    return None


def _candidate_entries(ledger: Any, candidate_id: str) -> list[dict[str, Any]]:
    return [e for e in _entries(ledger, "candidate") if e["record"]["candidate_id"] == candidate_id]


def _latest_decision(ledger: Any, candidate_id: str) -> dict[str, Any] | None:
    found = [e for e in _entries(ledger, "decision") if e["record"]["candidate_id"] == candidate_id]
    return max(found, key=lambda e: e["seq"]) if found else None


def _base(kind: str, fields: Mapping[str, Any]) -> dict[str, Any]:
    record: dict[str, Any] = {"schema": SCHEMA, "kind": kind}
    record.update(fields)
    return record


# ---------------------------------------------------------------- lineage

def check_lineage(candidate_id: str, problem_id: str, parent_ids: Sequence[str], ledger: Any) -> None:
    """Every parent is already in the ledger, for the same problem; no cycle."""
    parents = list(parent_ids)
    if len(set(parents)) != len(parents):
        _fail("parent ids contain a duplicate")
    graph: dict[str, set[str]] = {}
    problems: dict[str, set[str]] = {}
    for entry in _entries(ledger, "candidate"):
        rec = entry["record"]
        graph.setdefault(rec["candidate_id"], set()).update(rec["parent_ids"])
        problems.setdefault(rec["candidate_id"], set()).add(rec["problem_id"])
    for parent in parents:
        if parent == candidate_id:
            _fail("a candidate cannot be its own parent")
        if parent not in graph:
            _fail("parent id is not in the ledger: " + parent)
        if problems[parent] != {problem_id}:
            _fail("parent belongs to a different problem: " + parent)
    seen: set[str] = set()
    stack = list(parents)
    while stack:
        node = stack.pop()
        if node == candidate_id:
            _fail("lineage has a cycle")
        if node in seen:
            continue
        seen.add(node)
        stack.extend(graph.get(node, ()))


# ---------------------------------------------------------------- checks

def check_record(kind: str, record: Mapping[str, Any], ledger: Any, *,
                 allowed_authorities: Collection[str] | None = None,
                 allow_promotion: bool = False) -> None:
    """Raise ValueError unless `record` is acceptable as a `kind` record now."""
    if kind not in SHAPES:
        _fail("unknown record kind: " + repr(kind))
    if not isinstance(record, Mapping):
        _fail("record must be a mapping")
    if record.get("schema") != SCHEMA:
        _fail("record schema must be " + SCHEMA)
    if record.get("kind") != kind:
        _fail("record kind does not match " + kind)
    if kind == "evaluation_result" and "decision" in record:
        _fail("an evaluation result carries no decision field")
    keys = set(record) - {"schema", "kind"}
    if keys != SHAPES[kind]:
        missing = sorted(SHAPES[kind] - keys)
        extra = sorted(keys - SHAPES[kind])
        _fail(f"{kind} record has wrong fields (missing {missing}, unexpected {extra})")
    globals()["_check_" + kind](record, ledger, allowed_authorities=allowed_authorities,
                                allow_promotion=allow_promotion)


def _check_proposal(r: Mapping[str, Any], ledger: Any, **_: Any) -> None:
    _text("proposer_id", r["proposer_id"])
    _int("round", r["round"])
    _number("temperature", r["temperature"])
    if isinstance(r["seed"], bool) or not isinstance(r["seed"], int):
        _fail("seed must be an integer")
    _text("text", r["text"], allow_empty=True)
    if r["error"] is not None:
        _text("error", r["error"])
    if _number("cost_units", r["cost_units"]) < 0:
        _fail("cost_units must not be negative")


def _check_candidate(r: Mapping[str, Any], ledger: Any, **_: Any) -> None:
    _text("problem_id", r["problem_id"])
    _text("body", r["body"], allow_empty=True)
    _text("proposer_id", r["proposer_id"])
    _int("round", r["round"])
    parents = _str_list("parent_ids", r["parent_ids"])
    if r["candidate_id"] != digest({"problem_id": r["problem_id"], "body": r["body"]}):
        _fail("candidate_id does not match the content")
    check_lineage(r["candidate_id"], r["problem_id"], parents, ledger)


def _check_evaluation_request(r: Mapping[str, Any], ledger: Any, **_: Any) -> None:
    _text("oracle_id", r["oracle_id"])
    found = _candidate_entries(ledger, r["candidate_id"])
    if not found:
        _fail("evaluation request names a candidate that is not in the ledger")
    if any(e["record"]["problem_id"] != r["problem_id"] for e in found):
        _fail("evaluation request problem does not match the candidate")


def _check_evaluation_result(r: Mapping[str, Any], ledger: Any, **_: Any) -> None:
    request = _by_id(ledger, r["request_id"], "evaluation_request")
    if request is None:
        _fail("evaluation result names a request that is not in the ledger")
    if request["record"]["candidate_id"] != r["candidate_id"]:
        _fail("evaluation result candidate does not match its request")
    if request["record"]["oracle_id"] != r["oracle_id"]:
        _fail("evaluation result oracle does not match its request")
    if r["outcome"] not in {o.value for o in Outcome}:
        _fail("unknown outcome")
    score = _number("score", r["score"])
    if not 0.0 <= score <= 1.0:
        _fail("score must be between 0 and 1")
    failures = _str_list("failures", r["failures"])
    if len(failures) > MAX_PUBLIC_FAILURES:
        _fail("too many public failures")
    if any(len(f) > MAX_PUBLIC_FAILURE_CHARS for f in failures):
        _fail("a public failure is longer than the bound")
    _digest_map("evidence", r["evidence"])
    if not isinstance(r["has_private"], bool):
        _fail("has_private must be true or false")


def _check_critic_report(r: Mapping[str, Any], ledger: Any, **_: Any) -> None:
    _text("critic_id", r["critic_id"])
    if not _candidate_entries(ledger, r["candidate_id"]):
        _fail("critic report names a candidate that is not in the ledger")
    if not isinstance(r["refuted"], bool):
        _fail("refuted must be true or false")
    objections = _str_list("objections", r["objections"])
    if r["refuted"] and not objections:
        _fail("a refutation must state at least one objection")
    _digest_map("evidence", r["evidence"])


def _check_decision(r: Mapping[str, Any], ledger: Any, *, allowed_authorities: Collection[str] | None = None,
                    **_: Any) -> None:
    cid = r["candidate_id"]
    candidates = _candidate_entries(ledger, cid)
    if not candidates:
        _fail("decision names a candidate that is not in the ledger")
    if r["decision_kind"] not in {k.value for k in DecisionKind}:
        _fail("unknown decision kind")
    authority = _text("authority", r["authority"])
    reason = _text("reason", r["reason"])
    if r["decision_kind"] != DecisionKind.ACCEPT.value:
        _no_result_words("reason", reason)
    if not allowed_authorities:
        _fail("no allowed authorities are configured for this run")
    if authority not in set(allowed_authorities):
        _fail("authority is not allowed for this run")
    involved = {e["record"]["proposer_id"] for e in candidates}
    for kind in ("evaluation_request", "evaluation_result"):
        involved |= {e["record"]["oracle_id"] for e in _entries(ledger, kind)
                     if e["record"]["candidate_id"] == cid}
    reports = [e["record"] for e in _entries(ledger, "critic_report") if e["record"]["candidate_id"] == cid]
    involved |= {rep["critic_id"] for rep in reports}
    if authority in involved:
        _fail("authority took part in producing or evaluating this candidate")
    eval_ids = _str_list("evaluation_ids", r["evaluation_ids"])
    cited = []
    for eid in eval_ids:
        entry = _by_id(ledger, eid, "evaluation_result")
        if entry is None or entry["record"]["candidate_id"] != cid:
            _fail("decision cites an evaluation that is not on file for this candidate")
        cited.append(entry["record"])
    if r["decision_kind"] == DecisionKind.ACCEPT.value:
        if not cited:
            _fail("an accept decision must cite the evaluation it relies on")
        if not any(c["outcome"] == Outcome.PASS_CANDIDATE.value for c in cited):
            _fail("an accept decision must cite a passing evaluation")
        if any(rep["refuted"] for rep in reports):
            _fail("a critic refuted this candidate; it cannot be accepted")


def _check_promotion(r: Mapping[str, Any], ledger: Any, *, allow_promotion: bool = False, **_: Any) -> None:
    if not allow_promotion:
        _fail("promotion is off; pass allow_promotion=True to enable it")
    _text("target", r["target"], allow_empty=True)
    latest = _latest_decision(ledger, r["candidate_id"])
    if latest is None or latest["record"]["decision_kind"] != DecisionKind.ACCEPT.value:
        _fail("promotion requires an accept decision on the same candidate")
    if r["decision_id"] != latest["id"]:
        _fail("promotion must name the latest decision on the candidate")


def _check_note(r: Mapping[str, Any], ledger: Any, **_: Any) -> None:
    _no_result_words("text", _text("text", r["text"]))
    _text("problem_id", r["problem_id"], allow_empty=True)


def _check_goal(r: Mapping[str, Any], ledger: Any, **_: Any) -> None:
    _text("problem_id", r["problem_id"])
    _no_result_words("statement", _text("statement", r["statement"]))


def _check_direction(r: Mapping[str, Any], ledger: Any, **_: Any) -> None:
    _text("problem_id", r["problem_id"])
    _no_result_words("text", _text("text", r["text"]))
    _int("round", r["round"])


def _check_claim(r: Mapping[str, Any], ledger: Any, **_: Any) -> None:
    _text("problem_id", r["problem_id"])
    statement = _text("statement", r["statement"])
    if r["status"] not in {s.value for s in Status}:
        _fail("unknown status")
    for cid in _str_list("candidate_ids", r["candidate_ids"]):
        if not _candidate_entries(ledger, cid):
            _fail("claim names a candidate that is not in the ledger: " + cid)
    strong = r["status"] in (Status.PROVED.value, Status.RULED_OUT.value)
    evidence = _text("evidence_digest", r["evidence_digest"], allow_empty=True)
    decision_id = _text("decision_id", r["decision_id"], allow_empty=True)
    if not strong:
        _no_result_words("statement", statement)
        if evidence and not _HEX64.match(evidence):
            _fail("evidence_digest is not a SHA-256 hex digest")
        return
    if not _HEX64.match(evidence):
        _fail("a proved or ruled-out claim requires an evidence digest")
    entry = _by_id(ledger, decision_id, "decision") if decision_id else None
    if entry is None:
        _fail("a proved or ruled-out claim must name an accept decision on file")
    latest = _latest_decision(ledger, entry["record"]["candidate_id"])
    if (entry["record"]["decision_kind"] != DecisionKind.ACCEPT.value
            or latest is None or latest["id"] != entry["id"]):
        _fail("the named decision is not the latest accept decision on its candidate")


# ---------------------------------------------------------------- builders

def proposal_record(proposal: Proposal, ledger: Any) -> dict[str, Any]:
    rec = _base("proposal", {
        "proposer_id": proposal.proposer_id, "round": proposal.round,
        "temperature": proposal.temperature, "seed": proposal.seed,
        "text": proposal.text, "error": proposal.error, "cost_units": proposal.cost_units})
    check_record("proposal", rec, ledger)
    return rec


def candidate_record(candidate: Candidate, ledger: Any) -> dict[str, Any]:
    rec = _base("candidate", {
        "candidate_id": candidate.id, "problem_id": candidate.problem_id, "body": candidate.body,
        "proposer_id": candidate.proposer_id, "round": candidate.round,
        "parent_ids": list(candidate.parent_ids)})
    check_record("candidate", rec, ledger)
    return rec


def evaluation_request_record(candidate_id: str, oracle_id: str, ledger: Any) -> dict[str, Any]:
    found = _candidate_entries(ledger, candidate_id)
    if not found:
        _fail("evaluation request names a candidate that is not in the ledger")
    rec = _base("evaluation_request", {
        "candidate_id": candidate_id, "problem_id": found[0]["record"]["problem_id"],
        "oracle_id": oracle_id})
    check_record("evaluation_request", rec, ledger)
    return rec


TRUNCATION_MARKER = " [truncated]"


def bound_failures(failures: Sequence[str]) -> list[str]:
    """Fit failures to the contract bounds: long items cut with a visible marker,
    extra items dropped and replaced by one count line."""
    items = [f if len(f) <= MAX_PUBLIC_FAILURE_CHARS
             else f[: MAX_PUBLIC_FAILURE_CHARS - len(TRUNCATION_MARKER)] + TRUNCATION_MARKER
             for f in failures]
    if len(items) > MAX_PUBLIC_FAILURES:
        dropped = len(items) - (MAX_PUBLIC_FAILURES - 1)
        items = items[: MAX_PUBLIC_FAILURES - 1] + [f"[{dropped} more failures omitted]"]
    return items


def evaluation_result_record(request_id: str, verdict: Verdict, ledger: Any) -> dict[str, Any]:
    request = _by_id(ledger, request_id, "evaluation_request")
    if request is None:
        _fail("evaluation result names a request that is not in the ledger")
    # The private text never enters a record; only the fact that it exists.
    rec = _base("evaluation_result", {
        "request_id": request_id, "candidate_id": request["record"]["candidate_id"],
        "oracle_id": verdict.oracle_id, "outcome": Outcome(verdict.outcome).value,
        "score": verdict.score, "failures": bound_failures(verdict.failures),
        "evidence": dict(verdict.evidence), "has_private": bool(verdict.private)})
    check_record("evaluation_result", rec, ledger)
    return rec


def critic_report_record(report: CriticReport, ledger: Any) -> dict[str, Any]:
    rec = _base("critic_report", {
        "critic_id": report.critic_id, "candidate_id": report.candidate_id,
        "refuted": report.refuted, "objections": list(report.objections),
        "evidence": dict(report.evidence)})
    check_record("critic_report", rec, ledger)
    return rec


def decision_record(decision: Decision, ledger: Any, allowed_authorities: Collection[str]) -> dict[str, Any]:
    rec = _base("decision", {
        "candidate_id": decision.candidate_id, "decision_kind": DecisionKind(decision.kind).value,
        "authority": decision.authority, "reason": decision.reason,
        "evaluation_ids": list(decision.evaluation_ids)})
    check_record("decision", rec, ledger, allowed_authorities=allowed_authorities)
    return rec


def promotion_record(candidate_id: str, ledger: Any, allow_promotion: bool = False,
                     target: str = "") -> dict[str, Any]:
    if not allow_promotion:
        _fail("promotion is off; pass allow_promotion=True to enable it")
    latest = _latest_decision(ledger, candidate_id)
    if latest is None:
        _fail("promotion requires an accept decision on the same candidate")
    rec = _base("promotion", {"candidate_id": candidate_id, "decision_id": latest["id"], "target": target})
    check_record("promotion", rec, ledger, allow_promotion=True)
    return rec


def note_record(text: str, problem_id: str = "") -> dict[str, Any]:
    rec = _base("note", {"text": text, "problem_id": problem_id})
    check_record("note", rec, None)
    return rec


def goal_record(problem_id: str, statement: str) -> dict[str, Any]:
    rec = _base("goal", {"problem_id": problem_id, "statement": statement})
    check_record("goal", rec, None)
    return rec


def direction_record(problem_id: str, text: str, round: int = 0) -> dict[str, Any]:
    rec = _base("direction", {"problem_id": problem_id, "text": text, "round": round})
    check_record("direction", rec, None)
    return rec


def claim_record(problem_id: str, statement: str, status: Status, ledger: Any, *,
                 evidence_digest: str = "", decision_id: str = "",
                 candidate_ids: Sequence[str] = ()) -> dict[str, Any]:
    rec = _base("claim", {
        "problem_id": problem_id, "statement": statement, "status": Status(status).value,
        "evidence_digest": evidence_digest, "decision_id": decision_id,
        "candidate_ids": list(candidate_ids)})
    check_record("claim", rec, ledger)
    return rec

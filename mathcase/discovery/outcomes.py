"""Classify one proposal into an Outcome, and tally outcomes.

Rule: an infrastructure outcome (NOT_ATTEMPTED, BLOCKED_ENVIRONMENT) is never
rewritten into FAIL and never counts against a proposer.
"""
from __future__ import annotations

import math
from typing import Any, Iterable

from .contract import INFRASTRUCTURE, Candidate, Oracle, Outcome, Proposal, Verdict

# Last known health of each oracle, by oracle id. True healthy, False not.
_HEALTH: dict[str, bool] = {}

_AGAINST_PROPOSER = frozenset({Outcome.FAIL, Outcome.INVALID})


def note_health(oracle_id: str, report: Any) -> None:
    """Record the last health check of an oracle (a bool or a HealthReport)."""
    if isinstance(report, bool):
        ok = report
    else:
        ok = bool(getattr(report, "healthy", False)) and not bool(
            getattr(report, "vacuous", True))
    _HEALTH[str(oracle_id)] = ok


def last_health(oracle_id: str) -> bool | None:
    """True, False, or None when no check was recorded."""
    return _HEALTH.get(str(oracle_id))


def reset_health() -> None:
    _HEALTH.clear()


def valid_score(score: Any) -> bool:
    """A score is a real number in [0, 1]; NaN, infinity and bool are refused."""
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return False
    return math.isfinite(score) and 0.0 <= score <= 1.0


def evaluate_safely(oracle: Oracle, candidate: Candidate) -> Verdict:
    """Run oracle.evaluate; an exception is an environment fault, never FAIL."""
    try:
        verdict = oracle.evaluate(candidate)
    except Exception as exc:  # noqa: BLE001 - any oracle fault is infrastructure
        return Verdict(Outcome.BLOCKED_ENVIRONMENT,
                       str(getattr(oracle, "oracle_id", "")),
                       private=type(exc).__name__)
    return verdict


def classify(proposal: Proposal, candidate: Candidate | None,
             verdict: Verdict | None, healthy: bool | None = None) -> Outcome:
    """Decide the outcome of one proposal.

    `healthy` may carry the caller's latest health result; it is combined with
    the module record, and either one saying "not healthy" blocks.
    """
    if proposal.error is not None or not (proposal.text or "").strip():
        return Outcome.NOT_ATTEMPTED
    if candidate is None:
        return Outcome.INVALID
    if (not isinstance(verdict, Verdict)
            or not isinstance(verdict.outcome, Outcome)
            or not valid_score(verdict.score)):
        return Outcome.BLOCKED_ENVIRONMENT
    outcome = verdict.outcome
    unhealthy = healthy is False or _HEALTH.get(verdict.oracle_id) is False
    if unhealthy and outcome in (Outcome.FAIL, Outcome.PASS_CANDIDATE,
                                       Outcome.NEGATIVE_CANDIDATE):
        return Outcome.BLOCKED_ENVIRONMENT
    return outcome


def counts_against_proposer(outcome: Outcome) -> bool:
    return Outcome(outcome) in _AGAINST_PROPOSER


def tally(outcomes: Iterable[Outcome | str]) -> dict[str, Any]:
    """Count outcomes. Infrastructure is reported apart and never charged."""
    counts = {o.value: 0 for o in Outcome}
    total = 0
    for item in outcomes:
        counts[Outcome(item).value] += 1
        total += 1
    infra = sum(counts[o.value] for o in INFRASTRUCTURE)
    against = sum(counts[o.value] for o in _AGAINST_PROPOSER)
    return {
        "counts": counts,
        "total": total,
        "infrastructure": infra,
        "attributable": total - infra,
        "against_proposer": against,
    }

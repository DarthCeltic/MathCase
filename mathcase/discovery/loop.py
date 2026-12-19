"""Run a bounded discovery round. Decisions are supplied outside this loop."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, replace
import math
from typing import Any, Callable, Collection, Protocol, Sequence

from .contract import (
    BriefBuilder, Candidate, Critic, INFRASTRUCTURE, Ledger, MAX_ROUNDS,
    MAX_SAMPLES_PER_ROUND, Oracle, Outcome, Proposal, Proposer, RoundSummary,
    SCHEMA, Status, StopRule, Verdict, digest,
)


class HeadLedger(Ledger, Protocol):
    def head(self) -> str: ...


class Health(Protocol):
    healthy: bool
    vacuous: bool


class StallRule(Protocol):
    def seen(self, artifact_digest: str) -> bool: ...


@dataclass(frozen=True)
class Config:
    k: int = 1
    rounds: int = MAX_ROUNDS
    forbidden: tuple[str, ...] = ()


@dataclass(frozen=True)
class RunReport:
    rounds: tuple[RoundSummary, ...]
    reason: str
    candidate_ids: tuple[str, ...]
    tallies: dict[str, int]
    infrastructure: int
    ledger_head: str
    cost: float
    untried: tuple[str, ...]
    note: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def run(problem: str, proposers: Sequence[Proposer], oracle: Oracle,
        critics: Sequence[Critic], ledger: HeadLedger, brief_builder: BriefBuilder,
        stop_rule: StopRule, config: Config, *,
        check_health: Callable[[Oracle], Health],
        lint_oracle: Callable[[Oracle], Sequence[str]],
        lint_brief: Callable[[str, Collection[str]], Sequence[str]],
        stall_detector: StallRule | None = None) -> RunReport:
    """Run with supplied collaborators. Append records and return undecided IDs."""
    if not isinstance(problem, str) or not problem or oracle.problem_id != problem:
        raise ValueError("problem and oracle must have the same nonempty id")
    if type(config.k) is not int or not 1 <= config.k <= MAX_SAMPLES_PER_ROUND:
        raise ValueError("sample count outside the contract limit")
    if type(config.rounds) is not int or not 1 <= config.rounds <= MAX_ROUNDS:
        raise ValueError("round count outside the contract limit")
    proposers, critics = tuple(proposers), tuple(critics)
    if len({p.proposer_id for p in proposers}) != len(proposers):
        raise ValueError("proposer ids must be distinct")
    if len({c.critic_id for c in critics}) != len(critics):
        raise ValueError("critic ids must be distinct")

    def put(kind: str, **fields: Any) -> str:
        return ledger.append(kind, {"schema": SCHEMA, "kind": kind, **fields})

    summaries: list[RoundSummary] = []
    counts: Counter[str] = Counter()
    pending: list[str] = []
    cost = 0.0

    def finish(reason: str, note: str = "") -> RunReport:
        untried = ()
        if reason in ("plateau", "projection"):
            tiers = {p.cost_tier for p in proposers}
            sampled_tiers = {p.cost_tier for p in proposers[:config.k]}
            untried = tuple(f"proposer tier {t}" for t in sorted(tiers - sampled_tiers))
            if config.k < MAX_SAMPLES_PER_ROUND:
                untried += (f"sample counts {config.k + 1}..{MAX_SAMPLES_PER_ROUND}",)
        infra = sum(counts[o.value] for o in INFRASTRUCTURE)
        return RunReport(tuple(summaries), reason, tuple(pending), dict(sorted(counts.items())),
                         infra, ledger.head(), cost, untried, note)

    try:
        issues = list(lint_oracle(oracle))
        health = check_health(oracle)
        healthy = health.healthy and not health.vacuous
    except Exception as exc:
        issues, healthy = [f"oracle health check raised {type(exc).__name__}"], False
    if issues or not healthy:
        detail = "; ".join(issues or list(getattr(health, "problems", ())) or
                           ["oracle health check did not pass"])
        counts[Outcome.BLOCKED_ENVIRONMENT.value] += 1
        put("note", problem_id=problem, text=Outcome.BLOCKED_ENVIRONMENT.value + ": Oracle unavailable: " + detail)
        return finish("infrastructure", detail)

    seen: set[str] = set()
    hot = False
    for number in range(1, config.rounds + 1):
        try:
            brief = brief_builder.build(problem, number)
            problems = list(lint_brief(brief, config.forbidden))
        except Exception as exc:
            problems = [f"brief construction raised {type(exc).__name__}"]
        if problems:
            counts[Outcome.BLOCKED_ENVIRONMENT.value] += 1
            put("note", problem_id=problem, text=Outcome.BLOCKED_ENVIRONMENT.value + ": Brief withheld: " + "; ".join(problems))
            return finish("infrastructure", "brief failed its checks")
        best = 0.0
        new_count = 0
        infra = 0
        passes = 0
        round_cost = 0.0
        round_ids: list[str] = []
        for i in range(config.k if proposers else 0):
            proposer = proposers[i % len(proposers)]
            temperature = (0.5 if hot else 0.0) if config.k == 1 else (
                (0.5 + 0.5 * i / (config.k - 1)) if hot else i / (config.k - 1))
            seed = number * MAX_SAMPLES_PER_ROUND + i
            try:
                p = proposer.propose(brief, temperature, seed, number)
                if not isinstance(p, Proposal):
                    raise TypeError()
                if (p.proposer_id != proposer.proposer_id or p.round != number
                        or p.seed != seed or not math.isfinite(p.cost_units)
                        or p.cost_units < 0 or not math.isfinite(p.temperature)
                        or not isinstance(p.text, str)
                        or (p.error is not None and not isinstance(p.error, str))):
                    raise ValueError()
                if p.error is not None and not p.error.strip():
                    p = replace(p, error="proposer error")
            except Exception as exc:
                p = Proposal(proposer.proposer_id, number, temperature, seed,
                             error=type(exc).__name__)
            put("proposal", **asdict(p))
            round_cost += p.cost_units
            outcome = Outcome.NOT_ATTEMPTED
            candidate = None
            verdict = None
            if p.error is None and p.text.strip():
                try:
                    candidate = oracle.parse(p)
                except Exception:
                    outcome = Outcome.BLOCKED_ENVIRONMENT
                else:
                    outcome = Outcome.INVALID if candidate is None else Outcome.PASS_CANDIDATE
                if candidate is not None:
                    if candidate.problem_id != problem or candidate.proposer_id != p.proposer_id:
                        raise ValueError("oracle returned a candidate with incorrect lineage")
                    round_ids.append(candidate.id)
                    if candidate.id in seen:
                        continue
                    seen.add(candidate.id)
                    new_count += 1
                    put("candidate", candidate_id=candidate.id, problem_id=problem,
                        body=candidate.body, proposer_id=candidate.proposer_id,
                        round=candidate.round, parent_ids=list(candidate.parent_ids))
                    request = put("evaluation_request", candidate_id=candidate.id,
                                  problem_id=problem, oracle_id=oracle.oracle_id)
                    try:
                        verdict = oracle.evaluate(candidate)
                        if (not isinstance(verdict, Verdict)
                                or verdict.oracle_id != oracle.oracle_id
                                or not isinstance(verdict.outcome, Outcome)
                                or not math.isfinite(verdict.score) or not 0 <= verdict.score <= 1):
                            raise ValueError()
                    except Exception as exc:
                        verdict = Verdict(Outcome.BLOCKED_ENVIRONMENT, oracle.oracle_id,
                                          private=type(exc).__name__)
                    outcome = verdict.outcome
                    limit = 1100
                    failures = [f[:limit] for f in verdict.failures[:10]]
                    put("evaluation_result", request_id=request, candidate_id=candidate.id,
                        oracle_id=oracle.oracle_id, outcome=outcome.value, score=verdict.score,
                        failures=failures, evidence=dict(verdict.evidence),
                        has_private=bool(verdict.private))
                    best = max(best, verdict.score)
                    if outcome == Outcome.PASS_CANDIDATE:
                        refuted = False
                        for critic in critics:
                            try:
                                report = critic.attack(candidate, verdict)
                                if report.critic_id != critic.critic_id or report.candidate_id != candidate.id:
                                    raise ValueError()
                                put("critic_report", critic_id=report.critic_id,
                                    candidate_id=report.candidate_id, refuted=report.refuted,
                                    objections=list(report.objections), evidence=dict(report.evidence))
                                refuted |= report.refuted
                            except Exception as exc:
                                refuted = True
                                put("note", problem_id=problem,
                                    text="Critic unavailable: " + type(exc).__name__)
                        if not refuted:
                            pending.append(candidate.id)
                            passes += 1
                            put("claim", problem_id=problem, statement="Candidate awaiting decision",
                                status=Status.CANDIDATE.value, evidence_digest="", decision_id="",
                                candidate_ids=[candidate.id])
            counts[outcome.value] += 1
            infra += outcome in INFRASTRUCTURE
        cost += round_cost
        summary = RoundSummary(number, config.k if proposers else 0, new_count,
                               best, passes, infra, round_cost)
        summaries.append(summary)
        decision = stop_rule.observe(summary)
        stalled = bool(stall_detector and round_ids and
                       stall_detector.seen(digest(sorted(round_ids))))
        if passes:
            return finish("pass", "Candidates await a separate decision.")
        if decision.stop:
            return finish(decision.reason, decision.note)
        if stalled:
            return finish("stall", "The same set of candidate bodies recurred.")
        hot = best == 0
    return finish("cap", "Configured round limit reached.")

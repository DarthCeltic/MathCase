"""Shared contract for the discovery loop.

Every module in this package imports its shared types from here.

The loop, in one line:
    loop driver -> population of proposers -> exact oracle -> critics
    -> append-only ledger -> decision by a separate authority -> (certificate)

Three authorities that never merge: the proposer writes candidates, the oracle
returns a verdict with no say on acceptance, and a decision is supplied by
something that is neither. Promotion is a further step and is off by default.

Standard library only. Python 3.12.
"""
from __future__ import annotations

import enum
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, Sequence, runtime_checkable

SCHEMA = "discovery/1"

# Hard caps. A run may lower them, never raise them.
MAX_SAMPLES_PER_ROUND = 16
MAX_ROUNDS = 40
MAX_PUBLIC_FAILURES = 10
MAX_PUBLIC_FAILURE_CHARS = 1100
MAX_BRIEF_CHARS = 24000


class Outcome(str, enum.Enum):
    """What happened to one proposal. An infrastructure fault is never FAIL."""

    PASS_CANDIDATE = "pass_candidate"            # oracle accepted; still only a candidate
    FAIL = "fail"                                # oracle ran correctly and rejected it
    INVALID = "invalid"                          # text could not be made into a candidate
    NOT_ATTEMPTED = "not_attempted"              # proposer returned nothing (error, empty, timeout)
    BLOCKED_ENVIRONMENT = "blocked_environment"  # oracle, toolchain, sandbox or lease fault
    UNPROVED_NEGATIVE = "unproved_negative"      # "no solution" reported without a checked proof
    NEGATIVE_CANDIDATE = "negative_candidate"    # "no solution" with a proof an independent checker
    #                                              accepted; still only a candidate awaiting a decision


INFRASTRUCTURE = frozenset({Outcome.NOT_ATTEMPTED, Outcome.BLOCKED_ENVIRONMENT})


class DecisionKind(str, enum.Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    INCONCLUSIVE = "inconclusive"
    DEFER = "defer"


class Status(str, enum.Enum):
    """Vocabulary for the gap report and the ledger's claims."""

    PROVED = "proved"              # checked certificate on file
    RULED_OUT = "ruled_out"        # checked refutation or checked proof of impossibility
    CANDIDATE = "candidate"        # passed an oracle, not yet decided
    OPEN = "open"
    BLOCKED = "blocked"            # cannot be evaluated here; reason recorded
    UNCHECKED = "unchecked"        # claimed by someone, not verified by us


def canonical(obj: Any) -> bytes:
    """Deterministic JSON bytes: sorted keys, no spaces, UTF-8, enums by value."""

    def default(o: Any) -> Any:
        if isinstance(o, enum.Enum):
            return o.value
        if isinstance(o, (set, frozenset)):
            return sorted(o)
        if isinstance(o, tuple):
            return list(o)
        raise TypeError(f"not serialisable: {type(o).__name__}")

    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=default).encode("utf-8")


def digest(obj: Any) -> str:
    """SHA-256 hex of canonical(obj); of the bytes themselves if given bytes."""
    data = obj if isinstance(obj, (bytes, bytearray)) else canonical(obj)
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Proposal:
    """Raw output of one proposer call. `error` set means nothing usable came back."""

    proposer_id: str
    round: int
    temperature: float
    seed: int
    text: str = ""
    error: str | None = None
    cost_units: float = 0.0


@dataclass(frozen=True)
class Candidate:
    """A proposal accepted as well-formed for a problem. Identity is content."""

    problem_id: str
    body: str
    proposer_id: str
    round: int
    parent_ids: tuple[str, ...] = ()

    @property
    def id(self) -> str:
        return digest({"problem_id": self.problem_id, "body": self.body})


@dataclass(frozen=True)
class Verdict:
    """An oracle's result. It carries no decision.

    `failures` is the only part a proposer may ever see, already bounded.
    `private` is evaluator-internal and never reaches a brief.
    `evidence` maps artifact names to SHA-256 digests.
    """

    outcome: Outcome
    oracle_id: str
    score: float = 0.0                      # closeness in [0, 1]; higher is closer
    failures: tuple[str, ...] = ()
    evidence: Mapping[str, str] = field(default_factory=dict)
    private: str = ""


@dataclass(frozen=True)
class CriticReport:
    critic_id: str
    candidate_id: str
    refuted: bool
    objections: tuple[str, ...] = ()
    evidence: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Decision:
    """Supplied from outside the proposer and the oracle."""

    candidate_id: str
    kind: DecisionKind
    authority: str
    reason: str
    evaluation_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class RoundSummary:
    round: int
    proposals: int
    new_candidates: int          # after de-duplication against the whole run
    best_score: float            # best closeness seen in this round, 0.0 if none
    passes: int
    infrastructure: int          # NOT_ATTEMPTED + BLOCKED_ENVIRONMENT
    cost_units: float = 0.0


@dataclass(frozen=True)
class StopDecision:
    stop: bool
    reason: str                  # short code: "pass", "plateau", "no_new", "projection", "cap",
    #                              "stall", "infrastructure", "budget", "continue"
    note: str = ""


@runtime_checkable
class Proposer(Protocol):
    proposer_id: str
    cost_tier: int               # 0 is cheapest

    def propose(self, brief: str, temperature: float, seed: int, round: int) -> Proposal: ...


@runtime_checkable
class Oracle(Protocol):
    oracle_id: str
    problem_id: str

    def parse(self, proposal: Proposal) -> Candidate | None:
        """Return a candidate, or None when the text is not a well-formed candidate."""

    def evaluate(self, candidate: Candidate) -> Verdict: ...

    def known_good(self) -> Sequence[str]:
        """Candidate bodies that must be accepted. Empty means health cannot be shown."""

    def known_bad(self) -> Sequence[str]:
        """Candidate bodies that must be rejected with FAIL."""


@runtime_checkable
class Critic(Protocol):
    critic_id: str

    def attack(self, candidate: Candidate, verdict: Verdict) -> CriticReport: ...


@runtime_checkable
class StopRule(Protocol):
    def observe(self, summary: RoundSummary) -> StopDecision: ...


@runtime_checkable
class Ledger(Protocol):
    def append(self, kind: str, record: Mapping[str, Any]) -> str:
        """Append one record; return its id (the digest of the stored entry)."""

    def records(self, kind: str | None = None) -> Sequence[Mapping[str, Any]]: ...

    def verify(self) -> bool:
        """True when the hash chain is intact from the first entry to the head."""


@runtime_checkable
class BriefBuilder(Protocol):
    def build(self, problem_id: str, round: int) -> str:
        """Text for the proposers: public facts only, at most MAX_BRIEF_CHARS."""

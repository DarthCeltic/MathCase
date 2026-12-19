"""Gate for negative claims ("no solution exists")."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .contract import Outcome, Status

# Kinds that are not proofs: a search, a timeout or a bare solver line.
NON_PROOF_KINDS = frozenset({
    "", "none", "unknown", "search", "search_exhausted", "exhaustive_search",
    "timeout", "unsat", "unsat_line", "bare_unsat", "heuristic", "log",
})
_DIGEST = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class NegativeClaim:
    problem_id: str
    statement: str
    proof_kind: str
    proof_digest: str
    checker_id: str
    checker_passed: bool
    solver_id: str = ""      # optional; the checker must differ from it


def _text(v: object) -> bool:
    return isinstance(v, str) and bool(v.strip())


def gate_negative(claim: NegativeClaim) -> Outcome:
    """UNPROVED_NEGATIVE unless a proof digest, an independent named checker and
    a pass are all present. A claim that clears the gate is only a candidate
    (NEGATIVE_CANDIDATE): ruling out still needs a decision from an authority."""
    ok = (
        _text(claim.problem_id)
        and _text(claim.statement)
        and isinstance(claim.proof_kind, str)
        and claim.proof_kind.strip().lower() not in NON_PROOF_KINDS
        and isinstance(claim.proof_digest, str)
        and _DIGEST.fullmatch(claim.proof_digest) is not None
        and _text(claim.checker_id)
        and claim.checker_passed is True
        and not (_text(claim.solver_id) and claim.solver_id == claim.checker_id)
    )
    return Outcome.NEGATIVE_CANDIDATE if ok else Outcome.UNPROVED_NEGATIVE


def negative_status(claim: NegativeClaim) -> Status:
    """CANDIDATE when the gate is cleared, else UNCHECKED. Never RULED_OUT."""
    return Status.CANDIDATE if gate_negative(claim) == Outcome.NEGATIVE_CANDIDATE else Status.UNCHECKED

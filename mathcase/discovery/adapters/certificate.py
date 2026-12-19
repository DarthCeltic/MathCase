"""The Lean path as the certificate stage.

An ACCEPT decision on a formal claim needs a Lean verification receipt that the
standing axiom policy allows. The receipt is the Go verifier's output; this module only
reads it and refuses what does not satisfy the policy. It does not run Lean.
"""
from __future__ import annotations

import re
from typing import Any, Collection, Mapping

from ..closure import NegativeClaim, gate_negative
from ..contract import Decision, DecisionKind, Outcome, digest
from .. import records as R

# The standing policy of the Lean verifier: these axioms only, and never sorryAx.
STANDING_AXIOMS = frozenset({"Classical.choice", "Quot.sound", "propext"})
V3 = "mathcase-lean-verification-v3"
V4 = "mathcase-lean-verification-v4"


class CertificateRefused(ValueError):
    """An ACCEPT on a formal claim was refused; the message says why."""


def receipt_problems(receipt: Any, policy: Collection[str] = STANDING_AXIOMS) -> list[str]:
    """Plain sentences describing why `receipt` cannot back an ACCEPT; empty when it can."""
    problems: list[str] = []
    if not isinstance(receipt, Mapping):
        return ["no Lean verification receipt was given"]
    schema = receipt.get("schema_version")
    if schema == V4:
        audit = receipt.get("bound_audit")
        if not (isinstance(audit, Mapping)
                and all(isinstance(audit.get(k), (dict, str)) and audit.get(k)
                        for k in ("audit_execution", "candidate_sha256"))):
            problems.append("a version-4 receipt counts only with its isolated audit block")
    elif schema != V3:
        problems.append("the receipt is not a Lean verification receipt of a supported version")
    if receipt.get("status") != "PASSED":
        problems.append("the verification did not pass")
    if receipt.get("kernel_passed") is not True:
        problems.append("the kernel check did not pass")
    if receipt.get("axioms_passed") is not True:
        problems.append("the axiom audit did not pass")
    if receipt.get("output_truncated") is True:
        problems.append("the verifier output was truncated")
    policy = frozenset(policy)
    if "sorryAx" in policy:
        raise ValueError("sorryAx can never be part of the policy")
    for key in ("observed_axioms", "allowed_axioms"):
        axioms = receipt.get(key)
        if not isinstance(axioms, list) or not all(isinstance(a, str) for a in axioms):
            problems.append(f"the receipt has no readable {key.replace('_', ' ')} list")
            continue
        if "sorryAx" in axioms:
            problems.append("the proof uses sorryAx")
        extra = sorted(set(axioms) - policy)
        if extra:
            problems.append(f"the receipt's {key.replace('_', ' ')} include {', '.join(extra)}, "
                            "which the standing policy does not allow")
    return problems


def require_certificate(decision: Decision, receipt: Any,
                        policy: Collection[str] = STANDING_AXIOMS) -> Decision:
    """Return `decision` unchanged, or refuse an ACCEPT whose receipt fails the policy."""
    if decision.kind is DecisionKind.ACCEPT:
        problems = receipt_problems(receipt, policy)
        if problems:
            raise CertificateRefused("; ".join(problems))
    return decision


def formal_decision_record(decision: Decision, receipt: Any, ledger: Any,
                           allowed_authorities: Collection[str],
                           policy: Collection[str] = STANDING_AXIOMS) -> dict[str, Any]:
    """Build the decision record for a formal claim; an ACCEPT needs a passing receipt first."""
    require_certificate(decision, receipt, policy)
    return R.decision_record(decision, ledger, allowed_authorities)


def negative_claim(problem_id: str, statement: str, receipt: Any, solver_id: str = "",
                   policy: Collection[str] = STANDING_AXIOMS) -> NegativeClaim:
    """A negative claim ("no solution exists") backed by a Lean receipt.

    The claim carries a proof only when `receipt` passes the standing policy; otherwise it
    carries none, and the closure gate returns UNPROVED_NEGATIVE. The kernel is the
    independent checker; it is never the solver that proposed the claim."""
    ok = not receipt_problems(receipt, policy)
    sha = receipt.get("receipt_sha256") if isinstance(receipt, Mapping) else None
    if not (isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha)):
        sha = digest(receipt) if ok else ""
    return NegativeClaim(problem_id, statement, "lean_kernel_proof" if ok else "none",
                         sha if ok else "", "lean-kernel", ok, solver_id)


def gate(problem_id: str, statement: str, receipt: Any, solver_id: str = "") -> Outcome:
    """NEGATIVE_CANDIDATE only with a checked proof artifact; otherwise UNPROVED_NEGATIVE."""
    return gate_negative(negative_claim(problem_id, statement, receipt, solver_id))

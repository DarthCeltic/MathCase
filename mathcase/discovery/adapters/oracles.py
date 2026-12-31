"""Exact checker families from the case catalog, used as oracles.

An oracle built here accepts a candidate only when the catalog's exact checker accepts
it and the receipt it returns replays. Every oracle carries a known-good body and a
known-bad body taken from the family's own saved controls, so the loop can show the
oracle is not vacuous before it trusts a pass.
"""
from __future__ import annotations

import json
from typing import Callable, Mapping, Sequence

from mathcase.connect import catalog
from mathcase.connect.projection import ConnectRefusal

from ..contract import Candidate, Outcome, Proposal, Verdict, digest


class CatalogOracle:
    """The loop's Oracle protocol over `catalog.check_case`."""

    def __init__(self, *, problem_id: str, oracle_id: str, case_id: str,
                 make_input: Callable[[str], Mapping[str, object]],
                 accept: Sequence[str], reject: Sequence[str],
                 good: Sequence[str], bad: Sequence[str]) -> None:
        self.problem_id = problem_id
        self.oracle_id = oracle_id
        self.case_id = case_id
        self._make_input = make_input
        self._accept = frozenset(accept)
        self._reject = frozenset(reject)
        self._good = tuple(good)
        self._bad = tuple(bad)

    def parse(self, proposal: Proposal) -> Candidate | None:
        body = proposal.text.strip()
        if not body:
            return None
        try:
            self._make_input(body)
        except (ValueError, TypeError):
            return None
        return Candidate(self.problem_id, body, proposal.proposer_id, proposal.round)

    def evaluate(self, candidate: Candidate) -> Verdict:
        try:
            inputs = dict(self._make_input(candidate.body))
        except (ValueError, TypeError):
            return Verdict(Outcome.INVALID, self.oracle_id, 0.0, ("The candidate could not be read.",))
        try:
            data = catalog.check_case(self.case_id, inputs)["data"]
        except ConnectRefusal as refusal:
            return Verdict(Outcome.INVALID, self.oracle_id, 0.0,
                           (f"The checker did not accept the input ({refusal.code}).",))
        except Exception:
            return Verdict(Outcome.BLOCKED_ENVIRONMENT, self.oracle_id, 0.0,
                           ("The checker could not run.",))
        verdict = data.get("verdict", data.get("status"))
        receipt = data.get("receipt")
        try:
            replayed = isinstance(receipt, dict) and \
                catalog.replay(receipt)["data"]["verdict"] == "RECEIPT_VERIFIED"
        except Exception:
            replayed = False
        if not replayed:
            return Verdict(Outcome.BLOCKED_ENVIRONMENT, self.oracle_id, 0.0,
                           ("The checker's receipt did not replay.",))
        evidence = {"receipt": digest(receipt)}
        if verdict in self._accept:
            return Verdict(Outcome.PASS_CANDIDATE, self.oracle_id, 1.0, (), evidence)
        if verdict in self._reject:
            return Verdict(Outcome.FAIL, self.oracle_id, 0.0,
                           (f"The checker's verdict was {verdict}.",), evidence)
        return Verdict(Outcome.BLOCKED_ENVIRONMENT, self.oracle_id, 0.0,
                       ("The checker returned a verdict this oracle does not know.",))

    def known_good(self) -> Sequence[str]:
        return self._good

    def known_bad(self) -> Sequence[str]:
        return self._bad


def _denominators(body: str) -> list[str]:
    try:
        values = json.loads(body)
    except ValueError as exc:
        raise ValueError("body must be a JSON list of three decimal strings") from exc
    if not isinstance(values, list) or len(values) != 3 or not all(isinstance(v, str) for v in values):
        raise ValueError("body must be a JSON list of three decimal strings")
    return values


def egyptian_fractions_oracle(n: str = "157") -> CatalogOracle:
    """Find three denominators with 4/n = 1/x + 1/y + 1/z. The saved example is the known-good
    body; the same body with its last denominator changed is the known-bad control."""
    good = json.dumps(["40", "2094", "6575160"])
    bad = json.dumps(["40", "2094", "6575161"])
    return CatalogOracle(
        problem_id=f"egyptian-fractions-4-over-{n}", oracle_id="catalog-egyptian-fractions",
        case_id="egyptian-fractions",
        make_input=lambda body: {"n": n, "denominators": _denominators(body)},
        accept=("IDENTITY_VERIFIED",), reject=("IDENTITY_FALSE",), good=(good,), bad=(bad,))


def odd_sum_parity_oracle() -> CatalogOracle:
    """Name the parity of the sum of two odd integers. The family's saved false control is
    the claim that the sum is odd."""
    def make(body: str) -> dict[str, str]:
        if body not in ("odd", "even"):
            raise ValueError("body must be odd or even")
        return {"left_parity": "odd", "right_parity": "odd", "conclusion_parity": body}
    return CatalogOracle(
        problem_id="sum-of-two-odd-integers-parity", oracle_id="catalog-odd-sum-parity",
        case_id="odd-sum-parity", make_input=make,
        accept=("PARITY_VERIFIED",), reject=("PARITY_CLAIM_FALSE",), good=("even",), bad=("odd",))


def finite_witness_oracle(*, problem_id: str, spec, good: tuple[str, ...], bad: tuple[str, ...]):
    """Build a local discovery consumer for a typed finite witness claim."""
    from .finite import FiniteWitnessOracle
    return FiniteWitnessOracle(problem_id=problem_id, spec=spec, good=good, bad=bad)

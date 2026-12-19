"""A bounded, resumable comparison of proposers on a frozen corpus."""
from __future__ import annotations

import copy
import dataclasses
import json
import math
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from decimal import Decimal

from .contract import (INFRASTRUCTURE, MAX_ROUNDS, MAX_SAMPLES_PER_ROUND,
                       Ledger, Oracle, Outcome, Proposer, SCHEMA, canonical, digest)
from .proposers import _samples


def _data(problem):
    if dataclasses.is_dataclass(problem) and not isinstance(problem, type):
        return dataclasses.asdict(problem)
    if isinstance(problem, (str, int, float, bool, list, tuple, dict)):
        return problem
    if hasattr(problem, "__dict__"):
        return vars(problem)
    raise TypeError("problem must have a serialisable description")


def _id(problem):
    if isinstance(problem, str):
        return problem
    if isinstance(problem, Mapping):
        value = problem.get("problem_id", problem.get("id"))
    else:
        value = getattr(problem, "problem_id", getattr(problem, "id", None))
    if not isinstance(value, str) or not value:
        raise ValueError("problem needs a nonempty id")
    return value


def _brief(problem):
    if isinstance(problem, str):
        return problem
    if isinstance(problem, Mapping):
        text = problem.get("statement", problem.get("brief"))
    else:
        text = getattr(problem, "statement", getattr(problem, "brief", None))
    return text if isinstance(text, str) else canonical(_data(problem)).decode("utf-8")


class FrozenCorpus:
    """Snapshot the input; callers receive copies so the digest stays bound."""

    __slots__ = ("_problems", "_digest")

    def __init__(self, problems):
        if isinstance(problems, Mapping):
            if "problem_id" in problems or "id" in problems:
                problems = [problems]
            else:
                problems = [
                    dict(value, problem_id=key) if isinstance(value, Mapping)
                    else {"problem_id": key, "statement": value}
                    for key, value in sorted(problems.items())
                ]
        self._problems = tuple(copy.deepcopy(p) for p in problems)
        ids = [_id(p) for p in self._problems]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate problem id")
        self._digest = digest([_data(p) for p in self._problems])

    @property
    def digest(self):
        return self._digest

    @property
    def problems(self):
        return copy.deepcopy(self._problems)


def _number(value):
    try:
        result = Decimal(str(value))
    except Exception as exc:
        raise ValueError("invalid cost") from exc
    if not result.is_finite() or result < 0:
        raise ValueError("cost must be finite and nonnegative")
    return result


_NOTE_PREFIX = "matrix/1 "


def _append_note(ledger, problem_id, payload):
    text = _NOTE_PREFIX + canonical(payload).decode("utf-8")
    ledger.append("note", {"schema": SCHEMA, "kind": "note",
                           "problem_id": problem_id, "text": text})


def _entries(ledger):
    for entry in ledger.records():
        if not isinstance(entry, Mapping):
            continue
        body = entry.get("record", entry)
        if isinstance(body, Mapping):
            text = body.get("text")
            if body.get("kind") == "note" and isinstance(text, str) and text.startswith(_NOTE_PREFIX):
                yield json.loads(text[len(_NOTE_PREFIX):])
            else:
                yield body


def _spent(ledger):
    return sum((_number(r["cost_units"]) for r in _entries(ledger)
                if "cost_units" in r), Decimal(0))


def _completed(ledger):
    return {r["cell"]: r["result"] for r in _entries(ledger)
            if r.get("type") == "matrix_cell" and "cell" in r and "result" in r}


def _evaluate(oracle, proposal, state):
    if state == "error" or proposal.error or not proposal.text:
        return Outcome.NOT_ATTEMPTED, 0.0, None
    try:
        candidate = oracle.parse(proposal)
        if candidate is None:
            return Outcome.INVALID, 0.0, None
        verdict = oracle.evaluate(candidate)
        outcome = Outcome(verdict.outcome)
        score = float(verdict.score)
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("invalid score")
        return outcome, score, candidate.id
    except Exception:
        return Outcome.BLOCKED_ENVIRONMENT, 0.0, None


def run_matrix(corpus: FrozenCorpus, proposers: Iterable[Proposer],
               make_oracle: Callable[[object], Oracle], k: int, rounds: int,
               ceiling: float | None, ledger: Ledger):
    """Run fixed budgets per cell. A missing cost bound blocks a capped run.

    Completed cells are read from ledger notes. Cost is recorded per call,
    including duplicate and failed calls. A provider must honour its declared
    cost_per_call bound for the ceiling to be enforceable.
    """
    if not isinstance(corpus, FrozenCorpus):
        raise TypeError("corpus must be frozen")
    if not isinstance(k, int) or isinstance(k, bool) or not 1 <= k <= MAX_SAMPLES_PER_ROUND:
        raise ValueError("k exceeds the allowed range")
    if not isinstance(rounds, int) or isinstance(rounds, bool) or not 1 <= rounds <= MAX_ROUNDS:
        raise ValueError("rounds exceeds the allowed range")
    limit = None if ceiling is None else _number(ceiling)
    proposers = tuple(proposers)
    if len({p.proposer_id for p in proposers}) != len(proposers):
        raise ValueError("duplicate proposer id")
    cells = {}
    problems = corpus.problems
    oracles = {}
    stopped = False
    reason = None
    for proposer in proposers:
        results = cells.setdefault(proposer.proposer_id, {})
        for problem in problems:
            pid, brief = _id(problem), _brief(problem)
            if pid not in oracles:
                try:
                    oracle = make_oracle(copy.deepcopy(problem))
                    if oracle.problem_id != pid or not isinstance(oracle.oracle_id, str) or not oracle.oracle_id:
                        raise ValueError("invalid oracle identity")
                    oracles[pid] = oracle
                except Exception:
                    oracles[pid] = None
            oracle = oracles[pid]
            if oracle is None:
                results[pid] = {"outcome": Outcome.BLOCKED_ENVIRONMENT.value,
                                "counts": {}, "infrastructure": {
                                    Outcome.BLOCKED_ENVIRONMENT.value: 1}, "cost_units": 0.0}
                continue
            oid = oracle.oracle_id
            cell = digest({"corpus": corpus.digest, "proposer": proposer.proposer_id,
                           "problem": pid, "oracle": oid, "brief": digest(brief),
                           "k": k, "rounds": rounds})
            done = _completed(ledger)
            if cell in done:
                results[pid] = done[cell]
                continue
            spent = _spent(ledger)
            bound = getattr(proposer, "cost_per_call", None)
            if limit is not None:
                if bound is None:
                    stopped, reason = True, "unknown_cost"
                    break
                if spent + _number(bound) * k * rounds > limit:
                    stopped, reason = True, "budget"
                    break
            source = proposer.fresh() if hasattr(proposer, 'fresh') else proposer
            counts, infra = Counter(), Counter()
            seen = set()
            cost = Decimal(0)
            last = Outcome.NOT_ATTEMPTED
            duplicates = 0
            bad_cost = False
            for number in range(1, rounds + 1):
                for proposal, state, key in _samples([source], brief, k, number, seen):
                    if key is not None:
                        seen.add(key)
                    charge = _number(proposal.cost_units)
                    cost += charge
                    if bound is not None and charge > _number(bound):
                        bad_cost = True
                    if state == "duplicate":
                        duplicates += 1
                        _append_note(ledger, pid, {"type": "matrix_sample", "cell": cell,
                            "round": number, "seed": proposal.seed,
                            "outcome": "duplicate", "cost_units": float(charge)})
                    else:
                        outcome, score, cid = _evaluate(oracle, proposal, state)
                        last = outcome
                        (infra if outcome in INFRASTRUCTURE else counts)[outcome.value] += 1
                        _append_note(ledger, pid, {"type": "matrix_sample", "cell": cell,
                            "round": number, "seed": proposal.seed, "outcome": outcome.value,
                            "score": score, "candidate_id": cid, "cost_units": float(charge)})
                    if bad_cost:
                        break
                if bad_cost:
                    break
            result = {"outcome": last.value, "counts": dict(sorted(counts.items())),
                      "infrastructure": dict(sorted(infra.items())),
                      "duplicates": duplicates, "cost_units": float(cost)}
            results[pid] = result
            if bad_cost:
                stopped, reason = True, "cost_bound_exceeded"
                break
            _append_note(ledger, pid, {"type": "matrix_cell", "cell": cell, "result": result})
        if stopped:
            break
    return {"corpus_digest": corpus.digest, "cells": cells, "cost_units": float(_spent(ledger)),
            "stopped": stopped, "reason": reason}

"""Briefs for proposers, built only from public facts in the ledger.

A brief holds the problem statement, a few accepted examples from the ledger,
and, for the previous round only, the bounded public failures of the closest
attempts. It never holds an oracle's private text, another proposer's raw
output, oracle source, known cases, or anything on the forbidden list.

Standard library only.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Iterable, Sequence

from .contract import (
    MAX_BRIEF_CHARS,
    MAX_PUBLIC_FAILURE_CHARS,
    MAX_PUBLIC_FAILURES,
    digest,
)

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("contains a drive-letter or network path", re.compile(r"(?:\b[A-Za-z]:[\\/]|\\\\[^\s\\]+\\)")),
    ("contains an absolute system path", re.compile(
        r"(?<![\w.:/])/(?:usr|home|etc|var|tmp|opt|mnt|root|Users)/")),
    ("contains a key block", re.compile(r"BEGIN[^\n]{0,40}KEY")),
    ("contains a credential assignment", re.compile(
        r"\b(?:api[_-]?key|secret|token|password)\s*[:=]\s*\S+", re.IGNORECASE)),
    ("contains an e-mail address", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+")),
)


def lint_brief(text: str, forbidden: Iterable[str] = ()) -> list[str]:
    """One plain sentence per violation; an empty list means the brief may be sent."""
    problems: list[str] = []
    if not isinstance(text, str):
        return ["the brief is not text"]
    lowered = text.casefold()
    for index, item in enumerate(forbidden):
        if not isinstance(item, str) or not item:
            continue
        shown = f"forbidden item {index + 1}"
        if item.casefold() in lowered:
            problems.append(f"the brief contains {shown}")
        hashes = {hashlib.sha256(item.encode("utf-8")).hexdigest(), digest(item)}
        if any(h in lowered for h in hashes):
            problems.append(f"the brief contains the digest of {shown}")
    if len(text) > MAX_BRIEF_CHARS:
        problems.append(f"the brief is {len(text)} characters, over the limit of {MAX_BRIEF_CHARS}")
    for sentence, pattern in _PATTERNS:
        if pattern.search(text):
            problems.append("the brief " + sentence)
    return problems


def _clean(text: str, forbidden: Sequence[str]) -> bool:
    return not lint_brief(text, forbidden)


class LedgerBriefBuilder:
    """Implements the contract's BriefBuilder over a ledger that offers `entries`
    and `verified_neighbours` (the file ledger does)."""

    def __init__(self, statement: str, ledger: Any, forbidden: Iterable[str] = (), *,
                 problem_id: str | None = None, neighbours: int = 2, best: int = 3) -> None:
        if not isinstance(statement, str) or not statement.strip():
            raise ValueError("the problem statement must not be empty")
        self.statement = statement
        self.ledger = ledger
        self.forbidden = tuple(f for f in forbidden if isinstance(f, str) and f)
        self.problem_id = problem_id
        self.neighbours = max(0, int(neighbours))
        self.best = max(0, int(best))
        problems = lint_brief(statement, self.forbidden)
        if problems:
            raise ValueError("the problem statement fails the brief lint: " + "; ".join(problems))

    def _examples(self, problem_id: str) -> list[str]:
        found = self.ledger.verified_neighbours(problem_id, self.statement, self.neighbours)
        return [rec["body"] for rec in found if _clean(rec["body"], self.forbidden)]

    def _last_round(self, problem_id: str, round: int) -> list[tuple[float, list[str]]]:
        if round < 1 or self.best == 0:
            return []
        wanted = round - 1
        in_round = {e["record"]["candidate_id"] for e in self.ledger.entries("candidate")
                    if e["record"]["problem_id"] == problem_id and e["record"]["round"] == wanted}
        latest: dict[str, dict[str, Any]] = {}
        for e in self.ledger.entries("evaluation_result"):
            if e["record"]["candidate_id"] in in_round:
                latest[e["record"]["candidate_id"]] = e
        usable = [e for e in latest.values()
                  if e["record"]["outcome"] in ("fail", "pass_candidate") and e["record"]["failures"]]
        usable.sort(key=lambda e: (-e["record"]["score"], e["seq"]))
        out: list[tuple[float, list[str]]] = []
        for e in usable[: self.best]:
            lines = [line[:MAX_PUBLIC_FAILURE_CHARS] for line in e["record"]["failures"][:MAX_PUBLIC_FAILURES]
                     if _clean(line, self.forbidden)]
            if lines:
                out.append((e["record"]["score"], lines))
        return out

    def build(self, problem_id: str, round: int) -> str:
        if self.problem_id is not None and problem_id != self.problem_id:
            raise ValueError("this builder was made for a different problem")
        examples = self._examples(problem_id)
        attempts = self._last_round(problem_id, round)

        def render(ex: list[str], att: list[tuple[float, list[str]]]) -> str:
            parts = ["PROBLEM", self.statement]
            if ex:
                parts.append("ACCEPTED EXAMPLES")
                for i, body in enumerate(ex, 1):
                    parts.append(f"Example {i}:\n{body}")
            if att:
                parts.append(f"CLOSEST ATTEMPTS IN ROUND {round - 1}")
                for i, (score, lines) in enumerate(att, 1):
                    parts.append(f"Attempt {i} (closeness {score:.4f}):\n" + "\n".join("- " + l for l in lines))
            return "\n\n".join(parts) + "\n"

        text = render(examples, attempts)
        if len(text) > MAX_BRIEF_CHARS:
            text = render(examples, [])
        if len(text) > MAX_BRIEF_CHARS:
            text = render([], [])
        problems = lint_brief(text, self.forbidden)
        if problems:
            raise ValueError("refusing to build a brief that fails the lint: " + "; ".join(problems))
        return text

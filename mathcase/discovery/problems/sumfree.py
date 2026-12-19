"""Colour consecutive integers without a monochromatic sum."""
from __future__ import annotations

from itertools import islice
from ..contract import Candidate, Outcome, Proposal, Verdict


def count_direct(colours: tuple[int, ...]) -> tuple[int, int]:
    bad = total = 0
    for z in range(2, len(colours) + 1):
        for x in range(1, z // 2 + 1):
            y = z - x
            total += 1
            bad += colours[x - 1] == colours[y - 1] == colours[z - 1]
    return bad, total


def count_pairs(colours: tuple[int, ...]) -> tuple[int, int]:
    bad = total = 0
    for x, a in enumerate(colours, 1):
        for y in range(x, len(colours) - x + 1):
            total += 1
            bad += a == colours[y - 1] == colours[x + y - 1]
    return bad, total


def examples(n: int, k: int):
    """Enumerate a small prefix using incremental sum checks."""
    a: list[int] = []

    def visit():
        if len(a) == n:
            yield "".join(map(str, a))
            return
        z = len(a) + 1
        for c in range(k):
            if any(a[x - 1] == c == a[z - x - 1] for x in range(1, z // 2 + 1)):
                continue
            a.append(c)
            yield from visit()
            a.pop()

    return visit()


class SumFree:
    def __init__(self, n: int = 13, k: int = 3):
        if type(n) is not int or type(k) is not int or not 3 <= n <= 14 or not 1 <= k <= 3:
            raise ValueError("use 3..14 integers and 1..3 colours")
        self.n, self.k = n, k
        self.problem_id = f"sumfree-{n}-{k}"
        self.oracle_id = self.problem_id + "-dual"

    def _decode(self, body: str) -> tuple[int, ...] | None:
        if len(body) != self.n or any(ch not in "012"[:self.k] for ch in body):
            return None
        return tuple(map(int, body))

    def parse(self, proposal: Proposal) -> Candidate | None:
        body = proposal.text.strip()
        if self._decode(body) is None:
            return None
        return Candidate(self.problem_id, body, proposal.proposer_id, proposal.round)

    def evaluate(self, candidate: Candidate) -> Verdict:
        a = self._decode(candidate.body)
        if a is None:
            return Verdict(Outcome.FAIL, self.oracle_id, failures=("Use one colour digit per integer.",))
        first, second = count_direct(a), count_pairs(a)
        if first != second:
            return Verdict(Outcome.BLOCKED_ENVIRONMENT, self.oracle_id,
                           private="The two counts disagree.")
        bad, total = first
        return Verdict(Outcome.FAIL if bad else Outcome.PASS_CANDIDATE, self.oracle_id,
                       1 - bad / total if total else 1.0,
                       (f"{bad} of {total} sums share a colour.",) if bad else ())

    def known_good(self) -> tuple[str, ...]:
        return tuple(islice(examples(self.n, self.k), 2))

    def known_bad(self) -> tuple[str, ...]:
        bodies = ["0" * self.n]
        if self.k >= 2:
            bodies.extend(["1" * self.n, "00" + "1" * (self.n - 2)])
        else:
            bodies.extend(["?", "??"])
        return tuple(bodies)

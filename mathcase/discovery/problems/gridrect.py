"""Colour a square grid without a single-colour rectangle."""
from __future__ import annotations

from itertools import combinations, islice, product
from math import comb

from ..contract import Candidate, Outcome, Proposal, Verdict


def count_corners(rows: tuple[tuple[int, ...], ...]) -> tuple[int, int]:
    bad = total = 0
    for i, j in combinations(range(len(rows)), 2):
        for x, y in combinations(range(len(rows)), 2):
            total += 1
            bad += rows[i][x] == rows[i][y] == rows[j][x] == rows[j][y]
    return bad, total


def count_rows(rows: tuple[tuple[int, ...], ...], colours: int) -> tuple[int, int]:
    bad = 0
    for a, b in combinations(rows, 2):
        for colour in range(colours):
            matches = sum(x == colour and y == colour for x, y in zip(a, b))
            bad += comb(matches, 2)
    return bad, comb(len(rows), 2) ** 2


def examples(n: int, colours: int):
    """Extend rows only when they introduce no rectangle."""
    rows: list[tuple[int, ...]] = []
    options = tuple(product(range(colours), repeat=n))

    def visit():
        if len(rows) == n:
            yield "\n".join("".join(map(str, row)) for row in rows)
            return
        for row in options:
            if any(any(sum(x == c and y == c for x, y in zip(row, old)) >= 2
                       for c in range(colours)) for old in rows):
                continue
            rows.append(row)
            yield from visit()
            rows.pop()

    return visit()


class GridRect:
    def __init__(self, n: int = 4, colours: int = 2):
        if type(n) is not int or type(colours) is not int or not 3 <= n <= 5 or not 1 <= colours <= 2:
            raise ValueError("use 3..5 rows and 1..2 colours")
        self.n, self.colours = n, colours
        self.problem_id = f"gridrect-{n}-{colours}"
        self.oracle_id = self.problem_id + "-dual"

    def _decode(self, body: str) -> tuple[tuple[int, ...], ...] | None:
        lines = body.splitlines()
        if len(lines) != self.n or any(len(line) != self.n or
                any(c not in "01"[:self.colours] for c in line) for line in lines):
            return None
        return tuple(tuple(map(int, line)) for line in lines)

    def parse(self, proposal: Proposal) -> Candidate | None:
        body = proposal.text.strip()
        if self._decode(body) is None:
            return None
        return Candidate(self.problem_id, body, proposal.proposer_id, proposal.round)

    def evaluate(self, candidate: Candidate) -> Verdict:
        rows = self._decode(candidate.body)
        if rows is None:
            return Verdict(Outcome.FAIL, self.oracle_id, failures=("Use a square of colour digits.",))
        first, second = count_corners(rows), count_rows(rows, self.colours)
        if first != second:
            return Verdict(Outcome.BLOCKED_ENVIRONMENT, self.oracle_id,
                           private="The two counts disagree.")
        bad, total = first
        return Verdict(Outcome.FAIL if bad else Outcome.PASS_CANDIDATE,
                       self.oracle_id, 1 - bad / total,
                       (f"{bad} of {total} rectangles share a colour.",) if bad else ())

    def known_good(self) -> tuple[str, ...]:
        return tuple(islice(examples(self.n, self.colours), 2))

    def known_bad(self) -> tuple[str, ...]:
        zero = "0" * self.n
        if self.colours == 1:
            return ("\n".join([zero] * self.n), "?", "??")
        one = "1" * self.n
        return ("\n".join([zero] * self.n), "\n".join([one] * self.n),
                "\n".join([zero, zero] + [one] * (self.n - 2)))

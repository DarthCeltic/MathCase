"""Stop rules for the discovery loop."""
from __future__ import annotations

import math

from .contract import MAX_ROUNDS, RoundSummary, StopDecision

_SLOW_NOTE = "progressing too slowly; change something outside the loop"
_INFRA_NOTE = ("every proposal in these rounds was an infrastructure fault; "
               "the environment must be fixed; this is not a result about the problem")


def _check_int(name: str, value: object, low: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < low:
        raise ValueError(f"{name} must be an integer >= {low}")
    return value


def _slope(ys: list[float]) -> float:
    n = len(ys)
    mx = (n - 1) / 2.0
    my = math.fsum(ys) / n
    num = math.fsum((i - mx) * (y - my) for i, y in enumerate(ys))
    den = math.fsum((i - mx) ** 2 for i in range(n))
    return num / den


class TrendStop:
    """Feed one RoundSummary per round to `observe`; it says stop or continue.

    `rounds` is a floor for the plateau and projection rules, never a cap.
    Rounds made only of infrastructure outcomes say nothing about the problem,
    so they are left out of the score history.
    """

    def __init__(self, *, infra_rounds: int = 2, no_new_rounds: int = 2,
                 epsilon: float = 1e-9, patience: int = 4, min_rounds: int = 3,
                 window: int = 4, horizon: int = 25, budget: float | None = None,
                 cap: int = MAX_ROUNDS, rounds: int = 0) -> None:
        self.infra_rounds = _check_int("infra_rounds", infra_rounds, 1)
        self.no_new_rounds = _check_int("no_new_rounds", no_new_rounds, 1)
        self.patience = _check_int("patience", patience, 1)
        self.min_rounds = _check_int("min_rounds", min_rounds, 2)
        self.window = _check_int("window", window, 2)
        self.horizon = _check_int("horizon", horizon, 1)
        self.cap = _check_int("cap", cap, 1)
        if self.cap > MAX_ROUNDS:
            raise ValueError("cap may not exceed the contract maximum")
        self.rounds = _check_int("rounds", rounds, 0)
        if (isinstance(epsilon, bool) or not isinstance(epsilon, (int, float))
                or not math.isfinite(epsilon) or epsilon < 0):
            raise ValueError("epsilon must be a finite number >= 0")
        self.epsilon = float(epsilon)
        if budget is not None and (isinstance(budget, bool)
                                   or not isinstance(budget, (int, float))
                                   or not math.isfinite(budget) or budget < 0):
            raise ValueError("budget must be None or a finite number >= 0")
        self.budget = budget
        self._seen = 0
        self._last_round: int | None = None
        self._best = 0.0
        self._since = 0
        self._infra_run = 0
        self._no_new_run = 0
        self._curve: list[float] = []
        self._cost = 0.0
        self._final: StopDecision | None = None

    @staticmethod
    def _validate(s: RoundSummary) -> None:
        ints = (s.round, s.proposals, s.new_candidates, s.passes, s.infrastructure)
        if any(isinstance(v, bool) or not isinstance(v, int) for v in ints):
            raise ValueError("round summary counts must be integers")
        if min(ints) < 0:
            raise ValueError("round summary counts may not be negative")
        if s.passes > s.proposals or s.infrastructure > s.proposals:
            raise ValueError("passes and infrastructure cannot exceed proposals")
        if (isinstance(s.best_score, bool) or not isinstance(s.best_score, (int, float))
                or not math.isfinite(s.best_score) or not 0.0 <= s.best_score <= 1.0):
            raise ValueError("best_score must be a number in [0, 1]")
        if (isinstance(s.cost_units, bool) or not isinstance(s.cost_units, (int, float))
                or not math.isfinite(s.cost_units) or s.cost_units < 0):
            raise ValueError("cost_units must be a finite number >= 0")

    def observe(self, summary: RoundSummary) -> StopDecision:
        if self._final is not None:
            return self._final
        self._validate(summary)
        if self._last_round is not None and summary.round <= self._last_round:
            raise ValueError("rounds must be observed in increasing order")
        self._last_round = summary.round
        self._seen += 1
        self._cost += float(summary.cost_units)

        infra_round = summary.proposals > 0 and summary.infrastructure == summary.proposals
        self._infra_run = self._infra_run + 1 if infra_round else 0
        self._no_new_run = self._no_new_run + 1 if summary.new_candidates == 0 else 0
        if not infra_round:
            if summary.best_score > self._best + self.epsilon:
                self._best = float(summary.best_score)
                self._since = 0
            else:
                self._since += 1
            self._curve.append(self._best)

        decision = self._decide(summary)
        if decision.stop:
            self._final = decision
        return decision

    def _decide(self, s: RoundSummary) -> StopDecision:
        if s.passes > 0:
            return StopDecision(True, "pass", "a candidate passed the oracle; it still needs a decision")
        if self._infra_run >= self.infra_rounds:
            return StopDecision(True, "infrastructure", _INFRA_NOTE)
        if self._no_new_run >= self.no_new_rounds:
            return StopDecision(True, "no_new",
                                f"{self._no_new_run} rounds in a row produced no new candidates")
        past_floor = self._seen >= self.rounds
        if past_floor and self._since >= self.patience:
            return StopDecision(True, "plateau",
                                f"best score {self._best:.6g} not improved for {self._since} rounds")
        if (past_floor and len(self._curve) >= self.min_rounds
                and len(self._curve) >= 2):
            gap = 1.0 - self._best
            if gap > 0.0:
                rate = _slope(self._curve[-self.window:])
                if rate > 0.0 and gap / rate > self.horizon:
                    return StopDecision(True, "projection", _SLOW_NOTE)
        if self.budget is not None and self._cost > self.budget:
            return StopDecision(True, "budget",
                                f"cost {self._cost:.6g} is above the budget {self.budget:.6g}")
        if self._seen >= self.cap or s.round >= self.cap:
            return StopDecision(True, "cap", f"round cap {self.cap} reached")
        return StopDecision(False, "continue")


class StallDetector:
    """True when one artifact digest recurs more than `threshold` times."""

    def __init__(self, threshold: int = 3) -> None:
        self.threshold = _check_int("threshold", threshold, 1)
        self._counts: dict[str, int] = {}

    def seen(self, artifact_digest: str) -> bool:
        if not isinstance(artifact_digest, str) or not artifact_digest:
            raise ValueError("artifact digest must be a non-empty string")
        n = self._counts.get(artifact_digest, 0) + 1
        self._counts[artifact_digest] = n
        return n > self.threshold

    def count(self, artifact_digest: str) -> int:
        return self._counts.get(artifact_digest, 0)

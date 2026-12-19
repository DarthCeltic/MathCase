"""Health and lint checks for an oracle, run before the loop trusts it."""
from __future__ import annotations

from dataclasses import dataclass

from .contract import (MAX_PUBLIC_FAILURE_CHARS, MAX_PUBLIC_FAILURES, Candidate,
                       Oracle, Outcome, Verdict)
from .outcomes import valid_score


@dataclass(frozen=True)
class HealthReport:
    healthy: bool
    vacuous: bool
    problems: tuple[str, ...] = ()


def _cases(oracle: Oracle, name: str, problems: list[str]) -> list[str] | None:
    try:
        raw = getattr(oracle, name)()
        bodies = list(raw)
    except Exception as exc:  # noqa: BLE001
        problems.append(f"{name}() raised {type(exc).__name__}")
        return None
    for b in bodies:
        if not isinstance(b, str):
            problems.append(f"{name}() holds an item that is not text")
            return None
    return bodies


def _run(oracle: Oracle, body: str) -> Verdict:
    cand = Candidate(str(getattr(oracle, "problem_id", "")), body, "health", 0)
    return oracle.evaluate(cand)


def check_health(oracle: Oracle) -> HealthReport:
    problems: list[str] = []
    vacuous = False
    good = _cases(oracle, "known_good", problems)
    bad = _cases(oracle, "known_bad", problems)
    if good is not None and not good:
        problems.append("no known-good case; health cannot be shown")
    if bad is not None and not bad:
        problems.append("no known-bad case; the oracle may accept anything")
        vacuous = True
    for i, body in enumerate(good or []):
        try:
            v = _run(oracle, body)
        except Exception as exc:  # noqa: BLE001
            problems.append(f"known-good case {i} made evaluate raise {type(exc).__name__}")
            continue
        if not isinstance(v, Verdict) or not valid_score(v.score):
            problems.append(f"known-good case {i} gave a malformed verdict")
        elif v.outcome != Outcome.PASS_CANDIDATE:
            problems.append(f"known-good case {i} was not accepted (got {v.outcome.value})")
    accepted_bad = 0
    for i, body in enumerate(bad or []):
        try:
            v = _run(oracle, body)
        except Exception as exc:  # noqa: BLE001
            problems.append(f"known-bad case {i} made evaluate raise {type(exc).__name__}")
            continue
        if not isinstance(v, Verdict) or not valid_score(v.score):
            problems.append(f"known-bad case {i} gave a malformed verdict")
        elif v.outcome == Outcome.PASS_CANDIDATE:
            accepted_bad += 1
            problems.append(f"known-bad case {i} was accepted")
        elif v.outcome != Outcome.FAIL:
            problems.append(f"known-bad case {i} was not rejected with FAIL (got {v.outcome.value})")
    if accepted_bad:
        vacuous = True
    try:
        v = _run(oracle, "")
        if isinstance(v, Verdict) and v.outcome == Outcome.PASS_CANDIDATE:
            vacuous = True
            problems.append("an empty body was accepted")
    except Exception:  # noqa: BLE001 - refusing an empty body by raising is not acceptance
        pass
    if vacuous:
        problems.append("the oracle is vacuous and may not produce a pass")
    return HealthReport(healthy=not problems and not vacuous, vacuous=vacuous,
                        problems=tuple(problems))


def lint_oracle(oracle: Oracle) -> list[str]:
    out: list[str] = []
    good = _cases(oracle, "known_good", out)
    bad = _cases(oracle, "known_bad", out)
    if good is not None and not good:
        out.append("The oracle lists no known-good case.")
    if bad is not None and not bad:
        out.append("The oracle lists no known-bad case.")
    both = sorted(set(good or []) & set(bad or []))
    if both:
        out.append(f"{len(both)} body or bodies are listed as both known-good and known-bad.")
    for label, bodies in (("known-good", good or []), ("known-bad", bad or [])):
        for i, body in enumerate(bodies):
            try:
                first = _run(oracle, body)
                second = _run(oracle, body)
            except Exception as exc:  # noqa: BLE001
                out.append(f"evaluate raised {type(exc).__name__} on {label} case {i}.")
                continue
            if not isinstance(first, Verdict) or not isinstance(second, Verdict):
                out.append(f"evaluate did not return a verdict on {label} case {i}.")
                continue
            if first != second:
                out.append(f"The verdict differs between two calls on {label} case {i}.")
            if not valid_score(first.score):
                out.append(f"The score on {label} case {i} is outside [0, 1].")
            fails = tuple(first.failures)
            if len(fails) > MAX_PUBLIC_FAILURES:
                out.append(f"{label} case {i} gives more than {MAX_PUBLIC_FAILURES} failures.")
            if any(len(f) > MAX_PUBLIC_FAILURE_CHARS for f in fails):
                out.append(f"{label} case {i} gives a failure longer than "
                           f"{MAX_PUBLIC_FAILURE_CHARS} characters.")
            secret = (first.private or "").strip()
            if secret and any(secret in f for f in fails):
                out.append(f"Private text leaks into the failures on {label} case {i}.")
    return out

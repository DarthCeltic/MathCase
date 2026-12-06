"""Exact descriptive statistics and finite binomial probability checks.

The public structured door supplies JSON-shaped formal inputs as strings.  This
module keeps every value as a :class:`fractions.Fraction`, records the exact
normalised input in the receipt, and declines unsupported or unbounded forms.
It does not infer English meaning or make an empirical probability claim.
"""

from __future__ import annotations

from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from typing import Any

from mathcase.connect import projection


CASE_ID = "structured-statistics-probability"
SCHEMA = "mathcase-statistics-probability-v1"
SOURCE = "mathcase/connect/statistics_probability.py"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact finite descriptive statistics and binomial probabilities over supplied rational data. "
    "The result is a calculation under the supplied data and assumptions, not an empirical or population claim."
)
KINDS = {"mean", "median", "mode", "range", "variance", "binomial_probability"}
MAX_ITEMS = 200
MAX_ABS = 10**30


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _parse_fraction(value: Any, name: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise _refusal("STATISTICS_INPUT_INVALID", f"{name} must be an exact integer, decimal or fraction string.")
    text = str(value).strip()
    if not text or len(text) > 80:
        raise _refusal("STATISTICS_INPUT_INVALID", f"{name} must be a short exact number.")
    try:
        result = Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise _refusal("STATISTICS_INPUT_INVALID", f"{name} is not an exact rational number.") from exc
    if abs(result.numerator) > MAX_ABS or result.denominator > MAX_ABS:
        raise _refusal("STATISTICS_LIMIT_EXCEEDED", "Exact values must stay within the declared rational size limit.")
    return result


def _parse_json(problem: str) -> Any:
    if not isinstance(problem, str) or not problem.strip() or len(problem) > 4000:
        raise _refusal("STATISTICS_INPUT_INVALID", "problem must be a non-empty JSON string of at most 4000 characters.")
    try:
        return json.loads(problem)
    except json.JSONDecodeError as exc:
        raise _refusal("STATISTICS_INPUT_INVALID", "Use a JSON list of exact values or a binomial input object.") from exc


def _parse_values(problem: str) -> list[Fraction]:
    raw = _parse_json(problem)
    if not isinstance(raw, list) or not raw or len(raw) > MAX_ITEMS:
        raise _refusal("STATISTICS_INPUT_INVALID", f"Supply a non-empty list of at most {MAX_ITEMS} exact values.")
    values = [_parse_fraction(item, f"values[{index}]") for index, item in enumerate(raw)]
    return values


def _parse_answer(value: str, kind: str) -> Fraction | list[Fraction]:
    if not isinstance(value, str) or not value.strip() or len(value) > 1000:
        raise _refusal("STATISTICS_INPUT_INVALID", "answer must be an exact result string.")
    if kind != "mode":
        return _parse_fraction(value, "answer")
    try:
        raw = json.loads(value)
    except json.JSONDecodeError as exc:
        raise _refusal("STATISTICS_INPUT_INVALID", "mode answer must be a JSON list of exact values.") from exc
    if not isinstance(raw, list):
        raise _refusal("STATISTICS_INPUT_INVALID", "mode answer must be a JSON list of exact values.")
    return [_parse_fraction(item, f"answer[{index}]") for index, item in enumerate(raw)]


def _canonical_values(values: list[Fraction]) -> list[str]:
    return [_fraction_text(value) for value in values]


def _canonical_answer(value: Fraction | list[Fraction]) -> str | list[str]:
    if isinstance(value, list):
        return _canonical_values(value)
    return _fraction_text(value)


def _json_input(values: list[Fraction]) -> str:
    return json.dumps(_canonical_values(values), separators=(",", ":"), ensure_ascii=True)


def _check_size(values: list[Fraction]) -> None:
    if not values:
        raise _refusal("STATISTICS_INPUT_INVALID", "At least one value is required.")


def _statistic(kind: str, values: list[Fraction]) -> Fraction | list[Fraction]:
    ordered = sorted(values)
    if kind == "mean":
        return sum(values, Fraction(0)) / len(values)
    if kind == "median":
        middle = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2
    if kind == "mode":
        counts = Counter(values)
        maximum = max(counts.values())
        return sorted(value for value, count in counts.items() if count == maximum)
    if kind == "range":
        return ordered[-1] - ordered[0]
    if kind == "variance":
        mean = sum(values, Fraction(0)) / len(values)
        return sum((value - mean) ** 2 for value in values) / len(values)
    raise _refusal("STATISTICS_KIND_UNSUPPORTED", "Use mean, median, mode, range, variance or binomial_probability.")


def _parse_binomial(problem: str) -> tuple[int, int, Fraction, dict[str, Any]]:
    raw = _parse_json(problem)
    if not isinstance(raw, dict) or set(raw) != {"n", "k", "p"}:
        raise _refusal("PROBABILITY_INPUT_INVALID", "Use JSON {\"n\": integer, \"k\": integer, \"p\": exact fraction}.")
    n = raw["n"]
    k = raw["k"]
    if isinstance(n, bool) or not isinstance(n, int) or n < 0 or n > 100:
        raise _refusal("PROBABILITY_INPUT_INVALID", "n must be an integer in [0, 100].")
    if isinstance(k, bool) or not isinstance(k, int) or k < 0 or k > n:
        raise _refusal("PROBABILITY_INPUT_INVALID", "k must be an integer with 0 <= k <= n.")
    probability = _parse_fraction(raw["p"], "p")
    if probability < 0 or probability > 1:
        raise _refusal("PROBABILITY_INPUT_INVALID", "p must be an exact probability between 0 and 1.")
    canonical = {"n": n, "k": k, "p": _fraction_text(probability)}
    return n, k, probability, canonical


def _canonical_core(kind: str, problem: str, answer: str, result: Fraction | list[Fraction], claimed: Fraction | list[Fraction], canonical_problem: Any) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": problem,
        "answer": answer,
        "canonical_problem": canonical_problem,
        "computed": _canonical_answer(result),
        "claimed": _canonical_answer(claimed),
        "verdict": "STATISTICS_TRUE" if result == claimed else "STATISTICS_FALSE",
        "scope": SCOPE,
        "limits": {"items": MAX_ITEMS, "rational_absolute_value": MAX_ABS, "binomial_n": 100},
    }


def _receipt(core: dict[str, Any]) -> dict[str, Any]:
    raw = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return {**core, "receipt_sha256": hashlib.sha256(raw).hexdigest()}


def _sentence(kind: str, result: Fraction | list[Fraction], claimed: Fraction | list[Fraction], verdict: str) -> str:
    labels = {
        "mean": "mean",
        "median": "median",
        "mode": "mode",
        "range": "range",
        "variance": "population variance",
        "binomial_probability": "binomial probability",
    }
    label = labels[kind]
    computed = json.dumps(_canonical_answer(result), separators=(",", ":")) if isinstance(result, list) else _fraction_text(result)
    expected = json.dumps(_canonical_answer(claimed), separators=(",", ":")) if isinstance(claimed, list) else _fraction_text(claimed)
    return f"True — {label} = {computed}" if verdict == "STATISTICS_TRUE" else f"False — {label} = {computed}, not {expected}"


def check_statistics(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("STATISTICS_KIND_UNSUPPORTED", "Use mean, median, mode, range, variance or binomial_probability.")
    if kind == "binomial_probability":
        n, k, probability, canonical_problem = _parse_binomial(problem)
        claimed = _parse_answer(answer, kind)
        if isinstance(claimed, list):
            raise _refusal("PROBABILITY_INPUT_INVALID", "The binomial answer must be one exact fraction.")
        result = Fraction(math.comb(n, k)) * probability**k * (1 - probability) ** (n - k)
        display_problem = json.dumps(canonical_problem, separators=(",", ":"), ensure_ascii=True)
        worked = [
            f"Read n={n}, k={k} and exact success probability p={_fraction_text(probability)}.",
            f"Counted the {math.comb(n, k)} placements of k successes.",
            f"Computed C({n},{k}) p^{k} (1-p)^{n-k} exactly as {_fraction_text(result)}.",
        ]
    else:
        values = _parse_values(problem)
        claimed = _parse_answer(answer, kind)
        result = _statistic(kind, values)
        display_problem = _json_input(values)
        if kind == "mean":
            worked = [f"Added the {len(values)} exact values to {_fraction_text(sum(values, Fraction(0)))}.", f"Divided by {len(values)} to get {_fraction_text(result)}."]
        elif kind == "median":
            worked = [f"Sorted the values exactly: {_json_input(sorted(values))}.", f"Selected the middle value(s) and obtained {_fraction_text(result)}."]
        elif kind == "mode":
            counts = Counter(values)
            worked = ["Counted each exact value.", f"The highest frequency was {max(counts.values())}; the mode list is {_canonical_answer(result)}."]
        elif kind == "range":
            worked = [f"Found minimum {_fraction_text(min(values))} and maximum {_fraction_text(max(values))}.", f"Subtracted them to get {_fraction_text(result)}."]
        else:
            worked = [f"Computed the exact mean {_fraction_text(sum(values, Fraction(0)) / len(values))}.", "Squared each exact deviation from the mean.", f"Averaged those squared deviations to get {_fraction_text(result)}."]
    core = _canonical_core(kind, display_problem, answer, result, claimed, canonical_problem if kind == "binomial_probability" else json.loads(display_problem))
    receipt = _receipt(core)
    verdict = core["verdict"]
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": _sentence(kind, result, claimed, verdict),
            "how_worked": worked,
            "not_checked": "Only the supplied finite data and stated binomial model were checked; no population or empirical claim was inferred.",
            "scope": SCOPE,
            "limits": core["limits"],
            "receipt": receipt,
            "board_url": BOARD_URL,
        },
        sources=[SOURCE],
        untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"],
    )


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = check_statistics(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("STATISTICS_RECEIPT_INVALID", "The statistics receipt is missing a required field.") from exc
    if json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True) != json.dumps(expected, sort_keys=True, separators=(",", ":"), ensure_ascii=True):
        raise _refusal("REPLAY_MISMATCH", "The saved statistics receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE}, sources=[SOURCE])

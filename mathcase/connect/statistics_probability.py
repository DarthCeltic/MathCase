"""Exact descriptive statistics and finite binomial probability checks.

The public structured door supplies JSON-shaped formal inputs as strings.  This
module keeps every value as a :class:`fractions.Fraction`, records the exact
normalised input in the receipt, and declines unsupported or unbounded forms.
It does not infer English meaning or make an empirical probability claim.
"""

from __future__ import annotations

from collections import Counter
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
import re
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
OLD_KINDS = {"mean", "median", "mode", "range", "variance", "binomial_probability"}
SD_KINDS = {"standard_deviation", "sample_standard_deviation"}
LIST_ANSWER_KINDS = {"mode", "quartiles", "five_number_summary", "outliers"}
NEW_KINDS = {"sample_variance", "quartiles", "iqr", "five_number_summary", "outliers", "z_score"} | SD_KINDS
KINDS = OLD_KINDS | NEW_KINDS
KIND_NAMES = (
    "mean, median, mode, range, variance, sample_variance, standard_deviation, sample_standard_deviation, "
    "quartiles, iqr, five_number_summary, outliers, z_score or binomial_probability"
)
QUARTILE_METHOD = (
    "median of halves: the values are sorted and split in two; for an odd count the median is left out of both halves, "
    "as on TI-83/84 calculators and in most US textbooks"
)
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
    if kind in SD_KINDS:
        # A claimed standard deviation is an exact rational, or sqrt(<exact rational>); it is held as its square.
        match = re.fullmatch(r"\s*sqrt\(\s*(.+?)\s*\)\s*", value)
        if match:
            radicand = _parse_fraction(match.group(1), "answer")
            if radicand < 0:
                raise _refusal("STATISTICS_INPUT_INVALID", "A standard deviation cannot be the square root of a negative number.")
            return radicand
        claimed = _parse_fraction(value, "answer")
        if claimed < 0:
            raise _refusal("STATISTICS_INPUT_INVALID", "A standard deviation cannot be negative.")
        return claimed * claimed
    if kind not in LIST_ANSWER_KINDS:
        return _parse_fraction(value, "answer")
    try:
        raw = json.loads(value)
    except json.JSONDecodeError as exc:
        raise _refusal("STATISTICS_INPUT_INVALID", f"{kind} answer must be a JSON list of exact values.") from exc
    if not isinstance(raw, list):
        raise _refusal("STATISTICS_INPUT_INVALID", f"{kind} answer must be a JSON list of exact values.")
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
    if kind in SD_KINDS or kind == "sample_variance":
        mean = sum(values, Fraction(0)) / len(values)
        total = sum((value - mean) ** 2 for value in values)
        if kind == "standard_deviation":
            return total / len(values)
        if len(values) < 2:
            raise _refusal("STATISTICS_INPUT_INVALID", "A sample variance or standard deviation needs at least 2 values (it divides by n - 1).")
        return total / (len(values) - 1)
    if kind in {"quartiles", "iqr", "five_number_summary", "outliers"}:
        q1, q2, q3 = _quartiles(ordered)
        if kind == "quartiles":
            return [q1, q2, q3]
        if kind == "iqr":
            return q3 - q1
        if kind == "five_number_summary":
            return [ordered[0], q1, q2, q3, ordered[-1]]
        lower, upper = _fences(q1, q3)
        return [value for value in ordered if value < lower or value > upper]
    raise _refusal("STATISTICS_KIND_UNSUPPORTED", f"Use {KIND_NAMES}.")


def _median_of(ordered: list[Fraction]) -> Fraction:
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def _quartiles(ordered: list[Fraction]) -> tuple[Fraction, Fraction, Fraction]:
    """Quartiles by the median-of-halves method (the median is left out of both halves for an odd count)."""
    count = len(ordered)
    if count < 2:
        raise _refusal("STATISTICS_INPUT_INVALID", "Quartiles need at least 2 values.")
    half = count // 2
    lower, upper = ordered[:half], ordered[half + count % 2:]
    return _median_of(lower), _median_of(ordered), _median_of(upper)


def _fences(q1: Fraction, q3: Fraction) -> tuple[Fraction, Fraction]:
    spread = Fraction(3, 2) * (q3 - q1)
    return q1 - spread, q3 + spread


def _interpolated(ordered: list[Fraction], share: Fraction) -> Fraction:
    """The linear-interpolation quantile (Excel QUARTILE.INC, NumPy's default), shown only as a contrast."""
    position = (len(ordered) - 1) * share
    below = math.floor(position)
    if below + 1 >= len(ordered):
        return ordered[-1]
    return ordered[below] + (position - below) * (ordered[below + 1] - ordered[below])


def _radical(value: Fraction) -> tuple[str, str]:
    """Simplest radical text of sqrt(value) (value >= 0) and the decimal to 3 places (rounded)."""
    if value < 0:
        raise _refusal("STATISTICS_INPUT_INVALID", "A variance cannot be negative.")
    if value == 0:
        return "0", "0.000"
    num, den = value.numerator, value.denominator
    product = num * den  # sqrt(num/den) = sqrt(num*den) / den
    square, rest, factor = 1, product, 2
    while factor * factor <= rest and factor <= 10**6:
        while rest % (factor * factor) == 0:
            rest //= factor * factor
            square *= factor
        factor += 1
    divisor = math.gcd(square, den)
    outside, under, bottom = square // divisor, rest, den // divisor
    if under == 1:
        text = _fraction_text(Fraction(outside, bottom))
    else:
        top = f"{outside}*sqrt({under})" if outside != 1 else f"sqrt({under})"
        text = top if bottom == 1 else f"{top}/{bottom}"
    with localcontext() as context:
        context.prec = 60
        root = (Decimal(num) / Decimal(den)).sqrt()
        decimal = str(root.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))
    return text, decimal


def _show(value: Fraction) -> str:
    """A fraction as a short decimal when it terminates, else as a fraction."""
    denominator = value.denominator
    for prime in (2, 5):
        while denominator % prime == 0:
            denominator //= prime
    if denominator != 1:
        return _fraction_text(value)
    text = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _join_and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _plain_radical(text: str) -> str:
    return re.sub(r"(\d+)\*sqrt\((\d+)\)", r"\1√\2", text).replace("sqrt(", "√(")


def compute_answer(kind: str, problem: str) -> str:
    """The exact answer text for ``problem``, so the plain door can ask the checker the question it was asked."""
    result = _compute(kind, problem)
    if kind in SD_KINDS:
        text, _ = _radical(result)
        root = _perfect_root(result)
        return _fraction_text(root) if root is not None else f"sqrt({_fraction_text(result)})"
    if isinstance(result, list):
        return json.dumps(_canonical_answer(result), separators=(",", ":"))
    return _fraction_text(result)


def _perfect_root(value: Fraction) -> Fraction | None:
    top, bottom = math.isqrt(value.numerator), math.isqrt(value.denominator)
    return Fraction(top, bottom) if top * top == value.numerator and bottom * bottom == value.denominator else None


def _compute(kind: str, problem: str) -> Fraction | list[Fraction]:
    if kind == "z_score":
        x, mean, sd = _parse_z(problem)[:3]
        return (x - mean) / sd
    return _statistic(kind, _parse_values(problem))


def _parse_z(problem: str) -> tuple[Fraction, Fraction, Fraction, dict[str, str]]:
    raw = _parse_json(problem)
    if not isinstance(raw, dict) or set(raw) != {"x", "mean", "sd"}:
        raise _refusal("STATISTICS_INPUT_INVALID", "Use JSON {\"x\": value, \"mean\": value, \"sd\": value} with exact values.")
    x, mean, sd = (_parse_fraction(raw[name], name) for name in ("x", "mean", "sd"))
    if sd <= 0:
        raise _refusal("STATISTICS_INPUT_INVALID", "A z-score needs a standard deviation greater than 0.")
    return x, mean, sd, {"x": _fraction_text(x), "mean": _fraction_text(mean), "sd": _fraction_text(sd)}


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


def _canonical_core(kind: str, problem: str, answer: str, result: Fraction | list[Fraction], claimed: Fraction | list[Fraction], canonical_problem: Any, details: dict[str, Any] | None = None) -> dict[str, Any]:
    core = {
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
    if kind in SD_KINDS:
        # The computed value is the exact radical; the decimal is a rounded aid, never the checked value.
        core["computed"], core["computed_decimal_3dp_rounded"] = _radical(result)
        core["claimed"] = _radical(claimed)[0]
    if details:
        core["details"] = details
    return core


def _receipt(core: dict[str, Any]) -> dict[str, Any]:
    raw = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return {**core, "receipt_sha256": hashlib.sha256(raw).hexdigest()}


LABELS = {
    "mean": "mean",
    "median": "median",
    "mode": "mode",
    "range": "range",
    "variance": "population variance",
    "sample_variance": "sample variance",
    "standard_deviation": "population standard deviation",
    "sample_standard_deviation": "sample standard deviation",
    "quartiles": "quartiles [Q1, median, Q3]",
    "iqr": "interquartile range",
    "five_number_summary": "five-number summary [min, Q1, median, Q3, max]",
    "outliers": "outliers (1.5 x IQR rule)",
    "z_score": "z-score",
    "binomial_probability": "binomial probability",
}


def _sentence(kind: str, result: Fraction | list[Fraction], claimed: Fraction | list[Fraction], verdict: str, core: dict[str, Any] | None = None) -> str:
    labels = LABELS
    label = labels[kind]
    if kind in SD_KINDS:
        computed = core["computed"] if "sqrt" not in core["computed"] else f"{core['computed']} (about {core['computed_decimal_3dp_rounded']}, rounded)"
        return f"True — {label} = {computed}" if verdict == "STATISTICS_TRUE" else f"False — {label} = {computed}, not {core['claimed']}"
    computed = json.dumps(_canonical_answer(result), separators=(",", ":")) if isinstance(result, list) else _fraction_text(result)
    expected = json.dumps(_canonical_answer(claimed), separators=(",", ":")) if isinstance(claimed, list) else _fraction_text(claimed)
    return f"True — {label} = {computed}" if verdict == "STATISTICS_TRUE" else f"False — {label} = {computed}, not {expected}"


def check_statistics(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("STATISTICS_KIND_UNSUPPORTED", f"Use {KIND_NAMES}.")
    details: dict[str, Any] | None = None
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
    elif kind == "z_score":
        x, mean, sd, canonical_z = _parse_z(problem)
        claimed = _parse_answer(answer, kind)
        if isinstance(claimed, list):
            raise _refusal("STATISTICS_INPUT_INVALID", "The z-score answer must be one exact number.")
        result = (x - mean) / sd
        display_problem = json.dumps(canonical_z, separators=(",", ":"), ensure_ascii=True)
        worked = [f"Subtracted the mean {_fraction_text(mean)} from {_fraction_text(x)} to get {_fraction_text(x - mean)}.", f"Divided by the standard deviation {_fraction_text(sd)} to get {_fraction_text(result)}."]
    else:
        values = _parse_values(problem)
        claimed = _parse_answer(answer, kind)
        result = _statistic(kind, values)
        display_problem = _json_input(values)
        ordered = sorted(values)
        if kind in {"quartiles", "iqr", "five_number_summary", "outliers"}:
            q1, q2, q3 = _quartiles(ordered)
            lower, upper = _fences(q1, q3)
            details = {
                "method": QUARTILE_METHOD,
                "q1": _fraction_text(q1), "median": _fraction_text(q2), "q3": _fraction_text(q3), "iqr": _fraction_text(q3 - q1),
                "other_convention": {
                    "name": "linear interpolation (Excel QUARTILE.INC, NumPy default)",
                    "q1": _fraction_text(_interpolated(ordered, Fraction(1, 4))),
                    "q3": _fraction_text(_interpolated(ordered, Fraction(3, 4))),
                },
                "note": "Other quartile conventions give other values.",
            }
            if kind == "outliers":
                details["lower_fence"], details["upper_fence"] = _fraction_text(lower), _fraction_text(upper)
        if kind in SD_KINDS or kind in {"variance", "sample_variance"}:
            details = {"divisor": "n" if kind in {"variance", "standard_deviation"} else "n - 1", "n": len(values)} if kind != "variance" else None
        if kind in {"quartiles", "iqr", "five_number_summary", "outliers"}:
            worked = [
                f"Sorted the values exactly: {_json_input(ordered)}.",
                f"Quartiles by the median-of-halves method: Q1 = {_fraction_text(q1)}, median = {_fraction_text(q2)}, Q3 = {_fraction_text(q3)}.",
                f"Interquartile range = Q3 - Q1 = {_fraction_text(q3 - q1)}.",
            ]
            if kind == "outliers":
                worked.append(f"Fences Q1 - 1.5 IQR = {_fraction_text(lower)} and Q3 + 1.5 IQR = {_fraction_text(upper)}; values strictly outside them are outliers.")
        elif kind in SD_KINDS or kind == "sample_variance":
            divisor = len(values) if kind == "standard_deviation" else len(values) - 1
            worked = [f"Computed the exact mean {_fraction_text(sum(values, Fraction(0)) / len(values))}.", f"Summed the squared deviations and divided by {divisor} to get the variance {_fraction_text(result)}.", "A standard deviation is the exact square root of that variance." if kind in SD_KINDS else "This is the sample variance."]
        elif kind == "mean":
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
    core = _canonical_core(kind, display_problem, answer, result, claimed, canonical_problem if kind == "binomial_probability" else json.loads(display_problem), details)
    receipt = _receipt(core)
    verdict = core["verdict"]
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": _sentence(kind, result, claimed, verdict, core),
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


def _display_list(receipt: dict[str, Any]) -> str:
    problem = receipt["canonical_problem"]
    return ", ".join(_show(Fraction(item)) for item in problem) if isinstance(problem, list) else json.dumps(problem)


def _shown(value: Any) -> str:
    return _show(Fraction(value))


def plain_sentence(receipt: dict[str, Any], target: str | None = None) -> str:
    """The one human-facing sentence for a plain-question statistics receipt (exact values; decimals are labelled)."""
    kind = receipt["kind"]
    computed = receipt["computed"]
    details = receipt.get("details") or {}
    values = _display_list(receipt) if kind != "z_score" else ""
    method = "median-of-halves method, as on TI-83/84 calculators and in most US textbooks"
    other = details.get("other_convention") or {}
    contrast = ""
    if other:
        q1, q3 = _shown(other["q1"]), _shown(other["q3"])
        contrast = f"; other conventions give other values, for example linear interpolation gives Q1 = {q1}, Q3 = {q3}"
    if kind == "mode":
        shown = _join_and([_shown(item) for item in computed])
        if len(computed) > 1 and len(computed) == len(receipt["canonical_problem"]):
            return (f"Mode of {values}: every value appears once. Most classes say there is no mode; "
                    f"under the 'most frequent value' definition, all {len(computed)} tie ({shown}).")
        return f"Mode of {values} = {shown}" + (" (a tie, so there are several modes)" if len(computed) > 1 else "")
    if kind in {"median", "range", "mean", "iqr", "variance", "sample_variance"}:
        name = {"variance": "Population variance", "sample_variance": "Sample variance", "iqr": "IQR"}.get(kind, kind.capitalize())
        text = f"{name} of {values} = {_shown(computed)}"
        if kind == "iqr":
            text += f" (Q1 = {_shown(details['q1'])}, Q3 = {_shown(details['q3'])}; {method}{contrast})"
        return text
    if kind in SD_KINDS:
        label = "Population standard deviation σ" if kind == "standard_deviation" else "Sample standard deviation s"
        radical = _plain_radical(computed)
        tail = "" if "sqrt" not in computed else f" ≈ {receipt['computed_decimal_3dp_rounded']} (rounded to 3 places)"
        return f"{label} of {values} = {radical}{tail}"
    if kind == "quartiles":
        q1, q2, q3 = (_shown(item) for item in computed)
        return f"Quartiles of {values}: Q1 = {q1}, median = {q2}, Q3 = {q3} ({method}{contrast})"
    if kind == "five_number_summary":
        low, q1, q2, q3, high = (_shown(item) for item in computed)
        return f"Five-number summary of {values}: min {low}, Q1 {q1}, median {q2}, Q3 {q3}, max {high} ({method}{contrast})"
    if kind == "outliers":
        fences = f"Q1 = {_shown(details['q1'])}, Q3 = {_shown(details['q3'])}, IQR = {_shown(details['iqr'])}; the 1.5 × IQR fences are {_shown(details['lower_fence'])} and {_shown(details['upper_fence'])}"
        if target is not None:
            found = Fraction(target) in {Fraction(item) for item in computed}
            verdict = "Yes" if found else "No"
            verb = "is" if found else "is not"
            return f"{verdict} — {_shown(target)} {verb} an outlier in {values} ({fences}; {method})"
        shown = "none" if not computed else ", ".join(_shown(item) for item in computed)
        return f"Outliers in {values} by the 1.5 × IQR rule: {shown} ({fences}; {method})"
    if kind == "z_score":
        problem = receipt["canonical_problem"]
        return f"z = ({_shown(problem['x'])} − {_shown(problem['mean'])}) / {_shown(problem['sd'])} = {_shown(computed)}"
    return str(receipt.get("computed"))


def both_sentence(population: dict[str, Any], sample: dict[str, Any] | None, noun: str) -> str:
    """Say both the population and the sample figure when the question did not say which one."""
    pop = plain_sentence(population)
    if sample is None:
        return f"{pop}. A sample {noun} needs at least 2 values, so only the population figure applies here."
    values = _display_list(population)
    if noun == "variance":
        first, second = _shown(population["computed"]), _shown(sample["computed"])
        return (f"Variance of {values}: population σ² = {first}; sample s² = {second}. "
                "Some classes use one and some the other, so both are shown; say which one your class uses.")
    first = _plain_radical(population["computed"])
    second = _plain_radical(sample["computed"])
    second_tail = "" if "sqrt" not in sample["computed"] else f" ≈ {sample['computed_decimal_3dp_rounded']} (rounded to 3 places)"
    first_tail = "" if "sqrt" not in population["computed"] else f" ≈ {population['computed_decimal_3dp_rounded']} (rounded to 3 places)"
    return (f"Standard deviation of {values}: population σ = {first}{first_tail}; sample s = {second}{second_tail}. "
            "Some classes use one and some the other, so both are shown; say which one your class uses.")


def _rounded_form(receipt: dict[str, Any], claimed: str) -> bool:
    """True when ``claimed`` is a decimal that is the exact answer rounded to the places it shows."""
    match = re.fullmatch(r"\s*[+-]?\d*\.(\d+)\s*", claimed)
    if not match:
        return False
    places = len(match.group(1))
    computed = receipt["computed"]
    if isinstance(computed, str) and "sqrt" in computed:
        return places == 3 and claimed.strip().lstrip("+") == receipt["computed_decimal_3dp_rounded"]
    try:
        exact = Fraction(computed)
        value = Fraction(claimed.strip())
    except (TypeError, ValueError, ZeroDivisionError):
        return False
    scale = Fraction(10) ** places
    return exact != value and math.floor(exact * scale + Fraction(1, 2)) == value * scale


def claim_sentence(receipt: dict[str, Any], claimed: str) -> str:
    """Yes or no for a claimed value of one statistic, with the exact answer shown."""
    base = plain_sentence(receipt)
    shown = claimed.strip().lstrip("+")
    if receipt["verdict"] == "STATISTICS_TRUE":
        return f"Yes — {shown} is right. {base}"
    label = LABELS[receipt["kind"]]
    if _rounded_form(receipt, claimed):
        return f"No, not as an exact value — {shown} is the {label} rounded, not equal to it. {base}"
    return f"No — {shown} is not the {label}. {base}"

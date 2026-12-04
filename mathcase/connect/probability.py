"""A small exact probability case for fair Bernoulli trials."""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from mathcase.connect import projection


CASE_ID = "finite-binomial-probability"
SCHEMA = "mathcase-binomial-probability-v1"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact probability of exactly k successes in n independent fair Bernoulli trials. "
    "The result is a finite calculation under the stated model, not a claim about an observed process."
)
ASSUMPTIONS = [
    "There are n independent trials.",
    "Each trial has success probability 1/2.",
    "k is an integer with 0 <= k <= n.",
    "The supplied expected fraction is compared after exact reduction.",
]
_DECIMAL = re.compile(r"[0-9]{1,9}\Z")


def _integer(value: Any, name: str, *, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > maximum:
        raise projection.ConnectRefusal("PROBABILITY_INPUT_INVALID", f"{name} must be an integer in [0, {maximum}].")
    return value


def _positive_decimal(value: Any, name: str) -> int:
    if not isinstance(value, str) or not _DECIMAL.fullmatch(value) or int(value) <= 0:
        raise projection.ConnectRefusal("PROBABILITY_INPUT_INVALID", f"{name} must be a positive decimal string.")
    return int(value)


def _fraction(numerator: int, denominator: int) -> tuple[int, int]:
    divisor = math.gcd(numerator, denominator)
    return numerator // divisor, denominator // divisor


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _catalog_data() -> dict[str, Any]:
    return {
        "case_id": CASE_ID,
        "claim": "For fair independent trials, compute P(exactly k successes in n trials).",
        "scope": SCOPE,
        "assumptions": ASSUMPTIONS,
        "domain": "finite probability over {success, failure}^n",
        "example_input": {"n": 4, "k": 2, "expected_numerator": "3", "expected_denominator": "8"},
        "citation": "https://en.wikipedia.org/wiki/Binomial_distribution",
        "board_url": BOARD_URL,
    }


def find_case(question: str) -> dict[str, Any]:
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use a question of 1 to 500 characters.")
    lowered = question.casefold()
    matches: list[dict[str, str]] = []
    exact_fair_count = (
        ("fair" in lowered and re.search(r"\b(exactly|precisely)\b", lowered)
         and re.search(r"\b(success|successes|head|heads)\b", lowered)
         and re.search(r"\b(trial|trials|flip|flips)\b", lowered))
        or re.search(r"\b[0-9]+\s+independent\s+fair\s+coin\s+flips?\b", lowered)
    )
    if CASE_ID in lowered or exact_fair_count:
        matches.append({"case_id": CASE_ID, "title": "Exact probability for fair trials", "tool": "mathcase_check_case"})
    return projection.envelope({"matches": matches}, sources=["mathcase/connect/probability.py"])


def get_evidence(case_id: str) -> dict[str, Any]:
    if case_id != CASE_ID:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", f"Use the public case ID {CASE_ID}.")
    return projection.envelope(_catalog_data(), sources=["mathcase/connect/probability.py"])


def _evaluate(inputs: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(inputs, dict) or set(inputs) != {"n", "k", "expected_numerator", "expected_denominator"}:
        raise projection.ConnectRefusal("PROBABILITY_INPUT_INVALID", "Supply n, k, expected_numerator, and expected_denominator.")
    n = _integer(inputs["n"], "n", maximum=200)
    k = _integer(inputs["k"], "k", maximum=n)
    expected_num = _positive_decimal(inputs["expected_numerator"], "expected_numerator")
    expected_den = _positive_decimal(inputs["expected_denominator"], "expected_denominator")
    numerator, denominator = _fraction(math.comb(n, k), 2**n)
    expected = _fraction(expected_num, expected_den)
    verdict = "PROBABILITY_VERIFIED" if (numerator, denominator) == expected else "PROBABILITY_FALSE"
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "input": {"n": n, "k": k, "expected_numerator": str(expected_num), "expected_denominator": str(expected_den)},
        "exact_probability": {"numerator": str(numerator), "denominator": str(denominator)},
        "expected_probability": {"numerator": str(expected[0]), "denominator": str(expected[1])},
        "verdict": verdict,
        "assumptions": ASSUMPTIONS,
        "scope": SCOPE,
        "verification_kind": "exact integer binomial coefficient and rational reduction",
    }
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def check(inputs: dict[str, Any]) -> dict[str, Any]:
    receipt = _evaluate(inputs)
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "verdict": receipt["verdict"],
            "statement": "P(exactly k successes in n independent fair trials) = C(n,k) / 2^n.",
            "scope": SCOPE,
            "assumptions": ASSUMPTIONS,
            "exact_probability": receipt["exact_probability"],
            "receipt": receipt,
            "board_url": BOARD_URL,
            "model_note": "This is an exact consequence of the finite fair-trial model; it is not an empirical frequency claim.",
        },
        sources=["mathcase/connect/probability.py"],
    )


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    expected = _evaluate(packet.get("input"))
    if _canonical(packet) != _canonical(expected):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved probability receipt differs from exact recomputation.")
    return projection.envelope(
        {"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE},
        sources=["mathcase/connect/probability.py"],
    )

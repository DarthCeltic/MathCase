"""The public fraction case and portable receipts for supplied identities."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from typing import Any

from mathcase.connect import projection


CASE_ID = "egyptian-fractions"
SCHEMA = "mathcase-fraction-identity-v1"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
CATALOG_PATH = "research/public-question-catalog-v1/catalog.json"
CATALOG_URL = (
    "https://github.com/DarthCeltic/MathCase/blob/"
    "a3152dc2cde6325b4b983af8d4cd64ed59310b65/" + CATALOG_PATH
)
CITATION_URL = (
    "https://github.com/DarthCeltic/MathCase/blob/"
    "a3152dc2cde6325b4b983af8d4cd64ed59310b65/CITATION.cff"
)
SCOPE = "Checks one supplied identity with n ≥ 2 and three distinct positive denominators."
DECIMAL = re.compile(r"[1-9][0-9]{0,79}")


def _catalog_case() -> dict[str, Any]:
    try:
        catalog = json.loads((projection.PROJECT_ROOT / CATALOG_PATH).read_text(encoding="utf-8"))
        return next(case for case in catalog["questions"] if case["id"] == CASE_ID)
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as error:
        raise projection.ConnectRefusal(
            "FRACTION_CASE_UNAVAILABLE", "The public fraction case could not be read."
        ) from error


def find_case(question: str) -> dict[str, Any]:
    """Find the supported case using the public catalog keywords."""
    if not question.strip() or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use a question of 1 to 500 characters.")
    query = question.casefold()
    case = _catalog_case()
    matches = CASE_ID in query or bool(re.search(r"\b4\s*/\s*(?:[0-9]+|n)\b", query)) or any(
        re.search(r"\b" + re.escape(word.casefold()) + r"\b", query) for word in case["keywords"]
    )
    data: dict[str, Any] = {"matches": []}
    if matches:
        data["matches"].append(
            {"case_id": CASE_ID, "title": case["title"], "tool": "mathcase_check_fraction"}
        )
    return projection.envelope(data, sources=[CATALOG_URL])


def get_evidence(case_id: str) -> dict[str, Any]:
    """Return the fraction case, its evidence limits, and a known worked example."""
    if case_id != CASE_ID:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", "Use the public case ID egyptian-fractions.")
    case = _catalog_case()
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "claim": case["question"],
            "status": case["status"],
            "scope": SCOPE,
            "catalog_evidence": case["evidence"],
            "example_input": {"n": "157", "denominators": ["40", "2094", "6575160"]},
            "citation": CITATION_URL,
        },
        sources=[CATALOG_URL, CITATION_URL],
    )


def _positive_decimal(value: str) -> int:
    if not isinstance(value, str) or not DECIMAL.fullmatch(value):
        raise projection.ConnectRefusal(
            "FRACTION_INPUT_INVALID", "Use positive decimal strings with 1 to 80 digits."
        )
    return int(value)


def _encode(obj: dict[str, Any]) -> bytes:
    return json.dumps(obj, separators=(",", ":")).encode("utf-8")


def check_fraction(n: str, denominators: list[str]) -> dict[str, Any]:
    """Check 4/n against three supplied unit fractions by cross-multiplication."""
    target = _positive_decimal(n)
    if target < 2 or len(denominators) != 3:
        raise projection.ConnectRefusal(
            "FRACTION_INPUT_INVALID", "Use n of at least 2 and exactly three denominators."
        )
    x, y, z = sorted(_positive_decimal(value) for value in denominators)
    if not x < y < z:
        raise projection.ConnectRefusal("FRACTION_INPUT_INVALID", "The three denominators must be distinct.")
    left = 4 * x * y * z
    right = target * (x * y + x * z + y * z)
    verdict = "IDENTITY_VERIFIED" if left == right else "IDENTITY_FALSE"
    core = {"schema": SCHEMA, "n": n, "denominators": [str(x), str(y), str(z)], "verdict": verdict}
    receipt = {**core, "receipt_sha256": hashlib.sha256(_encode(core)).hexdigest()}
    fragment = base64.urlsafe_b64encode(_encode(receipt)).rstrip(b"=").decode("ascii")
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "statement": f"4/{n} = 1/{x} + 1/{y} + 1/{z}",
            "verdict": verdict,
            "cross_products": {"left": str(left), "right": str(right)},
            "scope": SCOPE,
            "receipt": receipt,
            "board_url": BOARD_URL + "#fraction-receipt=" + fragment,
        },
        sources=[CATALOG_URL],
    )

"""The public coordinate-midpoint case and its portable exact receipts.

This module deliberately mirrors the integer calculation used by the public
midpoint board.  It does not start Lean and it does not claim that one integer
input is a new proof of the general real-coordinate theorem.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from typing import Any

from mathcase.connect import projection


CASE_ID = "right-triangle-midpoint"
SCHEMA = "mathcase-coordinate-midpoint-receipt-v1"
CHECKER_VERSION = "mathcase-coordinate-midpoint-case-v1"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/midpoint.html"
LIMIT = 1_000_000
SOURCE_URL = (
    "https://github.com/DarthCeltic/MathCase/blob/"
    "94d1f2cb9c7768df31e0766f5ef986cd5b270da9/"
    "reproduction/coordinate-right-triangle-midpoint-general-v1/GeometryGeneral.lean"
)
SOURCE_SHA256 = "5c681f34857d51e38e23f8de86aeea29a38eb685c20a5d692d09ff32cf8e0261"
CATALOG_PATH = "research/public-question-catalog-v1/catalog.json"
CATALOG_URL = (
    "https://github.com/DarthCeltic/MathCase/blob/"
    "6a0495e3f9f043e75c63a33d018e5c63a27e3962/" + CATALOG_PATH
)
SCOPE = (
    "Checks one supplied integer-coordinate triangle exactly; the pinned theorem "
    "covers perpendicular real-coordinate vectors, while this tool evaluates only "
    "the stated integer input."
)
def _catalog_case() -> dict[str, Any]:
    try:
        catalog = json.loads(
            (projection.PROJECT_ROOT / CATALOG_PATH).read_text(encoding="utf-8")
        )
        return next(case for case in catalog["questions"] if case["id"] == CASE_ID)
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as error:
        raise projection.ConnectRefusal(
            "MIDPOINT_CASE_UNAVAILABLE", "The public midpoint case could not be read."
        ) from error


def find_case(question: str) -> dict[str, Any]:
    """Find the public right-triangle midpoint case from a short question."""
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use a question of 1 to 500 characters.")
    case = _catalog_case()
    query = question.casefold()
    matches = CASE_ID in query or any(
        re.search(r"\b" + re.escape(word.casefold()) + r"\b", query)
        for word in case["keywords"]
    )
    data: dict[str, Any] = {"matches": []}
    if matches:
        data["matches"].append(
            {"case_id": CASE_ID, "title": case["title"], "tool": "mathcase_check_midpoint"}
        )
    return projection.envelope(data, sources=[CATALOG_URL])


def get_evidence(case_id: str) -> dict[str, Any]:
    """Return the public claim, scope, example, and pinned theorem source."""
    if case_id != CASE_ID:
        raise projection.ConnectRefusal(
            "CASE_NOT_FOUND", "Use the public case ID right-triangle-midpoint."
        )
    case = _catalog_case()
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "claim": case["question"],
            "status": case["status"],
            "scope": SCOPE,
            "catalog_evidence": case["evidence"],
            "example_input": {"A": [0, 0], "B": [1, 0], "C": [0, 2]},
            "citation": SOURCE_URL,
            "checker_version": CHECKER_VERSION,
            "board_url": BOARD_URL,
        },
        sources=[CATALOG_URL, SOURCE_URL],
    )


def _point(name: str, value: Any) -> tuple[int, int]:
    if (
        not isinstance(value, list)
        or len(value) != 2
        or any(isinstance(item, bool) or not isinstance(item, int) for item in value)
        or any(item < -LIMIT or item > LIMIT for item in value)
    ):
        raise projection.ConnectRefusal(
            "MIDPOINT_INPUT_INVALID",
            f"{name} must be a two-item integer coordinate in [-{LIMIT}, {LIMIT}].",
        )
    return value[0], value[1]


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def _board_url(receipt: dict[str, Any]) -> str:
    token = base64.urlsafe_b64encode(
        json.dumps(receipt, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).rstrip(b"=").decode("ascii")
    return BOARD_URL + "#midpoint-receipt=" + token


def _receipt_for(A: tuple[int, int], B: tuple[int, int], C: tuple[int, int]) -> dict[str, Any]:
    ax, ay = A
    bx, by = B
    cx, cy = C
    ux, uy = bx - ax, by - ay
    vx, vy = cx - ax, cy - ay
    dot = ux * vx + uy * vy
    midpoint_twice = [bx + cx, by + cy]
    doubled_points = [[2 * ax, 2 * ay], [2 * bx, 2 * by], [2 * cx, 2 * cy]]
    four_squared_distances = [
        (midpoint_twice[0] - x) ** 2 + (midpoint_twice[1] - y) ** 2
        for x, y in doubled_points
    ]
    equal = all(value == four_squared_distances[0] for value in four_squared_distances)
    computed = {
        "dot_product": str(dot),
        "midpoint_twice": [str(value) for value in midpoint_twice],
        "four_squared_distances": [str(value) for value in four_squared_distances],
        "equal_squared_distances": equal,
        "residual_identity": str(four_squared_distances[0] - four_squared_distances[1]),
    }
    status = "RIGHT_ANGLE_EQUAL_DISTANCES" if dot == 0 and equal else "NOT_RIGHT_ANGLE"
    core: dict[str, Any] = {
        "schema_version": SCHEMA,
        "checker_version": CHECKER_VERSION,
        "theorem": {
            "source_url": SOURCE_URL,
            "source_sha256": SOURCE_SHA256,
            "scope": "general real-coordinate theorem; this page evaluates integer-coordinate examples exactly",
        },
        "input": {"A": list(A), "B": list(B), "C": list(C)},
        "computed": computed,
        "status": status,
        "verification_kind": "exact integer arithmetic; no Lean process run",
    }
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def check_midpoint(A: list[int], B: list[int], C: list[int]) -> dict[str, Any]:
    """Check one integer-coordinate midpoint case and return its exact receipt."""
    point_a = _point("A", A)
    point_b = _point("B", B)
    point_c = _point("C", C)
    receipt = _receipt_for(point_a, point_b, point_c)
    status = receipt["status"]
    if status == "RIGHT_ANGLE_EQUAL_DISTANCES":
        message = "The vectors are perpendicular, and the midpoint is equally far from all three corners."
    else:
        message = "The two vectors are not perpendicular, so the right-triangle theorem does not apply to this input."
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "statement": "The midpoint of BC is equally far from A, B, and C when (B-A)·(C-A)=0.",
            "status": status,
            "message": message,
            "computed": receipt["computed"],
            "scope": SCOPE,
            "receipt": receipt,
            "board_url": _board_url(receipt),
            "receipt_replay": "Save the receipt, then load it on the midpoint board; Check this case recomputes the arithmetic.",
        },
        sources=[SOURCE_URL, CATALOG_URL],
    )

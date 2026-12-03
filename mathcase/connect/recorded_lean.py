"""Expose a pinned, recorded Lean proof trace through the case catalog."""

import hashlib
import json
from pathlib import Path
import re
from typing import Any

from mathcase.connect import projection


CASE_ID = "r0b-nat-add-assoc-v1"
TITLE = "Read Lean's goal trace for associativity of natural-number addition"
AVAILABILITY = "saved-lean-goal-trace"
ARTIFACT_REVISION = "c119a1eaf85cfd5014f5428f1410e35c8ff75e8e"
RECEIPT_SHA256 = "e9cd72f6f0bce61735fde6a2c32c1ad2ab1ebe4206406fb9ded0a4068079e829"
PACKET_PATH = "proofs/r0b/teaching-trace-v1"
RECEIPT = Path(__file__).resolve().parents[2] / PACKET_PATH / "trace-receipt.json"
PACKAGE_URL = f"https://github.com/DarthCeltic/MathCase/tree/{ARTIFACT_REVISION}/{PACKET_PATH}"
SOURCE_URL = "https://github.com/DarthCeltic/MathCase/blob/17004de20cde4cb3727400745cb41c8e72e932bf/proofs/r0b/MathCaseR0b.lean"


def matches(question: str) -> bool:
    query = question.casefold()
    return bool(CASE_ID in query or re.search(r"\b(?:nat\.add_assoc|mathcasenataddassoc)\b", query)
                or ("natural" in query and "addition" in query and "associativ" in query))


def discovery_row() -> dict[str, str]:
    return {"case_id": CASE_ID, "title": TITLE, "tool": "mathcase_get_evidence", "availability": AVAILABILITY,
            "reason": "Read saved compiler goal states for this exact public proof. The package has a local Lean replay."}


def get_evidence() -> dict[str, Any]:
    try:
        raw = RECEIPT.read_bytes()
        if hashlib.sha256(raw).hexdigest() != RECEIPT_SHA256:
            raise ValueError("pinned digest disagrees")
        receipt = json.loads(raw)
    except (OSError, ValueError) as error:
        raise projection.ConnectRefusal("LEAN_TRACE_UNAVAILABLE", "The pinned Lean trace receipt is missing or has changed.") from error

    return projection.envelope({
        "case_id": CASE_ID,
        "title": TITLE,
        "availability": AVAILABILITY,
        "execution_status": "SAVED_RECORD_READ",
        "lean_status": "NOT_RUN_ON_HOST",
        "recorded_theorem": "mathcaseNatAddAssoc",
        "recorded_statement": "(n m k : Nat) : (n + m) + k = n + (m + k)",
        "evidence_revision": ARTIFACT_REVISION,
        "receipt_file_sha256": RECEIPT_SHA256,
        "trace_receipt": receipt,
        "replay_command": f"python -I -B {PACKET_PATH}/replay.py --lean /path/to/pinned/lean",
        "scope": "Recorded goal states, compiler results and a rejected rewrite control for the exact pinned R0b proof. A fresh replay requires the pinned local compiler.",
    }, sources=[PACKAGE_URL, SOURCE_URL])

"""Read a tiny SHA-pinned allowlist of public saved research records."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

from mathcase.connect import projection


ALLOWLIST = Path(__file__).resolve().parents[2] / "research" / "public-mcp-evidence-v1" / "allowlist.json"
ALLOWLIST_SHA256 = "e8a73b693f5393a76c8d4786eff72cd1460109488ecfd4a91b4e26d855f13e40"
ALLOWED_IDS = {"ramsey-r66-paley101-v1", "prime-sqrt2-source-replay-v1", "ising-fixed-density-log-concavity-v1"}
SOURCE = "research/public-mcp-evidence-v1/allowlist.json"


def _records() -> dict[str, dict[str, Any]]:
    try:
        raw = ALLOWLIST.read_bytes()
        if hashlib.sha256(raw).hexdigest() != ALLOWLIST_SHA256:
            raise ValueError("allowlist digest differs")
        document = json.loads(raw)
        if document.get("schema") != "mathcase-mcp-research-evidence-allowlist-v1":
            raise ValueError("allowlist schema differs")
        rows = document.get("entries")
        if not isinstance(rows, list) or {row.get("package_id") for row in rows} != ALLOWED_IDS:
            raise ValueError("allowlist entries differ")
        return {row["package_id"]: row for row in rows}
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
        raise projection.ConnectRefusal("RESEARCH_EVIDENCE_UNAVAILABLE", "The pinned research evidence allowlist is missing or changed.") from error


def _readme_url(row: dict[str, Any]) -> str:
    source = row["source"]
    repo = source["repository"]
    rev = source["revision"]
    path = source["readme"]
    return f"https://github.com/{repo}/blob/{rev}/{path}"


def find_case(question: str) -> dict[str, Any]:
    if not isinstance(question, str) or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use at most 500 characters.")
    q = question.casefold()
    rows = _records()
    matches = []
    r66 = re.search(r"r\s*\(?\s*6\s*,\s*6\s*\)?", q)
    named_paley = "ramsey" in q and re.search(r"paley|101[- ]vertex|102", q)
    pinned_lower_bound = r66 and re.search(r"101[- ]vertex|102", q)
    if "ramsey-r66-paley101-v1" in q or named_paley or pinned_lower_bound:
        row = rows["ramsey-r66-paley101-v1"]
        matches.append({"case_id": row["package_id"], "title": row["title"], "tool": "mathcase_get_evidence",
                        "availability": "package-replay", "reason": row["claim_boundary"]})
    if "ising-fixed-density-log-concavity-v1" in q or ("fixed-density" in q and "ising" in q and "log-concav" in q):
        row = rows["ising-fixed-density-log-concavity-v1"]
        matches.append({"case_id": row["package_id"], "title": row["title"], "tool": "mathcase_get_evidence",
                        "availability": "package-replay", "reason": row["claim_boundary"]})
    if "prime-sqrt2-source-replay-v1" in q or (re.search(r"(?:√\s*2|sqrt\s*\(?\s*2\)?|square root of 2)", q) and re.search(r"\b(rational|irrational)\b", q)):
        row = rows["prime-sqrt2-source-replay-v1"]
        matches.append({"case_id": row["package_id"], "title": row["title"], "tool": "mathcase_get_evidence",
                        "availability": "package-replay", "reason": row["claim_boundary"]})
    return projection.envelope({"matches": matches}, sources=[SOURCE])


def listed_evidence() -> list[dict[str, str]]:
    rows = _records()
    return [{"case_id": key, "title": row["title"], "tool": "mathcase_get_evidence",
             "availability": "package-replay", "reason": row["claim_boundary"]}
            for key, row in rows.items()]


def get_evidence(case_id: str) -> dict[str, Any]:
    try:
        row = _records()[case_id]
    except KeyError as error:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", "This ID is not in the pinned research evidence allowlist.") from error
    source = row["source"]
    receipt = row.get("receipt_format", {})
    data = {
        "case_id": case_id,
        "title": row["title"],
        "availability": "package-replay",
        "execution_status": "SAVED_PACKAGE_RECORD",
        "checker_status": "NOT_EXECUTED_BY_HOSTED_SERVICE",
        "fresh_compilation_status": "NOT_RUN",
        "lean_status": "NOT_RUN_ON_HOST",
        "evidence_class": row.get("evidence_class", []),
        "scope": row["claim_boundary"],
        "source_repository": source["repository"],
        "source_revision": source["revision"],
        "source_readme": _readme_url(row),
        "source_license_note": source.get("license", "Not stated in the pinned record."),
        "toolchain": row.get("toolchain", {}),
        "receipt_schema": receipt.get("schema"),
        "receipt_kind": receipt.get("kind"),
        "native_receipts": receipt.get("native_receipts", []),
        "replay_command": receipt.get("verification_command", row.get("command", [])),
        "bridge_registry_revision": _records_registry_revision(),
        "boundary": "This is allowlisted package evidence and replay metadata. The hosted service does not run the package command or claim a fresh Lean compile.",
        "registry_label_note": "evidence_class is copied verbatim from the pinned bridge record; it is provenance metadata, not a live execution status.",
    }
    return projection.envelope(data, sources=[SOURCE, data["source_readme"]])


def _records_registry_revision() -> str:
    try:
        document = json.loads(ALLOWLIST.read_bytes())
        return document["registry_revision"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise projection.ConnectRefusal("RESEARCH_EVIDENCE_UNAVAILABLE", "The pinned registry revision could not be read.") from error

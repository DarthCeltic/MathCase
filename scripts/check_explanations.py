"""Audit the evidence contract exposed by every live connector.

This is deliberately narrower than a prose or literature review.  It checks
that a live result has a declared scope, claim/check boundary, source locator,
and a receipt which the catalog can replay.  Saved package records are not
included here and are never upgraded to live checks by this audit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "mathcase-explanation-audit-v1"
RECEIPT_DIGEST = re.compile(r"^[0-9a-f]{64}$")
REPLAY_VERDICT = "RECEIPT_VERIFIED"


class ExplanationAuditError(RuntimeError):
    """A live connector failed the minimum explanation evidence contract."""


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _sources(evidence: dict[str, Any], result: dict[str, Any]) -> list[str]:
    data = evidence.get("data") if isinstance(evidence.get("data"), dict) else {}
    declared: list[Any] = []
    declared.extend(evidence.get("sources", []))
    declared.extend(result.get("sources", []))
    declared.extend(data.get(key) for key in ("citation", "source"))
    unique = {item.strip() for item in declared if isinstance(item, str) and item.strip()}
    return sorted(unique)


def _receipt_schema(receipt: dict[str, Any]) -> str:
    for key in ("schema", "schema_version", "checker_version"):
        value = receipt.get(key)
        if isinstance(value, str) and value:
            return value
    raise ExplanationAuditError("receipt has no schema/version identifier")


def _result_field(data: dict[str, Any]) -> tuple[str, Any]:
    for key in ("verdict", "status"):
        if key in data and isinstance(data[key], (str, bool, int, float)):
            return key, data[key]
    raise ExplanationAuditError("checker result has no verdict or status field")


def _audit_row(catalog: Any, match: dict[str, Any]) -> dict[str, Any]:
    case_id = match.get("case_id")
    if not isinstance(case_id, str) or not case_id:
        raise ExplanationAuditError("live catalog row has no case_id")
    evidence = catalog.get_evidence(case_id)
    evidence_data = evidence.get("data")
    if not isinstance(evidence_data, dict):
        raise ExplanationAuditError(f"{case_id}: evidence data is not an object")
    scope = evidence_data.get("scope")
    if not isinstance(scope, str) or not scope.strip():
        raise ExplanationAuditError(f"{case_id}: evidence scope is missing")
    claim_class = evidence_data.get("claim_class")
    check_class = evidence_data.get("check_class")
    if not isinstance(claim_class, str) or not claim_class.strip():
        raise ExplanationAuditError(f"{case_id}: claim_class is missing")
    if not isinstance(check_class, str) or not check_class.strip():
        raise ExplanationAuditError(f"{case_id}: check_class is missing")
    example_input = evidence_data.get("example_input")
    if not isinstance(example_input, dict):
        raise ExplanationAuditError(f"{case_id}: example_input is missing")

    result = catalog.check_case(case_id, example_input)
    result_data = result.get("data")
    if not isinstance(result_data, dict):
        raise ExplanationAuditError(f"{case_id}: checker data is not an object")
    receipt = result_data.get("receipt")
    if not isinstance(receipt, dict):
        raise ExplanationAuditError(f"{case_id}: checker returned no receipt")
    digest = receipt.get("receipt_sha256")
    if not isinstance(digest, str) or not RECEIPT_DIGEST.fullmatch(digest):
        raise ExplanationAuditError(f"{case_id}: receipt_sha256 is not a lowercase SHA-256 digest")
    replay = catalog.replay(receipt)
    replay_data = replay.get("data") if isinstance(replay, dict) else None
    verdict_key, verdict = _result_field(result_data)
    expected_replay = (
        "REGISTERED_REPLAY_MATCH"
        if verdict == "REGISTERED_REPLAY_PASS"
        else REPLAY_VERDICT
    )
    replay_marker = replay_data.get("verdict") if isinstance(replay_data, dict) else None
    if replay_marker is None and isinstance(replay_data, dict):
        replay_marker = replay_data.get("status")
    if replay_marker != expected_replay:
        raise ExplanationAuditError(f"{case_id}: receipt did not replay as {expected_replay}")
    locators = _sources(evidence, result)
    if not locators:
        raise ExplanationAuditError(f"{case_id}: no source locator was declared")
    assumptions = evidence_data.get("assumptions")
    receipt_digest = digest
    receipt_digest_kind = "receipt_sha256"
    if verdict == "REGISTERED_REPLAY_PASS":
        # Registered replay envelopes include a measured elapsed_seconds field.
        # Keep this audit reproducible without mislabeling a normalized digest
        # as the packet's own receipt hash.
        stable_core = {
            key: value
            for key, value in receipt.items()
            if key not in {"receipt_sha256", "elapsed_seconds"}
        }
        receipt_digest = hashlib.sha256(_canonical(stable_core)).hexdigest()
        receipt_digest_kind = "registered-replay-core-without-elapsed_seconds"
    return {
        "case_id": case_id,
        "title": match.get("title", case_id),
        "status": "PASS_LIVE_CHECK_REPLAY",
        "claim_class": claim_class,
        "check_class": check_class,
        "scope": scope,
        "assumptions_present": isinstance(assumptions, (dict, list, str)) and bool(assumptions),
        "source_locators": locators,
        "source_count": len(locators),
        "result_field": verdict_key,
        "result_value": verdict,
        "receipt_schema": _receipt_schema(receipt),
        "receipt_sha256": receipt_digest,
        "receipt_digest_kind": receipt_digest_kind,
        "replay_verdict": replay_marker,
    }


def build_audit() -> dict[str, Any]:
    # ``python -I`` strips the working directory from sys.path.  The catalog
    # is still an allowlisted local dependency, so add only this repository.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from mathcase.connect import catalog

    matches = catalog.find_case("")["data"]["matches"]
    # Explanation audits cover executable check_case routes only.  Saved
    # records exposed through get_evidence retain their own evidence boundary
    # and must not be upgraded into a live checker by this artifact.
    live_matches = [match for match in matches if match.get("tool") == "mathcase_check_case"]
    rows = [_audit_row(catalog, match) for match in live_matches]
    rows.sort(key=lambda row: row["case_id"])
    return {
        "schema": SCHEMA,
        "scope": "live connector catalog only; package/archive records are not upgraded",
        "policy": {
            "scope": "A non-empty evidence scope is required for every live connector.",
            "boundaries": "claim_class and check_class are copied from the connector evidence record.",
            "sources": "At least one declared URL or tracked local source locator is required; no network fetch is performed.",
            "receipts": "The example input must produce a receipt and catalog.replay must return RECEIPT_VERIFIED.",
            "prose": "This artifact does not claim English/formal semantic equivalence or literature review.",
        },
        "connector_count": len(rows),
        "passed": len(rows),
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or verify the live connector explanation evidence audit.")
    parser.add_argument("--json", type=Path, help="write a canonical audit file")
    parser.add_argument("--check", type=Path, help="compare a canonical audit file and fail on any byte change")
    args = parser.parse_args(argv)
    if args.json and args.check:
        parser.error("--json and --check are mutually exclusive")
    try:
        actual = _canonical(build_audit())
    except Exception as exc:  # Fail closed: a missing boundary is never a passing artifact.
        print(f"EXPLANATION_AUDIT_ERROR {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    digest = hashlib.sha256(actual).hexdigest()
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_bytes(actual)
        print(f"WROTE_EXPLANATION_AUDIT {digest}")
        return 0
    if args.check:
        try:
            expected = args.check.read_bytes()
        except OSError as exc:
            print(f"EXPLANATION_AUDIT_READ_ERROR {exc}", file=sys.stderr)
            return 1
        if expected != actual:
            print(
                f"EXPLANATION_AUDIT_MISMATCH expected={hashlib.sha256(expected).hexdigest()} actual={digest}",
                file=sys.stderr,
            )
            return 1
        payload = json.loads(actual)
        print(f"PASS_EXPLANATION_AUDIT {payload['connector_count']} connectors sha256={digest}")
        return 0
    sys.stdout.buffer.write(actual)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

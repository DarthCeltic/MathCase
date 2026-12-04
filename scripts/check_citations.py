"""Build or verify the provider-free live-connector citation inventory.

This is intentionally an offline build-time audit.  ``located`` means that a
connector declared a non-empty URL or a tracked local source path; it does not
claim that an external URL was fetched or that its title, authors, and quoted
passage were reviewed.  ``reviewed_supporting`` is reserved for a future
source-review record, and ``not_found`` is used when a connector has no
declared citation or its local source path is missing.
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
SCHEMA = "mathcase-citation-audit-v1"
STATUS_VOCABULARY = ("located", "reviewed_supporting", "not_found")
_URL = re.compile(r"^https?://[^\s]+$")


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _local_source(locator: str) -> dict[str, Any]:
    path = (ROOT / locator).resolve()
    try:
        path.relative_to(ROOT.resolve())
    except ValueError:
        return {"locator": locator, "kind": "local", "status": "not_found", "reason": "path escapes repository root"}
    if not path.is_file():
        return {"locator": locator, "kind": "local", "status": "not_found", "reason": "tracked source file is absent"}
    raw = path.read_bytes()
    return {
        "locator": locator,
        "kind": "local",
        "status": "located",
        "path": path.relative_to(ROOT).as_posix(),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def _locator(locator: Any) -> dict[str, Any]:
    if not isinstance(locator, str) or not locator.strip():
        return {"locator": locator, "kind": "unknown", "status": "not_found", "reason": "empty citation locator"}
    locator = locator.strip()
    if _URL.fullmatch(locator):
        return {
            "locator": locator,
            "kind": "url",
            "status": "located",
            "network_check": "NOT_RUN_OFFLINE",
        }
    return _local_source(locator)


def build_audit() -> dict[str, Any]:
    # Import lazily so --help and malformed invocations remain dependency-light.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from mathcase.connect import catalog

    matches = catalog.find_case("")["data"]["matches"]
    rows: list[dict[str, Any]] = []
    for match in matches:
        case_id = match["case_id"]
        row: dict[str, Any] = {
            "case_id": case_id,
            "title": match.get("title", case_id),
            "status": "not_found",
            "review_status": "not_reviewed",
            "locators": [],
        }
        try:
            evidence = catalog.get_evidence(case_id)
            data = evidence.get("data", {})
            declared: list[Any] = []
            for key in ("citation", "source"):
                value = data.get(key)
                if value not in (None, ""):
                    declared.append(value)
            declared.extend(evidence.get("sources", []))
            # Preserve first occurrence while keeping the output deterministic.
            seen: set[str] = set()
            locators = []
            for value in declared:
                marker = json.dumps(value, ensure_ascii=False, sort_keys=True)
                if marker in seen:
                    continue
                seen.add(marker)
                locators.append(_locator(value))
            row["locators"] = locators
            if locators and all(item["status"] == "located" for item in locators):
                row["status"] = "located"
            elif locators:
                row["status"] = "not_found"
            row["scope_note"] = str(data.get("scope", ""))
        except Exception as exc:  # A missing optional checker must be visible, not hidden.
            row["status"] = "not_found"
            row["reason"] = f"evidence lookup failed: {type(exc).__name__}: {exc}"
        rows.append(row)

    rows.sort(key=lambda row: row["case_id"])
    counts = {status: sum(row["status"] == status for row in rows) for status in STATUS_VOCABULARY}
    return {
        "schema": SCHEMA,
        "scope": "live connector catalog only; package/archive citations are audited separately",
        "status_vocabulary": list(STATUS_VOCABULARY),
        "review_policy": {
            "located": "A URL or tracked local source locator was declared; URL resolution and semantic review are not claimed.",
            "reviewed_supporting": "Reserved for a pinned source-review record that matches title, authors, and quoted support.",
            "not_found": "The connector has no usable declared locator or its local locator/evidence lookup failed.",
        },
        "connector_count": len(rows),
        "counts": counts,
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or verify the offline live-connector citation audit.")
    parser.add_argument("--json", type=Path, help="write a canonical audit file")
    parser.add_argument("--check", type=Path, help="compare a canonical audit file and fail on any byte change")
    args = parser.parse_args(argv)
    if args.json and args.check:
        parser.error("--json and --check are mutually exclusive")
    actual = _canonical(build_audit())
    digest = hashlib.sha256(actual).hexdigest()
    if args.json:
        args.json.write_bytes(actual)
        print(f"WROTE_CITATION_AUDIT {digest}")
        return 0
    if args.check:
        try:
            expected = args.check.read_bytes()
        except OSError as exc:
            print(f"CITATION_AUDIT_READ_ERROR {exc}", file=sys.stderr)
            return 1
        if expected != actual:
            print(
                f"CITATION_AUDIT_MISMATCH expected={hashlib.sha256(expected).hexdigest()} actual={digest}",
                file=sys.stderr,
            )
            return 1
        payload = json.loads(actual)
        print(f"PASS_CITATION_AUDIT {payload['connector_count']} connectors sha256={digest}")
        return 0
    sys.stdout.buffer.write(actual)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

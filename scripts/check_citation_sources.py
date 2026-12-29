"""Verify the additional, automated citation notes against the live offline catalog.

Run from the checkout with python -IB scripts/check_citation_sources.py.
This checks source identity and location. It never changes the review ledger.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import check_citations

NOTES = ROOT / "reproduction" / "CITATION_SOURCE_NOTES.json"
BASE = ROOT / "reproduction" / "CITATION_AUDIT.json"
GITHUB = re.compile(
    r"https://(?:(?:github\.com/DarthCeltic/MathCase/(?P<page>tree|blob))"
    r"|raw\.githubusercontent\.com/DarthCeltic/MathCase)/"
    r"[0-9a-f]{40}/(?P<path>[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_source(item, source):
    locator = item["locator"]
    require(item["status"] == "located", "missing declared source")
    keys = {"locator", "lines", "sha256", "anchor", "support"}
    if item["kind"] == "url":
        keys.add("github_blob")
    require(source.keys() == keys, "unexpected source fields")
    require(source["locator"] == locator, "changed locator")
    relative = locator
    if item["kind"] == "url":
        match = GITHUB.fullmatch(locator)
        require(match, "only immutable project sources have local mirrors")
        relative = match["path"]
        if match["page"] == "tree":
            relative += "/README.md"
    else:
        require(item["kind"] == "local" and item["path"] == locator, "unexpected path")
        require(source["sha256"] == item["sha256"], "changed local source")
    require(all(p not in ("", ".", "..") for p in relative.split("/")), "invalid path")
    path = (ROOT / relative).resolve()
    path.relative_to(ROOT)
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == source["sha256"], "source drift")
    if item["kind"] == "url":
        # Git object ID from the pinned source, in addition to SHA-256 above.
        header = b"blob " + str(len(data)).encode("ascii") + b"\0"
        oid = hashlib.sha1(header + data, usedforsecurity=False).hexdigest()
        require(oid == source["github_blob"], "pinned Git blob mismatch")
    lines = data.decode("utf-8").splitlines()
    lo, hi = source["lines"]
    require(type(lo) is int and type(hi) is int and 1 <= lo <= hi <= len(lines), "invalid lines")
    anchor = source["anchor"]
    require(isinstance(anchor, str) and anchor.strip()
            and any(anchor in line for line in lines[lo-1:hi]), "missing anchor")
    require(isinstance(source["support"], str) and source["support"].strip(), "missing support")


def check_notes(audit, notes):
    require(notes.keys() == {"schema", "basis", "cases"}, "unexpected note fields")
    require(notes["schema"] == "mathcase-citation-source-notes-v1", "unexpected schema")
    require(notes["basis"] == "automated-source-inspection", "unsupported review claim")
    require(all(row["status"] == "located" and row["review_status"] in
                ("reviewed_supporting", "not_reviewed") for row in audit["rows"]),
            "unlocated or partially reviewed source")
    expected = {r["case_id"]: r for r in audit["rows"] if r["review_status"] == "not_reviewed"}
    count = 0
    for case in notes["cases"]:
        require(case.keys() == {"case_id", "scope", "limit", "sources"}, "unexpected case fields")
        key = case["case_id"]
        row = expected.pop(key, None)
        require(row is not None, f"{key} duplicate or unexpected")
        require(row["scope_note"] == case["scope"], f"{key} scope changed")
        require(isinstance(case["limit"], str) and case["limit"].strip(), f"{key} missing limit")
        require(len(row["locators"]) == len(case["sources"]) > 0, f"{key} source list changed")
        for item, source in zip(row["locators"], case["sources"]):
            try:
                check_source(item, source)
            except (ValueError, OSError, KeyError, TypeError) as error:
                raise ValueError(f"{key} {item['locator']} {error}") from error
            count += 1
    require(not expected, f"missing cases {sorted(expected)}")
    return {"base_reviewed": audit["review_counts"]["reviewed_supporting"],
            "source_notes": len(notes["cases"]), "sources_checked": count,
            "basis": notes["basis"], "human_review_added": False}


def main():
    try:
        audit = check_citations.build_audit()
        require(check_citations._canonical(audit) == BASE.read_bytes(), "stale base audit")
        notes = json.loads(NOTES.read_bytes())
        print(json.dumps(check_notes(audit, notes), sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RuntimeError) as error:
        print(f"CITATION_SOURCE_ERROR {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

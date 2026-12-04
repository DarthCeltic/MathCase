"""Build or verify the provider-free live-connector citation inventory.

This is intentionally an offline build-time audit.  ``located`` means that a
connector declared a non-empty URL or a tracked local source path; it does not
claim that an external URL was fetched or that its title, authors, and quoted
passage were reviewed.  Immutable local implementation citations may opt into
``reviewed_supporting`` through ``CITATION_REVIEWS.json``.  External URLs stay
located unless they are immutable GitHub blob URLs with a pinned commit or
Wikipedia revision URLs with a pinned oldid and retrieved-byte digest in that
review record.  ``not_found`` is used when a
connector has no declared citation or its local source path is missing.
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
REVIEWS = ROOT / "reproduction" / "CITATION_REVIEWS.json"
STATUS_VOCABULARY = ("located", "reviewed_supporting", "not_found")
_URL = re.compile(r"^https?://[^\s]+$")
_IMMUTABLE_GITHUB_BLOB = re.compile(
    r"^https://github\.com/([^/]+/[^/]+)/blob/([0-9a-f]{40})/(.+)$"
)
_IMMUTABLE_WIKIPEDIA_REVISION = re.compile(
    r"^https://en\.wikipedia\.org/w/index\.php\?oldid=([0-9]+)$"
)


class CitationReviewError(RuntimeError):
    """A review record is stale, malformed or not bound to a declared source."""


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


def _load_reviews(path: Path) -> tuple[dict[tuple[str, str], dict[str, Any]], str]:
    try:
        raw = path.read_bytes()
        payload = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        raise CitationReviewError(f"citation review record cannot be read: {exc}") from exc
    if payload.get("schema") != "mathcase-citation-review-v1":
        raise CitationReviewError("citation review record has the wrong schema")
    reviews = payload.get("reviews")
    if not isinstance(reviews, list):
        raise CitationReviewError("citation review record has no reviews list")
    indexed: dict[tuple[str, str], dict[str, Any]] = {}
    for review in reviews:
        if not isinstance(review, dict):
            raise CitationReviewError("citation review entry is not an object")
        case_id = review.get("case_id")
        locator = review.get("locator")
        status = review.get("review_status")
        source_sha256 = review.get("source_sha256")
        if not isinstance(case_id, str) or not case_id:
            raise CitationReviewError("citation review entry has no case_id")
        if not isinstance(locator, str) or not locator:
            raise CitationReviewError(f"{case_id}: citation review entry has no locator")
        if status != "reviewed_supporting":
            raise CitationReviewError(f"{case_id}: unsupported citation review status {status!r}")
        if not isinstance(source_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
            raise CitationReviewError(f"{case_id}: citation review has no lowercase source SHA-256")
        key = (case_id, locator)
        if key in indexed:
            raise CitationReviewError(f"duplicate citation review for {case_id} {locator}")
        indexed[key] = review
    return indexed, hashlib.sha256(raw).hexdigest()


def _apply_review(
    case_id: str,
    item: dict[str, Any],
    review: dict[str, Any] | None,
) -> tuple[dict[str, Any], bool]:
    if review is None:
        return item, False
    if item.get("status") != "located":
        raise CitationReviewError(f"{case_id}: only located sources may be reviewed")
    if not isinstance(review.get("source_title"), str) or not review["source_title"].strip():
        raise CitationReviewError(f"{case_id}: reviewed citation has no source_title")
    if not isinstance(review.get("authors"), list) or not review["authors"]:
        raise CitationReviewError(f"{case_id}: reviewed citation has no authors")
    if not isinstance(review.get("support_note"), str) or not review["support_note"].strip():
        raise CitationReviewError(f"{case_id}: reviewed citation has no support_note")
    source_kind = item.get("kind")
    enriched = dict(item)
    review_payload = {
        "review_status": "reviewed_supporting",
        "source_title": review["source_title"],
        "authors": list(review["authors"]),
        "support_note": review["support_note"],
        "source_sha256": review["source_sha256"],
    }
    if source_kind == "local":
        if review["source_sha256"] != item.get("sha256"):
            raise CitationReviewError(
                f"{case_id}: citation review SHA mismatch for {item.get('locator')} "
                f"expected={review['source_sha256']} actual={item.get('sha256')}"
            )
        review_payload["source_kind"] = "local"
    elif source_kind == "url":
        locator = str(item.get("locator", ""))
        match = _IMMUTABLE_GITHUB_BLOB.fullmatch(locator)
        if match:
            revision = match.group(2)
            if review.get("source_revision") != revision:
                raise CitationReviewError(
                    f"{case_id}: citation review revision mismatch for {locator}"
                )
            expected_raw = f"https://raw.githubusercontent.com/{match.group(1)}/{revision}/{match.group(3)}"
            if review.get("retrieval_url") != expected_raw:
                raise CitationReviewError(
                    f"{case_id}: citation review retrieval URL is not the pinned raw GitHub URL"
                )
            if review.get("retrieval_method") != "raw.githubusercontent.com at pinned commit":
                raise CitationReviewError(
                    f"{case_id}: citation review retrieval method is not pinned raw GitHub"
                )
            review_payload.update(
                {
                    "source_kind": "immutable_github_blob",
                    "source_revision": revision,
                    "retrieval_url": expected_raw,
                    "retrieval_method": review["retrieval_method"],
                }
            )
        else:
            wiki = _IMMUTABLE_WIKIPEDIA_REVISION.fullmatch(locator)
            if not wiki:
                raise CitationReviewError(
                    f"{case_id}: only immutable GitHub blob or Wikipedia revision URLs may be reviewed offline"
                )
            revision = wiki.group(1)
            if review.get("source_revision") != revision:
                raise CitationReviewError(
                    f"{case_id}: citation review revision mismatch for {locator}"
                )
            if review.get("retrieval_url") != locator:
                raise CitationReviewError(
                    f"{case_id}: citation review retrieval URL is not the pinned Wikipedia revision"
                )
            if review.get("retrieval_method") != "Wikipedia revision HTML at pinned oldid":
                raise CitationReviewError(
                    f"{case_id}: citation review retrieval method is not pinned Wikipedia HTML"
                )
            review_payload.update(
                {
                    "source_kind": "immutable_wikipedia_revision",
                    "source_revision": revision,
                    "retrieval_url": locator,
                    "retrieval_method": review["retrieval_method"],
                }
            )
    else:
        raise CitationReviewError(f"{case_id}: unsupported citation source kind {source_kind!r}")
    enriched["review_status"] = "reviewed_supporting"
    enriched["review"] = review_payload
    return enriched, True


def build_audit(reviews_path: Path = REVIEWS) -> dict[str, Any]:
    # Import lazily so --help and malformed invocations remain dependency-light.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from mathcase.connect import catalog

    reviews, reviews_sha256 = _load_reviews(reviews_path)
    matches = catalog.find_case("")["data"]["matches"]
    rows: list[dict[str, Any]] = []
    seen_reviews: set[tuple[str, str]] = set()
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
            reviewed_count = 0
            for value in declared:
                marker = json.dumps(value, ensure_ascii=False, sort_keys=True)
                if marker in seen:
                    continue
                seen.add(marker)
                located = _locator(value)
                review_key = (case_id, located.get("locator"))
                review = reviews.get(review_key)
                if review is not None:
                    seen_reviews.add(review_key)
                located, reviewed = _apply_review(case_id, located, review)
                reviewed_count += int(reviewed)
                locators.append(located)
            row["locators"] = locators
            if locators and all(item["status"] == "located" for item in locators):
                row["status"] = "located"
            elif locators:
                row["status"] = "not_found"
            row["reviewed_locator_count"] = reviewed_count
            if reviewed_count == len(locators) and reviewed_count:
                row["review_status"] = "reviewed_supporting"
            elif reviewed_count:
                row["review_status"] = "partially_reviewed"
            row["scope_note"] = str(data.get("scope", ""))
        except CitationReviewError:
            raise
        except Exception as exc:  # A missing optional checker must be visible, not hidden.
            row["status"] = "not_found"
            row["reason"] = f"evidence lookup failed: {type(exc).__name__}: {exc}"
        rows.append(row)

    unknown_reviews = sorted(set(reviews) - seen_reviews)
    if unknown_reviews:
        case_id, locator = unknown_reviews[0]
        raise CitationReviewError(f"citation review does not match a declared locator: {case_id} {locator}")
    rows.sort(key=lambda row: row["case_id"])
    counts = {status: sum(row["status"] == status for row in rows) for status in STATUS_VOCABULARY}
    review_counts = {
        status: sum(row["review_status"] == status for row in rows)
        for status in ("not_reviewed", "partially_reviewed", "reviewed_supporting")
    }
    return {
        "schema": SCHEMA,
        "scope": "live connector catalog only; package/archive citations are audited separately",
        "review_record_sha256": reviews_sha256,
        "status_vocabulary": list(STATUS_VOCABULARY),
        "review_policy": {
            "located": "A URL or tracked local source locator was declared; URL resolution and semantic review are not claimed.",
            "reviewed_supporting": "A review record matches a located local source SHA or an immutable GitHub blob commit plus retrieved-byte SHA, title, authors and support note. It does not claim that implementation code or a source record is an external theorem citation.",
            "partially_reviewed": "At least one locator is reviewed, while another locator (usually an external URL) remains only located.",
            "not_found": "The connector has no usable declared locator or its local locator/evidence lookup failed.",
        },
        "connector_count": len(rows),
        "counts": counts,
        "review_counts": review_counts,
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or verify the offline live-connector citation audit.")
    parser.add_argument("--json", type=Path, help="write a canonical audit file")
    parser.add_argument("--check", type=Path, help="compare a canonical audit file and fail on any byte change")
    parser.add_argument("--reviews", type=Path, default=REVIEWS, help="citation review record (default: reproduction/CITATION_REVIEWS.json)")
    args = parser.parse_args(argv)
    if args.json and args.check:
        parser.error("--json and --check are mutually exclusive")
    try:
        actual = _canonical(build_audit(args.reviews))
    except Exception as exc:
        print(f"CITATION_REVIEW_ERROR {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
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

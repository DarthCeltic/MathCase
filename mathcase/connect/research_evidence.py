"""Read a tiny SHA-pinned allowlist of public saved research records."""

from __future__ import annotations

import hashlib
import http.client
import json
from pathlib import Path
import re
import tempfile
import urllib.error
import urllib.request
from typing import Any

from mathcase.connect import projection, registry


ALLOWLIST = Path(__file__).resolve().parents[2] / "research" / "public-mcp-evidence-v1" / "allowlist.json"
ALLOWLIST_SHA256 = "05e09f8081c0f57080d9d0f1254258ab15ca3b4d45246430e5ffc601bc2f9ccf"
ALLOWED_IDS = {"ramsey-r66-paley101-v1", "prime-sqrt2-source-replay-v1", "ising-fixed-density-log-concavity-v1"}
SOURCE = "research/public-mcp-evidence-v1/allowlist.json"

# K1 formal-index pin.  Keep the pin and file digests together so a future K2/K3
# reader cannot silently mix records from different upstream snapshots.  The
# The fetch is opt-in and never runs during import or the test suite.
FORMAL_INDEX_REPOSITORY = "darthceltic85/mathcase-formal-index"
FORMAL_INDEX_REVISION = "8edf4b349ed4476820f1a7a5e1d73efe135ebf5a"
FORMAL_INDEX_FILES = {
    "works.jsonl.gz": "8cf201f6e61cb745c07ef87073a91ad9e2162404da98b4f246688ce71c674b41",
    "mathcase.jsonl": "3fc3da2cb79bb8e0c587c87dd0eb5c8dc2ecf79b1ac8d4bf86741300eaa9b401",
    "axioms.jsonl": "0ceaa6ad1076d31d5c404b5868fb1b1e99a73ecac845cb73a5061a63679adfd7",
    "SOURCES.json": "e4585370c8e5decd28e30e4f087645eee25fe08b0781291f3e663553e168e8fe",
}
FORMAL_INDEX_URL = (
    f"https://huggingface.co/datasets/{FORMAL_INDEX_REPOSITORY}/resolve/"
    f"{FORMAL_INDEX_REVISION}"
    "/{filename}"
)
FORMAL_INDEX_FIXTURE = Path(__file__).resolve().parents[2] / "reproduction" / "formal-index-v1" / "k1-fixture.jsonl"
# The one directory the hosted image fetches the pinned files into at build time
# (deploy/mcp-http/Dockerfile) and the one place the service looks for them.
FORMAL_INDEX_DIRECTORY = Path("/app/formal-index")


def formal_index_pin() -> dict[str, Any]:
    """Return the immutable K1 source pin without performing a network call."""
    return {
        "repository": FORMAL_INDEX_REPOSITORY,
        "revision": FORMAL_INDEX_REVISION,
        "files": dict(FORMAL_INDEX_FILES),
    }


def formal_index_status(directory: Path | None = None) -> dict[str, Any]:
    """Say whether the pinned index is on disk, never touching the network.

    The status is ``fetched`` only when all four pinned files are present and each
    one matches its pinned SHA-256; anything else, including one flipped byte or a
    missing file, is ``not-fetched``.  Files are hashed in blocks, so the check
    holds a megabyte at a time.  The counts come from the pinned SOURCES.json.
    """
    directory = Path(FORMAL_INDEX_DIRECTORY if directory is None else directory)
    status: dict[str, Any] = {"status": "not-fetched", "revision": FORMAL_INDEX_REVISION}
    try:
        for filename, expected in FORMAL_INDEX_FILES.items():
            digest = hashlib.sha256()
            with (directory / filename).open("rb") as handle:
                for block in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(block)
            if digest.hexdigest() != expected:
                return status
        counts = json.loads((directory / "SOURCES.json").read_text(encoding="utf-8"))["counts"]
        counts = {
            key: value for key, value in counts.items()
            if isinstance(key, str) and isinstance(value, int) and not isinstance(value, bool)
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return status
    return {"status": "fetched", "revision": FORMAL_INDEX_REVISION, "counts": counts}


def fetch_formal_index(destination: Path, *, opener: Any = urllib.request.urlopen) -> dict[str, Any]:
    """Fetch all pinned index files atomically, refusing mismatches before writing.

    The caller supplies an opener in tests.  The normal opener is never reached by
    imports or the offline suite.  A staging directory is committed only after
    every response has the expected SHA-256, so a failed or unavailable fetch leaves
    the destination untouched.
    """
    destination = Path(destination)
    parent = destination.parent
    parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="formal-index-", dir=parent) as staging_name:
            staging = Path(staging_name)
            sizes: dict[str, int] = {}
            for filename, expected in FORMAL_INDEX_FILES.items():
                url = FORMAL_INDEX_URL.format(filename=filename)
                try:
                    with opener(url, timeout=30) as response:
                        payload = response.read()
                except (OSError, urllib.error.URLError, http.client.HTTPException, ValueError) as error:
                    raise projection.ConnectRefusal(
                        "FORMAL_INDEX_FETCH_FAILED",
                        "FORMAL_INDEX_FETCH_FAILED: the pinned formal index could not be fetched; no files were written.",
                    ) from error
                actual = hashlib.sha256(payload).hexdigest()
                if actual != expected:
                    raise projection.ConnectRefusal(
                        "FORMAL_INDEX_DIGEST_MISMATCH",
                        f"FORMAL_INDEX_DIGEST_MISMATCH: pinned formal index file {filename} has digest {actual}, not the pinned digest.",
                    )
                (staging / filename).write_bytes(payload)
                sizes[filename] = len(payload)
            destination.mkdir(parents=True, exist_ok=True)
            for filename in FORMAL_INDEX_FILES:
                (staging / filename).replace(destination / filename)
    except projection.ConnectRefusal:
        raise
    return {"repository": FORMAL_INDEX_REPOSITORY, "revision": FORMAL_INDEX_REVISION, "files": sizes}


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


def _snapshot(row: dict[str, Any]) -> dict[str, str] | None:
    snapshot = row.get("public_artifact_snapshot")
    if not isinstance(snapshot, dict):
        return None
    repo, rev, path = snapshot["repository"], snapshot["revision"], snapshot["readme"]
    return {"repository": repo, "revision": rev, "readme": path,
            "url": f"https://github.com/{repo}/blob/{rev}/{path}"}


def find_case(question: str, *, legacy: bool = False) -> dict[str, Any]:
    if not isinstance(question, str) or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use at most 500 characters.")
    q = question.casefold()
    rows = _records()
    matches = []
    r66 = re.search(r"r\s*\(?\s*6\s*,\s*6\s*\)?", q)
    named_paley = "ramsey" in q and re.search(r"paley|101[- ]vertex|102", q)
    pinned_lower_bound = r66 and re.search(r"101[- ]vertex|102", q)
    matching_pair = legacy or registry.ramsey_pairs(q).issubset(registry.ramsey_pairs(rows["ramsey-r66-paley101-v1"]["title"]))
    if matching_pair and ("ramsey-r66-paley101-v1" in q or named_paley or pinned_lower_bound):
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
    snapshot = _snapshot(row)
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
        "public_artifact_snapshot": snapshot,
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
    sources = [SOURCE, data["source_readme"]]
    if snapshot is not None:
        sources.append(snapshot["url"])
    return projection.envelope(data, sources=sources)


def _records_registry_revision() -> str:
    try:
        document = json.loads(ALLOWLIST.read_bytes())
        return document["registry_revision"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise projection.ConnectRefusal("RESEARCH_EVIDENCE_UNAVAILABLE", "The pinned registry revision could not be read.") from error

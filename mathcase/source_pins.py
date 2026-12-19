"""Read-only validation for pinned local corpus sources and reference items."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any


MANIFEST_SCHEMA = "mathcase-local-source-manifest-v1"
REFERENCE_ITEMS_SCHEMA = "mathcase-arxiv-reference-items-v1"
CATALOG_SNAPSHOT_SCHEMA = "mathcase-catalog-v1"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_ARXIV_ID = re.compile(r"^(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})v[1-9]\d*$")
_ARXIV_LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
_ARXIV_USES = {"LOCAL_STORAGE", "REFERENCE"}
_M5_RECEIPT_SCHEMA = "mathcase-m5-local-retrieval-verification-v1"
_M5_ALLOWED_USE_CEILING = {"INDEX", "LOCAL_STORAGE", "REFERENCE", "TRAINING"}


def _strict_json(data: str) -> Any:
    def object_without_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key {key!r}")
            result[key] = value
        return result

    def reject_constant(value: str) -> None:
        raise ValueError(f"unsupported JSON constant {value}")

    return json.loads(data, object_pairs_hook=object_without_duplicates, parse_constant=reject_constant)


def _relative_parts(value: Any, label: str) -> tuple[str, ...]:
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError(f"{label} must be a nonempty forward-slash relative path")
    posix = PurePosixPath(value)
    windows = PureWindowsPath(value)
    if posix.is_absolute() or windows.is_absolute() or windows.drive:
        raise ValueError(f"{label} must stay relative")
    parts = posix.parts
    if not parts or any(part in {"", ".", ".."} for part in parts):
        raise ValueError(f"{label} contains an unsafe path component")
    return parts


def _resolve_without_symlinks(root: Path, value: Any, label: str) -> Path:
    parts = _relative_parts(value, label)
    candidate = root
    for part in parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ValueError(f"{label} contains a symbolic link")
    resolved_root = root.resolve(strict=True)
    resolved = candidate.resolve(strict=True)
    if not resolved.is_relative_to(resolved_root):
        raise ValueError(f"{label} resolves outside its allowed root")
    return resolved


def _git(repo_path: Path, *arguments: str) -> str:
    environment = os.environ.copy()
    environment["GIT_TERMINAL_PROMPT"] = "0"
    completed = subprocess.run(
        ["git", "-C", str(repo_path), *arguments],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
        env=environment,
    )
    if completed.returncode != 0:
        raise RuntimeError("git " + " ".join(arguments) + " failed")
    return completed.stdout.strip()


def _git_blob_bytes(repo_path: Path, revision: str, item_path: str) -> bytes:
    environment = os.environ.copy()
    environment["GIT_TERMINAL_PROMPT"] = "0"
    completed = subprocess.run(
        ["git", "-C", str(repo_path), "cat-file", "blob", f"{revision}:{item_path}"],
        check=False,
        capture_output=True,
        timeout=15,
        env=environment,
    )
    if completed.returncode != 0:
        raise RuntimeError("git cat-file blob failed")
    return completed.stdout


def _git_blob_sha256(repo_path: Path, revision: str, item_path: str) -> str:
    return hashlib.sha256(_git_blob_bytes(repo_path, revision, item_path)).hexdigest()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _arxiv_source_id(arxiv_id: str) -> str:
    return "arxiv_" + arxiv_id.replace(".", "_").replace("/", "_")


def _verify_arxiv_reference_lane(lane: Any, manifest_root: Path) -> dict[str, Any]:
    if not isinstance(lane, dict):
        raise ValueError("arXiv reference lane must be an object")
    if lane.get("status") != "LOCAL_REFERENCE_ONLY":
        raise ValueError("arXiv reference lane status is not the expected local-only state")
    if lane.get("allowed_uses") != ["LOCAL_STORAGE", "REFERENCE"]:
        raise ValueError("arXiv reference lane must grant only local storage and reference use")
    if lane.get("initial_taste_training") is not False or lane.get("model_input") is not False or lane.get("public_export") is not False:
        raise ValueError("arXiv reference lane must prohibit training, model input, and public export")

    items_path = _resolve_without_symlinks(
        manifest_root, lane.get("items_manifest"), "arXiv items manifest"
    )
    snapshot_path = _resolve_without_symlinks(
        manifest_root, lane.get("catalog_snapshot"), "arXiv catalog snapshot"
    )
    if not items_path.is_file() or items_path.stat().st_size > 2_000_000:
        raise ValueError("arXiv items manifest must be a regular file within the 2 MB limit")
    if not snapshot_path.is_file() or snapshot_path.stat().st_size > 2_000_000:
        raise ValueError("arXiv catalog snapshot must be a regular file within the 2 MB limit")

    items_manifest = _strict_json(items_path.read_text(encoding="utf-8"))
    snapshot = _strict_json(snapshot_path.read_text(encoding="utf-8"))
    if not isinstance(items_manifest, dict) or items_manifest.get("schema_version") != REFERENCE_ITEMS_SCHEMA:
        raise ValueError("unsupported arXiv items manifest schema")
    if items_manifest.get("storage_bucket") != "reference-only/arxiv":
        raise ValueError("arXiv items must remain in the reference-only bucket")
    if items_manifest.get("training_performed") is not False or items_manifest.get("items_indexed") is not False:
        raise ValueError("arXiv items manifest must state that training and indexing were not performed")
    items = items_manifest.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("arXiv items manifest must contain at least one item")
    if lane.get("item_count") != len(items):
        raise ValueError("arXiv reference lane item_count does not match its manifest")

    if not isinstance(snapshot, dict) or snapshot.get("schema_version") != CATALOG_SNAPSHOT_SCHEMA:
        raise ValueError("unsupported arXiv catalog snapshot schema")
    if not isinstance(snapshot.get("content_sha256"), str) or not _SHA256.fullmatch(snapshot["content_sha256"]):
        raise ValueError("arXiv catalog snapshot digest is invalid")
    if snapshot.get("problems") not in (None, []):
        raise ValueError("arXiv reference snapshot must not add problem records")
    catalog_sources = snapshot.get("sources")
    if not isinstance(catalog_sources, list) or len(catalog_sources) != len(items):
        raise ValueError("arXiv catalog source count does not match its item manifest")
    catalog_by_id: dict[str, dict[str, Any]] = {}
    for source in catalog_sources:
        if not isinstance(source, dict) or not isinstance(source.get("id"), str):
            raise ValueError("arXiv catalog contains an invalid source record")
        if source["id"] in catalog_by_id:
            raise ValueError("arXiv catalog contains a duplicate source ID")
        catalog_by_id[source["id"]] = source

    resolved_bucket = _resolve_without_symlinks(
        manifest_root, lane.get("storage_path"), "arXiv storage_path"
    )
    item_reports: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("arXiv item must be an object")
        arxiv_id = item.get("arxiv_id")
        source_id = item.get("source_id")
        if not isinstance(arxiv_id, str) or not _ARXIV_ID.fullmatch(arxiv_id):
            raise ValueError("arXiv item has an invalid exact version ID")
        expected_source_id = _arxiv_source_id(arxiv_id)
        if not isinstance(source_id, str) or source_id != expected_source_id or source_id in seen_ids:
            raise ValueError("arXiv item source ID is invalid or duplicated")
        seen_ids.add(source_id)
        if item.get("version") != "v" + arxiv_id.rsplit("v", 1)[1]:
            raise ValueError(f"{arxiv_id}: item version does not match its arXiv ID")
        abstract_url = f"https://arxiv.org/abs/{arxiv_id}"
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"
        if item.get("abstract_url") != abstract_url or item.get("pdf_url") != pdf_url:
            raise ValueError(f"{arxiv_id}: arXiv URLs must identify the exact version")
        if item.get("license") != "CC-BY-4.0" or item.get("license_terms_url") != _ARXIV_LICENSE_URL:
            raise ValueError(f"{arxiv_id}: only the verified CC BY 4.0 reference lane is supported")
        if item.get("allowed_uses") != ["LOCAL_STORAGE", "REFERENCE"]:
            raise ValueError(f"{arxiv_id}: allowed uses exceed local storage and reference")
        if item.get("initial_taste_training") is not False or item.get("model_input_approved") is not False or item.get("public_export_approved") is not False:
            raise ValueError(f"{arxiv_id}: training, model input, and public export must remain disabled")
        if item.get("rights_status") != "CLEARED":
            raise ValueError(f"{arxiv_id}: item-level rights status must be CLEARED for recorded uses")
        title = item.get("title")
        authors = item.get("authors")
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"{arxiv_id}: title is required")
        if not isinstance(authors, list) or not authors or not all(
            isinstance(author, str) and author.strip() for author in authors
        ):
            raise ValueError(f"{arxiv_id}: author attribution is required")
        attribution = item.get("attribution")
        terms_note = item.get("terms_note")
        if not isinstance(attribution, str) or not attribution.strip():
            raise ValueError(f"{arxiv_id}: attribution is required")
        if not isinstance(terms_note, str) or not terms_note.strip():
            raise ValueError(f"{arxiv_id}: reviewed terms note is required")
        expected_sha = item.get("sha256")
        if not isinstance(expected_sha, str) or not _SHA256.fullmatch(expected_sha):
            raise ValueError(f"{arxiv_id}: content SHA-256 is invalid")
        size = item.get("bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            raise ValueError(f"{arxiv_id}: content size is invalid")

        local_path = _resolve_without_symlinks(
            manifest_root, item.get("local_path"), f"{arxiv_id} local_path"
        )
        if not local_path.is_relative_to(resolved_bucket) or not local_path.is_file():
            raise ValueError(f"{arxiv_id}: PDF must be a regular file in the reference-only bucket")
        actual_sha = _sha256(local_path)
        actual_size = local_path.stat().st_size
        if actual_sha != expected_sha or actual_size != size:
            raise ValueError(f"{arxiv_id}: PDF bytes do not match the recorded hash and size")

        source = catalog_by_id.get(source_id)
        if source is None:
            raise ValueError(f"{arxiv_id}: M0 snapshot is missing its source record")
        expected_catalog_fields = {
            "url": abstract_url,
            "item_locator": f"arXiv:{arxiv_id} PDF",
            "source_lane": "ARXIV_EXPOSITION",
            "revision": arxiv_id,
            "retrieved_at": item.get("retrieved_at"),
            "content_sha256": expected_sha,
            "author_or_rights_holder": f"{', '.join(authors)} (authors listed on arXiv record)",
            "license": "CC-BY-4.0",
            "license_terms_url": _ARXIV_LICENSE_URL,
            "terms_note": terms_note,
            "attribution": attribution,
            "allowed_uses": ["LOCAL_STORAGE", "REFERENCE"],
            "rights_reviewer_id": item.get("rights_reviewer_id"),
            "rights_reviewed_at": item.get("rights_reviewed_at"),
            "rights_evidence_id": item.get("rights_evidence_id"),
            "rights_status": "CLEARED",
        }
        if any(source.get(key) != value for key, value in expected_catalog_fields.items()):
            raise ValueError(f"{arxiv_id}: M0 source record does not match its item-level record")
        item_reports.append(
            {
                "arxiv_id": arxiv_id,
                "source_id": source_id,
                "path": item["local_path"],
                "sha256": actual_sha,
                "bytes": actual_size,
                "file_matches": True,
                "catalog_matches": True,
            }
        )

    if set(catalog_by_id) != seen_ids:
        raise ValueError("arXiv catalog contains unlisted or missing source records")
    return {
        "status": "PASSED",
        "item_count": len(item_reports),
        "snapshot_sha256": snapshot["content_sha256"],
        "allowed_uses": ["LOCAL_STORAGE", "REFERENCE"],
        "training_performed": False,
        "model_input_approved": False,
        "items": item_reports,
    }


def _verify_mathlib_proof_index_lane(
    lane: Any,
    manifest_root: Path,
    manifest: dict[str, Any],
    repository_reports: list[dict[str, Any]],
) -> dict[str, Any]:
    """Verify the single recorded M5 Mathlib retrieval pilot and its evidence links."""
    if not isinstance(lane, dict):
        raise ValueError("Mathlib proof-index lane must be an object")
    if lane.get("status") != "ONE_LOCAL_M5_RETRIEVAL_PILOT_PASSED":
        raise ValueError("Mathlib proof-index lane status is not the recorded pilot state")
    if lane.get("training_run_performed") is not False or lane.get("public_export") is not False:
        raise ValueError("Mathlib proof-index lane must state that training and public export were not performed")

    allowed_uses = lane.get("allowed_uses")
    if (
        not isinstance(allowed_uses, list)
        or not all(isinstance(use, str) for use in allowed_uses)
        or len(set(allowed_uses)) != len(allowed_uses)
        or "INDEX" not in allowed_uses
        or not set(allowed_uses).issubset(_M5_ALLOWED_USE_CEILING)
    ):
        raise ValueError("Mathlib proof-index lane has invalid or expanded allowed uses")

    storage_root = _resolve_without_symlinks(
        manifest_root, lane.get("storage_path"), "Mathlib proof-index storage_path"
    )
    if not storage_root.is_dir():
        raise ValueError("Mathlib proof-index storage_path must be a directory")

    def load_hashed_json(path_field: str, digest_field: str, label: str) -> tuple[Path, dict[str, Any], str]:
        expected_digest = lane.get(digest_field)
        if not isinstance(expected_digest, str) or not _SHA256.fullmatch(expected_digest):
            raise ValueError(f"{label} SHA-256 is invalid")
        path = _resolve_without_symlinks(manifest_root, lane.get(path_field), f"Mathlib {label} path")
        if not path.is_relative_to(storage_root):
            raise ValueError(f"Mathlib {label} must remain inside the recorded pilot directory")
        if not path.is_file() or path.stat().st_size > 2_000_000:
            raise ValueError(f"Mathlib {label} must be a regular file within the 2 MB limit")
        actual_digest = _sha256(path)
        if actual_digest != expected_digest:
            raise ValueError(f"Mathlib {label} bytes do not match their recorded SHA-256")
        value = _strict_json(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError(f"Mathlib {label} must contain a JSON object")
        return path, value, actual_digest

    source_id = lane.get("source_id")
    source_revision = lane.get("source_revision")
    item_locator = lane.get("item_locator")
    item_sha256 = lane.get("item_source_sha256")
    if (
        not isinstance(source_id, str)
        or not isinstance(source_revision, str)
        or not _COMMIT.fullmatch(source_revision)
        or not isinstance(item_locator, str)
        or not isinstance(item_sha256, str)
        or not _SHA256.fullmatch(item_sha256)
    ):
        raise ValueError("Mathlib proof-index source identity is invalid")
    if lane.get("rights_status") != "CLEARED":
        raise ValueError("Mathlib proof-index source rights are not CLEARED")

    source_repositories = manifest.get("source_repositories")
    if not isinstance(source_repositories, list):
        raise ValueError("source_repositories must be an array for the Mathlib proof-index lane")
    mathlib_repositories = [
        entry for entry in source_repositories
        if isinstance(entry, dict) and entry.get("name") == "mathlib4"
    ]
    mathlib_reports = [report for report in repository_reports if report.get("name") == "mathlib4"]
    if len(mathlib_repositories) != 1 or len(mathlib_reports) != 1 or mathlib_reports[0].get("passed") is not True:
        raise ValueError("Mathlib proof-index source must link to one verified mathlib4 repository pin")
    mathlib_entry = mathlib_repositories[0]
    if mathlib_entry.get("commit") != source_revision:
        raise ValueError("Mathlib proof-index revision does not match the pinned mathlib4 repository")
    item_pins = mathlib_entry.get("item_pins")
    if not isinstance(item_pins, list) or not any(
        isinstance(item, dict)
        and item.get("path") == item_locator
        and item.get("sha256") == item_sha256
        for item in item_pins
    ):
        raise ValueError("Mathlib proof-index item is missing from the pinned repository item records")

    rights_path, rights, rights_sha256 = load_hashed_json(
        "rights_evidence_path", "rights_evidence_sha256", "rights evidence"
    )
    if rights.get("schema_version") != "mathcase-source-rights-evidence-v1":
        raise ValueError("Mathlib rights evidence schema is unsupported")
    rights_allowed_uses = rights.get("allowed_uses")
    if (
        rights.get("source_id") != source_id
        or rights.get("source_revision") != source_revision
        or rights.get("item_locator") != item_locator
        or rights.get("item_sha256") != item_sha256
        or rights.get("license") != "Apache-2.0"
        or not isinstance(rights_allowed_uses, list)
        or not all(isinstance(use, str) for use in rights_allowed_uses)
        or len(set(rights_allowed_uses)) != len(rights_allowed_uses)
        or set(rights_allowed_uses) != set(allowed_uses)
    ):
        raise ValueError("Mathlib rights evidence does not match the source pin and allowed uses")
    rights_evidence_id = rights.get("evidence_id")
    if not isinstance(rights_evidence_id, str) or not rights_evidence_id:
        raise ValueError("Mathlib rights evidence ID is missing")
    not_cleared_for = rights.get("not_cleared_for")
    if (
        not isinstance(not_cleared_for, list)
        or not all(isinstance(use, str) for use in not_cleared_for)
        or "PUBLIC_EXPORT" not in not_cleared_for
    ):
        raise ValueError("Mathlib rights evidence must retain the public-export restriction")

    catalog_path, snapshot, catalog_file_sha256 = load_hashed_json(
        "catalog_snapshot", "catalog_snapshot_file_sha256", "M0 catalog snapshot"
    )
    catalog_sha256 = lane.get("catalog_snapshot_sha256")
    if snapshot.get("schema_version") != CATALOG_SNAPSHOT_SCHEMA:
        raise ValueError("Mathlib M0 catalog snapshot schema is unsupported")
    if (
        not isinstance(catalog_sha256, str)
        or not _SHA256.fullmatch(catalog_sha256)
        or snapshot.get("content_sha256") != catalog_sha256
    ):
        raise ValueError("Mathlib M0 catalog content digest does not match the source manifest")
    sources = snapshot.get("sources")
    if not isinstance(sources, list) or len(sources) != 1 or not isinstance(sources[0], dict):
        raise ValueError("Mathlib M0 catalog must contain exactly the recorded source item")
    source = sources[0]
    source_allowed_uses = source.get("allowed_uses")
    if (
        source.get("id") != source_id
        or source.get("revision") != source_revision
        or source.get("item_locator") != item_locator
        or source.get("content_sha256") != item_sha256
        or source.get("license") != "Apache-2.0"
        or source.get("rights_status") != "CLEARED"
        or source.get("rights_evidence_id") != rights_evidence_id
        or not isinstance(source_allowed_uses, list)
        or not all(isinstance(use, str) for use in source_allowed_uses)
        or len(set(source_allowed_uses)) != len(source_allowed_uses)
        or set(source_allowed_uses) != set(allowed_uses)
    ):
        raise ValueError("Mathlib M0 source record does not match its rights evidence and repository pin")

    query_problem_id = lane.get("query_problem_id")
    candidate_problem_id = lane.get("candidate_problem_id")
    query_theorem = lane.get("query_theorem")
    candidate_theorem = lane.get("candidate_theorem")
    if (
        not isinstance(query_problem_id, str)
        or not query_problem_id
        or not isinstance(candidate_problem_id, str)
        or not candidate_problem_id
    ):
        raise ValueError("Mathlib query and candidate problem IDs are invalid")
    problems = snapshot.get("problems")
    if not isinstance(problems, list) or not all(isinstance(problem, dict) for problem in problems):
        raise ValueError("Mathlib M0 catalog problems must be an array of objects")
    problem_by_id: dict[str, dict[str, Any]] = {}
    for problem in problems:
        problem_id = problem.get("id")
        problem_source_ids = problem.get("source_ids")
        if (
            not isinstance(problem_id, str)
            or not problem_id
            or not isinstance(problem_source_ids, list)
            or not all(isinstance(value, str) for value in problem_source_ids)
        ):
            raise ValueError("Mathlib M0 problem identity or source links are invalid")
        if problem_id in problem_by_id:
            raise ValueError("Mathlib M0 catalog contains duplicate problem IDs")
        problem_by_id[problem_id] = problem
    query_problem = problem_by_id.get(query_problem_id)
    candidate_problem = problem_by_id.get(candidate_problem_id)
    if query_problem is None or candidate_problem is None:
        raise ValueError("Mathlib M0 catalog is missing the recorded query or candidate problem")
    for problem, theorem in ((query_problem, query_theorem), (candidate_problem, candidate_theorem)):
        theorem_name = theorem.rsplit(".", 1)[-1] if isinstance(theorem, str) else ""
        title = problem.get("title")
        if not theorem_name or not isinstance(title, str) or theorem_name not in title:
            raise ValueError("Mathlib M0 problem title does not identify its recorded theorem")
        if source_id not in problem.get("source_ids", []):
            raise ValueError("Mathlib M0 problem is not linked to the cleared source item")

    proof_path = _resolve_without_symlinks(manifest_root, lane.get("proof_path"), "Mathlib proof path")
    if not proof_path.is_relative_to(storage_root) or not proof_path.is_file() or proof_path.stat().st_size > 1_000_000:
        raise ValueError("Mathlib proof must be a regular file in the pilot directory within the 1 MB limit")
    proof_sha256 = lane.get("proof_sha256")
    if not isinstance(proof_sha256, str) or not _SHA256.fullmatch(proof_sha256):
        raise ValueError("Mathlib proof SHA-256 is invalid")
    actual_proof_sha256 = _sha256(proof_path)
    if actual_proof_sha256 != proof_sha256:
        raise ValueError("Mathlib proof bytes do not match their recorded SHA-256")
    source_root = _resolve_without_symlinks(manifest_root, mathlib_entry.get("local_path"), "mathlib4 local_path")
    source_file = _resolve_without_symlinks(source_root, item_locator, "Mathlib source item")
    source_blob = _git_blob_bytes(source_root, source_revision, item_locator)
    if not source_file.is_file() or proof_path.read_bytes() not in source_blob:
        raise ValueError("Mathlib proof bytes are not a substring of the pinned source item")
    proof_reference = proof_path.relative_to(storage_root).as_posix()

    request_path, request, request_sha256 = load_hashed_json(
        "request_path", "request_sha256", "retrieval request"
    )
    if request.get("schema_version") != "mathcase-retrieval-request-v2":
        raise ValueError("Mathlib retrieval request schema is unsupported")
    query = request.get("query")
    corpus = request.get("corpus")
    if (
        not isinstance(query, dict)
        or query.get("problem_id") != query_problem_id
        or query.get("source_snapshot_sha256") != catalog_sha256
        or not isinstance(corpus, list)
        or len(corpus) != 1
        or not isinstance(corpus[0], dict)
    ):
        raise ValueError("Mathlib retrieval request is not bound to the recorded M0 query and snapshot")
    requested_candidate = corpus[0]
    if (
        requested_candidate.get("theorem_id") != candidate_problem_id
        or requested_candidate.get("proof_ref") != proof_reference
        or requested_candidate.get("proof_sha256") != proof_sha256
        or requested_candidate.get("source_snapshot_sha256") != catalog_sha256
        or requested_candidate.get("source_ids") != [source_id]
    ):
        raise ValueError("Mathlib retrieval request candidate does not match its pinned proof and source")

    output_path, output, output_sha256 = load_hashed_json(
        "retrieval_output_path", "retrieval_output_sha256", "retrieval output"
    )
    match_count = lane.get("match_count")
    matches = output.get("matches")
    if (
        output.get("schema_version") != "mathcase-retrieval-output-v2"
        or output.get("status") != lane.get("retrieval_status")
        or output.get("status") != "COMPLETED"
        or output.get("query") != query
        or output.get("catalog_snapshot_sha256") != catalog_sha256
        or isinstance(match_count, bool)
        or not isinstance(match_count, int)
        or not isinstance(matches, list)
        or len(matches) != match_count
        or match_count != 1
        or not isinstance(matches[0], dict)
    ):
        raise ValueError("Mathlib retrieval output status, query, or result count does not match the recorded run")
    match = matches[0]
    if (
        match.get("theorem_id") != candidate_problem_id
        or match.get("proof_ref") != proof_reference
        or match.get("proof_sha256") != proof_sha256
        or match.get("source_snapshot_sha256") != catalog_sha256
        or match.get("source_ids") != [source_id]
    ):
        raise ValueError("Mathlib retrieval match does not match its verified candidate proof")

    receipt_path, receipt, receipt_sha256 = load_hashed_json(
        "verification_receipt_path", "verification_receipt_sha256", "M5 verification receipt"
    )
    retrieval_receipt = receipt.get("retrieval")
    receipt_allowed_uses = receipt.get("allowed_uses")
    if (
        receipt.get("schema_version") != _M5_RECEIPT_SCHEMA
        or receipt.get("source_revision") != source_revision
        or receipt.get("source_item_locator") != item_locator
        or receipt.get("source_item_sha256") != item_sha256
        or receipt.get("rights_status") != "CLEARED"
        or not isinstance(receipt_allowed_uses, list)
        or not all(isinstance(use, str) for use in receipt_allowed_uses)
        or len(set(receipt_allowed_uses)) != len(receipt_allowed_uses)
        or set(receipt_allowed_uses) != set(allowed_uses)
        or receipt.get("m0_snapshot_sha256") != catalog_sha256
        or receipt.get("m0_snapshot_file_sha256") != catalog_file_sha256
        or receipt.get("proof_reference") != proof_reference
        or receipt.get("proof_sha256") != proof_sha256
        or not isinstance(retrieval_receipt, dict)
        or retrieval_receipt.get("request_sha256") != request_sha256
        or retrieval_receipt.get("output_sha256") != output_sha256
        or retrieval_receipt.get("status") != lane.get("retrieval_status")
        or retrieval_receipt.get("match_count") != match_count
    ):
        raise ValueError("M5 verification receipt does not match the pinned source, rights, proof, and retrieval files")

    return {
        "status": "PASSED",
        "source_id": source_id,
        "source_revision": source_revision,
        "item_locator": item_locator,
        "item_source_sha256": item_sha256,
        "rights_status": "CLEARED",
        "allowed_uses": allowed_uses,
        "catalog_snapshot_sha256": catalog_sha256,
        "catalog_snapshot_file_sha256": catalog_file_sha256,
        "proof_sha256": proof_sha256,
        "request_sha256": request_sha256,
        "retrieval_output_sha256": output_sha256,
        "verification_receipt_sha256": receipt_sha256,
        "retrieval_status": lane["retrieval_status"],
        "match_count": match_count,
        "training_run_performed": False,
        "public_export": False,
        "files": [str(path.relative_to(manifest_root)) for path in (
            rights_path, catalog_path, proof_path, request_path, output_path, receipt_path
        )],
    }


def _verify_repository(entry: Any, manifest_root: Path, raw_root: Path, seen_names: set[str]) -> dict[str, Any]:
    if not isinstance(entry, dict):
        raise ValueError("repository entry must be an object")
    name = entry.get("name")
    if not isinstance(name, str) or not _NAME.fullmatch(name) or name in seen_names:
        raise ValueError("repository name is invalid or duplicated")
    seen_names.add(name)

    expected_commit = entry.get("commit")
    if not isinstance(expected_commit, str) or not _COMMIT.fullmatch(expected_commit):
        raise ValueError(f"{name}: expected commit must be a 40-character lowercase Git SHA")
    repo_path = _resolve_without_symlinks(manifest_root, entry.get("local_path"), f"{name} local_path")
    if not repo_path.is_relative_to(raw_root):
        raise ValueError(f"{name}: local_path must remain inside the raw-source root")
    if not repo_path.is_dir():
        raise ValueError(f"{name}: local source path is not a directory")

    actual_commit = _git(repo_path, "rev-parse", "--verify", "HEAD")
    dirty_entries = _git(repo_path, "status", "--porcelain", "--untracked-files=all").splitlines()
    license_items = entry.get("license_evidence")
    if not isinstance(license_items, list) or not license_items:
        raise ValueError(f"{name}: license_evidence must be a nonempty array")

    license_results: list[dict[str, Any]] = []
    for item in license_items:
        if not isinstance(item, dict):
            raise ValueError(f"{name}: license evidence entry must be an object")
        expected_sha = item.get("sha256")
        if not isinstance(expected_sha, str) or not _SHA256.fullmatch(expected_sha):
            raise ValueError(f"{name}: license evidence SHA-256 is invalid")
        license_path = _resolve_without_symlinks(repo_path, item.get("path"), f"{name} license path")
        if not license_path.is_file():
            raise ValueError(f"{name}: license evidence path is not a file")
        actual_sha = _sha256(license_path)
        license_results.append(
            {
                "path": item["path"],
                "expected_sha256": expected_sha,
                "actual_sha256": actual_sha,
                "matches": actual_sha == expected_sha,
            }
        )

    item_pins = entry.get("item_pins", [])
    if not isinstance(item_pins, list):
        raise ValueError(f"{name}: item_pins must be an array")
    item_results: list[dict[str, Any]] = []
    seen_item_paths: set[str] = set()
    for item in item_pins:
        if not isinstance(item, dict):
            raise ValueError(f"{name}: item pin must be an object")
        item_path_value = item.get("path")
        expected_sha = item.get("sha256")
        if not isinstance(item_path_value, str) or item_path_value in seen_item_paths:
            raise ValueError(f"{name}: item pin path is invalid or duplicated")
        if not isinstance(expected_sha, str) or not _SHA256.fullmatch(expected_sha):
            raise ValueError(f"{name}: item pin SHA-256 is invalid")
        seen_item_paths.add(item_path_value)
        pinned_path = _resolve_without_symlinks(repo_path, item_path_value, f"{name} item path")
        if not pinned_path.is_file():
            raise ValueError(f"{name}: item pin path is not a file")
        actual_sha = _git_blob_sha256(repo_path, expected_commit, item_path_value)
        item_results.append(
            {
                "path": item_path_value,
                "hash_source": "pinned_git_blob_at_expected_commit",
                "expected_sha256": expected_sha,
                "actual_sha256": actual_sha,
                "matches": actual_sha == expected_sha,
            }
        )

    commit_matches = actual_commit == expected_commit
    clean = not dirty_entries
    licenses_match = all(item["matches"] for item in license_results)
    items_match = all(item["matches"] for item in item_results)
    declared_clean = entry.get("working_tree_clean") is True
    passed = commit_matches and clean and declared_clean and licenses_match and items_match
    return {
        "name": name,
        "expected_commit": expected_commit,
        "actual_commit": actual_commit,
        "commit_matches": commit_matches,
        "working_tree_clean": clean,
        "declared_clean": declared_clean,
        "dirty_entry_count": len(dirty_entries),
        "license_evidence": license_results,
        "item_pins": item_results,
        "passed": passed,
    }


def verify_manifest(manifest_path: Path) -> dict[str, Any]:
    """Verify pinned clones and any explicitly configured reference items."""
    manifest_path = Path(manifest_path)
    try:
        if manifest_path.is_symlink() or not manifest_path.is_file():
            raise ValueError("manifest must be a regular, non-symlink file")
        manifest_root = manifest_path.parent.resolve(strict=True)
        raw_root_path = manifest_root / "raw"
        if raw_root_path.is_symlink() or not raw_root_path.is_dir():
            raise ValueError("manifest raw root must be an existing regular directory")
        raw_root = raw_root_path.resolve(strict=True)
        manifest = _strict_json(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict) or manifest.get("schema_version") != MANIFEST_SCHEMA:
            raise ValueError("unsupported local source-manifest schema")
        repositories = manifest.get("source_repositories")
        if not isinstance(repositories, list) or not repositories:
            raise ValueError("source_repositories must be a nonempty array")
    except (OSError, UnicodeError, ValueError) as error:
        return {"schema_version": "mathcase-source-pin-check-v1", "status": "ERROR", "error": str(error), "repositories": []}

    reports: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for entry in repositories:
        name = entry.get("name") if isinstance(entry, dict) else None
        try:
            reports.append(_verify_repository(entry, manifest_root, raw_root, seen_names))
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            reports.append({"name": name, "passed": False, "error": str(error)})

    reference_report: dict[str, Any] | None = None
    approved_lanes = manifest.get("approved_lanes")
    arxiv_lane = approved_lanes.get("arxiv_exposition") if isinstance(approved_lanes, dict) else None
    if arxiv_lane is not None:
        try:
            reference_report = _verify_arxiv_reference_lane(arxiv_lane, manifest_root)
        except (OSError, UnicodeError, ValueError) as error:
            reference_report = {"status": "FAILED", "error": str(error), "item_count": 0, "items": []}

    m5_report: dict[str, Any] | None = None
    m5_lane = approved_lanes.get("mathlib_proof_index") if isinstance(approved_lanes, dict) else None
    if m5_lane is not None:
        try:
            m5_report = _verify_mathlib_proof_index_lane(m5_lane, manifest_root, manifest, reports)
        except (OSError, UnicodeError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            m5_report = {"status": "FAILED", "error": str(error)}

    passed = (
        len(reports) == len(repositories)
        and all(report.get("passed") is True for report in reports)
        and (reference_report is None or reference_report.get("status") == "PASSED")
        and (m5_report is None or m5_report.get("status") == "PASSED")
    )
    return {
        "schema_version": "mathcase-source-pin-check-v1",
        "status": "PASSED" if passed else "FAILED",
        "corpus_ingested": manifest.get("corpus_ingested"),
        "training_corpus_ingested": manifest.get("training_corpus_ingested"),
        "training_run_performed": manifest.get("training_run_performed"),
        "repositories": reports,
        "reference_items": reference_report,
        "mathlib_proof_index": m5_report,
    }


def main() -> int:
    repository_root = Path(__file__).resolve().parents[1]
    result = verify_manifest(repository_root / "data" / "local" / "source-manifest.json")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result.get("status") == "PASSED" else 1

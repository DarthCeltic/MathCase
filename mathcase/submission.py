"""Local submission review and locking. Network operations are caller supplied.

A preview must describe the actual destination form. The gate never constructs
a substitute preview and never retries an uncertain submission automatically.
"""
from __future__ import annotations

import hashlib
import sqlite3
from typing import Callable

from mathcase.client import ClientRefusal, canonical, digest, private_database


def _sha(raw: bytes) -> str:
    if not isinstance(raw, bytes) or not raw:
        raise ClientRefusal("BYTES_REQUIRED", "Supply the exact nonempty bytes.", "artifact")
    return hashlib.sha256(raw).hexdigest()


def _required(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ClientRefusal("SUBMISSION_FIELD_MISSING", "Supply the required field.", field)
    return value


def freeze(*, round_id: str, problem: str, project: str, trajectory: bytes, artifact: bytes,
           contract: dict, preview: dict) -> dict:
    """Validate the form preview against the frozen artifact and private trajectory."""
    context = {name: _required(value, name) for name, value in
               (("round", round_id), ("problem", problem), ("project", project))}
    artifact_hash, trajectory_hash = _sha(artifact), _sha(trajectory)
    if not isinstance(contract, dict) or set(contract) != {"kind", "encoding", "line_ending", "trailing_newline"}:
        raise ClientRefusal("FORMAT_CONTRACT_INVALID", "Use the documented format contract.", "contract")
    kind, encoding = contract["kind"], contract["encoding"]
    ending, trailing = contract["line_ending"], contract["trailing_newline"]
    if kind not in {"single_line", "rows", "bytes"} or encoding != "utf-8" or ending not in {"\n", "\r\n"} or type(trailing) is not bool:
        raise ClientRefusal("FORMAT_CONTRACT_INVALID", "Use single_line, rows or bytes with UTF-8 and a line ending.", "contract")
    if not isinstance(preview, dict) or set(preview) != {
            "context", "contract_sha256", "trajectory_sha256", "artifact_sha256", "rows", "raw_sha256"}:
        raise ClientRefusal("PREVIEW_MISSING", "Obtain the complete current destination preview.", "preview")
    for field, expected in (("context", context), ("contract_sha256", digest(contract)),
                            ("trajectory_sha256", trajectory_hash), ("artifact_sha256", artifact_hash)):
        if canonical(preview[field]) != canonical(expected):
            raise ClientRefusal("PREVIEW_STALE", "Refresh the destination preview.", field)
    raw_hash = preview["raw_sha256"]
    if raw_hash is not None and raw_hash != artifact_hash:
        raise ClientRefusal("RAW_BYTES_DIFFER", "Refresh the preview from the exact bytes.", "raw_sha256")
    rows = preview["rows"]
    if kind == "bytes":
        if raw_hash != artifact_hash or rows is not None:
            raise ClientRefusal("RAW_BYTES_REQUIRED", "Verify the raw bytes in the destination preview.", "raw_sha256")
    else:
        try:
            text = artifact.decode(encoding)
        except UnicodeDecodeError:
            raise ClientRefusal("FORMAT_INVALID", "Supply valid UTF-8 bytes.", "artifact") from None
        if trailing:
            if not text.endswith(ending):
                raise ClientRefusal("FORMAT_INVALID", "Use the required final line ending.", "artifact")
            text = text[:-len(ending)]
        elif text.endswith(ending):
            raise ClientRefusal("FORMAT_INVALID", "Remove the unexpected final line ending.", "artifact")
        expected_rows = text.split(ending)
        if any("\r" in row or "\n" in row for row in expected_rows):
            raise ClientRefusal("FORMAT_INVALID", "Use the declared line ending.", "artifact")
        if kind == "single_line" and len(expected_rows) != 1:
            raise ClientRefusal("SINGLE_LINE_REQUIRED", "Provide one line for this field.", "artifact")
        if canonical(rows) != canonical(expected_rows):
            raise ClientRefusal("PREVIEW_ROWS_DIFFER", "Refresh the preview and compare each row.", "rows")
    body = {"schema": "mathcase-submission-freeze-v1", "context": context,
            "artifact_sha256": artifact_hash, "trajectory_sha256": trajectory_hash,
            "contract_sha256": digest(contract), "preview_sha256": digest(preview)}
    return {**body, "freeze_sha256": digest(body)}


def checked_freeze(*, log, obligations: list[dict], bindings: list[dict], **inputs) -> dict:
    """Bind the preview to every declared obligation and relevant local review.

    The problem ID doubles as the task ID. This validates the supplied checklist,
    not whether its author specified every requirement of an external judge.
    """
    from mathcase.obligations import ready_obligations
    from mathcase.review_queue import ReviewQueue

    frozen = freeze(**inputs)
    project, problem = inputs["project"], inputs["problem"]
    if not ready_obligations(obligations, bindings, inputs["artifact"], log, project=project, task=problem):
        raise ClientRefusal("EVIDENCE_INCOMPLETE", "Recheck the full obligation list for these bytes.", "bindings")
    queue = ReviewQueue(log)
    for binding in bindings:
        capture = log.resolve(binding["reference"], project, problem)
        if queue.latest_reference(project, problem, capture["claim"]) != capture["reference"]:
            raise ClientRefusal("STALE_EVIDENCE", "Review the latest version of this claim.", "reference")
    reviews = []
    for item in queue.requests(project=project, task=problem, include_completed=True):
        if item["candidate_sha256"] != frozen["artifact_sha256"]:
            continue
        if item["stale"] or item.get("outcome") != "accepted" or not item["completed_at"]:
            raise ClientRefusal("REVIEW_PENDING", "Resolve the open review for these bytes.", "review")
        reviews.append(item["request_id"])
    body = {key: value for key, value in frozen.items() if key != "freeze_sha256"}
    body["evidence_sha256"] = digest({"obligations": obligations, "bindings": bindings,
                                     "completed_reviews": sorted(reviews)})
    return {**body, "freeze_sha256": digest(body)}


class SubmissionGate:
    """Persist one attempt per round, problem and project across processes."""

    def __init__(self, path):
        self.db = private_database(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS submission_attempts (
            key TEXT PRIMARY KEY, freeze_sha256 TEXT NOT NULL, state TEXT NOT NULL, receipt TEXT)""")
        self.db.commit()

    def close(self):
        self.db.close()

    @staticmethod
    def _key(frozen):
        return digest(frozen["context"])

    def submit(self, *, confirmed_sha256: str, send: Callable, **inputs):
        """Call an explicitly authorized submitter once after rechecking the preview."""
        frozen = checked_freeze(**inputs)
        if confirmed_sha256 != frozen["freeze_sha256"]:
            raise ClientRefusal("CONFIRMATION_STALE", "Review and confirm the current frozen preview.", "confirmation")
        key = self._key(frozen)
        try:
            with self.db:
                self.db.execute("INSERT INTO submission_attempts VALUES (?, ?, 'pending', NULL)",
                                (key, frozen["freeze_sha256"]))
        except sqlite3.IntegrityError:
            raise ClientRefusal("ATTEMPT_LOCKED", "Look up the existing attempt receipt.", "attempt") from None
        try:
            receipt = send(inputs["artifact"], inputs["trajectory"], dict(frozen, context=dict(frozen["context"])))
            self._validate_receipt(receipt, frozen)
        except Exception:
            with self.db:
                self.db.execute("UPDATE submission_attempts SET state='ambiguous' WHERE key=?", (key,))
            raise ClientRefusal("SUBMISSION_AMBIGUOUS", "Look up the attempt receipt before retrying.", "attempt") from None
        self._record(key, receipt)
        return receipt

    @staticmethod
    def _validate_receipt(receipt, frozen):
        if not isinstance(receipt, dict) or receipt.get("freeze_sha256") != frozen["freeze_sha256"] or (
                receipt.get("status") not in {"accepted", "rejected"}) or not receipt.get("receipt_id"):
            raise ClientRefusal("SUBMISSION_RECEIPT_INVALID", "Look up the receipt for this frozen attempt.", "receipt")

    def _record(self, key, receipt):
        with self.db:
            self.db.execute("UPDATE submission_attempts SET state=?, receipt=? WHERE key=?",
                            (receipt["status"], canonical(receipt).decode("ascii"), key))

    def reconcile(self, frozen: dict, lookup: Callable):
        """Resolve a pending or ambiguous attempt using the destination's receipt lookup."""
        if digest({k: v for k, v in frozen.items() if k != "freeze_sha256"}) != frozen.get("freeze_sha256"):
            raise ClientRefusal("CONFIRMATION_STALE", "Retrieve the original frozen review.", "confirmation")
        key = self._key(frozen)
        row = self.db.execute("SELECT freeze_sha256, state FROM submission_attempts WHERE key=?", (key,)).fetchone()
        if row is None or row[0] != frozen.get("freeze_sha256") or row[1] not in {"pending", "ambiguous"}:
            raise ClientRefusal("ATTEMPT_UNAVAILABLE", "Select the original unresolved attempt.", "attempt")
        try:
            receipt = lookup(frozen)
            self._validate_receipt(receipt, frozen)
        except Exception:
            raise ClientRefusal("SUBMISSION_AMBIGUOUS", "Look up the attempt receipt before retrying.", "attempt") from None
        self._record(key, receipt)
        return receipt

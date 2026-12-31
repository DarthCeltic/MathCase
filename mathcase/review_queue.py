"""A local review queue backed by the append-only CaseLog.

No delivery is inferred. A reviewer explicitly acknowledges delivery and
records the result. All transitions require the original verified capture.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from typing import Callable
from uuid import uuid4

from mathcase.client import CaseLog, ClientRefusal, digest


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _refuse(code: str, field: str = "") -> ClientRefusal:
    return ClientRefusal(code, "Select the current verified review request.", field)


def _identity(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise _refuse("REVIEW_ID_INVALID", "reviewer")
    return value


class ReviewQueue:
    """Queue and acknowledge reviews within one project and task."""

    def __init__(self, log: CaseLog, *, clock: Callable[[], datetime] = _now):
        self.log = log
        self.clock = clock

    def _time(self) -> datetime:
        value = self.clock()
        if not isinstance(value, datetime) or value.utcoffset() is None:
            raise _refuse("REVIEW_CLOCK_INVALID")
        return value.astimezone(timezone.utc)

    @contextmanager
    def _transaction(self):
        # Serialize read/check/append across local processes. CaseLog.event
        # commits the append; failures before it roll back here.
        with self.log.db:
            self.log.db.execute("BEGIN IMMEDIATE")
            yield

    def latest_reference(self, project: str, task: str, claim: str) -> str | None:
        # A later capture of the same claim supersedes earlier candidates,
        # even when the later capture has not yet been replayed.
        rows = self.log.db.execute(
            "SELECT reference, body FROM captures WHERE project=? AND task=? ORDER BY rowid DESC",
            (project, task)
        )
        for reference, raw in rows:
            if json.loads(raw).get("claim") == claim:
                return self.log.resolve(reference, project, task)["reference"]
        return None

    def _binding(self, *, project: str, task: str, reference: str,
                 claim: str, candidate: bytes) -> dict:
        if type(candidate) is not bytes:
            raise _refuse("REVIEW_CANDIDATE_INVALID", "candidate")
        capture = self.log.verified(reference, project, task)["capture"]
        if capture.get("claim") != claim:
            raise _refuse("CLAIM_CHANGED", "claim")
        if self.latest_reference(project, task, claim) != capture["reference"]:
            raise _refuse("REVIEW_REQUEST_STALE", "reference")
        candidate_hash = hashlib.sha256(candidate).hexdigest()
        if capture.get("candidate_sha256") != candidate_hash:
            raise _refuse("REVIEW_CANDIDATE_CHANGED", "candidate")
        return {"reference": capture["reference"], "claim_sha256": digest(claim),
                "candidate_sha256": candidate_hash}

    def _records(self, project: str, task: str) -> dict:
        rows = self.log.db.execute(
            "SELECT e.reference, e.body FROM events e JOIN captures c ON c.reference=e.reference "
            "WHERE c.project=? AND c.task=? ORDER BY e.sequence", (project, task)
        )
        records = {}
        for reference, raw in rows:
            event = json.loads(raw)
            if event.get("kind") != "review_queue":
                continue
            request = event["request_id"]
            action = event["action"]
            if action == "queued":
                records[request] = {**event, "reference": reference, "queued_at": event["at"],
                                    "delivered_at": None, "completed_at": None}
            elif request in records and records[request]["reference"] == reference:
                record = records[request]
                if action == "delivered":
                    record["delivered_at"] = event["at"]
                    record["reviewer"] = event["reviewer"]
                elif action == "completed":
                    record["completed_at"] = event["at"]
                    record["outcome"] = event["outcome"]
        return records

    def queue(self, *, project: str, task: str, reference: str,
              claim: str, candidate: bytes) -> str:
        """Append a request and return its local ID. Nothing is sent."""
        with self._transaction():
            binding = self._binding(project=project, task=task, reference=reference,
                                    claim=claim, candidate=candidate)
            if any(r["reference"] == binding["reference"] for r in self._records(project, task).values()):
                raise _refuse("REVIEW_ALREADY_QUEUED", "reference")
            request = uuid4().hex
            self.log.event(binding["reference"], {"kind": "review_queue", "action": "queued",
                           "request_id": request, "at": self._time().isoformat(), **binding})
        return request

    def _transition(self, action: str, *, request_id: str, project: str, task: str,
                    reference: str, claim: str, candidate: bytes, reviewer: str,
                    outcome: str | None = None) -> None:
        reviewer = _identity(reviewer)
        with self._transaction():
            binding = self._binding(project=project, task=task, reference=reference,
                                    claim=claim, candidate=candidate)
            record = self._records(project, task).get(request_id)
            if record is None or any(record.get(k) != v for k, v in binding.items()):
                raise _refuse("REVIEW_REQUEST_STALE", "request_id")
            if action == "delivered":
                if record["delivered_at"] is not None or record["completed_at"] is not None:
                    raise _refuse("REVIEW_ORDER_INVALID", "request_id")
                previous = record["queued_at"]
            else:
                if (record["delivered_at"] is None or record["completed_at"] is not None
                        or record.get("reviewer") != reviewer):
                    raise _refuse("REVIEW_ORDER_INVALID", "request_id")
                if outcome not in ("accepted", "rejected", "inconclusive"):
                    raise _refuse("REVIEW_OUTCOME_INVALID", "outcome")
                previous = record["delivered_at"]
            now = self._time()
            if now < datetime.fromisoformat(previous):
                raise _refuse("REVIEW_CLOCK_REVERSED")
            event = {"kind": "review_queue", "action": action, "request_id": request_id,
                     "at": now.isoformat(), "reviewer": reviewer, **binding}
            if outcome is not None:
                event["outcome"] = outcome
            self.log.event(binding["reference"], event)

    def acknowledge_delivery(self, *, request_id: str, project: str, task: str,
                             reference: str, claim: str, candidate: bytes, reviewer: str) -> None:
        """Record an explicit acknowledgement from the named reviewer."""
        self._transition("delivered", request_id=request_id, project=project, task=task,
                         reference=reference, claim=claim, candidate=candidate, reviewer=reviewer)

    def complete(self, *, request_id: str, project: str, task: str, reference: str,
                 claim: str, candidate: bytes, reviewer: str, outcome: str) -> None:
        """Record the acknowledged reviewer's result after delivery."""
        self._transition("completed", request_id=request_id, project=project, task=task,
                         reference=reference, claim=claim, candidate=candidate,
                         reviewer=reviewer, outcome=outcome)

    def requests(self, *, project: str, task: str, include_completed: bool = False) -> list[dict]:
        """List scoped requests with wall-clock timestamps and wait ages."""
        now = self._time()
        results = []
        for record in self._records(project, task).values():
            if record["completed_at"] is not None and not include_completed:
                continue
            try:
                capture = self.log.verified(record["reference"], project, task)["capture"]
                claim = capture["claim"]
                stale = (self.latest_reference(project, task, claim) != record["reference"]
                         or digest(claim) != record["claim_sha256"]
                         or capture.get("candidate_sha256") != record["candidate_sha256"])
            except ClientRefusal:
                stale = True
            start = datetime.fromisoformat(record["queued_at"])
            delivered = datetime.fromisoformat(record["delivered_at"]) if record["delivered_at"] else None
            completed = datetime.fromisoformat(record["completed_at"]) if record["completed_at"] else None
            results.append({**record, "stale": stale,
                            "wait_seconds": max(0.0, ((delivered or now) - start).total_seconds()),
                            "elapsed_seconds": max(0.0, ((completed or now) - start).total_seconds())})
        return results
import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from mathcase.client import CaseLog, ClientRefusal, digest
from mathcase.review_queue import ReviewQueue


class ReviewQueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = CaseLog(Path(self.tmp.name) / "cases.sqlite")
        self.addCleanup(self.log.close)
        self.now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        self.queue = ReviewQueue(self.log, clock=lambda: self.now)
        self.candidate = b"synthetic candidate"
        self.claim = "synthetic claim"
        receipt = {"verdict": "FINITE_TRUE"}
        self.ref = self.log.capture("project", "task", {
            "claim": self.claim,
            "candidate_sha256": hashlib.sha256(self.candidate).hexdigest(),
            "receipt": receipt,
            "receipt_sha256": digest(receipt),
        })
        capture = self.log.resolve(self.ref, "project", "task")
        self.log.event(self.ref, {"kind": "replay", "replay_outcome": "match",
                                  "receipt_sha256": digest(receipt),
                                  "capture_sha256": digest(capture)})
        self.binding = dict(project="project", task="task", reference=self.ref,
                            claim=self.claim, candidate=self.candidate)

    def assert_refused(self, code, function, **kwargs):
        with self.assertRaises(ClientRefusal) as error:
            function(**kwargs)
        self.assertEqual(error.exception.code, code)

    def test_explicit_delivery_completion_and_ages(self):
        request = self.queue.queue(**self.binding)
        self.now += timedelta(seconds=12)
        pending = self.queue.requests(project="project", task="task")[0]
        self.assertIsNone(pending["delivered_at"])
        self.assertIsNone(pending["completed_at"])
        self.assertEqual((pending["wait_seconds"], pending["elapsed_seconds"]), (12, 12))
        self.assert_refused("REVIEW_ORDER_INVALID", self.queue.complete, request_id=request,
                            reviewer="reviewer", outcome="accepted", **self.binding)
        self.queue.acknowledge_delivery(request_id=request, reviewer="reviewer", **self.binding)
        self.now += timedelta(seconds=8)
        pending = self.queue.requests(project="project", task="task")[0]
        self.assertEqual((pending["wait_seconds"], pending["elapsed_seconds"]), (12, 20))
        self.queue.complete(request_id=request, reviewer="reviewer", outcome="accepted", **self.binding)
        self.now += timedelta(seconds=10)
        self.assertEqual(self.queue.requests(project="project", task="task"), [])
        done = self.queue.requests(project="project", task="task", include_completed=True)[0]
        self.assertEqual((done["wait_seconds"], done["elapsed_seconds"], done["outcome"]), (12, 20, "accepted"))
        self.assertIsNotNone(done["completed_at"])
        self.assertFalse(done["stale"])

    def test_scoping_and_changed_candidate_or_claim_are_rejected(self):
        request = self.queue.queue(**self.binding)
        self.assertEqual(self.queue.requests(project="other", task="task"), [])
        self.assertEqual(self.queue.requests(project="project", task="other"), [])
        self.assert_refused("REFERENCE_UNAVAILABLE", self.queue.acknowledge_delivery,
                            request_id=request, reviewer="r", **{**self.binding, "task": "other"})
        self.assert_refused("CLAIM_CHANGED", self.queue.acknowledge_delivery,
                            request_id=request, reviewer="r", **{**self.binding, "claim": "changed"})
        self.assert_refused("REVIEW_CANDIDATE_CHANGED", self.queue.acknowledge_delivery,
                            request_id=request, reviewer="r", **{**self.binding, "candidate": b"changed"})
        self.assert_refused("REVIEW_ALREADY_QUEUED", self.queue.queue, **self.binding)
        self.assert_refused("REVIEW_REQUEST_STALE", self.queue.acknowledge_delivery,
                            request_id="unknown", reviewer="r", **self.binding)

    def test_explicit_acknowledgement_and_reviewer_order(self):
        request = self.queue.queue(**self.binding)
        self.assert_refused("REVIEW_ID_INVALID", self.queue.acknowledge_delivery,
                            request_id=request, reviewer="", **self.binding)
        self.queue.acknowledge_delivery(request_id=request, reviewer="r", **self.binding)
        self.assert_refused("REVIEW_ORDER_INVALID", self.queue.acknowledge_delivery,
                            request_id=request, reviewer="r", **self.binding)
        self.assert_refused("REVIEW_ORDER_INVALID", self.queue.complete,
                            request_id=request, reviewer="other", outcome="accepted", **self.binding)
        self.assert_refused("REVIEW_OUTCOME_INVALID", self.queue.complete,
                            request_id=request, reviewer="r", outcome="unknown", **self.binding)
        self.queue.complete(request_id=request, reviewer="r", outcome="inconclusive", **self.binding)
        self.assert_refused("REVIEW_ORDER_INVALID", self.queue.complete,
                            request_id=request, reviewer="r", outcome="accepted", **self.binding)

    def test_rejected_replay_stales_the_request(self):
        request = self.queue.queue(**self.binding)
        self.log.event(self.ref, {"kind": "rejected", "code": "synthetic"})
        self.assertTrue(self.queue.requests(project="project", task="task")[0]["stale"])
        self.assert_refused("REPLAY_REQUIRED", self.queue.acknowledge_delivery,
                            request_id=request, reviewer="r", **self.binding)

    def test_a_capture_without_a_candidate_cannot_be_queued(self):
        receipt = {"verdict": "FINITE_TRUE"}
        reference = self.log.capture("project", "task", {
            "claim": self.claim, "candidate_sha256": None,
            "receipt": receipt, "receipt_sha256": digest(receipt)})
        capture = self.log.resolve(reference, "project", "task")
        self.log.event(reference, {"kind": "replay", "replay_outcome": "match",
                                   "receipt_sha256": digest(receipt),
                                   "capture_sha256": digest(capture)})
        self.assert_refused("REVIEW_CANDIDATE_CHANGED", self.queue.queue,
                            **{**self.binding, "reference": reference})

    def test_new_capture_of_same_claim_supersedes_old_request(self):
        request = self.queue.queue(**self.binding)
        self.log.capture("project", "task", {
            "claim": self.claim, "candidate_sha256": hashlib.sha256(b"new").hexdigest(),
            "receipt": {}, "receipt_sha256": digest({})})
        self.assertTrue(self.queue.requests(project="project", task="task")[0]["stale"])
        self.assert_refused("REVIEW_REQUEST_STALE", self.queue.acknowledge_delivery,
                            request_id=request, reviewer="r", **self.binding)

    def test_clock_reversal_cannot_acknowledge(self):
        request = self.queue.queue(**self.binding)
        self.now -= timedelta(seconds=1)
        self.assert_refused("REVIEW_CLOCK_REVERSED", self.queue.acknowledge_delivery,
                            request_id=request, reviewer="r", **self.binding)
        self.assertIsNone(self.queue.requests(project="project", task="task")[0]["delivered_at"])


if __name__ == "__main__":
    unittest.main()
"""Synthetic tests for local receipt ownership and private transport."""
import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from mathcase.client import CaseLog, ClientRefusal, ReceiptClient, digest, formal_claim
from mathcase.client_privacy import PrivacyTransport
from mathcase.connect import catalog, projection, structured_math
from mathcase.obligations import bind_evidence, make_obligation, ready_obligations
from mathcase.submission import SubmissionGate, checked_freeze, freeze


async def local_tool(name, arguments):
    if name == "mathcase_check_math":
        result = structured_math.check_math(**arguments)
        result["data"]["engine_revision"] = projection.ENGINE_REVISION
    elif name == "mathcase_check_case":
        result = catalog.check_case(**arguments)
        result["data"]["engine_revision"] = projection.ENGINE_REVISION
    elif name == "mathcase_replay":
        report = {}
        result = catalog.replay(arguments["packet"], report)
        result["data"]["replay_report"] = {"recomputed": bool(report.get("recomputed")),
                                           "engine_revision": projection.ENGINE_REVISION}
    else:
        raise AssertionError(name)
    return {"structuredContent": result}


class ClientTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = CaseLog(Path(self.tmp.name) / "private.sqlite")
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.log.close)
        self.client = ReceiptClient(local_tool, self.log, local=True)

    async def check(self, problem="1+1", answer="3", kind="evaluate", candidate=b"candidate"):
        args = {"kind": kind, "problem": problem, "answer": answer}
        result = await self.client.check(project="p", task="t", claim=formal_claim("mathcase_check_math", args),
                                         tool="mathcase_check_math", arguments=args, candidate=candidate)
        return result, args

    async def test_false_replay_is_not_true_and_capture_is_immutable(self):
        result, _ = await self.check()
        self.assertEqual((result["claim_truth"], result["replay_outcome"], result["recomputed"]),
                         ("false", "match", True))
        capture = self.log.resolve(result["reference"][:12], "p", "t")
        self.assertEqual(capture["engine_revision"], projection.ENGINE_REVISION)
        self.assertEqual(capture["receipt_sha256"], digest(capture["receipt"]))
        capture["receipt"]["problem"] = "changed"
        self.assertNotEqual(self.log.resolve(result["reference"], "p", "t")["receipt"], capture["receipt"])
        with self.assertRaises(sqlite3.IntegrityError):
            self.log.db.execute("UPDATE captures SET task='other'")

    async def test_edits_are_rejected_and_recorded_before_recovery(self):
        result, _ = await self.check()
        ref = result["reference"]
        original = self.log.resolve(ref, "p", "t")
        edits = [("claim", "other"), ("project", "other"), ("task", "other"),
                 ("event", "other"), ("engine_revision", "other"), ("candidate_sha256", "other"),
                 ("receipt_sha256", "0"*64), ("request", {}), ("summary", {}), ("receipt", "{}")]
        for field, value in edits:
            packet = deepcopy(original)
            packet[field] = value
            with self.subTest(field=field), self.assertRaises(ClientRefusal):
                await self.client.replay(reference=ref, project="p", task="t", claim=original["claim"], packet=packet)
        with self.assertRaises(ClientRefusal):
            self.log.verified(ref, "p", "t")
        self.assertEqual((await self.client.replay(reference=ref, project="p", task="t",
                                                  claim=original["claim"]))["replay_outcome"], "match")
        for project, task in (("other", "t"), ("p", "other")):
            with self.assertRaises(ClientRefusal):
                self.log.resolve(ref, project, task)
        self.assertEqual(self.log.db.execute("SELECT count(*) FROM events WHERE reference=?", (ref,)).fetchone()[0], 12)

    async def test_mismatched_claim_and_receipt_and_nested_error(self):
        args = {"kind": "evaluate", "problem": "1+1", "answer": "2"}
        with self.assertRaisesRegex(ClientRefusal, "CLAIM_CHANGED"):
            await self.client.check(project="p", task="t", claim="Riemann proved",
                                    tool="mathcase_check_math", arguments=args)
        async def wrong(name, arguments):
            return await local_tool(name, {**arguments, "problem": "2+2"})
        with self.assertRaisesRegex(ClientRefusal, "RECEIPT_REQUEST_MISMATCH"):
            await ReceiptClient(wrong, self.log, local=True).check(project="p", task="t",
                claim=formal_claim("mathcase_check_math", args), tool="mathcase_check_math", arguments=args)
        async def error(name, arguments):
            response = await local_tool(name, arguments)
            return {"result": {**response, "isError": True}}
        with self.assertRaisesRegex(ClientRefusal, "TOOL_REFUSED"):
            await ReceiptClient(error, self.log, local=True).check(project="p", task="t",
                claim=formal_claim("mathcase_check_math", args), tool="mathcase_check_math", arguments=args)

    async def test_primality_and_case_inputs_cannot_be_substituted(self):
        args = {"kind": "primality", "problem": "91", "answer": "prime"}
        async def substitute(name, arguments):
            return await local_tool(name, {**arguments, "problem": "97"})
        with self.assertRaisesRegex(ClientRefusal, "RECEIPT_REQUEST_MISMATCH"):
            await ReceiptClient(substitute, self.log, local=True).check(project="p", task="t",
                claim=formal_claim("mathcase_check_math", args), tool="mathcase_check_math", arguments=args)
        result, _ = await self.check("91", "prime", "primality")
        self.assertEqual(result["claim_truth"], "false")
        args = {"case_id": "rational-arithmetic", "inputs": {"claim": "1+1=3"}}
        async def wrong_case(name, arguments):
            return await local_tool(name, {**arguments, "inputs": {"claim": "1+1=2"}})
        with self.assertRaisesRegex(ClientRefusal, "RECEIPT_REQUEST_MISMATCH"):
            await ReceiptClient(wrong_case, self.log, local=True).check(project="p", task="t",
                claim=formal_claim("mathcase_check_case", args), tool="mathcase_check_case", arguments=args)
        with self.assertRaises(ClientRefusal):
            formal_claim("mathcase_check_case", {"case_id": "primality", "inputs": {"n": 91}})

    async def test_private_printout_and_stateless_replay_reject_damaged_receipts(self):
        from mathcase.connect.answer_printout import render_printout
        result = structured_math.check_math("identity", "x/x", "1")
        receipt = result["data"]["receipt"]
        self.assertIsNone(projection.claim_share_url("https://example.invalid/", "secret", private=True))
        text = render_printout(result, private=True)
        self.assertNotIn("https://", text)
        self.assertNotIn("#pipeline=", text)
        for field in ("schema", "kind", "problem", "answer", "canonical_problem", "canonical_answer",
                      "verdict", "result", "scope", "receipt_sha256"):
            damaged = {**receipt, field: "damaged"}
            with self.subTest(field=field), self.assertRaises(projection.ConnectRefusal):
                catalog.replay(damaged)
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(json.dumps(receipt))
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    async def test_full_finite_domain_can_bind(self):
        result, args = await self.check("x in range(0, 4)", "x < 4", "finite_claim")
        req = {"name": "mathcase_check_math", "arguments": args}
        obligation = make_obligation(identifier="finite", assumptions=[], conclusion=formal_claim(req["name"], args),
                                     mode="finite_exhaustive", dependencies=[], check_request=req)
        binding = bind_evidence(obligation, self.log, reference=result["reference"],
                                project="p", task="t", artifact=b"candidate")
        self.assertTrue(ready_obligations([obligation], [binding], b"candidate", self.log, project="p", task="t"))
        damaged = {**binding, "receipt_sha256": "0"*64}
        self.assertFalse(ready_obligations([obligation], [damaged], b"candidate", self.log, project="p", task="t"))

    async def test_default_private_transport_blocks_all_case_data_and_smoke_is_fixed(self):
        calls = []
        async def send(name, arguments):
            calls.append((name, arguments))
            return await local_tool(name, arguments)
        transport = PrivacyTransport(send)
        for value in ("secret", "derived", "https://example.invalid/#encoded"):
            with self.assertRaisesRegex(ClientRefusal, "PRIVATE_REMOTE_BLOCKED"):
                await transport("mathcase_check_math", {"problem": value})
        self.assertEqual(calls, [])
        self.assertEqual(await asyncio.gather(transport.smoke_test(), transport.smoke_test()), [True, True])
        self.assertEqual(calls, [("mathcase_check_math", {"kind": "evaluate", "problem": "1+1", "answer": "2"})])
        with self.assertRaisesRegex(ClientRefusal, "PRIVATE_REMOTE_BLOCKED"):
            await ReceiptClient(send, self.log).check(project="p", task="t", claim="1=1",
                tool="mathcase_check_arithmetic", arguments={"claim": "1=1"})
        self.assertEqual(len(calls), 1)

    async def test_restricted_claim_needs_each_domain_argument_and_artifact_is_bound(self):
        result, args = await self.check("x/x", "1", "identity")
        self.assertTrue(result["domain_argument_required"])
        req = {"name": "mathcase_check_math", "arguments": args}
        obligation = make_obligation(identifier="O1", assumptions=[], conclusion=formal_claim(**{
            "tool": req["name"], "arguments": args}), mode="tested", dependencies=[], check_request=req)
        with self.assertRaisesRegex(ClientRefusal, "DOMAIN_ARGUMENT_REQUIRED"):
            bind_evidence(obligation, self.log, reference=result["reference"], project="p", task="t", artifact=b"candidate")
        binding = bind_evidence(obligation, self.log, reference=result["reference"], project="p", task="t",
                                artifact=b"candidate", domain_argument={"x ≠ 0": "Assume x is nonzero."})
        self.assertTrue(ready_obligations([obligation], [binding], b"candidate", self.log, project="p", task="t"))
        self.assertFalse(ready_obligations([obligation], [binding], b"changed", self.log, project="p", task="t"))
        with self.assertRaisesRegex(ClientRefusal, "FINITE_EVIDENCE_REQUIRED"):
            bind_evidence(make_obligation(identifier="O2", assumptions=[], conclusion=obligation["conclusion"],
                mode="finite_exhaustive", dependencies=[], check_request=req), self.log,
                reference=result["reference"], project="p", task="t", artifact=b"candidate",
                domain_argument={"x ≠ 0": "Assume x is nonzero."})

    async def test_finite_empty_is_not_an_obligation(self):
        result, args = await self.check("x in range(0, 0)", "x == 1", "finite_claim")
        req = {"name": "mathcase_check_math", "arguments": args}
        obligation = make_obligation(identifier="empty", assumptions=[], conclusion=formal_claim(req["name"], args),
                                     mode="finite_exhaustive", dependencies=[], check_request=req)
        with self.assertRaisesRegex(ClientRefusal, "EMPTY_OR_INCOMPLETE_DOMAIN"):
            bind_evidence(obligation, self.log, reference=result["reference"], project="p", task="t", artifact=b"candidate")


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.contract = {"kind": "rows", "encoding": "utf-8", "line_ending": "\n", "trailing_newline": False}
        self.artifact, self.trajectory = b"one\ntwo", b"private trajectory"
        self.preview = {"context": {"round": "r", "problem": "q", "project": "p"},
                        "contract_sha256": digest(self.contract),
                        "trajectory_sha256": hashlib.sha256(self.trajectory).hexdigest(),
                        "artifact_sha256": hashlib.sha256(self.artifact).hexdigest(),
                        "rows": ["one", "two"], "raw_sha256": None}
        self.args = dict(round_id="r", problem="q", project="p", trajectory=self.trajectory,
                         artifact=self.artifact, contract=self.contract, preview=self.preview)

    def test_rows_stale_preview_and_single_line(self):
        freeze(**self.args)
        for rows in (["one two"], ["two", "one"], ["one", "two", ""]):
            with self.assertRaisesRegex(ClientRefusal, "PREVIEW_ROWS_DIFFER"):
                freeze(**{**self.args, "preview": {**self.preview, "rows": rows}})
        with self.assertRaisesRegex(ClientRefusal, "PREVIEW_STALE"):
            freeze(**{**self.args, "trajectory": b"different"})
        contract = {**self.contract, "kind": "single_line"}
        with self.assertRaisesRegex(ClientRefusal, "SINGLE_LINE_REQUIRED"):
            freeze(**{**self.args, "contract": contract,
                      "preview": {**self.preview, "contract_sha256": digest(contract)}})
        with self.assertRaisesRegex(ClientRefusal, "BYTES_REQUIRED"):
            freeze(**{**self.args, "trajectory": b""})

    def checked(self):
        log = CaseLog(Path(self.tmp.name) / "review.sqlite")
        self.addCleanup(log.close)
        request = {"name": "mathcase_check_math", "arguments": {
            "kind": "evaluate", "problem": "14/7", "answer": "2"}}
        claim = formal_claim(request["name"], request["arguments"])
        client = ReceiptClient(local_tool, log, local=True)
        result = asyncio.run(client.check(project="p", task="q", claim=claim, tool=request["name"],
                                          arguments=request["arguments"], candidate=self.artifact))
        required = make_obligation(identifier="size", assumptions=[], conclusion=claim, mode="tested",
                                   dependencies=[], check_request=request)
        binding = bind_evidence(required, log, reference=result["reference"], project="p", task="q",
                                artifact=self.artifact)
        return dict(**self.args, log=log, obligations=[required], bindings=[binding])

    def test_review_and_evidence_are_bound_to_confirmation(self):
        from mathcase.review_queue import ReviewQueue
        context = self.checked()
        first = checked_freeze(**context)
        with self.assertRaisesRegex(ClientRefusal, "EVIDENCE_INCOMPLETE"):
            checked_freeze(**{**context, "bindings": []})
        queue = ReviewQueue(context["log"])
        params = dict(project="p", task="q", reference=context["bindings"][0]["reference"],
                      claim=context["obligations"][0]["conclusion"], candidate=self.artifact)
        request = queue.queue(**params)
        with self.assertRaisesRegex(ClientRefusal, "REVIEW_PENDING"):
            checked_freeze(**context)
        queue.acknowledge_delivery(**params, request_id=request, reviewer="reader")
        queue.complete(**params, request_id=request, reviewer="reader", outcome="accepted")
        final = checked_freeze(**context)
        self.assertNotEqual(first["freeze_sha256"], final["freeze_sha256"])
        gate = SubmissionGate(Path(self.tmp.name) / "gate.sqlite")
        self.addCleanup(gate.close)
        with self.assertRaisesRegex(ClientRefusal, "CONFIRMATION_STALE"):
            gate.submit(**context, confirmed_sha256=first["freeze_sha256"], send=self.fail)

    def test_ambiguous_attempt_is_locked_until_receipt_lookup(self):
        gate = SubmissionGate(Path(self.tmp.name) / "gate.sqlite")
        self.addCleanup(gate.close)
        context = self.checked()
        frozen = checked_freeze(**context)
        calls = []
        def send(artifact, trajectory, record):
            self.assertEqual(trajectory, self.trajectory)
            calls.append(artifact)
            raise TimeoutError()
        with self.assertRaisesRegex(ClientRefusal, "SUBMISSION_AMBIGUOUS"):
            gate.submit(confirmed_sha256=frozen["freeze_sha256"], send=send, **context)
        with self.assertRaisesRegex(ClientRefusal, "ATTEMPT_LOCKED"):
            gate.submit(confirmed_sha256=frozen["freeze_sha256"], send=send, **context)
        self.assertEqual(calls, [self.artifact])
        receipt = gate.reconcile(frozen, lambda _: {"freeze_sha256": frozen["freeze_sha256"],
                                                  "status": "accepted", "receipt_id": "test-1"})
        self.assertEqual(receipt["status"], "accepted")


if __name__ == "__main__":
    unittest.main()

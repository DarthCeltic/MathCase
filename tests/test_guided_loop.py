import json
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

from mathcase.connect import catalog, fraction_server, guided_loop, pipeline, projection


def _note(**values):
    return json.dumps(values, sort_keys=True)


class GuidedLoopTests(unittest.TestCase):
    def test_prompt_is_discoverable_and_provider_free(self):
        result = fraction_server.mathcase_get_guided_prompt()
        self.assertEqual(result["data"]["prompt"]["first_slice"], ["TS01", "TS12", "TS14"])
        self.assertEqual(result["data"]["prompt"]["steps"][0]["step"], "pose")
        self.assertEqual(result["data"]["prompt"]["steps"][-1]["step"], "write_up")
        self.assertIn("receipt", result["data"]["prompt"]["claim_rule"])

    def _finish(self, claim, case_id, receipts, *, attack_receipts=None, witness=None):
        started = pipeline.start_pipeline(claim)["data"]
        pid = started["pipeline"]["pipeline_id"]
        with self.assertRaises(projection.ConnectRefusal) as skipped:
            pipeline.guided_step(pid, "check", "")
        self.assertEqual(skipped.exception.code, "GUIDED_STEP_ORDER")
        pose = pipeline.guided_step(pid, "pose", _note(assumptions=["Use the declared checker scope."], case_id=case_id))["data"]
        self.assertEqual(pose["next_actions"], ["guided_try_small_cases"])
        pipeline.guided_step(pid, "try_small_cases", _note(cases=[{"input": 1, "observation": "checked"}]))
        pipeline.guided_step(pid, "conjecture", _note(statement="The caller's proposed statement."))
        attack = pipeline.guided_step(pid, "attack", _note(
            witness_receipts=attack_receipts or receipts,
            witness=witness,
            refutes=bool(witness),
        ))["data"]
        self.assertEqual(attack["next_actions"], ["guided_choose_method"])
        pipeline.guided_step(pid, "choose_method", _note(methods=[
            {"name": "direct computation", "best_for": "small exact instances", "tradeoff": "bounded"},
            {"name": "structural proof", "best_for": "a reusable invariant", "tradeoff": "needs a proof"},
        ]))
        checked = pipeline.guided_step(pid, "check", _note(receipts=receipts))["data"]
        self.assertEqual(checked["next_actions"], ["guided_write_up"])
        statement = checked["pipeline"]["guided_session"]["records"][-1]["output"]["linked_receipts"][0]["statement"]
        current = pipeline.guided_step(pid, "write_up", _note(
            text=f"The checked statement {statement} is supported by its linked receipt.",
            not_proved="The caller wording is not proved beyond the checked instances.",
            next_question="What broader statement should be checked next?",
        ))
        session = current["data"]["pipeline"]["guided_session"]
        self.assertEqual(session["status"], "FINISHED")
        self.assertEqual(guided_loop.replay_receipt(session["receipt"])["status"], "REPLAY_MATCH")
        self.assertEqual(catalog.replay(session["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        restored = pipeline.pipeline_status(checkpoint=current["data"]["checkpoint"])["data"]
        self.assertEqual(restored["pipeline"]["guided_session"], session)
        return session

    def test_pose_refuses_unsupported_claim_before_any_guided_step(self):
        started = pipeline.start_pipeline("Explain the Riemann hypothesis in this session.")["data"]
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.guided_step(started["pipeline"]["pipeline_id"], "pose", _note(assumptions=[], case_id="not-a-registered-case"))
        self.assertEqual(refused.exception.code, "GUIDED_CASE_UNSUPPORTED")

    def test_prose_only_check_is_refused(self):
        started = pipeline.start_pipeline("Is 1+3+5+...+(2n-1)=n^2 for every n?")["data"]
        pid = started["pipeline"]["pipeline_id"]
        pipeline.guided_step(pid, "pose", _note(assumptions=["n is natural"], case_id="rational-arithmetic"))
        pipeline.guided_step(pid, "try_small_cases", _note(cases=[{"n": 1, "result": 1}]))
        pipeline.guided_step(pid, "conjecture", _note(statement="The odd-sum identity holds."))
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.guided_step(pid, "attack", _note(witness_receipts=[]))
        self.assertEqual(refused.exception.code, "GUIDED_RECEIPTS_REQUIRED")

    def test_false_gcd_receipt_is_replayed_and_recorded_as_refuted(self):
        receipt = catalog.check_case("bounded-concrete-math", {"operation": "gcd", "arguments": {"a": 84, "b": 30}, "expected": 7})["data"]["receipt"]
        self.assertEqual(receipt["verdict"], "CONCRETE_FALSE")
        session = self._finish("Give a certificate that gcd(84,30) = 7", "bounded-concrete-math", [receipt], witness={"a": 84, "b": 30, "claimed": 7})
        status = session["records"][5]["output"]["status_text"]
        self.assertIn("caller reports a counterexample; checked fact:", status)
        self.assertIn("gcd(84, 30)", status)

    def test_linked_statement_includes_verdict_and_write_up_must_quote_it(self):
        receipt = catalog.check_case("rational-arithmetic", {"claim": "1 + 3 + 5 = 10"})["data"]["receipt"]
        self.assertEqual(receipt["verdict"], "ARITHMETIC_FALSE")
        started = pipeline.start_pipeline("Check the odd-sum instance.")["data"]
        pid = started["pipeline"]["pipeline_id"]
        pipeline.guided_step(pid, "pose", _note(assumptions=["exact"], case_id="rational-arithmetic"))
        pipeline.guided_step(pid, "try_small_cases", _note(cases=[{"input": "1+3+5"}]))
        pipeline.guided_step(pid, "conjecture", _note(statement="The instance is true."))
        pipeline.guided_step(pid, "attack", _note(witness_receipts=[receipt]))
        pipeline.guided_step(pid, "choose_method", _note(methods=[
            {"name": "direct", "best_for": "small exact cases", "tradeoff": "bounded"},
            {"name": "proof", "best_for": "general claims", "tradeoff": "needs a proof"},
        ]))
        checked = pipeline.guided_step(pid, "check", _note(receipts=[receipt]))["data"]
        status = checked["pipeline"]["guided_session"]["records"][-1]["output"]["status_text"]
        self.assertIn("false: 1 + 3 + 5 = 10", status)
        with self.assertRaises(projection.ConnectRefusal) as bare:
            pipeline.guided_step(pid, "write_up", _note(
                text="1 + 3 + 5 = 10.", not_proved="The caller wording is not checked.", next_question="What next?",
            ))
        self.assertEqual(bare.exception.code, "GUIDED_WRITEUP_UNSUPPORTED")
        finished = pipeline.guided_step(pid, "write_up", _note(
            text="false: 1 + 3 + 5 = 10.", not_proved="The caller wording is not checked.", next_question="What next?",
        ))["data"]
        self.assertEqual(finished["pipeline"]["guided_session"]["records"][-2]["output"]["caller_reported_refutation"], False)

    def test_quadratic_counterexample_receipt_is_linked_at_n_40(self):
        receipt = catalog.check_case("integer-primality-factorization", {"n": "1681"})["data"]["receipt"]
        self.assertEqual(receipt["verdict"], "COMPOSITE")
        session = self._finish(
            "Is n^2+n+41 prime for every n?", "integer-primality-factorization", [receipt],
            witness={"n": 40, "value": 1681, "factorization": [41, 41]},
        )
        self.assertIn("composite: 1681", session["records"][5]["output"]["status_text"])
        self.assertNotIn("composite: 1681 is composite", session["records"][5]["output"]["status_text"])

    def test_odd_sum_uses_instance_receipts_and_does_not_claim_universal_proof(self):
        receipts = [
            catalog.check_case("rational-arithmetic", {"claim": "1 + 3 = 4"})["data"]["receipt"],
            catalog.check_case("rational-arithmetic", {"claim": "1 + 3 + 5 = 9"})["data"]["receipt"],
        ]
        session = self._finish("Is 1+3+5+...+(2n-1) = n^2 for every n?", "rational-arithmetic", receipts)
        status = session["records"][5]["output"]["status_text"]
        self.assertIn("checked instances:", status)
        self.assertIn("Not proved for all n", status)

    def test_linked_receipt_with_changed_number_is_rejected_at_link_time(self):
        receipt = catalog.check_case("rational-arithmetic", {"claim": "1 + 3 = 4"})["data"]["receipt"]
        altered = {**receipt, "claim": "1 + 3 = 5"}
        started = pipeline.start_pipeline("Check this instance.")["data"]
        pid = started["pipeline"]["pipeline_id"]
        pipeline.guided_step(pid, "pose", _note(assumptions=["exact"], case_id="rational-arithmetic"))
        pipeline.guided_step(pid, "try_small_cases", _note(cases=[{"input": 1}]))
        pipeline.guided_step(pid, "conjecture", _note(statement="The instance is true."))
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.guided_step(pid, "attack", _note(witness_receipts=[altered]))
        self.assertEqual(refused.exception.code, "GUIDED_RECEIPT_REJECTED")

    def test_refuting_witness_cannot_reuse_a_receipt_for_another_input(self):
        receipt = catalog.check_case(
            "bounded-concrete-math",
            {"operation": "gcd", "arguments": {"a": 84, "b": 30}, "expected": 7},
        )["data"]["receipt"]
        started = pipeline.start_pipeline("Give a certificate that gcd(100,75) = 25.")["data"]
        pid = started["pipeline"]["pipeline_id"]
        pipeline.guided_step(pid, "pose", _note(assumptions=["exact integers"], case_id="bounded-concrete-math"))
        pipeline.guided_step(pid, "try_small_cases", _note(cases=[{"a": 100, "b": 75}]))
        pipeline.guided_step(pid, "conjecture", _note(statement="gcd(100,75) = 25"))
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.guided_step(
                pid,
                "attack",
                _note(
                    witness_receipts=[receipt],
                    witness={"a": 100, "b": 75, "claimed": 25},
                    refutes=True,
                ),
            )
        self.assertEqual(refused.exception.code, "GUIDED_WITNESS_MISMATCH")

    def test_guided_receipt_replay_checks_each_ordered_record_digest(self):
        receipt = catalog.check_case("rational-arithmetic", {"claim": "1 + 3 = 4"})["data"]["receipt"]
        session = self._finish("Check this instance.", "rational-arithmetic", [receipt])
        tampered = json.loads(json.dumps(session["receipt"]))
        tampered["records"][0]["supplied"]["assumptions"] = ["changed"]
        core = {key: value for key, value in tampered.items() if key not in {"schema", "receipt_sha256"}}
        tampered["receipt_sha256"] = guided_loop._sha(core)
        with self.assertRaises(projection.ConnectRefusal) as refused:
            guided_loop.replay_receipt(tampered)
        self.assertEqual(refused.exception.code, "GUIDED_RECEIPT_MISMATCH")

    def test_registered_package_replay_is_a_verified_link(self):
        receipt = catalog.check_case("matrix-exponent-2x2-v1", {"action": "run"})["data"]["receipt"]
        replayed = catalog.replay(receipt)
        self.assertEqual(replayed["data"]["status"], "REGISTERED_REPLAY_MATCH")
        linked = guided_loop._link_receipts([receipt], field="receipts")
        self.assertEqual(linked[0]["case_id"], "matrix-exponent-2x2-v1")
        self.assertEqual(linked[0]["verdict"], "REGISTERED_REPLAY_MATCH")
        self.assertIn("ordinary/Strassen multiplication", linked[0]["statement"])

    def test_malformed_link_metadata_is_a_guided_refusal(self):
        receipt = catalog.check_case("rational-arithmetic", {"claim": "1 + 3 = 4"})["data"]["receipt"]
        with self.assertRaises(projection.ConnectRefusal) as bad_statement:
            guided_loop._link_receipts([{"receipt": receipt, "statement": 4}], field="receipts")
        self.assertEqual(bad_statement.exception.code, "GUIDED_RECEIPT_INVALID")

        started = pipeline.start_pipeline("Check one exact instance.")["data"]
        pid = started["pipeline"]["pipeline_id"]
        pipeline.guided_step(pid, "pose", _note(assumptions=["exact"], case_id="rational-arithmetic"))
        pipeline.guided_step(pid, "try_small_cases", _note(cases=[{"input": 1}]))
        pipeline.guided_step(pid, "conjecture", _note(statement="The instance is true."))
        with self.assertRaises(projection.ConnectRefusal) as bad_refutes:
            pipeline.guided_step(pid, "attack", _note(witness_receipts=[receipt], refutes="false"))
        self.assertEqual(bad_refutes.exception.code, "GUIDED_ATTACK_INVALID")

    def test_write_up_requires_a_statement_or_digest_not_the_word_receipt(self):
        receipt = catalog.check_case("rational-arithmetic", {"claim": "1 + 3 = 4"})["data"]["receipt"]
        started = pipeline.start_pipeline("Check this instance.")["data"]
        pid = started["pipeline"]["pipeline_id"]
        pipeline.guided_step(pid, "pose", _note(assumptions=["exact"], case_id="rational-arithmetic"))
        pipeline.guided_step(pid, "try_small_cases", _note(cases=[{"input": 1}]))
        pipeline.guided_step(pid, "conjecture", _note(statement="The instance is true."))
        pipeline.guided_step(pid, "attack", _note(witness_receipts=[receipt]))
        pipeline.guided_step(pid, "choose_method", _note(methods=[
            {"name": "direct", "best_for": "small inputs", "tradeoff": "bounded"},
            {"name": "proof", "best_for": "all inputs", "tradeoff": "more work"},
        ]))
        pipeline.guided_step(pid, "check", _note(receipts=[receipt]))
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.guided_step(pid, "write_up", _note(text="This receipt proves everything.", not_proved="Not proved.", next_question="What next?"))
        self.assertEqual(refused.exception.code, "GUIDED_WRITEUP_UNSUPPORTED")


@unittest.skipUnless(find_spec("mcp") is not None, "requires the pinned MCP SDK")
class GuidedLoopProtocolTests(unittest.TestCase):
    async def _protocol_flow(self):
        from mcp import Client, StdioServerParameters

        async with Client(StdioServerParameters(
            command=sys.executable,
            cwd=str(Path(__file__).resolve().parents[1]),
            args=["-B", "-m", "mathcase.connect.mcp_server"],
        ), read_timeout_seconds=15) as client:
            self.client = client
            await self._run_protocol_controls()

    async def call(self, name, arguments):
        result = await self.client.call_tool(name, arguments)
        self.assertFalse(result.is_error, name)
        return result.structured_content

    async def prepare(self, claim, case_id):
        started = await self.call("mathcase_start_pipeline", {"claim": claim})
        pid = started["data"]["pipeline"]["pipeline_id"]
        await self.call("mathcase_guided_step", {
            "pipeline_id": pid, "step": "pose",
            "note": _note(assumptions=["Use the registered checker scope."], case_id=case_id),
        })
        await self.call("mathcase_guided_step", {
            "pipeline_id": pid, "step": "try_small_cases",
            "note": _note(cases=[{"input": 1, "observation": "recorded"}]),
        })
        await self.call("mathcase_guided_step", {
            "pipeline_id": pid, "step": "conjecture",
            "note": _note(statement="The caller's proposed statement."),
        })
        return pid

    async def advance_to_check(self, pid, receipt, *, witness=None, refutes=False):
        await self.call("mathcase_guided_step", {
            "pipeline_id": pid, "step": "attack",
            "note": _note(witness_receipts=[receipt], witness=witness, refutes=refutes),
        })
        await self.call("mathcase_guided_step", {
            "pipeline_id": pid, "step": "choose_method",
            "note": _note(methods=[
                {"name": "direct", "best_for": "small exact cases", "tradeoff": "bounded"},
                {"name": "proof", "best_for": "general claims", "tradeoff": "requires a proof"},
            ]),
        })

    async def _run_protocol_controls(self):
        false_gcd = (await self.call("mathcase_check_case", {
            "case_id": "bounded-concrete-math",
            "inputs": {"operation": "gcd", "arguments": {"a": 84, "b": 30}, "expected": 7},
        })) ["data"]["receipt"]
        composite = (await self.call("mathcase_check_case", {
            "case_id": "integer-primality-factorization", "inputs": {"n": "1681"},
        })) ["data"]["receipt"]
        instance = (await self.call("mathcase_check_case", {
            "case_id": "rational-arithmetic", "inputs": {"claim": "1 + 3 = 4"},
        })) ["data"]["receipt"]
        parity = (await self.call("mathcase_check_case", {
            "case_id": "odd-sum-parity",
            "inputs": {"left_parity": "odd", "right_parity": "odd", "conclusion_parity": "even"},
        })) ["data"]["receipt"]

        # A prose claim cannot pass check without a linked checker receipt.
        pid = await self.prepare("Check this prose claim.", "rational-arithmetic")
        await self.advance_to_check(pid, instance)
        refused = await self.client.call_tool("mathcase_guided_step", {
            "pipeline_id": pid, "step": "check", "note": _note(receipts=[]),
        })
        self.assertFalse(refused.is_error)
        self.assertEqual(refused.structured_content["code"], "GUIDED_RECEIPTS_REQUIRED")

        # A false concrete receipt is recorded as a refutation, not a session verdict.
        pid = await self.prepare("Give a certificate that gcd(84,30) = 7", "bounded-concrete-math")
        await self.advance_to_check(pid, false_gcd, witness={"a": 84, "b": 30, "claimed": 7}, refutes=True)
        checked = await self.call("mathcase_guided_step", {
            "pipeline_id": pid, "step": "check", "note": _note(receipts=[false_gcd]),
        })
        self.assertIn("caller reports a counterexample; checked fact:", checked["data"]["pipeline"]["guided_session"]["records"][-1]["output"]["status_text"])

        # A caller may report a counterexample, but MathCase labels the claim
        # rather than pretending the linked positive fact refuted it.
        pid = await self.prepare("Is n^2+n+41 always prime?", "rational-arithmetic")
        await self.advance_to_check(pid, instance, witness={"n": 2}, refutes=True)
        checked = await self.call("mathcase_guided_step", {
            "pipeline_id": pid, "step": "check", "note": _note(receipts=[instance]),
        })
        output = checked["data"]["pipeline"]["guided_session"]["records"][-1]["output"]
        self.assertIn("caller reports a counterexample; checked fact:", output["status_text"])
        self.assertTrue(output["caller_reported_refutation"])

        # The caller supplies n=40; MathCase links the independently checked 1681 witness.
        pid = await self.prepare("Is n^2+n+41 prime for every n?", "integer-primality-factorization")
        await self.advance_to_check(pid, composite, witness={"n": 40, "value": 1681, "factorization": [41, 41]}, refutes=True)
        checked = await self.call("mathcase_guided_step", {
            "pipeline_id": pid, "step": "check",
            "note": _note(receipts=[composite], witness={"n": 40, "value": 1681}),
        })
        self.assertIn("composite: 1681", checked["data"]["pipeline"]["guided_session"]["records"][-1]["output"]["status_text"])

        # Instance receipts for a universal identity are reported as instances only.
        pid = await self.prepare("Is odd + odd always even for every instance?", "odd-sum-parity")
        await self.advance_to_check(pid, parity)
        checked = await self.call("mathcase_guided_step", {
            "pipeline_id": pid, "step": "check", "note": _note(receipts=[parity, instance]),
        })
        status = checked["data"]["pipeline"]["guided_session"]["records"][-1]["output"]["status_text"]
        self.assertIn("checked instances:", status)
        self.assertIn("Not proved for all n", status)

        # Rehashing a linked receipt after changing its claim is refused at link time.
        altered = {**instance, "claim": "1 + 3 = 5"}
        pid = await self.prepare("Check this altered receipt.", "rational-arithmetic")
        rejected = await self.client.call_tool("mathcase_guided_step", {
            "pipeline_id": pid, "step": "attack", "note": _note(witness_receipts=[altered]),
        })
        self.assertFalse(rejected.is_error)
        self.assertEqual(rejected.structured_content["code"], "GUIDED_RECEIPT_REJECTED")

    def test_tools_call_receipt_linking_controls(self):
        import anyio
        anyio.run(self._protocol_flow)


if __name__ == "__main__":
    unittest.main()

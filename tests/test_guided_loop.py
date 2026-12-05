import json
import unittest

from mathcase.connect import fraction_server, guided_loop, pipeline, projection


def _note(**values):
    return json.dumps(values, sort_keys=True)


class GuidedLoopTests(unittest.TestCase):
    def test_prompt_is_discoverable_and_provider_free(self):
        result = fraction_server.mathcase_get_guided_prompt()
        self.assertEqual(result["data"]["prompt"]["first_slice"], ["TS01", "TS12", "TS14"])
        self.assertEqual(result["data"]["prompt"]["steps"][0]["step"], "pose")
        self.assertEqual(result["data"]["prompt"]["steps"][-1]["step"], "write_up")
        self.assertIn("receipt", result["data"]["prompt"]["claim_rule"])

    def _finish(self, claim, *, attack_assertion=None):
        started = pipeline.start_pipeline(claim)["data"]
        pid = started["pipeline"]["pipeline_id"]
        with self.assertRaises(projection.ConnectRefusal) as skipped:
            pipeline.guided_step(pid, "check", "")
        self.assertEqual(skipped.exception.code, "GUIDED_STEP_ORDER")
        steps = [
            ("pose", _note(assumptions=["Use the domain stated in the question."])),
            ("try_small_cases", _note(cases=[{"input": 1, "observation": "checked"}, {"input": 2, "observation": "checked"}])),
            ("conjecture", _note(statement="The stated claim holds within its declared scope.")),
            ("attack", ""),
            ("choose_method", _note(methods=[
                {"name": "direct computation", "best_for": "small exact instances", "tradeoff": "bounded rather than universal"},
                {"name": "structural proof", "best_for": "a reusable invariant", "tradeoff": "requires a proof of the invariant"},
            ])),
            ("check", ""),
            ("write_up", _note(
                text="The checked result is supported by the receipt.",
                not_proved="The finite check is not proved for every possible input.",
                next_question="What broader case should be checked next?",
            )),
        ]
        current = None
        for step, note in steps:
            current = pipeline.guided_step(pid, step, note)
        data = current["data"]
        session = data["pipeline"]["guided_session"]
        self.assertEqual(session["status"], "FINISHED")
        self.assertIsNotNone(session["receipt"])
        self.assertEqual(guided_loop.replay_receipt(session["receipt"])["status"], "REPLAY_MATCH")
        restored = pipeline.pipeline_status(checkpoint=data["checkpoint"])["data"]
        self.assertEqual(restored["pipeline"]["guided_session"], session)
        if attack_assertion:
            attack = next(row for row in session["records"] if row["step"] == "attack")["output"]
            attack_assertion(attack)
        return data

    def test_ts01_identity_session_replays(self):
        self._finish("For every natural n, 1 + 3 + ... + (2n - 1) = n^2.")

    def test_ts12_attack_finds_n_41(self):
        self._finish(
            "The conjecture n^2+n+41 is prime for every natural n.",
            attack_assertion=lambda attack: self.assertEqual(attack["counterexample"]["n"], 41),
        )

    def test_ts14_certificate_session_replays(self):
        self._finish("gcd(84,30)=6 with a certificate.")

    def test_unsupported_writeup_is_refused(self):
        started = pipeline.start_pipeline("For every natural n, 1 + 3 + ... + (2n - 1) = n^2.")["data"]
        pid = started["pipeline"]["pipeline_id"]
        notes = [
            ("pose", _note(assumptions=[])),
            ("try_small_cases", _note(cases=[1])),
            ("conjecture", _note(statement="The identity holds.")),
            ("attack", ""),
            ("choose_method", _note(methods=[
                {"name": "direct", "best_for": "small inputs", "tradeoff": "bounded"},
                {"name": "induction", "best_for": "all natural n", "tradeoff": "needs a proof"},
            ])),
            ("check", ""),
        ]
        for step, note in notes:
            result = pipeline.guided_step(pid, step, note)
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.guided_step(pid, "write_up", _note(
                text="The identity is true for every n.",
                not_proved="None.",
                next_question="What is next?",
            ))
        self.assertEqual(refused.exception.code, "GUIDED_WRITEUP_UNSUPPORTED")


if __name__ == "__main__":
    unittest.main()

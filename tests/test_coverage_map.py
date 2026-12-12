import copy
import json
import re
import unittest

from mathcase.connect import catalog, coverage, fraction_server, pipeline, projection


class CoverageMapTests(unittest.TestCase):
    def test_primality_disclosure_separates_its_exact_finite_and_certified_routes(self):
        row = next(row for row in coverage.get_map()["data"]["entries"] if row["kind"] == "bounded primality")
        self.assertIn("first 13 prime bases below 3317044064679887385961981", row["checked_by"])
        self.assertIn("below 3317044064679887385961981", row["boundary"])
        self.assertIn("larger prime answers", row["boundary"])
        self.assertIn("historical profiles", row["boundary"])

    @staticmethod
    def _structured_example(example: str) -> tuple[str, str, str] | None:
        if not example.startswith("kind="):
            return None
        kind, marker, rest = example.partition(", problem='")
        if not marker:
            raise AssertionError(f"malformed structured coverage example: {example}")
        problem, answer = rest.rsplit("', answer='", 1)
        if not answer.endswith("'"):
            raise AssertionError(f"malformed structured coverage example: {example}")
        return kind.removeprefix("kind="), problem, answer[:-1]

    def test_every_structured_map_example_is_a_true_checked_claim(self):
        from mathcase.connect import fraction_server

        checked = 0
        for row in coverage.get_map()["data"]["entries"]:
            for example in row["examples"]:
                parsed = self._structured_example(example)
                if parsed is None:
                    continue
                kind, problem, answer = parsed
                with self.subTest(kind=kind, example=example):
                    result = fraction_server.mathcase_check_math(kind, problem, answer)
                    self.assertTrue(result.get("data"), result)
                    verdict = result["data"]["verdict"]
                    self.assertTrue(verdict.endswith("_TRUE"), result)
                checked += 1
        self.assertGreaterEqual(checked, 60)

    def test_engine_map_has_states_examples_and_boundaries(self):
        result = coverage.get_map()
        data = result["data"]
        self.assertEqual(data["schema"], "mathcase-coverage-map-v1")
        self.assertGreaterEqual(len(data["entries"]), 8)
        self.assertEqual({row["state"] for row in data["entries"]}, {
            "answers", "checked_structured_not_plain", "recognised_not_yet_checkable", "not_yet",
        })
        for row in data["entries"]:
            self.assertTrue(row["kind"])
            self.assertTrue(row["examples"])
            self.assertTrue(row["checked_by"])
            self.assertTrue(row["boundary"])
        self.assertEqual(sum(data["state_counts"].values()), len(data["entries"]))

    def test_map_kind_names_are_unique_and_linear_inequalities_have_one_true_row(self):
        rows = coverage.get_map()["data"]["entries"]
        kinds = [row["kind"] for row in rows]
        self.assertEqual(len(kinds), len(set(kinds)))
        linear = [row for row in rows if row["kind"] == "linear inequalities"]
        self.assertEqual(len(linear), 1)
        self.assertEqual(linear[0]["state"], "checked_structured_not_plain")

    def test_motion_row_states_answer_and_decline_boundary(self):
        row = next(row for row in coverage.get_map()["data"]["entries"] if row["kind"] == "two-traveler motion")
        self.assertEqual(row["state"], "answers")
        self.assertTrue(any("runners" in example and "opposite ends" in example for example in row["examples"]))
        self.assertTrue(any("Ann" in example and "Ben" in example for example in row["examples"]))
        self.assertIn("ambiguous positions", row["boundary"])

    def test_linear_inequality_set_form_runs_through_registered_checker(self):
        row = next(row for row in coverage.get_map()["data"]["entries"] if row["kind"] == "linear inequalities")
        example = next(example for example in row["examples"] if example.startswith("case=linear-integer-implication"))
        payload = json.loads(re.search(r"inputs='(.+)'$", example).group(1))
        result = fraction_server.mathcase_check_case("linear-integer-implication", payload)
        self.assertEqual(result["data"]["verdict"], "TRUE")
        self.assertEqual(catalog.replay(result["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_map_is_copy_safe_and_keeps_open_claims_bounded(self):
        first = coverage.get_map()["data"]
        first["entries"][0]["examples"].append("tampered")
        second = coverage.get_map()["data"]
        self.assertNotIn("tampered", second["entries"][0]["examples"])
        open_rows = [row for row in second["entries"] if row["state"] == "not_yet"]
        self.assertTrue(any("Explore" in row["checked_by"] for row in open_rows))

    def test_typed_only_rows_keep_their_declared_boundary(self):
        rows = coverage.get_map()["data"]["entries"]
        self.assertEqual(
            [row["kind"] for row in rows if row["state"] == "recognised_not_yet_checkable"],
            ["triangle midpoint", "guided proof and revision"],
        )
        self.assertEqual(
            [row["kind"] for row in rows if row["state"] == "checked_structured_not_plain" and row["kind"] == "linear inequalities"],
            ["linear inequalities"],
        )

    def test_every_map_example_reaches_the_declared_engine_state(self):
        for row in coverage.get_map()["data"]["entries"]:
            for question in row["examples"]:
                with self.subTest(kind=row["kind"], question=question):
                    state = pipeline.start_pipeline(question)["data"]["pipeline"]
                    if row["state"] == "answers":
                        self.assertIn(state["status"], {"NATIVE_CHECKED", "READY_FOR_LEAN_CHECK"})
                        self.assertTrue(state["formalization"].get("plain_answer"))
                    elif row["state"] == "recognised_not_yet_checkable":
                        self.assertEqual(state["status"], "NEEDS_FORMALIZATION_REVIEW")
                    else:
                        self.assertEqual(state["status"], "NEEDS_FORMALIZATION_REVIEW")

    def test_every_map_example_reaches_the_declared_plain_question_surface(self):
        for row in coverage.get_map()["data"]["entries"]:
            for question in row["examples"]:
                with self.subTest(kind=row["kind"], question=question):
                    result = fraction_server.mathcase_plain_question(question)
                    data = result["data"]
                    if row["state"] == "answers":
                        self.assertIn(data["status"], {"NATIVE_CHECKED", "READY_FOR_LEAN_CHECK"})
                        self.assertTrue(data.get("answer_sentence"))
                        self.assertTrue(data.get("receipt_sha256"))
                    elif row["state"] == "recognised_not_yet_checkable":
                        self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
                        self.assertTrue(data.get("answer_sentence"))
                        self.assertTrue(data.get("questions"))
                    else:
                        self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
                        self.assertTrue(data.get("answer_sentence"))
                        self.assertTrue(data.get("questions"))
                        self.assertNotIn("unique safe proposition", data["answer_sentence"])

    def test_every_answered_example_replays_and_rejects_a_changed_field(self):
        for row in coverage.get_map()["data"]["entries"]:
            if row["state"] != "answers":
                continue
            for question in row["examples"]:
                with self.subTest(kind=row["kind"], question=question):
                    data = fraction_server.mathcase_plain_question(question)["data"]
                    receipt = data["receipt"]
                    self.assertIsInstance(receipt, dict)
                    self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                    changed = copy.deepcopy(receipt)
                    changed["receipt_sha256"] = "0" * 64
                    with self.assertRaises(projection.ConnectRefusal):
                        catalog.replay(changed)


if __name__ == "__main__":
    unittest.main()

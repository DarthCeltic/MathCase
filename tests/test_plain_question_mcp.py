import unittest

from mathcase.connect import fraction_server


class PlainQuestionMCPTests(unittest.TestCase):
    def test_checked_projection_matches_pipeline_owned_sentence(self):
        result = fraction_server.mathcase_plain_question("What is 2 + 2?")
        data = result["data"]
        self.assertEqual(data["schema"], "mathcase-plain-question-v1")
        self.assertEqual(data["answer_sentence"], "2 + 2 = 4")
        self.assertTrue(data["how_worked"])
        self.assertTrue(data["receipt_sha256"])
        self.assertIn("Not yet proved in Lean", data["not_checked"])

    def test_decline_projection_has_next_questions_and_no_receipt(self):
        result = fraction_server.mathcase_plain_question("What is the square root of 2?")
        data = result["data"]
        self.assertIsNone(data["receipt"])
        self.assertTrue(data["questions"])
        self.assertIn("No checker ran", data["not_checked"])

    def test_current_copy_uses_plain_boundaries_not_internal_formalization_jargon(self):
        declined = fraction_server.mathcase_plain_question("Explain this graph claim")["data"]
        visible = " ".join([
            declined["answer_sentence"],
            *declined["how_worked"],
            declined["not_checked"],
            *declined["questions"],
        ])
        for phrase in ("unique safe proposition", "open formalization", "objects, assumptions, and conclusion"):
            self.assertNotIn(phrase, visible)
        self.assertIn("mathematical kind", visible)

        checked = fraction_server.mathcase_plain_question("What is 2 + 2?")["data"]
        self.assertNotIn("Run the pinned Lean checker", " ".join(checked["how_worked"]))
        self.assertIn("Not yet proved in Lean", checked["not_checked"])


if __name__ == "__main__":
    unittest.main()

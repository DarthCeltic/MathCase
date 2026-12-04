import unittest

from scripts.plain_question_scoreboard import run_scoreboard


class PlainQuestionScoreboardTests(unittest.TestCase):
    def test_release_baseline_has_no_wrong_verified_rows(self):
        report = run_scoreboard()
        self.assertEqual(report["question_count"], 30)
        self.assertEqual(report["counts"]["checked_wrong"], 0)
        self.assertEqual(report["counts"]["checked_right"], 13)
        self.assertEqual(report["counts"]["declined_useful_reason"], 17)
        self.assertEqual(report["counts"]["declined_no_route"], 0)
        self.assertEqual(report["changed_controls_passed"], 13)
        self.assertTrue(report["replay_controls"]["all_checked_receipts_replayed"])
        self.assertEqual(report["replay_controls"]["provider_calls"], 0)
        self.assertEqual(report["replay_controls"]["paid_credits_used"], 0)


if __name__ == "__main__":
    unittest.main()

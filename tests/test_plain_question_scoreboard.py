import hashlib
import unittest
from pathlib import Path

from scripts.plain_question_scoreboard import run_scoreboard


ROOT = Path(__file__).resolve().parents[1]
HISTORICAL_HASHES = {
    "docs/scoreboard-20261204-v1-historical.json": "635bcacd73258ae1fd2011f7a151cdc8c4145e4f0c2eee672b5ba6dd6307e57e",
    "docs/scoreboard-20261204-v1-historical.md": "1678b67bb35c04ca13f5ef4a67a290b0be94f4a8f33a792d94f0640a9c00b2da",
    "docs/scoreboard-20261204.json": "a4e2887a591e0bd46d9b04e0e912e6eededf5009ae0a76088cc9e18e65ecb414",
    "docs/scoreboard-20261204.md": "4d13a40b05a76fc248140263ae2a27ad4b9450cbc760956323f05632aa7d3a08",
    "docs/scoreboard-20261206-v1-historical.json": "c6ee7a0595c717d302c947e45ae7c02d5721e06f8d660848b874b509320a6b13",
    "docs/scoreboard-20261206-v1-historical.md": "6f3286fe8b6aae5ca6a08fdea966f34d29c6b9cd0dae34b6c8a8cf928b9eb4b3",
}


class PlainQuestionScoreboardTests(unittest.TestCase):
    def test_v1_historical_artifacts_are_byte_stable(self):
        for relative, expected in HISTORICAL_HASHES.items():
            with self.subTest(relative=relative):
                self.assertEqual(hashlib.sha256((ROOT / relative).read_bytes()).hexdigest(), expected)

    def test_release_baseline_has_no_wrong_verified_rows(self):
        report = run_scoreboard()
        self.assertEqual(report["question_count"], 30)
        self.assertEqual(report["counts"]["checked_wrong"], 0)
        self.assertEqual(report["counts"]["checked_right"], 23)
        self.assertEqual(report["counts"]["declined_useful_reason"], 7)
        self.assertEqual(report["counts"]["declined_no_route"], 0)
        self.assertEqual(report["changed_controls_passed"], 23)
        self.assertTrue(report["replay_controls"]["all_checked_receipts_replayed"])
        self.assertEqual(report["replay_controls"]["provider_calls"], 0)
        self.assertEqual(report["replay_controls"]["paid_credits_used"], 0)

    def test_stated_scoreboard_numbers_match_the_run(self):
        counts = run_scoreboard()["counts"]
        right, declined = counts["checked_right"], counts["declined_useful_reason"]
        scoreboard = (ROOT / "docs" / "MATHCASE-SCOREBOARD.md").read_text(encoding="utf-8")
        wiki = (ROOT / "docs" / "MATHCASE-WIKI.md").read_text(encoding="utf-8")
        self.assertIn(f"| Checked and right | {right} |", scoreboard)
        self.assertIn(f"| Declined with a useful reason | {declined} |", scoreboard)
        self.assertIn(f"This reaches {right}/30 on the exact front door", scoreboard)
        self.assertIn(f"the {right}/30 provider-free scoreboard", wiki)
        self.assertIn(
            f"**{right} checked/right, 0 checked/wrong, {declined} useful declines, {right}/{right} changed-input",
            wiki,
        )


if __name__ == "__main__":
    unittest.main()

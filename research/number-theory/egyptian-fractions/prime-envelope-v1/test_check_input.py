import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import check_input


class InputReceiptTests(unittest.TestCase):
    SCRIPT = Path(__file__).with_name("check_input.py")

    def test_examples_and_scope(self):
        positive = check_input.evaluate(881, 3)
        self.assertEqual(positive["status"], "EXISTS_WITHIN_CAP")
        self.assertEqual(positive["witness"]["denominators"], [228, 10572, 16739])
        negative = check_input.evaluate(883, 3)
        self.assertEqual(negative["status"], "NO_TRIPLE_WITHIN_CAP")
        self.assertEqual(negative["cap"], 16777)
        self.assertEqual(check_input.evaluate(884, 3)["status"], "UNSUPPORTED_INPUT")
        self.assertEqual(check_input.evaluate(31, 0)["status"], "UNSUPPORTED_INPUT")
        self.assertIn(check_input.evaluate(887, 3)["status"], {"EXISTS_WITHIN_CAP", "NO_TRIPLE_WITHIN_CAP"})

    def test_receipt_replay_and_tamper(self):
        receipt = check_input.evaluate(881, 3)
        self.assertEqual(check_input.verify(receipt), (True, "REPLAY_MATCH"))
        receipt["witness"]["denominators"][0] += 1
        self.assertEqual(check_input.verify(receipt), (False, "RECEIPT_DIGEST_MISMATCH"))

    def test_legacy_browser_receipt_replay_and_tamper(self):
        fixture = Path(__file__).with_name("fixtures") / "browser-v1-883-s3.json"
        receipt = json.loads(fixture.read_text(encoding="utf-8"))
        self.assertEqual(check_input.verify(receipt), (True, "REPLAY_MATCH"))
        receipt["claim"] = receipt["claim"].replace("16777", "16776")
        self.assertEqual(check_input.verify(receipt), (False, "RECEIPT_DIGEST_MISMATCH"))

    def test_actual_browser_witness_fixture_replays(self):
        fixture = Path(__file__).with_name("fixtures") / "browser-v1-1181-s1.json"
        receipt = json.loads(fixture.read_text(encoding="utf-8"))
        self.assertEqual(check_input.verify(receipt), (True, "REPLAY_MATCH"))
        self.assertEqual(receipt["hit"]["triple"], [304, 18896, 22439])

        changed = json.loads(fixture.read_text(encoding="utf-8"))
        changed["input"]["s"] = 2
        self.assertEqual(check_input.verify(changed), (False, "RECEIPT_DIGEST_MISMATCH"))

    def test_new_prime_fixture_replays(self):
        fixture = Path(__file__).with_name("fixtures") / "prime-v1-887-s3.json"
        receipt = json.loads(fixture.read_text(encoding="utf-8"))
        self.assertEqual(check_input.verify(receipt), (True, "REPLAY_MATCH"))
        self.assertEqual(receipt["status"], "NO_TRIPLE_WITHIN_CAP")
        self.assertEqual(receipt["cap"], 16853)

    def test_browser_receipt_replays_through_the_command(self):
        fixture = Path(__file__).with_name("fixtures") / "browser-v1-883-s3.json"
        result = subprocess.run(
            [sys.executable, "-B", str(self.SCRIPT), "--verify", str(fixture)],
            cwd=self.SCRIPT.parent,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn('"status": "REPLAY_MATCH"', result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            damaged = Path(directory) / "damaged-browser.json"
            receipt = json.loads(fixture.read_text(encoding="utf-8"))
            receipt["claim"] = receipt["claim"].replace("16777", "16776")
            damaged.write_text(json.dumps(receipt), encoding="utf-8")
            rejected = subprocess.run(
                [sys.executable, "-O", str(self.SCRIPT), "--verify", str(damaged)],
                cwd=self.SCRIPT.parent,
                capture_output=True,
                text=True,
            )
            self.assertEqual(rejected.returncode, 1)
            self.assertIn('"valid": false', rejected.stdout)

    def test_verify_exit_status_is_nonzero_for_bad_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            receipt = check_input.evaluate(881, 3)
            receipt["witness"]["denominators"][0] += 1
            path.write_text(json.dumps(receipt), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-B", str(self.SCRIPT), "--verify", str(path)],
                cwd=self.SCRIPT.parent,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn('"valid": false', result.stdout)


if __name__ == "__main__":
    unittest.main()

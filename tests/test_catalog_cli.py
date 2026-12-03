import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

from scripts import mathcase_case_cli


class CatalogCliTests(unittest.TestCase):
    def run_cli(self, *args):
        output = io.StringIO()
        with redirect_stdout(output):
            code = mathcase_case_cli.main(list(args))
        return code, json.loads(output.getvalue())

    def test_probability_check_and_replay_use_catalog_contract(self):
        code, checked = self.run_cli(
            "check", "finite-binomial-probability", "--inputs",
            json.dumps({"n": 4, "k": 2, "expected_numerator": "3", "expected_denominator": "8"}),
        )
        self.assertEqual(code, 0)
        self.assertEqual(checked["data"]["verdict"], "PROBABILITY_VERIFIED")
        receipt = checked["data"]["receipt"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            path.write_text(json.dumps(receipt), encoding="utf-8")
            code, replayed = self.run_cli("replay", str(path))
        self.assertEqual(code, 0)
        self.assertEqual(replayed["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_invalid_json_is_nonzero_and_structured(self):
        code, result = self.run_cli("check", "polynomial-derivative", "--inputs", "[]")
        self.assertEqual(code, 1)
        self.assertTrue(result["refused"])
        self.assertEqual(result["code"], "CLI_JSON_INVALID")

    def test_registered_flagship_uses_catalog_check_and_replay(self):
        code, checked = self.run_cli(
            "check", "matrix-exponent-2x2-v1", "--inputs", json.dumps({"action": "run"})
        )
        self.assertEqual(code, 0)
        self.assertEqual(checked["data"]["verdict"], "REGISTERED_REPLAY_PASS")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registered-receipt.json"
            path.write_text(json.dumps(checked["data"]["receipt"]), encoding="utf-8")
            code, replayed = self.run_cli("replay", str(path))
        self.assertEqual(code, 0)
        self.assertEqual(replayed["data"]["status"], "REGISTERED_REPLAY_MATCH")


if __name__ == "__main__":
    unittest.main()

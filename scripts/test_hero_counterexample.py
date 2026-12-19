"""Check receipt/statement/source binding failures, not merely displayed prose."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from hero_counterexample import DIRECTORY, RECEIPT_PATH, STATEMENT_PATH, read_record


class CounterexampleBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        original = Path(__file__).resolve().parents[1]
        for relative in (RECEIPT_PATH, STATEMENT_PATH, "scripts/hero_counterexample.py"):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / relative, target)

    def test_changed_witness_is_rejected(self):
        self.assertEqual(read_record(self.root)["receipt"]["status"], "COUNTEREXAMPLE_CHECKED")
        path = self.root / RECEIPT_PATH
        value = json.loads(path.read_text())
        value["calculation"]["witness"] = 4
        path.write_text(json.dumps(value))
        with self.assertRaises(ValueError):
            read_record(self.root)

    def test_changed_statement_or_checker_is_rejected(self):
        path = self.root / STATEMENT_PATH
        raw = path.read_bytes()
        path.write_bytes(raw + b" ")
        with self.assertRaises(ValueError):
            read_record(self.root)
        path.write_bytes(raw)
        path = self.root / "scripts/hero_counterexample.py"
        path.write_bytes(path.read_bytes() + b"\n# different checker\n")
        with self.assertRaises(ValueError):
            read_record(self.root)


if __name__ == "__main__":
    unittest.main()

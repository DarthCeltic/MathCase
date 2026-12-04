import json
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "reproduction" / "mcp-question-coverage-v1"
SPEC = importlib.util.spec_from_file_location("check_breadth_audit", PACKET / "check_breadth_audit.py")
check_breadth_audit = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(check_breadth_audit)


class McpBreadthAuditTests(unittest.TestCase):
    def test_pinned_capture_is_valid(self):
        summary = check_breadth_audit.check(
            PACKET / "questions-msc2020.json",
            PACKET / "hosted-capture-1.9.0.json",
        )
        self.assertEqual(summary["question_count"], 90)
        self.assertEqual(summary["request_count"], 275)
        self.assertEqual(summary["replayable_plain_rows"], 20)
        self.assertEqual(summary["plain_replay_failures"], 0)
        self.assertEqual(summary["model_calls"], 0)

    def test_changed_capture_binding_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "changed.json"
            capture = json.loads((PACKET / "hosted-capture-1.9.0.json").read_text(encoding="utf-8"))
            capture["questions"][0]["plain"] = "receipt_replay_failed"
            changed.write_text(json.dumps(capture), encoding="utf-8")
            with self.assertRaises(SystemExit):
                check_breadth_audit.check(PACKET / "questions-msc2020.json", changed)


if __name__ == "__main__":
    unittest.main()

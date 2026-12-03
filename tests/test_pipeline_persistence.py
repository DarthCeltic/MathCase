from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mathcase.connect import pipeline
from mathcase.connect.projection import ConnectRefusal


ROOT = Path(__file__).resolve().parents[1]


class FilePipelinePersistenceTests(unittest.TestCase):
    def test_opt_in_store_reopens_id_after_memory_and_process_restart(self):
        with tempfile.TemporaryDirectory(prefix="mathcase-pipeline-store-") as temporary:
            with patch.dict(os.environ, {"MATHCASE_PIPELINE_STORE": temporary}, clear=False):
                started = pipeline.start_pipeline("2 + 2 = 4", "Durable case")
                data = started["data"]
                pipeline_id = data["pipeline"]["pipeline_id"]
                record = Path(temporary) / f"{pipeline_id}.json"
                self.assertTrue(record.is_file())
                if os.name != "nt":
                    self.assertLessEqual(record.stat().st_mode & 0o777, 0o600)

                pipeline._SESSIONS.pop(pipeline_id, None)
                resumed = pipeline.pipeline_status(pipeline_id)
                self.assertEqual(resumed["data"]["checkpoint"], data["checkpoint"])
                next_step = pipeline.continue_pipeline(pipeline_id, "add_result", note="saved")
                self.assertEqual(next_step["data"]["pipeline"]["events"][-1]["type"], "add_result")
                pipeline._SESSIONS.pop(pipeline_id, None)

                child = subprocess.run(
                    [sys.executable, "-B", "-c", (
                        "import json, sys; "
                        "from mathcase.connect import pipeline; "
                        "result = pipeline.pipeline_status(sys.argv[1]); "
                        "print(json.dumps(result, sort_keys=True))"
                    ), pipeline_id],
                    cwd=ROOT,
                    env={**os.environ, "MATHCASE_PIPELINE_STORE": temporary},
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
                restored = json.loads(child.stdout)
                self.assertEqual(restored["data"]["pipeline"]["status"], "USER_RESULT_ATTACHED")
                self.assertEqual(restored["data"]["checkpoint"], next_step["data"]["checkpoint"])

    def test_store_refuses_tampering_and_keeps_stateless_default(self):
        with tempfile.TemporaryDirectory(prefix="mathcase-pipeline-tamper-") as temporary:
            with patch.dict(os.environ, {"MATHCASE_PIPELINE_STORE": temporary}, clear=False):
                started = pipeline.start_pipeline("3 + 3 = 6")
                checkpoint = started["data"]["checkpoint"]
                pipeline_id = checkpoint["pipeline_id"]
                record = Path(temporary) / f"{pipeline_id}.json"
                tampered = json.loads(record.read_text(encoding="utf-8"))
                tampered["title"] = "changed outside the pipeline"
                record.write_text(json.dumps(tampered, sort_keys=True), encoding="utf-8")
                pipeline._SESSIONS.pop(pipeline_id, None)
                with self.assertRaises(ConnectRefusal) as rejected:
                    pipeline.pipeline_status(pipeline_id)
                self.assertEqual(rejected.exception.code, "PIPELINE_CHECKPOINT_MISMATCH")

        with patch.dict(os.environ, {"MATHCASE_PIPELINE_STORE": ""}, clear=False):
            started = pipeline.start_pipeline("4 + 4 = 8")
            pipeline_id = started["data"]["pipeline"]["pipeline_id"]
            self.assertEqual(pipeline.pipeline_status(pipeline_id)["data"]["checkpoint"], started["data"]["checkpoint"])


if __name__ == "__main__":
    unittest.main()

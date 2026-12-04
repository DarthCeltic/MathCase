from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_explanations.py"
ARTIFACT = ROOT / "reproduction" / "EXPLANATION_AUDIT.json"


class ExplanationAuditTests(unittest.TestCase):
    def test_committed_audit_is_reproducible(self):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), "--check", str(ARTIFACT)],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS_EXPLANATION_AUDIT 11 connectors", result.stdout)

    def test_changed_receipt_linkage_is_rejected(self):
        payload = json.loads(ARTIFACT.read_text(encoding="utf-8"))
        payload["rows"][0]["receipt_sha256"] = "0" * 64
        changed = (json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "explanation-audit.json"
            target.write_bytes(changed)
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(SCRIPT), "--check", str(target)],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("EXPLANATION_AUDIT_MISMATCH", result.stderr)

    def test_artifact_digest_is_stable(self):
        digest = hashlib.sha256(ARTIFACT.read_bytes()).hexdigest()
        self.assertRegex(digest, r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()

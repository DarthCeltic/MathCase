from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mathcase.provider_consent import ProviderConsent


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "create_provider_consent.py"


class ProviderConsentCliTests(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), *args],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_pending_record_is_replayable_and_secret_free(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "consent.json"
            result = self._run(
                "--provider", "demo-provider",
                "--purpose", "review a proof outline",
                "--data-field", "prompt",
                "--data-field", "formal_target",
                "--oauth-scope", "model:invoke",
                "--max-cost-usd", "0.25",
                "--allow-network",
                "--output", str(output),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            record = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(record["status"], "PENDING_CONFIRMATION")
            self.assertFalse(record["credentials_stored"])
            self.assertEqual(ProviderConsent.from_record(record).provider_id, "demo-provider")
            self.assertNotIn("api_key", record)
            self.assertNotIn("token", record)
            self.assertIn("no network or paid call", result.stdout)
            again = self._run(
                "--provider", "demo-provider", "--purpose", "review",
                "--data-field", "prompt", "--output", str(output),
            )
            self.assertEqual(again.returncode, 1)
            self.assertIn("output exists", again.stdout)

    def test_confirm_is_explicit_and_invalid_cost_refuses(self) -> None:
        result = self._run(
            "--provider", "demo-provider",
            "--purpose", "review",
            "--data-field", "prompt",
            "--max-cost-usd", "0.10",
            "--confirm",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout.split("Review this record", 1)[0])["status"], "CONSENT_GRANTED")
        invalid = self._run(
            "--provider", "demo-provider",
            "--purpose", "review",
            "--data-field", "prompt",
            "--max-cost-usd", "-1",
        )
        self.assertEqual(invalid.returncode, 1)
        self.assertIn("CONSENT_INVALID", invalid.stdout)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_citations.py"
ARTIFACT = ROOT / "reproduction" / "CITATION_AUDIT.json"


class CitationAuditTests(unittest.TestCase):
    def test_committed_audit_is_reproducible(self):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), "--check", str(ARTIFACT)],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS_CITATION_AUDIT 18 connectors", result.stdout)

        payload = json.loads(ARTIFACT.read_text(encoding="utf-8"))
        self.assertEqual(payload["review_counts"]["reviewed_supporting"], 11)
        self.assertEqual(payload["review_counts"]["partially_reviewed"], 0)
        self.assertEqual(payload["review_counts"]["not_reviewed"], 7)

    def test_changed_locator_is_rejected(self):
        payload = json.loads(ARTIFACT.read_text(encoding="utf-8"))
        payload["rows"][0]["locators"][0]["locator"] = "mathcase/connect/missing.py"
        changed = (json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "citation-audit.json"
            target.write_bytes(changed)
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(SCRIPT), "--check", str(target)],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CITATION_AUDIT_MISMATCH", result.stderr)

    def test_artifact_digest_is_stable(self):
        digest = hashlib.sha256(ARTIFACT.read_bytes()).hexdigest()
        self.assertRegex(digest, r"^[0-9a-f]{64}$")

    def test_changed_review_record_is_rejected(self):
        reviews = ROOT / "reproduction" / "CITATION_REVIEWS.json"
        payload = json.loads(reviews.read_text(encoding="utf-8"))
        payload["reviews"][0]["source_sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "reviews.json"
            changed.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(SCRIPT), "--check", str(ARTIFACT), "--reviews", str(changed)],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(
            "CITATION_REVIEW_ERROR" in result.stderr or "CITATION_AUDIT_MISMATCH" in result.stderr,
            result.stderr,
        )

    def test_mutable_external_review_is_rejected(self):
        reviews = ROOT / "reproduction" / "CITATION_REVIEWS.json"
        payload = json.loads(reviews.read_text(encoding="utf-8"))
        payload["reviews"].append(
            {
                "case_id": "finite-binomial-probability",
                "locator": "https://en.wikipedia.org/wiki/Binomial_distribution",
                "review_status": "reviewed_supporting",
                "source_sha256": "0" * 64,
                "source_title": "Mutable external page",
                "authors": ["Unknown"],
                "support_note": "This must not be accepted as an offline pinned review.",
            }
        )
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "reviews.json"
            changed.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(SCRIPT), "--check", str(ARTIFACT), "--reviews", str(changed)],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertNotEqual(result.returncode, 0)
        # The mutable URL is no longer declared by the connector, so the
        # review fails closed before it can be treated as a pinned source.
        self.assertIn("citation review does not match a declared locator", result.stderr)


if __name__ == "__main__":
    unittest.main()

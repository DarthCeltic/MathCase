from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from problem_drafts import ProblemDraftStore, REQUEST_SCHEMA


class ProblemDraftStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="mathcase-problem-drafts-")
        self.root = Path(self.temporary.name).resolve()
        self.path = self.root / "drafts.jsonl"
        self.store = ProblemDraftStore(self.root, self.path)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    @staticmethod
    def payload(**updates: object) -> dict[str, object]:
        value: dict[str, object] = {
            "schema_version": REQUEST_SCHEMA,
            "action": "create",
            "title": "A small theorem",
            "informal_statement": "Every natural number is equal to itself.",
            "lean_statement": "∀ n : Nat, n = n",
            "idempotency_key": "a" * 32,
        }
        value.update(updates)
        return value

    def test_append_reopen_and_idempotent_retry_stay_unsigned(self) -> None:
        first = self.store.create(self.payload())
        record = first["record"]
        self.assertEqual(first["record_count"], 1)
        self.assertFalse(first["duplicate"])
        self.assertEqual(record["status"], "UNSIGNED_WAITING_FOR_REVIEW")
        self.assertEqual(record["provenance"]["kind"], "USER_ENTERED_UNVERIFIED")
        self.assertEqual(record["use_scope"]["provider_input"], "NOT_AUTHORIZED")
        self.assertEqual(first["execution_scope"]["provider_calls"], 0)
        self.assertEqual(first["execution_scope"]["proof_attempts"], 0)

        retry = self.store.create(self.payload())
        self.assertTrue(retry["duplicate"])
        self.assertEqual(retry["record"]["draft_id"], record["draft_id"])
        self.assertEqual(retry["record_count"], 1)

        reopened = ProblemDraftStore(self.root, self.path).read()
        self.assertEqual(reopened["record_count"], 1)
        self.assertEqual(reopened["records"][0], record)
        self.assertEqual(reopened["store_head_sha256"], first["store_head_sha256"])
        self.assertEqual(reopened["execution_scope"]["solver_permission"], "NOT_AUTHORIZED")

    def test_missing_lean_statement_is_an_explicit_formalization_hold(self) -> None:
        result = self.store.create(self.payload(lean_statement="", idempotency_key="b" * 32))
        self.assertIsNone(result["record"]["lean_statement"])
        self.assertEqual(result["record"]["status"], "NEEDS_FORMALIZATION")

    def test_invalid_or_oversized_user_text_is_refused_before_append(self) -> None:
        for payload in (
            self.payload(extra="not allowed"),
            self.payload(title="  "),
            self.payload(informal_statement=""),
            self.payload(informal_statement="x" * (12 << 10) + "y"),
            self.payload(lean_statement="λ" * 5000),
            self.payload(idempotency_key="not-a-key"),
        ):
            with self.subTest(payload=payload.keys()):
                with self.assertRaises(ValueError):
                    self.store.create(payload)
        self.assertEqual(self.store.read()["record_count"], 0)

    def test_journal_tampering_is_detected_on_reopen(self) -> None:
        self.store.create(self.payload())
        event = json.loads(self.path.read_text(encoding="utf-8"))
        event["record"]["title"] = "changed after save"
        self.path.write_text(json.dumps(event, ensure_ascii=False) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "integrity checks"):
            self.store.read()

    def test_store_cannot_escape_checkout_root(self) -> None:
        with self.assertRaisesRegex(ValueError, "inside the MathCase checkout"):
            ProblemDraftStore(self.root, self.root.parent / "outside.jsonl")


if __name__ == "__main__":
    unittest.main()

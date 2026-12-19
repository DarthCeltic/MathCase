from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import two_congruence_proof_review_store as store


ROOT = Path(__file__).resolve().parents[1]
CASE_ID = "two-congruence-example"
ARTIFACT_SHA256 = "2dc3dfd9bd0fbfc4a6b9ea92464674f7fa4cf1e03a16aaf2779aabe64fa8f157"


class TwoCongruenceProofReviewStoreTests(unittest.TestCase):




    def test_exact_chunks_drafts_and_local_review_reopen(self) -> None:
        case_store = ROOT / "data" / "local" / "dossier-store" / "cases" / CASE_ID
        if not case_store.is_dir():
            self.skipTest(
                "the end-to-end companion reopen needs the owner's ignored local dossier and artifact"
            )
        with tempfile.TemporaryDirectory(prefix="mathcase-proof-review-") as temporary:
            review_path = Path(temporary) / "proof-reviews.jsonl"
            view = store.read_view(ROOT, CASE_ID, ARTIFACT_SHA256, review_store_path=review_path)
            self.assertEqual(view["status"], "REOPENED_EXACT_COMPANION")
            binding = view["binding"]
            self.assertEqual(len(binding["chunks"]), 4)
            self.assertEqual(len(binding["drafts"]), 5)
            self.assertEqual(binding["proof"]["typed_m4_receipt"], "NOT_ISSUED")
            self.assertEqual(binding["boundary"]["gate_effect"], "NONE")

            changed = copy.deepcopy(binding)
            changed["chunks"][0]["code_sha256"] = "0" * 64
            self.assertFalse(store._binding_matches({
                **store._current_binding(binding),
                "chunks": [{
                    "chunk_id": item["chunk_id"],
                    "source_start_line": item["source_start_line"],
                    "source_end_line": item["source_end_line"],
                    "code_sha256": item["code_sha256"],
                } for item in binding["chunks"]],
                "drafts": [{"tier": item["tier"], "text_sha256": item["text_sha256"]} for item in binding["drafts"]],
            }, changed))

            payload = {
                "schema_version": "mathcase-two-congruence-proof-review-submit-v1",
                "case_id": binding["case_id"],
                **{key: binding[key] for key in (
                    "m0_catalog_snapshot_sha256", "problem_statement_sha256", "parent_dossier_sha256",
                    "artifact_parent_dossier_sha256", "artifact_sha256", "companion_revision",
                    "companion_dossier_sha256",
                )},
                **{key: binding["proof"][key] for key in (
                    "source_sha256", "metrics_receipt_sha256", "run_receipt_sha256",
                    "preflight_receipt_sha256", "snapshot_manifest_sha256",
                )},
                "idempotency_key": "1" * 32,
                "reviewer_label": "Temporary automated check",
                "human_direction": {
                    "kind": "QUESTION",
                    "problem_statement_sha256": binding["problem_statement_sha256"],
                    "text": "Does the witness step make the negative solutions clear?",
                },
                "chunks": [{
                    "chunk_id": item["chunk_id"],
                    "source_start_line": item["source_start_line"],
                    "source_end_line": item["source_end_line"],
                    "code_sha256": item["code_sha256"],
                    "rating": "NOT_REVIEWED",
                    "comment": "",
                } for index, item in enumerate(binding["chunks"])],
                "drafts": [{
                    "tier": item["tier"], "text_sha256": item["text_sha256"],
                    "rating": "NOT_REVIEWED", "comment": "",
                } for item in binding["drafts"]],
            }
            saved = store.append_review(ROOT, payload, review_store_path=review_path)
            duplicate = store.append_review(ROOT, payload, review_store_path=review_path)
            self.assertEqual(saved["status"], "SAVED_AND_REOPENED")
            self.assertEqual(len(saved["reviews"]), 1)
            self.assertEqual(duplicate["status"], "REOPENED_IDEMPOTENT")
            self.assertTrue(duplicate["duplicate"])
            self.assertEqual(duplicate["record"]["identity_status"], "LOCAL_SELF_ATTESTATION_UNAUTHENTICATED")
            self.assertEqual(duplicate["record"]["m4_typed_receipt"], "NOT_ISSUED")
            self.assertEqual(duplicate["record"]["gate_effect"], "NONE")
            self.assertEqual(duplicate["record"]["training_use"], "NOT_AUTHORIZED")
            self.assertEqual(duplicate["record"]["human_direction"]["kind"], "QUESTION")
            self.assertEqual(duplicate["record"]["human_direction"]["problem_statement_sha256"], binding["problem_statement_sha256"])

    def test_review_append_and_reopen_are_portable_without_owner_local_case(self) -> None:
        proof = {
            "source_sha256": store.SOURCE_SHA256,
            "metrics_receipt_sha256": store.METRICS_SHA256,
            "run_receipt_sha256": store.RUN_SHA256,
            "preflight_receipt_sha256": store.PREFLIGHT_SHA256,
            "snapshot_manifest_sha256": store.SNAPSHOT_SHA256,
        }
        binding = {
            "case_id": CASE_ID,
            "m0_catalog_snapshot_sha256": "1" * 64,
            "problem_statement_sha256": "2" * 64,
            "parent_dossier_sha256": store.PARENT_DOSSIER_SHA256,
            "artifact_parent_dossier_sha256": "3" * 64,
            "artifact_sha256": ARTIFACT_SHA256,
            "companion_revision": store.COMPANION_REVISION,
            "companion_dossier_sha256": store.COMPANION_SHA256,
            "proof": proof,
            "chunks": [
                {
                    "chunk_id": chunk_id,
                    "source_start_line": start,
                    "source_end_line": end,
                    "code_sha256": f"{index + 1:064x}",
                }
                for index, (chunk_id, _title, start, end, _description)
                in enumerate(store.CHUNK_DEFINITIONS)
            ],
            "drafts": [
                {"tier": tier, "status": "DRAFT_ONLY", "text_sha256": f"{index + 11:064x}"}
                for index, tier in enumerate(store.REVIEW_TIERS)
            ],
        }
        payload = {
            "schema_version": "mathcase-two-congruence-proof-review-submit-v1",
            "case_id": CASE_ID,
            **{key: binding[key] for key in (
                "m0_catalog_snapshot_sha256", "problem_statement_sha256", "parent_dossier_sha256",
                "artifact_parent_dossier_sha256", "artifact_sha256", "companion_revision",
                "companion_dossier_sha256",
            )},
            **proof,
            "idempotency_key": "2" * 32,
            "reviewer_label": "Portable automated check",
            "human_direction": {
                "kind": "QUESTION",
                "problem_statement_sha256": binding["problem_statement_sha256"],
                "text": "Does the witness step make the negative solutions clear?",
            },
            "chunks": [
                {**item, "rating": "NEEDS_EXPERT_REVIEW" if index == 0 else "NOT_REVIEWED",
                 "comment": "Needs a subject-matter review." if index == 0 else ""}
                for index, item in enumerate(binding["chunks"])
            ],
            "drafts": [
                {"tier": item["tier"], "text_sha256": item["text_sha256"],
                 "rating": "NOT_REVIEWED", "comment": ""}
                for item in binding["drafts"]
            ],
        }

        with tempfile.TemporaryDirectory(prefix="mathcase-proof-review-portable-") as temporary:
            review_path = Path(temporary) / "proof-reviews.jsonl"
            with patch.object(store, "_read_companion", return_value=binding):
                reopened = store.read_view(
                    Path(temporary), CASE_ID, ARTIFACT_SHA256, review_store_path=review_path
                )
                saved = store.append_review(
                    Path(temporary), payload, review_store_path=review_path
                )
                duplicate = store.append_review(
                    Path(temporary), payload, review_store_path=review_path
                )

        self.assertEqual(reopened["status"], "REOPENED_EXACT_COMPANION")
        self.assertEqual(saved["status"], "SAVED_AND_REOPENED")
        legacy = copy.deepcopy(duplicate["record"])
        legacy["companion_revision"] = 7
        legacy["companion_dossier_sha256"] = store.ORIGINAL_COMPANION_SHA256
        self.assertTrue(store._review_record_valid(legacy))
        self.assertFalse(store._binding_matches(legacy, binding))
        self.assertEqual(len(saved["reviews"]), 1)
        self.assertEqual(duplicate["status"], "REOPENED_IDEMPOTENT")
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(duplicate["record"]["identity_status"], "LOCAL_SELF_ATTESTATION_UNAUTHENTICATED")
        self.assertEqual(duplicate["record"]["m4_typed_receipt"], "NOT_ISSUED")
        self.assertEqual(duplicate["record"]["m7_effect"], "NONE")
        self.assertEqual(duplicate["record"]["gate_effect"], "NONE")
        self.assertEqual(duplicate["record"]["training_use"], "NOT_AUTHORIZED")
        self.assertEqual(duplicate["record"]["human_direction"]["kind"], "QUESTION")
        self.assertEqual(duplicate["record"]["chunks"][0]["rating"], "NEEDS_EXPERT_REVIEW")

        changed = copy.deepcopy(binding)
        changed["chunks"][0]["code_sha256"] = "0" * 64
        self.assertFalse(store._binding_matches(duplicate["record"], changed))


if __name__ == "__main__":
    unittest.main()

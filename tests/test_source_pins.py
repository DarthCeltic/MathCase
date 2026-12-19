import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from mathcase.source_pins import verify_manifest


class SourcePinVerificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "data" / "local"
        self.raw = self.root / "raw"
        self.raw.mkdir(parents=True)
        self.repo = self.raw / "fixture"
        self.repo.mkdir()
        self._git("init", "-q")
        self._git("config", "user.name", "MathCase Test")
        self._git("config", "user.email", "mathcase-test@example.invalid")
        self._git("config", "core.autocrlf", "false")
        self.license_contents = b"Fixture source terms.\n"
        (self.repo / "LICENSE").write_bytes(self.license_contents)
        self._git("add", "LICENSE")
        self._git("commit", "-q", "-m", "fixture")
        self.manifest_path = self.root / "source-manifest.json"
        self.manifest = {
            "schema_version": "mathcase-local-source-manifest-v1",
            "corpus_ingested": False,
            "training_run_performed": False,
            "source_repositories": [
                {
                    "name": "fixture",
                    "local_path": "raw/fixture",
                    "commit": self._git("rev-parse", "HEAD"),
                    "working_tree_clean": True,
                    "license_evidence": [
                        {
                            "path": "LICENSE",
                            "sha256": hashlib.sha256(self.license_contents).hexdigest(),
                        }
                    ],
                }
            ],
        }
        self._write_manifest()

    def _git(self, *arguments: str) -> str:
        completed = subprocess.run(
            ["git", "-C", str(self.repo), *arguments],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()

    def _write_manifest(self) -> None:
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")

    def _add_reference_item(self) -> Path:
        bucket = self.root / "reference-only" / "arxiv"
        bucket.mkdir(parents=True)
        pdf = bucket / "2405.10387v1.pdf"
        pdf_bytes = b"%PDF-1.7\nfixture\n%%EOF\n"
        pdf.write_bytes(pdf_bytes)
        digest = hashlib.sha256(pdf_bytes).hexdigest()
        arxiv_id = "2405.10387v1"
        source_id = "arxiv_2405_10387v1"
        retrieved_at = "2026-10-20T08:00:00Z"
        reviewed_at = "2026-10-20T08:01:00Z"
        rights_evidence_id = "license_2405_10387v1_20261020"
        reviewer = "codex_source_review_20261020"
        abstract_url = f"https://arxiv.org/abs/{arxiv_id}"
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"
        license_url = "https://creativecommons.org/licenses/by/4.0/"
        attribution = "Fixture paper, by Test Author, arXiv:2405.10387v1, CC BY 4.0."
        terms_note = f"The exact version at {abstract_url} links to CC BY 4.0."
        item = {
            "source_id": source_id,
            "arxiv_id": arxiv_id,
            "version": "v1",
            "title": "Fixture paper",
            "authors": ["Test Author"],
            "abstract_url": abstract_url,
            "pdf_url": pdf_url,
            "local_path": "reference-only/arxiv/2405.10387v1.pdf",
            "bytes": len(pdf_bytes),
            "sha256": digest,
            "license": "CC-BY-4.0",
            "license_terms_url": license_url,
            "rights_evidence_id": rights_evidence_id,
            "rights_reviewer_id": reviewer,
            "rights_reviewed_at": reviewed_at,
            "retrieved_at": retrieved_at,
            "rights_status": "CLEARED",
            "allowed_uses": ["LOCAL_STORAGE", "REFERENCE"],
            "initial_taste_training": False,
            "model_input_approved": False,
            "public_export_approved": False,
            "attribution": attribution,
            "terms_note": terms_note,
        }
        item_manifest = {
            "schema_version": "mathcase-arxiv-reference-items-v1",
            "storage_bucket": "reference-only/arxiv",
            "training_performed": False,
            "items_indexed": False,
            "items": [item],
        }
        (self.root / "arxiv-reference-items.json").write_text(
            json.dumps(item_manifest), encoding="utf-8"
        )
        source = {
            "id": source_id,
            "url": abstract_url,
            "item_locator": f"arXiv:{arxiv_id} PDF",
            "source_lane": "ARXIV_EXPOSITION",
            "revision": arxiv_id,
            "retrieved_at": retrieved_at,
            "content_sha256": digest,
            "author_or_rights_holder": "Test Author (authors listed on arXiv record)",
            "license": "CC-BY-4.0",
            "license_terms_url": license_url,
            "terms_note": terms_note,
            "attribution": attribution,
            "allowed_uses": ["LOCAL_STORAGE", "REFERENCE"],
            "rights_reviewer_id": reviewer,
            "rights_reviewed_at": reviewed_at,
            "rights_evidence_id": rights_evidence_id,
            "rights_status": "CLEARED",
        }
        snapshot = {
            "schema_version": "mathcase-catalog-v1",
            "content_sha256": "a" * 64,
            "sources": [source],
            "problems": None,
        }
        (self.root / "arxiv-reference.snapshot.json").write_text(
            json.dumps(snapshot), encoding="utf-8"
        )
        self.manifest["approved_lanes"] = {
            "arxiv_exposition": {
                "status": "LOCAL_REFERENCE_ONLY",
                "storage_path": "reference-only/arxiv/",
                "items_manifest": "arxiv-reference-items.json",
                "catalog_snapshot": "arxiv-reference.snapshot.json",
                "item_count": 1,
                "allowed_uses": ["LOCAL_STORAGE", "REFERENCE"],
                "initial_taste_training": False,
                "model_input": False,
                "public_export": False,
            }
        }
        self._write_manifest()
        return pdf

    def _add_item_pin(self) -> Path:
        item_path = self.repo / "FormalConjectures" / "ErdosProblems" / "1.lean"
        item_path.parent.mkdir(parents=True)
        item_bytes = b"/- Apache-2.0 fixture item. -/\n"
        self._git("config", "core.autocrlf", "true")
        item_path.write_bytes(item_bytes.replace(b"\n", b"\r\n"))
        self._git("add", "FormalConjectures/ErdosProblems/1.lean")
        self._git("commit", "-q", "-m", "add item fixture")
        self.manifest["source_repositories"][0]["commit"] = self._git("rev-parse", "HEAD")
        self.manifest["source_repositories"][0]["item_pins"] = [
            {
                "path": "FormalConjectures/ErdosProblems/1.lean",
                "sha256": hashlib.sha256(item_bytes).hexdigest(),
            }
        ]
        self._write_manifest()
        return item_path

    def _add_m5_lane(self) -> dict[str, Path]:
        source_id = "mathlib_fixture_source"
        source_path_value = "Mathlib/Algebra/Group/Basic.lean"
        source_path = self.repo / source_path_value
        source_path.parent.mkdir(parents=True)
        source_bytes = b"lemma mul_one_div : True := by\n  trivial\n"
        source_path.write_bytes(source_bytes)
        self._git("add", source_path_value)
        self._git("commit", "-q", "-m", "add M5 source fixture")
        source_revision = self._git("rev-parse", "HEAD")
        source_sha256 = hashlib.sha256(source_bytes).hexdigest()
        repository = self.manifest["source_repositories"][0]
        repository["name"] = "mathlib4"
        repository["commit"] = source_revision
        repository["item_pins"] = [{"path": source_path_value, "sha256": source_sha256}]

        storage_relative = "staging/mathlib-proof-index/pilot-fixture"
        storage = self.root / storage_relative
        (storage / "evidence").mkdir(parents=True)
        (storage / "proofs").mkdir()
        proof = b"by\n  trivial"
        proof_path = storage / "proofs" / "mul_one_div.proof"
        proof_path.write_bytes(proof)
        proof_sha256 = hashlib.sha256(proof).hexdigest()
        allowed_uses = ["INDEX", "LOCAL_STORAGE", "REFERENCE", "TRAINING"]
        evidence_id = "mathlib_fixture_rights"
        rights_path = storage / "evidence" / "rights-review.json"
        rights = {
            "schema_version": "mathcase-source-rights-evidence-v1",
            "evidence_id": evidence_id,
            "source_id": source_id,
            "source_revision": source_revision,
            "item_locator": source_path_value,
            "item_sha256": source_sha256,
            "license": "Apache-2.0",
            "allowed_uses": allowed_uses,
            "not_cleared_for": ["PUBLIC_EXPORT"],
            "owner_approval": "Fixture approval for local INDEX use only.",
        }
        rights_path.write_text(json.dumps(rights, indent=2), encoding="utf-8")
        rights_sha256 = hashlib.sha256(rights_path.read_bytes()).hexdigest()

        catalog_sha256 = "a" * 64
        snapshot_path = storage / "catalog.snapshot.json"
        snapshot = {
            "schema_version": "mathcase-catalog-v1",
            "captured_at": "2026-10-20T10:00:00Z",
            "sources": [
                {
                    "id": source_id,
                    "url": "https://example.invalid/mathlib",
                    "item_locator": source_path_value,
                    "source_lane": "MATHLIB_PROOF_PAIRS",
                    "revision": source_revision,
                    "retrieved_at": "2026-10-20T10:00:00Z",
                    "content_sha256": source_sha256,
                    "author_or_rights_holder": "Fixture author",
                    "license": "Apache-2.0",
                    "license_terms_url": "https://www.apache.org/licenses/LICENSE-2.0",
                    "terms_note": "Fixture source terms.",
                    "attribution": "Fixture attribution.",
                    "allowed_uses": allowed_uses,
                    "rights_reviewer_id": "fixture-reviewer",
                    "rights_reviewed_at": "2026-10-20T10:00:00Z",
                    "rights_evidence_id": evidence_id,
                    "rights_status": "CLEARED",
                }
            ],
            "problems": [
                {
                    "id": "mathlib-ite-mul-one",
                    "title": "Mathlib theorem ite_mul_one",
                    "source_ids": [source_id],
                    "domain_tags": ["algebra", "identity", "monoid", "multiplication"],
                },
                {
                    "id": "mathlib-mul-one-div",
                    "title": "Mathlib theorem mul_one_div",
                    "source_ids": [source_id],
                    "domain_tags": ["algebra", "div-inv-monoid", "identity", "multiplication"],
                },
            ],
            "content_sha256": catalog_sha256,
        }
        snapshot_path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        snapshot_file_sha256 = hashlib.sha256(snapshot_path.read_bytes()).hexdigest()

        proof_reference = "proofs/mul_one_div.proof"
        query = {
            "problem_id": "mathlib-ite-mul-one",
            "home_domain": "monoid",
            "tags": ["identity", "multiplication"],
            "source_snapshot_sha256": catalog_sha256,
            "limit": 5,
        }
        request_path = storage / "retrieval.request.json"
        request = {
            "schema_version": "mathcase-retrieval-request-v2",
            "query": query,
            "corpus": [
                {
                    "theorem_id": "mathlib-mul-one-div",
                    "domain": "div-inv-monoid",
                    "tags": ["identity", "multiplication"],
                    "proof_ref": proof_reference,
                    "proof_sha256": proof_sha256,
                    "source_ids": [source_id],
                    "source_snapshot_sha256": catalog_sha256,
                }
            ],
        }
        request_path.write_text(json.dumps(request, indent=2), encoding="utf-8")
        request_sha256 = hashlib.sha256(request_path.read_bytes()).hexdigest()
        output_path = storage / "retrieval.output.json"
        output = {
            "schema_version": "mathcase-retrieval-output-v2",
            "status": "COMPLETED",
            "query": query,
            "catalog_snapshot_sha256": catalog_sha256,
            "match_count": 1,
            "matches": [
                {
                    "theorem_id": "mathlib-mul-one-div",
                    "proof_ref": proof_reference,
                    "proof_sha256": proof_sha256,
                    "source_ids": [source_id],
                    "source_snapshot_sha256": catalog_sha256,
                }
            ],
        }
        output_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
        output_sha256 = hashlib.sha256(output_path.read_bytes()).hexdigest()

        receipt_path = storage / "evidence" / "retrieval-verification.json"
        receipt = {
            "schema_version": "mathcase-m5-local-retrieval-verification-v1",
            "source_revision": source_revision,
            "source_item_locator": source_path_value,
            "source_item_sha256": source_sha256,
            "rights_status": "CLEARED",
            "allowed_uses": allowed_uses,
            "m0_snapshot_sha256": catalog_sha256,
            "m0_snapshot_file_sha256": snapshot_file_sha256,
            "proof_reference": proof_reference,
            "proof_sha256": proof_sha256,
            "retrieval": {
                "request_sha256": request_sha256,
                "output_sha256": output_sha256,
                "status": "COMPLETED",
                "match_count": 1,
            },
            "limits": ["No model was trained and no external call or public export occurred."],
        }
        receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        receipt_sha256 = hashlib.sha256(receipt_path.read_bytes()).hexdigest()

        self.manifest["approved_lanes"] = {
            "mathlib_proof_index": {
                "storage_path": storage_relative + "/",
                "status": "ONE_LOCAL_M5_RETRIEVAL_PILOT_PASSED",
                "source_id": source_id,
                "source_revision": source_revision,
                "item_locator": source_path_value,
                "item_source_sha256": source_sha256,
                "rights_status": "CLEARED",
                "allowed_uses": allowed_uses,
                "rights_evidence_path": f"{storage_relative}/evidence/rights-review.json",
                "rights_evidence_sha256": rights_sha256,
                "catalog_snapshot": f"{storage_relative}/catalog.snapshot.json",
                "catalog_snapshot_sha256": catalog_sha256,
                "catalog_snapshot_file_sha256": snapshot_file_sha256,
                "query_theorem": "Mathlib.ite_mul_one",
                "query_problem_id": "mathlib-ite-mul-one",
                "candidate_theorem": "Mathlib.mul_one_div",
                "candidate_problem_id": "mathlib-mul-one-div",
                "proof_path": f"{storage_relative}/{proof_reference}",
                "proof_sha256": proof_sha256,
                "request_path": f"{storage_relative}/retrieval.request.json",
                "request_sha256": request_sha256,
                "retrieval_output_path": f"{storage_relative}/retrieval.output.json",
                "retrieval_output_sha256": output_sha256,
                "verification_receipt_path": f"{storage_relative}/evidence/retrieval-verification.json",
                "verification_receipt_sha256": receipt_sha256,
                "retrieval_status": "COMPLETED",
                "match_count": 1,
                "training_run_performed": False,
                "public_export": False,
            }
        }
        self._write_manifest()
        return {
            "storage": storage,
            "rights": rights_path,
            "snapshot": snapshot_path,
            "proof": proof_path,
            "request": request_path,
            "output": output_path,
            "receipt": receipt_path,
        }

    def test_valid_clean_clone_and_license_hash_pass(self) -> None:
        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "PASSED")
        self.assertTrue(result["repositories"][0]["commit_matches"])
        self.assertTrue(result["repositories"][0]["working_tree_clean"])
        self.assertTrue(result["repositories"][0]["license_evidence"][0]["matches"])

    def test_dirty_worktree_fails(self) -> None:
        (self.repo / "untracked.txt").write_text("local edit", encoding="utf-8")

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertFalse(result["repositories"][0]["working_tree_clean"])
        self.assertEqual(result["repositories"][0]["dirty_entry_count"], 1)

    def test_changed_head_fails(self) -> None:
        self.manifest["source_repositories"][0]["commit"] = "0" * 40
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertFalse(result["repositories"][0]["commit_matches"])

    def test_changed_license_hash_fails(self) -> None:
        self.manifest["source_repositories"][0]["license_evidence"][0]["sha256"] = "0" * 64
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertFalse(result["repositories"][0]["license_evidence"][0]["matches"])

    def test_item_pin_hash_matches_pinned_repository_file(self) -> None:
        self._add_item_pin()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "PASSED")
        self.assertTrue(result["repositories"][0]["item_pins"][0]["matches"])

    def test_changed_item_pin_hash_fails(self) -> None:
        self._add_item_pin()
        self.manifest["source_repositories"][0]["item_pins"][0]["sha256"] = "0" * 64
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertFalse(result["repositories"][0]["item_pins"][0]["matches"])

    def test_item_pin_path_traversal_fails(self) -> None:
        self._add_item_pin()
        self.manifest["source_repositories"][0]["item_pins"][0]["path"] = "../outside.lean"
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("unsafe path component", result["repositories"][0]["error"])

    def test_manifest_path_traversal_fails(self) -> None:
        self.manifest["source_repositories"][0]["local_path"] = "raw/../outside"
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("unsafe path component", result["repositories"][0]["error"])

    def test_repository_symlink_fails(self) -> None:
        outside = Path(self.temporary.name) / "outside"
        outside.mkdir()
        link = self.raw / "linked"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"symbolic links are unavailable in this test environment: {error}")
        self.manifest["source_repositories"][0]["local_path"] = "raw/linked"
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("symbolic link", result["repositories"][0]["error"])

    def test_reference_item_manifest_matches_pdf_and_m0_snapshot(self) -> None:
        self._add_reference_item()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(result["reference_items"]["item_count"], 1)
        self.assertTrue(result["reference_items"]["items"][0]["file_matches"])
        self.assertTrue(result["reference_items"]["items"][0]["catalog_matches"])
        self.assertEqual(result["reference_items"]["allowed_uses"], ["LOCAL_STORAGE", "REFERENCE"])

    def test_changed_reference_pdf_hash_fails(self) -> None:
        pdf = self._add_reference_item()
        pdf.write_bytes(b"%PDF-1.7\nchanged\n%%EOF\n")

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("PDF bytes do not match", result["reference_items"]["error"])

    def test_reference_item_cannot_expand_to_training(self) -> None:
        self._add_reference_item()
        items_path = self.root / "arxiv-reference-items.json"
        items = json.loads(items_path.read_text(encoding="utf-8"))
        items["items"][0]["allowed_uses"].append("TRAINING")
        items_path.write_text(json.dumps(items), encoding="utf-8")

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("allowed uses exceed", result["reference_items"]["error"])

    def test_reference_local_path_traversal_fails(self) -> None:
        self._add_reference_item()
        items_path = self.root / "arxiv-reference-items.json"
        items = json.loads(items_path.read_text(encoding="utf-8"))
        items["items"][0]["local_path"] = "../outside.pdf"
        items_path.write_text(json.dumps(items), encoding="utf-8")

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("unsafe path component", result["reference_items"]["error"])

    def test_m5_pilot_source_rights_snapshot_and_retrieval_chain_pass(self) -> None:
        self._add_m5_lane()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(result["mathlib_proof_index"]["status"], "PASSED")
        self.assertEqual(result["mathlib_proof_index"]["match_count"], 1)
        self.assertFalse(result["mathlib_proof_index"]["training_run_performed"])

    def test_m5_rights_evidence_cannot_expand_to_public_export(self) -> None:
        paths = self._add_m5_lane()
        rights = json.loads(paths["rights"].read_text(encoding="utf-8"))
        rights["allowed_uses"].append("PUBLIC_EXPORT")
        paths["rights"].write_text(json.dumps(rights, indent=2), encoding="utf-8")
        lane = self.manifest["approved_lanes"]["mathlib_proof_index"]
        lane["rights_evidence_sha256"] = hashlib.sha256(paths["rights"].read_bytes()).hexdigest()
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("does not match the source pin", result["mathlib_proof_index"]["error"])

    def test_m5_changed_proof_bytes_fail(self) -> None:
        paths = self._add_m5_lane()
        paths["proof"].write_bytes(b"by trivial -- changed")

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("proof bytes do not match", result["mathlib_proof_index"]["error"])

    def test_m5_changed_snapshot_digest_link_fails(self) -> None:
        paths = self._add_m5_lane()
        snapshot = json.loads(paths["snapshot"].read_text(encoding="utf-8"))
        snapshot["content_sha256"] = "b" * 64
        paths["snapshot"].write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        lane = self.manifest["approved_lanes"]["mathlib_proof_index"]
        lane["catalog_snapshot_file_sha256"] = hashlib.sha256(paths["snapshot"].read_bytes()).hexdigest()
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("content digest does not match", result["mathlib_proof_index"]["error"])

    def test_m5_changed_request_crosslink_fails(self) -> None:
        paths = self._add_m5_lane()
        request = json.loads(paths["request"].read_text(encoding="utf-8"))
        request["query"]["problem_id"] = "unrelated-problem"
        paths["request"].write_text(json.dumps(request, indent=2), encoding="utf-8")
        lane = self.manifest["approved_lanes"]["mathlib_proof_index"]
        lane["request_sha256"] = hashlib.sha256(paths["request"].read_bytes()).hexdigest()
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("not bound to the recorded M0 query", result["mathlib_proof_index"]["error"])

    def test_m5_changed_output_match_fails(self) -> None:
        paths = self._add_m5_lane()
        output = json.loads(paths["output"].read_text(encoding="utf-8"))
        output["matches"][0]["theorem_id"] = "unrelated-theorem"
        paths["output"].write_text(json.dumps(output, indent=2), encoding="utf-8")
        lane = self.manifest["approved_lanes"]["mathlib_proof_index"]
        lane["retrieval_output_sha256"] = hashlib.sha256(paths["output"].read_bytes()).hexdigest()
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("match does not match", result["mathlib_proof_index"]["error"])

    def test_m5_path_traversal_fails_closed(self) -> None:
        self._add_m5_lane()
        lane = self.manifest["approved_lanes"]["mathlib_proof_index"]
        lane["proof_path"] = "../outside.proof"
        self._write_manifest()

        result = verify_manifest(self.manifest_path)

        self.assertEqual(result["status"], "FAILED")
        self.assertIn("unsafe path component", result["mathlib_proof_index"]["error"])


if __name__ == "__main__":
    unittest.main()

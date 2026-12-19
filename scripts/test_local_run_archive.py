from __future__ import annotations

import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from scripts import local_run_archive as archive


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class RunArchiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="mathcase-runs-archive-")
        self.root = Path(self.temp.name)
        self.rows: list[dict[str, Any]] = []
        self.run_id = "proofdesk-ui-test-20261029-r1"
        self.run_dir = f"data/local/verification/proofdesk-ui-dispatch-r1/{self.run_id}"
        self.launch = {
            "schema_version": archive.DISPATCH_LAUNCH_SCHEMA,
            "run_id": self.run_id,
            "status": "STARTED",
            "recorded_at_utc": "2026-10-29T12:00:00Z",
            "provider_id": "nebius-token-factory",
            "model_id": "nvidia/Nemotron-3_5-Lightning",
            "problem_statement_sha256": "f" * 64,
        }
        self.launch_ref = self._add_json(f"{self.run_dir}/launch-receipt.json", self.launch)
        self.provider_result = {
            "schema_version": archive.PROVIDER_RESULT_SCHEMA,
            "run_id": self.run_id,
            "provider_id": "nebius-token-factory",
            "model_id": "nvidia/Nemotron-3_5-Lightning",
            "solved": True,
            "proof": "this raw result must not be returned",
        }
        self.result_ref = self._add_json(f"{self.run_dir}/provider-solve.json", self.provider_result)
        self.lean_receipt = {
            "schema_version": "mathcase-lean-verification-v3",
            "run_id": self.run_id,
            "status": "KERNEL_REJECTED",
            "summary": "raw receipt prose must not be returned",
        }
        self.lean_ref = self._add_json(f"{self.run_dir}/lean-receipts/lean-check.json", self.lean_receipt)
        self.completion = {
            "schema_version": archive.DISPATCH_COMPLETION_SCHEMA,
            "run_id": self.run_id,
            "status": "COMPLETED",
            "recorded_at_utc": "2026-10-29T12:03:04.125+00:00",
            "provider_id": "nebius-token-factory",
            "model_id": "nvidia/Nemotron-3_5-Lightning",
            "result_path": self.result_ref["path"],
            "result_sha256": self.result_ref["sha256"],
            "artifacts": [self.launch_ref, self.result_ref, self.lean_ref],
        }
        self.completion_ref = self._add_json(f"{self.run_dir}/completion-receipt.json", self.completion)
        self._write_manifest()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _add_bytes(self, source_path: str, raw: bytes, *, lane: str = "app_model_lean") -> dict[str, Any]:
        archive_path = f"runs/files/{source_path}"
        path = self.root / archive_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        row = {
            "lane": lane,
            "source_path": source_path,
            "archive_path": archive_path,
            "sha256": _sha(raw),
            "size_bytes": len(raw),
        }
        self.rows.append(row)
        return {"path": source_path, "sha256": row["sha256"], "size_bytes": row["size_bytes"]}

    def _add_json(self, source_path: str, value: dict[str, Any]) -> dict[str, Any]:
        raw = json.dumps(value, separators=(",", ":")).encode("utf-8")
        return self._add_bytes(source_path, raw)

    def _write_manifest(self) -> None:
        manifest = {
            "schema_version": archive.RUN_MANIFEST_SCHEMA,
            "source_commit_at_import": "a" * 40,
            "files": self.rows,
            "excluded": [],
            "scope_note": "Synthetic fixture for read-only helper tests.",
        }
        path = self.root / archive.RUN_MANIFEST_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(manifest, separators=(",", ":")), encoding="utf-8")

    def _rewrite_completion(self, mutate: Any) -> None:
        mutate(self.completion)
        path = self.root / f"runs/files/{self.run_dir}/completion-receipt.json"
        path.write_bytes(json.dumps(self.completion, separators=(",", ":")).encode("utf-8"))
        completion_row = next(
            row for row in self.rows if row["source_path"] == f"{self.run_dir}/completion-receipt.json"
        )
        raw = path.read_bytes()
        completion_row["sha256"] = _sha(raw)
        completion_row["size_bytes"] = len(raw)
        self._write_manifest()

    def _rewrite_json(self, source_path: str, value: dict[str, Any]) -> dict[str, Any]:
        raw = json.dumps(value, separators=(",", ":")).encode("utf-8")
        path = self.root / f"runs/files/{source_path}"
        path.write_bytes(raw)
        row = next(item for item in self.rows if item["source_path"] == source_path)
        row["sha256"] = _sha(raw)
        row["size_bytes"] = len(raw)
        return {"path": source_path, "sha256": row["sha256"], "size_bytes": row["size_bytes"]}

    def _replace_recorded_at(self, receipt: str, value: object, *, remove: bool = False) -> None:
        if receipt == "launch":
            target = self.launch
            source_path = f"{self.run_dir}/launch-receipt.json"
        else:
            target = self.completion
            source_path = f"{self.run_dir}/completion-receipt.json"
        if remove:
            target.pop("recorded_at_utc", None)
        else:
            target["recorded_at_utc"] = value
        ref = self._rewrite_json(source_path, target)
        if receipt == "launch":
            self.launch_ref.update(ref)
            self.completion["artifacts"][0].update(ref)
            completion_path = f"{self.run_dir}/completion-receipt.json"
            self.completion_ref.update(self._rewrite_json(completion_path, self.completion))
        else:
            self.completion_ref.update(ref)
        self._write_manifest()

    def test_ignores_duplicate_portable_copy_and_keeps_provider_and_lean_statuses_separate(self) -> None:
        portable_copy = (
            f"docs/portable-hero/evidence/{self.run_id}/completion-receipt.json"
        )
        self._add_bytes(portable_copy, b"portable duplicate is intentionally not parsed", lane="tracked_portable")
        self._add_bytes(
            "data/local/verification/model-comparison-pilot-test/results.json",
            b"model-pilot row is outside the reader scope",
        )
        self._write_manifest()
        summaries = archive.run_summaries(self.root)
        self.assertEqual(len(summaries), 1)
        summary = summaries[0]
        self.assertEqual(summary.run_id, self.run_id)
        self.assertEqual(summary.launch_status, "STARTED")
        self.assertEqual(summary.launch_recorded_at_utc, "2026-10-29T12:00:00Z")
        self.assertEqual(summary.completion_status, "COMPLETED")
        self.assertEqual(summary.completion_recorded_at_utc, "2026-10-29T12:03:04.125+00:00")
        self.assertEqual(summary.provider_id, "nebius-token-factory")
        self.assertEqual(summary.model_id, "nvidia/Nemotron-3_5-Lightning")
        self.assertEqual(
            {field.name for field in dataclasses.fields(summary)},
            {
                "run_id",
                "launch_status",
                "launch_recorded_at_utc",
                "completion_status",
                "completion_recorded_at_utc",
                "provider_id",
                "model_id",
                "results",
                "lean_receipts",
                "artifact_refs",
            },
        )

        provider_result = next(result for result in summary.results if result.schema_version == archive.PROVIDER_RESULT_SCHEMA)
        self.assertIsNone(provider_result.status)
        self.assertIs(provider_result.provider_solved, True)
        self.assertEqual(len(summary.results), 1)
        self.assertEqual(summary.results[0].schema_version, archive.PROVIDER_RESULT_SCHEMA)
        self.assertEqual(len(summary.lean_receipts), 1)
        self.assertEqual(summary.lean_receipts[0].schema_version, "mathcase-lean-verification-v3")
        self.assertEqual(summary.lean_receipts[0].status, "KERNEL_REJECTED")
        self.assertTrue(all(ref.size_bytes >= 0 and len(ref.sha256) == 64 for ref in summary.artifact_refs))

    def test_recorded_timestamps_are_optional_only_when_absent(self) -> None:
        self._replace_recorded_at("launch", None, remove=True)
        self._replace_recorded_at("completion", None, remove=True)
        summary = archive.run_summaries(self.root)[0]
        self.assertIsNone(summary.launch_recorded_at_utc)
        self.assertIsNone(summary.completion_recorded_at_utc)

        self._replace_recorded_at("completion", None)
        with self.assertRaisesRegex(archive.RunArchiveError, "UTC timestamp"):
            archive.run_summaries(self.root)

    def test_rejects_malformed_launch_timestamp(self) -> None:
        self._replace_recorded_at("launch", "yesterday")
        with self.assertRaisesRegex(archive.RunArchiveError, "UTC timestamp"):
            archive.run_summaries(self.root)

    def test_rejects_non_utc_completion_timestamp(self) -> None:
        self._replace_recorded_at("completion", "2026-10-29T08:03:04-04:00")
        with self.assertRaisesRegex(archive.RunArchiveError, "UTC timestamp"):
            archive.run_summaries(self.root)

    def test_lookup_returns_only_selected_verified_artifact_metadata(self) -> None:
        ref = archive.lookup_artifact(self.root, self.lean_ref["path"])
        self.assertIsNotNone(ref)
        assert ref is not None
        self.assertEqual(ref.kind, "lean_receipt")
        self.assertEqual(ref.path, f"runs/files/{self.lean_ref['path']}")
        self.assertEqual(ref.sha256, self.lean_ref["sha256"])
        self.assertEqual(ref.size_bytes, self.lean_ref["size_bytes"])
        self.assertIsNone(archive.lookup_artifact(self.root, "data/unselected/private.json"))

    def test_rejects_unsupported_manifest_schema(self) -> None:
        path = self.root / archive.RUN_MANIFEST_PATH
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["schema_version"] = "mathcase-private-run-archive-v2"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(archive.RunArchiveError, "schema"):
            archive.run_summaries(self.root)

    def test_rejects_traversal_and_noncanonical_archive_paths(self) -> None:
        path = self.root / archive.RUN_MANIFEST_PATH
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["files"][0]["source_path"] = "../outside.json"
        manifest["files"][0]["archive_path"] = "runs/files/../outside.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(archive.RunArchiveError, "safe relative path"):
            archive.run_summaries(self.root)

        self._write_manifest()
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["files"][0]["archive_path"] = "elsewhere/launch.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(archive.RunArchiveError, "does not match source path"):
            archive.run_summaries(self.root)

    def test_rejects_completion_result_hash_binding_mismatch(self) -> None:
        self._rewrite_completion(lambda receipt: receipt.update(result_sha256="0" * 64))
        with self.assertRaisesRegex(archive.RunArchiveError, "result hash"):
            archive.run_summaries(self.root)

    def test_rejects_changed_exact_artifact_bytes(self) -> None:
        path = self.root / f"runs/files/{self.result_ref['path']}"
        path.write_bytes(b"tampered provider result")
        with self.assertRaisesRegex(archive.RunArchiveError, "size does not match manifest"):
            archive.run_summaries(self.root)

    def test_rejects_same_size_exact_artifact_hash_mismatch(self) -> None:
        path = self.root / f"runs/files/{self.result_ref['path']}"
        original = path.read_bytes()
        path.write_bytes(b" " + original[1:])
        with self.assertRaisesRegex(archive.RunArchiveError, "hash does not match manifest"):
            archive.run_summaries(self.root)

    def test_rejects_symlinked_selected_artifact(self) -> None:
        target = self.root / f"runs/files/{self.launch_ref['path']}"
        saved = target.read_bytes()
        replacement = self.root / "outside.json"
        replacement.write_bytes(saved)
        target.unlink()
        try:
            target.symlink_to(replacement)
        except OSError as exc:
            self.skipTest(f"symlink creation unavailable: {exc}")
        with self.assertRaisesRegex(archive.RunArchiveError, "symlinks"):
            archive.run_summaries(self.root)

    def _replace_lean_receipt(self, value: dict[str, Any]) -> None:
        ref = self._rewrite_json(f"{self.run_dir}/lean-receipts/lean-check.json", value)
        self.lean_ref.update(ref)
        self.completion["artifacts"][2].update(ref)
        self._rewrite_completion(lambda completion: None)

    def test_a_v4_pass_with_the_isolated_audit_block_is_archived_as_a_pass(self) -> None:
        audit = {"audit_execution": {"status": "ACCEPT"}, "candidate_sha256": "a" * 64}
        self._replace_lean_receipt({"schema_version": "mathcase-lean-verification-v4", "run_id": self.run_id, "status": "PASSED", "bound_audit": audit})
        receipt = archive.run_summaries(self.root)[0].lean_receipts[0]
        self.assertEqual((receipt.schema_version, receipt.status), ("mathcase-lean-verification-v4", "PASSED"))

    def test_a_v4_pass_without_the_isolated_audit_block_is_not_archived(self) -> None:
        for audit in (None, {}, {"audit_execution": {}, "candidate_sha256": "a" * 64}, {"audit_execution": {"status": "ACCEPT"}}, "yes"):
            with self.subTest(audit=audit):
                value = {"schema_version": "mathcase-lean-verification-v4", "run_id": self.run_id, "status": "PASSED"}
                if audit is not None:
                    value["bound_audit"] = audit
                self._replace_lean_receipt(value)
                with self.assertRaisesRegex(archive.RunArchiveError, "without an isolated audit block"):
                    archive.run_summaries(self.root)

    def test_a_v4_rejection_needs_no_audit_block_and_v3_is_read_as_before(self) -> None:
        self._replace_lean_receipt({"schema_version": "mathcase-lean-verification-v4", "run_id": self.run_id, "status": "KERNEL_REJECTED"})
        self.assertEqual(archive.run_summaries(self.root)[0].lean_receipts[0].status, "KERNEL_REJECTED")
        self._replace_lean_receipt({"schema_version": "mathcase-lean-verification-v3", "run_id": self.run_id, "status": "PASSED"})
        self.assertEqual(archive.run_summaries(self.root)[0].lean_receipts[0].status, "PASSED")

    def test_the_proof_reading_rule_for_receipt_versions(self) -> None:
        audit = {"audit_execution": {"status": "ACCEPT"}, "candidate_sha256": "a" * 64}
        counts = archive.lean_receipt_counts_as_proof
        self.assertTrue(counts({"schema_version": "mathcase-lean-verification-v3"}))
        self.assertTrue(counts({"schema_version": "mathcase-lean-verification-v4", "bound_audit": audit}))
        self.assertFalse(counts({"schema_version": "mathcase-lean-verification-v4"}))
        self.assertFalse(counts({"schema_version": "mathcase-lean-verification-v4", "bound_audit": {}}))
        self.assertFalse(counts({"schema_version": "mathcase-lean-verification-v5", "bound_audit": audit}))
        self.assertFalse(counts({"schema_version": "mathcase-lean-verification-v3-copy"}))
        self.assertFalse(counts(None))
        self.assertFalse(counts([]))


if __name__ == "__main__":
    unittest.main()

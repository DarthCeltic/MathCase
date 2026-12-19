"""Small in-memory regressions for reference intake and resume boundaries."""
import copy
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import build_reference_wave as wave
import reference_corpus as corpus


def spec():
    return {"id": "sample", "kind": "files", "revision": "pinned-v1",
            "canonical_url": "https://example.test/sample", "source_root": "C:/reference-test",
            "locked": False, "license_files": [], "declared_license": "MIT"}


def row(path, size):
    return {"path": path, "git_size": size, "git_mode": None,
            "blob_oid": None, "object_format": None}


class AcquisitionBindingTests(unittest.TestCase):
    def test_hf_membership_and_digest_types_are_bound(self):
        value = spec()
        value["file_inventory"] = [
            {"rfilename": "README.md", "size": 4, "blobId": "a" * 40},
            {"rfilename": "data.parquet", "size": 9,
             "lfs": {"size": 9, "sha256": "b" * 64}},
        ]
        bound = corpus.bind_acquisition_inventory(value, [row("README.md", 4), row("data.parquet", 9)])
        self.assertEqual(bound[0]["acquired_git_blob_oid"], "a" * 40)
        self.assertEqual(bound[1]["acquired_sha256"], "b" * 64)
        for actual in ([row("README.md", 4)],
                       [row("README.md", 4), row("data.parquet", 9), row("extra.txt", 0)]):
            with self.subTest(actual=actual), self.assertRaisesRegex(ValueError, "membership"):
                corpus.bind_acquisition_inventory(value, actual)

    def test_extracted_inventory_rejects_missing_and_resized_files(self):
        value = spec()
        value["extracted_files"] = [{"path": "proof.lean", "bytes": 4, "sha256": "a" * 64}]
        for actual, error in (([], "membership"), ([row("proof.lean", 5)], "size differs")):
            with self.subTest(actual=actual), self.assertRaisesRegex(ValueError, error):
                corpus.bind_acquisition_inventory(value, actual)

    def test_same_size_content_change_fails_acquired_sha256(self):
        value = spec()
        value["files"] = [{"path": "paper.pdf", "bytes": 4, "sha256": hashlib.sha256(b"good").hexdigest()}]
        bound = corpus.bind_acquisition_inventory(value, [row("paper.pdf", 4)])[0]
        fake = SimpleNamespace(stat=lambda: SimpleNamespace(st_size=4, st_mtime_ns=0))
        with patch.object(corpus.safe, "_safe_tracked_file", return_value=fake), \
                patch.object(corpus, "sha", return_value=hashlib.sha256(b"evil").hexdigest()):
            with self.assertRaisesRegex(ValueError, "SHA-256 differs"):
                corpus.hash_row(Path("C:/unused"), bound)

    def test_hf_normal_file_is_checked_as_git_blob(self):
        original = b"good"
        expected = hashlib.sha1(b"blob 4\0" + original).hexdigest()
        value = spec()
        value["file_inventory"] = [{"rfilename": "README.md", "size": 4, "blobId": expected}]
        bound = corpus.bind_acquisition_inventory(value, [row("README.md", 4)])[0]
        fake = SimpleNamespace(stat=lambda: SimpleNamespace(st_size=4, st_mtime_ns=0),
                               open=lambda mode: io.BytesIO(b"evil"))
        with patch.object(corpus.safe, "_safe_tracked_file", return_value=fake):
            with self.assertRaisesRegex(corpus.safe.CorpusError, "Git blob hash mismatch"):
                corpus.hash_row(Path("C:/unused"), bound)

    def test_counts_only_receipt_is_checked_and_labeled(self):
        value = {**spec(), "tracked_files": 2, "tracked_bytes": 7}
        rows = [row("a.json", 3), row("b.json", 4)]
        self.assertEqual(len(corpus.bind_acquisition_inventory(value, rows)), 2)
        self.assertEqual(corpus.acquisition_binding(value),
                         "ACQUISITION_COUNTS_ONLY_NO_UPSTREAM_PER_FILE_DIGESTS")
        for actual in (rows[:1], [row("a.json", 3), row("b.json", 5)]):
            with self.subTest(actual=actual), self.assertRaisesRegex(ValueError, "count or bytes"):
                corpus.bind_acquisition_inventory(value, actual)

    def test_files_without_acquisition_inventory_or_counts_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "requires a file inventory"):
            corpus.bind_acquisition_inventory(spec(), [row("a.txt", 1)])

    def test_single_file_receipt_rejects_extra_content(self):
        value = {**spec(), "file": "paper.pdf", "bytes": 4, "sha256": "a" * 64}
        with self.assertRaisesRegex(ValueError, "membership"):
            corpus.bind_acquisition_inventory(value, [row("paper.pdf", 4), row("extra.txt", 1)])

    def test_duplicate_manifest_path_is_rejected(self):
        item = {"path": "proof.lean", "bytes": 4, "sha256": "a" * 64}
        value = {**spec(), "extracted_files": [item, item]}
        with self.assertRaisesRegex(corpus.safe.CorpusError, "collision"):
            corpus.acquisition_files(value)


class ResumePolicyTests(unittest.TestCase):
    def setUp(self):
        self.stored = spec()
        self.previous = {"revision": "pinned-v1", "locked": False,
                         "status": "COMPLETE_REFERENCE",
                         "index_location": "C:/reference-test-index",
                         "manifest_sha256": "manifest-hash", "verification_sha256": "verify-hash"}

    def resume(self, incoming):
        with patch.object(corpus, "reopen", return_value={"locked": False}), \
                patch.object(Path, "read_text", return_value=json.dumps(self.stored)), \
                patch.object(corpus, "verify") as verify, \
                patch.object(corpus, "sha", side_effect=lambda p: "manifest-hash" if p.name == "manifest.json" else "verify-hash"):
            wave.require_matching_resume(self.previous, incoming)
            verify.assert_called_once()

    def test_same_revision_policy_or_input_change_refuses_reuse(self):
        changes = ({"locked": True}, {"kind": "git"}, {"source_root": "C:/another-source"},
                   {"license_files": ["LICENSE"]}, {"declared_license": "UNKNOWN"},
                   {"canonical_url": "https://example.test/another"},
                   {"archive_sha256": "a" * 64},
                   {"git_export_map": "C:/map.jsonl", "git_export_map_sha256": "a" * 64},
                   {"files": [{"path": "new.txt", "bytes": 1, "sha256": "a" * 64}]})
        for change in changes:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "input or policy changed"):
                self.resume({**self.stored, **change})

    def test_finished_acquisition_audit_metadata_does_not_force_rebuild(self):
        incoming = copy.deepcopy(self.stored)
        incoming.update({"acquisition_receipt_sha256": "new-receipt-hash",
                         "acquisition_status": "ACQUISITION_COMPLETE", "byte_integrity_status": "VERIFIED"})
        self.resume(incoming)

    def test_lock_flag_cannot_be_omitted_or_given_as_string(self):
        for value in (None, "false", 0):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "explicit boolean"):
                corpus.effective_spec({**self.stored, "locked": value})

    def test_provider_grant_is_rejected_on_wave2_spec(self):
        with self.assertRaisesRegex(ValueError, "denies provider_input_allowed"):
            corpus.effective_spec({**self.stored, "provider_input_allowed": True})

    def test_registered_digest_change_refuses_reuse(self):
        self.previous["manifest_sha256"] = "other-hash"
        with self.assertRaisesRegex(ValueError, "registered digest"):
            self.resume(self.stored)

    def test_locked_bundle_never_opens_search_database(self):
        with patch.object(corpus, "reopen", return_value={"locked": True}), \
                patch.object(corpus.sqlite3, "connect", side_effect=AssertionError("must not query")):
            with self.assertRaisesRegex(ValueError, "LOCKED_EVALUATION"):
                corpus.search_metadata("C:/unused", "secret benchmark")

    def test_changed_spec_requires_explicit_fresh_attempt(self):
        with patch.object(wave, "require_matching_resume", side_effect=wave.ChangedSourceSpec("changed")):
            with self.assertRaises(wave.ChangedSourceSpec):
                wave.preserve_completed(self.previous, {**self.stored, "locked": True})
            self.assertFalse(wave.preserve_completed(self.previous, {**self.stored, "locked": True},
                                                     rebuild_changed=True))
        self.assertEqual(self.previous["index_location"], "C:/reference-test-index")

    def test_rebuild_flag_does_not_hide_integrity_failure(self):
        with patch.object(wave, "require_matching_resume", side_effect=ValueError("source digest mismatch")):
            with self.assertRaisesRegex(ValueError, "source digest mismatch"):
                wave.preserve_completed(self.previous, self.stored, rebuild_changed=True)

    def test_old_files_index_requires_current_acquisition_verification(self):
        with patch.object(corpus, "reopen", return_value={"locked": False}), \
                patch.object(Path, "read_text", return_value=json.dumps(self.stored)), \
                patch.object(corpus, "sha", side_effect=lambda p: "manifest-hash" if p.name == "manifest.json" else "verify-hash"), \
                patch.object(corpus, "verify", side_effect=ValueError("source membership differs")):
            with self.assertRaisesRegex(ValueError, "source membership differs"):
                wave.require_matching_resume(self.previous, self.stored)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
corpus = importlib.import_module("reference_corpus")


class ReferenceCorpusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="mathcase-reference-test-")
        self.base = Path(self.temp.name)
        self.root = self.base / "source"
        self.root.mkdir()
        self.output = self.base / "index"
        self.spec_path = self.base / "spec.json"
        (self.root / "LICENSE").write_text("Synthetic root license evidence.\n", encoding="utf-8")
        (self.root / "README.md").write_text("Pythagorean reference text.\n", encoding="utf-8")
        (self.root / "diagram.bin").write_bytes(b"\0\x01\x02")
        nested = self.root / "nested"
        nested.mkdir()
        (nested / "LICENSE.txt").write_text("Synthetic nested license evidence.\n", encoding="utf-8")
        (nested / "proof.lean").write_text("theorem example : True := by trivial\n", encoding="utf-8")
        self.spec = {
            "id": "synthetic-reference", "kind": "files", "revision": "fixture-v1",
            "source_root": str(self.root), "canonical_url": "https://example.invalid/fixture",
            "declared_license": "SYNTHETIC_TEST_ONLY", "locked": False,
        }

    def tearDown(self):
        self.temp.cleanup()

    def build(self, output=None):
        # Freeze acquisition evidence before the first build. Verification must
        # keep using these digests when a test later changes the source tree.
        if self.spec["kind"] == "files" and "files" not in self.spec:
            self.spec["files"] = []
            for path in sorted(self.root.rglob("*")):
                if path.is_file():
                    body = path.read_bytes()
                    self.spec["files"].append({
                        "path": path.relative_to(self.root).as_posix(),
                        "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                    })
        self.spec_path.write_text(json.dumps(self.spec), encoding="utf-8")
        return corpus.build(self.spec_path, output or self.output, workers=2)

    def rows(self):
        return {r["path"]: r for r in (
            json.loads(line) for line in (self.output / "files.jsonl").read_text(encoding="utf-8").splitlines()
        )}

    def git(self, *args, **kwargs):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True,
                              capture_output=True, **kwargs).stdout

    def init_git(self):
        self.git("init", "-q")
        self.git("config", "user.name", "Reference Corpus Test")
        self.git("config", "user.email", "corpus@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("add", ".")
        self.git("commit", "-qm", "synthetic fixture")
        self.spec.update(kind="git", revision=self.git("rev-parse", "HEAD").decode().strip())

    def junction(self, link, target):
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                self.skipTest("directory symlinks unavailable")
            env = os.environ.copy()
            env.update(MATHCASE_TEST_LINK=str(link), MATHCASE_TEST_TARGET=str(target))
            result = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                 "New-Item -ItemType Junction -Path $env:MATHCASE_TEST_LINK -Target $env:MATHCASE_TEST_TARGET -ErrorAction Stop | Out-Null"],
                env=env, capture_output=True,
            )
            if result.returncode:
                self.skipTest("directory junction creation unavailable")

    def test_files_roundtrip_license_scope_and_metadata_only_search(self):
        manifest = self.build()
        self.assertEqual(manifest["status"], "COMPLETE_REFERENCE")
        self.assertEqual(corpus.verify(self.output, workers=2)["status"], "VERIFIED")
        rows = self.rows()
        self.assertEqual(rows["diagram.bin"]["search_status"], "metadata_only")
        self.assertEqual({r["path"] for r in rows["nested/proof.lean"]["license_evidence"]},
                         {"LICENSE", "nested/LICENSE.txt"})
        self.assertEqual({r["path"] for r in rows["README.md"]["license_evidence"]}, {"LICENSE"})
        results = corpus.search_metadata(self.output, "Pythagorean")
        self.assertEqual(len(results), 1)
        self.assertEqual(set(results[0]), {"source_id", "path", "provider_input"})
        self.assertFalse(results[0]["provider_input"])
        self.assertNotIn("Pythagorean", json.dumps(results))
        for row in rows.values():
            self.assertEqual(row["rights_status"], "REFERENCE_ONLY_UNCLEARED")
            self.assertIn("PROVIDER_INPUT", row["denied_uses"])
            self.assertNotIn("PROVIDER_INPUT", row["allowed_uses"])

    def test_locked_evaluation_refuses_search_without_exposing_matches(self):
        self.spec["locked"] = True
        self.build()
        self.assertTrue(corpus.verify(self.output)["locked"])
        with self.assertRaisesRegex(ValueError, "LOCKED_EVALUATION"):
            corpus.search_metadata(self.output, "Pythagorean")

    def test_artifact_tampering_is_detected_before_search(self):
        self.build()
        for filename in ("manifest.json", "files.jsonl", "search.sqlite3", "source-spec.json"):
            with self.subTest(filename=filename):
                path = self.output / filename
                original = path.read_bytes()
                try:
                    path.write_bytes(original + b"tamper")
                    with self.assertRaisesRegex(ValueError, "hash mismatch"):
                        corpus.search_metadata(self.output, "Pythagorean")
                finally:
                    path.write_bytes(original)

    def test_source_content_and_added_file_tampering_are_detected(self):
        self.build()
        path = self.root / "README.md"
        original = path.read_bytes()
        path.write_bytes(b"Z" * len(original))
        with self.assertRaisesRegex(ValueError, "source SHA-256 differs from acquisition inventory"):
            corpus.verify(self.output)
        path.write_bytes(original)
        (self.root / "new.txt").write_text("not in receipt", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "source membership differs from acquisition file inventory"):
            corpus.verify(self.output)

    def test_license_evidence_is_reopened(self):
        self.build()
        path = self.root / "nested" / "LICENSE.txt"
        path.write_bytes(b"Z" * path.stat().st_size)
        with self.assertRaisesRegex(ValueError, "license evidence changed"):
            corpus.verify(self.output)

    def test_git_pin_and_untracked_license_refusal(self):
        self.init_git()
        self.build()
        self.assertEqual(corpus.verify(self.output)["status"], "VERIFIED")
        (self.root / "EXTRA-LICENSE").write_text("not pinned", encoding="utf-8")
        self.spec["license_files"] = ["EXTRA-LICENSE"]
        with self.assertRaisesRegex(ValueError, "not part of the pinned inventory"):
            self.build(self.base / "untracked-license-index")
        self.spec.pop("license_files")
        self.git("add", "EXTRA-LICENSE")
        self.git("commit", "-qm", "new head")
        with self.assertRaisesRegex(RuntimeError, "HEAD mismatch"):
            corpus.verify(self.output)

    def test_extraction_failure_and_lfs_pointer_are_explicit_limits(self):
        (self.root / "bad.txt").write_bytes(b"\xff\xfe")
        (self.root / "large.dat").write_text(
            "version https://git-lfs.github.com/spec/v1\noid sha256:" + "1" * 64 + "\nsize 99999\n",
            encoding="ascii",
        )
        manifest = self.build()
        self.assertEqual(manifest["status"], "ACQUIRED_WITH_INDEX_LIMITS")
        self.assertEqual(manifest["counts"]["extraction_failures"], 1)
        self.assertEqual(manifest["counts"]["lfs_pointers"], 1)
        self.assertEqual(self.rows()["bad.txt"]["indexed_units"], 0)
        self.assertEqual(self.rows()["large.dat"]["search_status"], "unresolved_lfs_pointer")
        self.assertEqual(corpus.verify(self.output)["status"], "VERIFIED")

    def test_extraction_error_rolls_back_partial_text(self):
        original = corpus.text_units

        def failing(path, *args, **kwargs):
            if path.name == "README.md":
                yield "first", "PartialMustNotLeak"
                raise ValueError("synthetic extraction interruption")
            yield from original(path, *args, **kwargs)

        with mock.patch.object(corpus, "text_units", failing):
            self.build()
        self.assertEqual(corpus.search_metadata(self.output, "PartialMustNotLeak"), [])
        self.assertEqual(self.rows()["README.md"]["search_status"], "extraction_failed")

    def test_change_between_hash_and_text_extraction_refuses_completion(self):
        original = corpus.text_units

        def mutating(path, *args, **kwargs):
            if path.name == "README.md":
                path.write_bytes(b"Z" * path.stat().st_size)
            yield from original(path, *args, **kwargs)

        with mock.patch.object(corpus, "text_units", mutating):
            with self.assertRaisesRegex((ValueError, RuntimeError), "changed|mismatch|differs"):
                self.build()
        self.assertFalse((self.output / "manifest.json").exists())

    def test_junction_source_nested_directory_and_output_are_rejected(self):
        alias = self.base / "source-alias"
        self.junction(alias, self.root)
        self.spec["source_root"] = str(alias)
        with self.assertRaisesRegex(RuntimeError, "reparse point or symlink"):
            corpus.inventory(self.spec)
        self.spec["source_root"] = str(self.root)
        self.build()
        output_alias = self.base / "index-alias"
        self.junction(output_alias, self.output)
        with self.assertRaisesRegex(RuntimeError, "reparse point or symlink"):
            corpus.reopen(output_alias)
        external = self.base / "external"
        external.mkdir()
        self.junction(self.root / "nested-link", external)
        with self.assertRaisesRegex(RuntimeError, "reparse point or symlink"):
            corpus.inventory(self.spec)

    def test_export_map_retains_original_identity_and_binds_bytes(self):
        mapping = []
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            body = path.read_bytes()
            rel = path.relative_to(self.root).as_posix()
            mapping.append({"export_path": rel, "original_path": "original:name.lean" if rel == "nested/proof.lean" else rel,
                            "git_mode": "100644", "git_size": len(body),
                            "git_blob_oid": hashlib.sha1(f"blob {len(body)}\0".encode() + body).hexdigest()})
        mapping_path = self.base / "export-map.json"
        mapping_path.write_text(json.dumps(mapping), encoding="utf-8")
        self.spec.update(git_export_map=str(mapping_path), git_export_map_sha256=corpus.sha(mapping_path))
        self.build()
        self.assertEqual(self.rows()["nested/proof.lean"]["original_path"], "original:name.lean")
        self.assertEqual(corpus.verify(self.output)["status"], "VERIFIED")
        mapping_path.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Git export map hash mismatch"):
            corpus.verify(self.output)

    def test_output_never_overwrites_or_enters_source_tree(self):
        self.build()
        with self.assertRaisesRegex(RuntimeError, "refusing to overwrite"):
            self.build()
        with self.assertRaisesRegex(RuntimeError, "outside the source tree"):
            self.build(self.root / "index")


if __name__ == "__main__":
    unittest.main()

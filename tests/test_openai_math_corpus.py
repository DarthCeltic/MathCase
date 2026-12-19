from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest import mock

from scripts import verify_openai_math_corpus as corpus

from scripts.verify_openai_math_corpus import (
    CorpusError,
    _validate_git_path,
    build_corpus,
    search_corpus,
    verify_corpus,
)


class OpenAIMathCorpusTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="mathcase-corpus-test-")
        self.base = Path(self.temp.name)
        self.repo = self.base / "source"
        self.repo.mkdir()
        self.output = self.base / "corpus-output"
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.name", "Corpus Test"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.email", "corpus-test@example.invalid"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "core.autocrlf", "false"], check=True)
        (self.repo / "README.md").write_text("A local reference corpus for Pythagorean triples.\n", encoding="utf-8")
        (self.repo / "Lemma.lean").write_text(
            "theorem pythagorean_example : True := by trivial\n", encoding="utf-8"
        )
        (self.repo / "diagram.pdf").write_bytes(b"%PDF-synthetic-fixture\x00")
        (self.repo / "template.sty").write_text("\\ProvidesPackage{template}\n", encoding="utf-8")
        (self.repo / "rights-helper.tex").write_text("UniquePendingRightsPhrase\n", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(self.repo), "add", "README.md", "Lemma.lean", "diagram.pdf", "template.sty", "rights-helper.tex"],
            check=True,
        )
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "synthetic corpus fixture"], check=True)
        self.commit = subprocess.run(
            ["git", "-C", str(self.repo), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _build(self, *, exclude_text_paths: tuple[str, ...] = ()) -> dict[str, object]:
        return build_corpus(self.repo, self.output, self.commit, exclude_text_paths=exclude_text_paths)

    def _edit_database_and_reseal_fixture(self, *statements: tuple[str, tuple[object, ...]]) -> None:
        """Reach consistency checks after valid artifact hashes in a tiny fixture."""
        database = sqlite3.connect(self.output / corpus.DATABASE_NAME)
        try:
            for sql, parameters in statements:
                database.execute(sql, parameters)
            database.commit()
        finally:
            database.close()
        manifest_path = self.output / corpus.MANIFEST_NAME
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["search_database_sha256"] = corpus._sha256_path(self.output / corpus.DATABASE_NAME)
        manifest_bytes = (json.dumps(manifest, sort_keys=True) + "\n").encode("utf-8")
        manifest_path.write_bytes(manifest_bytes)
        (self.output / corpus.MANIFEST_HASH_NAME).write_text(
            f"{hashlib.sha256(manifest_bytes).hexdigest()}  {corpus.MANIFEST_NAME}\n", encoding="ascii"
        )

    def test_search_uses_bounded_sqlite_metadata_without_jsonl_scan(self) -> None:
        self._build(exclude_text_paths=("rights-helper.tex",))
        expected = {
            row["relative_path"]: row
            for row in corpus._index_records(self.output / corpus.INDEX_NAME)
        }
        with (
            mock.patch.object(corpus, "_index_records", side_effect=AssertionError("full JSONL parse")),
            mock.patch.object(corpus, "_sha256_path", wraps=corpus._sha256_path) as artifact_hashes,
            mock.patch.object(corpus, "_hash_file", wraps=corpus._hash_file) as source_hashes,
        ):
            results = search_corpus(self.repo, self.output, "Pythagorean", limit=1)
            self.assertEqual(len(results), 1)
            self.assertEqual(source_hashes.call_count, 1)
            selected = results[0]
            for field in ("source_id", "sha256", "git_blob_oid", "git_blob_sha1", "bytes"):
                self.assertEqual(selected[field], expected[selected["relative_path"]][field])
            self.assertEqual(search_corpus(self.repo, self.output, "absentsearchterm"), [])
            self.assertEqual(source_hashes.call_count, 1)
            hashed_paths = [Path(call.args[0]).resolve(strict=True) for call in artifact_hashes.call_args_list]
            self.assertEqual(hashed_paths.count((self.output / corpus.INDEX_NAME).resolve(strict=True)), 2)
            self.assertEqual(hashed_paths.count((self.output / corpus.DATABASE_NAME).resolve(strict=True)), 2)

    def test_search_rejects_artifact_tampering_even_with_same_size_and_mtime(self) -> None:
        self._build()
        for filename, error in (
            (corpus.MANIFEST_NAME, "manifest SHA-256"),
            (corpus.INDEX_NAME, "inventory JSONL SHA-256"),
            (corpus.DATABASE_NAME, "search database SHA-256"),
        ):
            with self.subTest(artifact=filename):
                path = self.output / filename
                original = path.read_bytes()
                stat = path.stat()
                path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
                os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
                try:
                    with self.assertRaisesRegex(CorpusError, error):
                        search_corpus(self.repo, self.output, "Pythagorean")
                finally:
                    path.write_bytes(original)

    def test_search_rejects_missing_or_duplicate_selected_metadata(self) -> None:
        self._build()
        self._edit_database_and_reseal_fixture(
            ("DELETE FROM files WHERE relative_path=?", ("Lemma.lean",)),
        )
        with self.assertRaisesRegex(CorpusError, "absent from hashed SQLite metadata"):
            search_corpus(self.repo, self.output, "Pythagorean")

        self.output = self.base / "duplicate-metadata-output"
        self._build()
        self._edit_database_and_reseal_fixture(
            ("ALTER TABLE files RENAME TO original_files", ()),
            ("CREATE TABLE files AS SELECT * FROM original_files", ()),
            ("INSERT INTO files SELECT * FROM original_files WHERE relative_path=?", ("Lemma.lean",)),
        )
        with self.assertRaisesRegex(CorpusError, "duplicate path in SQLite metadata"):
            search_corpus(self.repo, self.output, "Pythagorean")

    def test_search_rejects_duplicate_fts_hit_paths(self) -> None:
        self._build()
        self._edit_database_and_reseal_fixture(
            ("INSERT INTO source_text(path, content) VALUES (?, ?)", ("Lemma.lean", "Pythagorean")),
        )
        with self.assertRaisesRegex(CorpusError, "duplicate path in search results"):
            search_corpus(self.repo, self.output, "Pythagorean")

    def test_search_rejects_inconsistent_selected_metadata_after_fixture_reseal(self) -> None:
        cases = (
            ("source_id", "wrong-source", "source identity is inconsistent"),
            ("git_mode", "120000", "Git metadata is inconsistent"),
            ("git_blob_oid", "not-a-blob", "Git metadata is inconsistent"),
            ("git_blob_sha1", "0" * 40, "Git metadata is inconsistent"),
            ("bytes", -1, "size/hash metadata is invalid"),
            ("sha256", "not-a-hash", "size/hash metadata is invalid"),
            ("sha256", "0" * 64, "selected search result failed source hash"),
            ("content_class", "binary_unparsed", "content class is inconsistent"),
            ("search_status", "text_policy_excluded", "not marked as indexed text"),
        )
        for number, (column, value, error) in enumerate(cases):
            with self.subTest(column=column, value=value):
                self.output = self.base / f"metadata-case-{number}"
                self._build()
                self._edit_database_and_reseal_fixture(
                    (f"UPDATE files SET {column}=? WHERE relative_path=?", (value, "Lemma.lean")),
                )
                with self.assertRaisesRegex(CorpusError, error):
                    search_corpus(self.repo, self.output, "Pythagorean")

    def test_search_preserves_manifest_and_extension_exclusions(self) -> None:
        for number, path in enumerate(("rights-helper.tex", "template.sty")):
            with self.subTest(path=path):
                self.output = self.base / f"excluded-case-{number}"
                self._build(exclude_text_paths=("rights-helper.tex",))
                self._edit_database_and_reseal_fixture(
                    ("UPDATE files SET search_status='indexed_text' WHERE relative_path=?", (path,)),
                    ("INSERT INTO source_text(path, content) VALUES (?, ?)", (path, "forbiddenreference")),
                )
                with self.assertRaisesRegex(CorpusError, "excluded by text policy"):
                    search_corpus(self.repo, self.output, "forbiddenreference")

    def test_search_rehashes_selected_source_even_with_same_size_and_mtime(self) -> None:
        self._build()
        path = self.repo / "Lemma.lean"
        original = path.read_bytes()
        stat = path.stat()
        path.write_bytes(original.replace(b"trivial", b"Trivial"))
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        with self.assertRaisesRegex(CorpusError, "Git blob hash mismatch"):
            search_corpus(self.repo, self.output, "Pythagorean")

    def test_build_verify_and_search_recheck_selected_file(self) -> None:
        manifest = self._build(exclude_text_paths=("rights-helper.tex",))
        self.assertEqual(manifest["coverage"]["tracked_files"], 5)
        self.assertEqual(manifest["coverage"]["indexed_text_files"], 2)
        self.assertEqual(manifest["coverage"]["binary_unparsed_files"], 1)
        self.assertEqual(manifest["coverage"]["text_policy_excluded"], 2)
        self.assertEqual(verify_corpus(self.repo, self.output)["status"], "verified")
        parallel = verify_corpus(self.repo, self.output, workers=3)
        self.assertEqual(parallel["tracked_files"], 5)
        self.assertEqual(parallel["indexed_text_files"], 2)

        results = search_corpus(self.repo, self.output, "Pythagorean")
        self.assertEqual({row["relative_path"] for row in results}, {"README.md", "Lemma.lean"})
        for row in results:
            self.assertTrue(row["source_id"].startswith("openai-math-"))
            self.assertTrue(row["git_blob_sha1"])
            self.assertGreater(row["bytes"], 0)
        self.assertEqual(search_corpus(self.repo, self.output, "UniquePendingRightsPhrase"), [])

        (self.repo / "README.md").write_text("changed after indexing\n", encoding="utf-8")
        with self.assertRaisesRegex(CorpusError, "tracked file size differs|Git blob hash mismatch|selected search result"):
            search_corpus(self.repo, self.output, "Pythagorean")

    def test_parallel_verify_rechecks_file_bytes_and_bounds_worker_count(self) -> None:
        self._build()
        self.assertEqual(verify_corpus(self.repo, self.output, workers=2)["status"], "verified")
        with self.assertRaisesRegex(CorpusError, "between 1 and 64"):
            verify_corpus(self.repo, self.output, workers=0)
        (self.repo / "Lemma.lean").write_text("theorem changed : True := by trivial\n", encoding="utf-8")
        with self.assertRaisesRegex(CorpusError, "tracked file size differs|Git blob hash mismatch"):
            verify_corpus(self.repo, self.output, workers=2)

    def test_inventory_and_manifest_hashes_detect_output_tampering(self) -> None:
        self._build()
        manifest = self.output / "corpus_manifest.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["coverage"]["tracked_files"] = 999
        manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(CorpusError, "manifest SHA-256"):
            verify_corpus(self.repo, self.output)

    def test_build_refuses_existing_output_and_source_subdirectory(self) -> None:
        self._build()
        with self.assertRaisesRegex(CorpusError, "refusing to overwrite"):
            build_corpus(self.repo, self.output, self.commit)
        with self.assertRaisesRegex(CorpusError, "outside the source tree"):
            build_corpus(self.repo, self.repo / "inventory", self.commit)

    def test_git_symlink_mode_is_rejected_before_worktree_read(self) -> None:
        blob = subprocess.run(
            ["git", "-C", str(self.repo), "hash-object", "-w", "--stdin"],
            input=b"target-file",
            check=True,
            capture_output=True,
        ).stdout.decode("ascii").strip()
        subprocess.run(
            ["git", "-C", str(self.repo), "update-index", "--add", "--cacheinfo", f"120000,{blob},linked"],
            check=True,
        )
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "add symlink entry"], check=True)
        commit = subprocess.run(
            ["git", "-C", str(self.repo), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        with self.assertRaisesRegex(CorpusError, "symlink is not allowed"):
            build_corpus(self.repo, self.output, commit)

    def test_git_relative_path_traversal_is_rejected(self) -> None:
        with self.assertRaisesRegex(CorpusError, "unsafe|traversal"):
            _validate_git_path(b"../outside.txt", set())


if __name__ == "__main__":
    unittest.main()

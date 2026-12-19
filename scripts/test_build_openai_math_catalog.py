"""Focused provenance and rights-policy checks; no native catalog builds."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from build_openai_math_catalog import validate_inputs


class CatalogInputValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="mathcase-catalog-inputs-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.index = self.root / "corpus_index.jsonl"
        self.manifest_path = self.root / "corpus_manifest.json"
        self.rights_path = self.root / "rights.json"
        self.items = []
        for name, content in (("LICENSE", b"test root license"),
                              ("lean/LICENSE", b"test Lean license"),
                              ("preprints/vendor.tex", b"test pending helper")):
            self.items.append({
                "source_id": "openai-math-" + hashlib.sha256(name.encode()).hexdigest()[:24],
                "relative_path": name, "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "search_status": "text_policy_excluded" if name.endswith(".tex") else "indexed_text",
            })
        self.rights = {
            "schema": "mathcase-openai-math-rights-evidence-v1",
            "commit": "1581d4cbdd69a0faf34b2089614fe2a814316a6a",
            "expected_file_count": len(self.items),
            "expected_tracked_bytes": sum(item["bytes"] for item in self.items),
            "pending_paths": ["preprints/vendor.tex"],
            "allowed_uses_for_other_pinned_files": ["LOCAL_STORAGE", "REFERENCE", "INDEX", "PROVIDER_INPUT"],
            "disallowed_uses": ["TRAINING", "DERIVATIVE", "PUBLIC_EXPORT"],
            "license_evidence": [{"path": item["relative_path"], "sha256": item["sha256"],
                                  "license": "Apache-2.0"} for item in self.items[:2]],
        }
        self.manifest = {
            "schema": "mathcase.openai-math-corpus.v1",
            "source_commit": self.rights["commit"],
            "inventory_file": self.index.name,
            "explicit_text_exclusions": ["preprints/vendor.tex"],
            "coverage": {"tracked_files": len(self.items),
                         "tracked_bytes": self.rights["expected_tracked_bytes"]},
        }

    def write_inputs(self):
        index_bytes = b"".join((json.dumps(item) + "\n").encode() for item in self.items)
        self.index.write_bytes(index_bytes)
        index_sha = hashlib.sha256(index_bytes).hexdigest()
        self.manifest["inventory_sha256"] = index_sha
        self.write_manifest()
        self.rights_path.write_text(json.dumps(self.rights), encoding="utf-8")
        return index_sha

    def write_manifest(self):
        manifest_bytes = json.dumps(self.manifest).encode()
        self.manifest_path.write_bytes(manifest_bytes)
        self.manifest_path.with_suffix(".sha256").write_text(
            hashlib.sha256(manifest_bytes).hexdigest() + "  " + self.manifest_path.name + "\n",
            encoding="ascii")

    def validate(self, index_sha):
        return validate_inputs(self.index, index_sha, self.rights_path, self.manifest_path)

    def test_accepts_bound_complete_reference_inventory(self):
        index_sha = self.write_inputs()
        rights, manifest, rights_sha, manifest_sha = self.validate(index_sha)
        self.assertEqual(rights, self.rights)
        self.assertEqual(manifest, self.manifest)
        self.assertEqual(rights_sha, hashlib.sha256(self.rights_path.read_bytes()).hexdigest())
        self.assertEqual(manifest_sha, hashlib.sha256(self.manifest_path.read_bytes()).hexdigest())

    def test_rejects_narrower_or_different_rights(self):
        cases = (
            ("narrower grant", "allowed_uses_for_other_pinned_files", ["LOCAL_STORAGE", "REFERENCE"], "allowed uses"),
            ("extra grant", "allowed_uses_for_other_pinned_files",
             ["LOCAL_STORAGE", "REFERENCE", "INDEX", "PROVIDER_INPUT", "TRAINING"], "allowed uses"),
            ("missing prohibition", "disallowed_uses", ["TRAINING", "PUBLIC_EXPORT"], "disallowed uses"),
            ("wrong schema", "schema", "other-rights-schema", "rights evidence schema"),
        )
        original = copy.deepcopy(self.rights)
        for name, field, value, error in cases:
            with self.subTest(name=name):
                self.rights = copy.deepcopy(original)
                self.rights[field] = value
                index_sha = self.write_inputs()
                with self.assertRaisesRegex(ValueError, error):
                    self.validate(index_sha)

    def test_rejects_commit_mismatch(self):
        self.manifest["source_commit"] = "f" * 40
        index_sha = self.write_inputs()
        with self.assertRaisesRegex(ValueError, "commit mismatch"):
            self.validate(index_sha)

    def test_rejects_changed_manifest_or_sidecar_filename(self):
        for sidecar in ("0" * 64 + "  corpus_manifest.json\n",
                        "{digest}  another_manifest.json\n"):
            with self.subTest(sidecar=sidecar):
                index_sha = self.write_inputs()
                actual = hashlib.sha256(self.manifest_path.read_bytes()).hexdigest()
                self.manifest_path.with_suffix(".sha256").write_text(
                    sidecar.format(digest=actual), encoding="ascii")
                with self.assertRaisesRegex(ValueError, "manifest sidecar"):
                    self.validate(index_sha)

    def test_rejects_index_hash_not_bound_by_manifest(self):
        index_sha = self.write_inputs()
        self.manifest["inventory_sha256"] = "0" * 64
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "inventory binding mismatch"):
            self.validate(index_sha)

    def test_rejects_changed_index_bytes(self):
        index_sha = self.write_inputs()
        self.index.write_bytes(self.index.read_bytes().replace(b"\n", b" \n", 1))
        with self.assertRaisesRegex(ValueError, "file index digest mismatch"):
            self.validate(index_sha)

    def test_rejects_count_or_byte_disagreement(self):
        for field in ("tracked_files", "tracked_bytes"):
            with self.subTest(field=field):
                self.manifest["coverage"][field] += 1
                index_sha = self.write_inputs()
                with self.assertRaisesRegex(ValueError, field + " mismatch"):
                    self.validate(index_sha)
                self.manifest["coverage"][field] -= 1

    def test_rejects_inventory_not_matching_declared_totals(self):
        self.manifest["coverage"]["tracked_bytes"] += 1
        self.rights["expected_tracked_bytes"] += 1
        index_sha = self.write_inputs()
        with self.assertRaisesRegex(ValueError, "inventory count or tracked bytes"):
            self.validate(index_sha)

    def test_rejects_license_evidence_mismatch(self):
        self.rights["license_evidence"][0]["sha256"] = "0" * 64
        index_sha = self.write_inputs()
        with self.assertRaisesRegex(ValueError, "license evidence digest"):
            self.validate(index_sha)

    def test_rejects_pending_source_exposed_by_index(self):
        self.items[-1]["search_status"] = "indexed_text"
        index_sha = self.write_inputs()
        with self.assertRaisesRegex(ValueError, "pending rights source was text-indexed"):
            self.validate(index_sha)

    def test_rejects_missing_pending_text_exclusion(self):
        self.manifest["explicit_text_exclusions"] = []
        index_sha = self.write_inputs()
        with self.assertRaisesRegex(ValueError, "corpus text exclusions and pending rights paths"):
            self.validate(index_sha)

    def test_rejects_dropped_pending_rights_entry(self):
        self.rights["pending_paths"] = []
        index_sha = self.write_inputs()
        with self.assertRaisesRegex(ValueError, "corpus text exclusions and pending rights paths"):
            self.validate(index_sha)


if __name__ == "__main__":
    unittest.main()

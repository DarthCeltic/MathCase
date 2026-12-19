#!/usr/bin/env python3
"""Fail-closed tests for the M3 cache handoff and provenance binding."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from jsonschema import Draft202012Validator

from scripts.m3_cache_provenance import (
    CACHE_MOUNT_PATH,
    CacheProvenanceError,
    REQUIRED_TARGET_MODULES,
    cache_lean_path,
    cache_mount_args,
    load_cache_provenance,
)


REVISION = "1" * 40
MANIFEST_SHA = "2" * 64
MODULE = "Mathlib.Test.Sample"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class M3CacheProvenanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.cache = self.root / "cache"
        module_path = self.cache / "build" / "lib" / "lean" / "Mathlib" / "Test" / "Sample.olean"
        module_path.parent.mkdir(parents=True)
        module_bytes = b"synthetic olean bytes"
        module_path.write_bytes(module_bytes)
        self.target_bytes: dict[str, bytes] = {}
        for target_module in REQUIRED_TARGET_MODULES:
            target_path = self.cache / "build" / "lib" / "lean" / Path(*target_module.split("." )).with_suffix(".olean")
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_bytes = f"synthetic {target_module}".encode()
            target_path.write_bytes(target_bytes)
            self.target_bytes[target_module] = target_bytes
        for package in ("aesop", "batteries", "importGraph", "LeanSearchClient", "plausible", "proofwidgets", "Qq"):
            (self.cache / "packages" / package / ".lake" / "build" / "lib" / "lean").mkdir(parents=True)

        relative = "build/lib/lean/Mathlib/Test/Sample.olean"
        inventory = self.root / "cache-inventory.jsonl"
        inventory_rows = [{"kind": "file", "path": relative, "sha256": _sha(module_bytes), "stable_during_hash": True}]
        inventory_rows.extend(
            {
                "kind": "file",
                "path": (Path("build", "lib", "lean", *target_module.split(".")).with_suffix(".olean")).as_posix(),
                "sha256": _sha(target_bytes),
                "stable_during_hash": True,
            }
            for target_module, target_bytes in self.target_bytes.items()
        )
        inventory.write_text("".join(json.dumps(row) + "\n" for row in inventory_rows), encoding="utf-8")
        summary = self.root / "cache-inventory-summary.json"
        summary.write_text(json.dumps({"target_present_count": 5}), encoding="utf-8")
        self.receipt = self.root / "cache-run-receipt.json"
        self._write_receipt(inventory, summary)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _write_receipt(self, inventory: Path, summary: Path) -> None:
        self.receipt.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": "m3-cache-test",
                    "result": "LOCAL_BUILD_COMPLETE",
                    "request": {
                        "target_cache_copy": str(self.cache),
                        "pinned_revision": REVISION,
                        "lean_toolchain": "Lean 4.33.1",
                        "lake_manifest_sha256": MANIFEST_SHA,
                    },
                    "inventories": {
                        "after": {
                            "target_modules_present": "5/5",
                            "inventory": {"path": str(inventory), "sha256": _sha(inventory.read_bytes())},
                            "summary": {"path": str(summary), "sha256": _sha(summary.read_bytes())},
                        }
                    },
                    "local_source_build": {"provenance_class": "LOCAL_ISOLATED_SOURCE_BUILD"},
                }
            ),
            encoding="utf-8",
        )

    def _load(self):
        return load_cache_provenance(
            self.cache,
            self.receipt,
            expected_mathlib_revision=REVISION,
            expected_lean_toolchain="Lean 4.33.1",
            expected_lake_manifest_sha256=MANIFEST_SHA,
            module=MODULE,
        )

    def test_accepts_bound_cache_and_returns_item_module_hash(self) -> None:
        provenance = self._load()
        self.assertEqual("LOCAL_ISOLATED_SOURCE_BUILD", provenance["provenance_class"])
        self.assertEqual(REVISION, provenance["mathlib_revision"])
        self.assertEqual(_sha(b"synthetic olean bytes"), provenance["module_olean"]["sha256"])
        self.assertEqual(CACHE_MOUNT_PATH, provenance["cache_mount_path"])
        self.assertEqual(list(REQUIRED_TARGET_MODULES), [row["module"] for row in provenance["target_modules"]])

    def test_refuses_missing_or_changed_required_target_module(self) -> None:
        target_module = REQUIRED_TARGET_MODULES[-1]
        target_path = self.cache / "build" / "lib" / "lean" / Path(*target_module.split("." )).with_suffix(".olean")
        target_path.unlink()
        with self.assertRaisesRegex(CacheProvenanceError, "required module OLean is missing"):
            self._load()

        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(b"changed target")
        with self.assertRaisesRegex(CacheProvenanceError, "differs from the pinned inventory"):
            self._load()

    def test_emitted_provenance_matches_the_versioned_schema(self) -> None:
        schema_path = Path(__file__).resolve().parents[1] / "schemas" / "flywheel" / "m3-cache-provenance-v1.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        errors = list(Draft202012Validator(schema).iter_errors(self._load()))
        self.assertEqual([], errors)

    def test_refuses_cache_path_revision_and_manifest_mismatches(self) -> None:
        with self.assertRaisesRegex(CacheProvenanceError, "cache root does not match"):
            load_cache_provenance(
                self.root,
                self.receipt,
                expected_mathlib_revision=REVISION,
                expected_lean_toolchain="Lean 4.33.1",
                expected_lake_manifest_sha256=MANIFEST_SHA,
                module=MODULE,
            )
        with self.assertRaisesRegex(CacheProvenanceError, "different Mathlib revision"):
            load_cache_provenance(
                self.cache,
                self.receipt,
                expected_mathlib_revision="3" * 40,
                expected_lean_toolchain="Lean 4.33.1",
                expected_lake_manifest_sha256=MANIFEST_SHA,
                module=MODULE,
            )
        with self.assertRaisesRegex(CacheProvenanceError, "different Lean toolchain"):
            load_cache_provenance(
                self.cache,
                self.receipt,
                expected_mathlib_revision=REVISION,
                expected_lean_toolchain="Lean 4.32.0",
                expected_lake_manifest_sha256=MANIFEST_SHA,
                module=MODULE,
            )
        with self.assertRaisesRegex(CacheProvenanceError, "different Lake manifest"):
            load_cache_provenance(
                self.cache,
                self.receipt,
                expected_mathlib_revision=REVISION,
                expected_lean_toolchain="Lean 4.33.1",
                expected_lake_manifest_sha256="4" * 64,
                module=MODULE,
            )

    def test_refuses_missing_module_and_inventory_content_mismatch(self) -> None:
        with self.assertRaisesRegex(CacheProvenanceError, "required module OLean is missing"):
            load_cache_provenance(
                self.cache,
                self.receipt,
                expected_mathlib_revision=REVISION,
                expected_lean_toolchain="Lean 4.33.1",
                expected_lake_manifest_sha256=MANIFEST_SHA,
                module="Mathlib.Missing.Module",
            )

        module_path = self.cache / "build" / "lib" / "lean" / "Mathlib" / "Test" / "Sample.olean"
        module_path.write_bytes(b"changed after inventory")
        with self.assertRaisesRegex(CacheProvenanceError, "differs from the pinned inventory"):
            self._load()

    def test_rejects_tampered_inventory_receipt(self) -> None:
        inventory_path = self.root / "cache-inventory.jsonl"
        inventory_path.write_text(inventory_path.read_text(encoding="utf-8") + "{}\n", encoding="utf-8")
        with self.assertRaisesRegex(CacheProvenanceError, "after inventory SHA-256"):
            self._load()

    def test_cache_search_path_and_mount_consume_the_same_copy(self) -> None:
        roots = cache_lean_path().split(":")
        self.assertEqual("/mathcase/cache/build/lib/lean", roots[0])
        self.assertIn("/mathcase/cache/packages/aesop/.lake/build/lib/lean", roots)
        mount = cache_mount_args(self.cache)[1]
        self.assertIn(f"target={CACHE_MOUNT_PATH},readonly", mount)
        self.assertIn(str(self.cache.resolve(strict=True)), mount)


if __name__ == "__main__":
    unittest.main()

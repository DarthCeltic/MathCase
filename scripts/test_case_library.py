from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_case_library as samples
import serve_ui_preview as preview


class CaseLibraryTests(unittest.TestCase):
    def test_hero_library_items_use_the_exact_saved_context_readers(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            counterexample_context = {
                "case_id": "hero-composite-counterexample-r1",
                "selected_run": {"status": "COUNTEREXAMPLE_CHECKED"},
                "case_provider_call_count": 0,
                "delivery_ready": False,
            }
            with patch("serve_ui_preview.counterexample_case_context", return_value=counterexample_context) as read_counterexample:
                counterexample = preview._local_library_item(root, "hero-composite-counterexample-r1")
            read_counterexample.assert_called_once_with(root)
            self.assertEqual(counterexample["record_type"], "executable_case")
            self.assertEqual(counterexample["domain_assessment"], "UNASSESSED")

            child_context = {
                "case_id": "hero-sqrt2-parent-reuse-r2",
                "selected_run": {"status": "COMPILED_REUSE_PASS"},
                "case_provider_call_count": 0,
                "delivery_ready": False,
                "parent_reuse": {"case_id": "hero-prime-divisibility-r1"},
            }
            dispatcher = object()
            with patch("serve_ui_preview._prime_child_case_context", return_value=child_context) as read_child:
                child = preview._local_library_item(root, "hero-sqrt2-parent-reuse-r2", dispatcher)
            read_child.assert_called_once_with(root, dispatcher)
            self.assertEqual(child["record_type"], "executable_case")
            self.assertEqual(child["domain_assessment"], "UNASSESSED")
            self.assertEqual(child["parent_reuse"]["case_id"], "hero-prime-divisibility-r1")

    def _fixture(self, root: Path) -> Path:
        package = root / samples.PACKAGE_DIR
        artifact = package / "evidence/data/local/demo/math.txt"
        artifact.parent.mkdir(parents=True)
        artifact.write_bytes(b"saved mathematics fixture\n")
        digest = samples.sha(artifact.read_bytes())
        records, items = [], {}
        for item_id in ("demo-case-a", "demo-case-b"):
            item = {"schema_version": "mathcase-case-context-v1", "case_id": item_id, "record_type": "executable_case", "scope": {"mode": samples.SCOPE}}
            raw = samples.canonical(item) + b"\n"
            path = f"{samples.PACKAGE_DIR}/items/{item_id}.json"
            (root / path).parent.mkdir(exist_ok=True)
            (root / path).write_bytes(raw)
            items[item_id] = {"path": path, "sha256": samples.sha(raw)}
            records.append({"item_id": item_id, "case_id": item_id, "record_type": "executable_case"})
        library = {"schema_version": "mathcase-case-library-v1", "records": records, "pair_bank": {}, "scope": {"mode": samples.SCOPE}}
        raw = samples.canonical(library) + b"\n"
        (package / "library.json").write_bytes(raw)
        manifest = {"schema_version": "mathcase-portable-case-library-v1", "status": samples.SCOPE, "scope": {"mode": samples.SCOPE},
                    "library": {"path": f"{samples.PACKAGE_DIR}/library.json", "sha256": samples.sha(raw)}, "items": items,
                    "evidence": [{"original_path": "data/local/demo/math.txt", "package_path": f"{samples.PACKAGE_DIR}/evidence/data/local/demo/math.txt", "sha256": digest, "bytes": artifact.stat().st_size}]}
        manifest["package_sha256"] = samples.sha(samples.canonical(manifest))
        (package / "manifest.json").write_bytes(samples.canonical(manifest) + b"\n")
        return artifact



    def test_existing_live_case_path_keeps_priority(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._fixture(root)
            live = root / preview.M3_PAIR_RECONCILIATION_PATH
            live.parent.mkdir(parents=True)
            live.write_bytes(b"{}")
            context = {"case_id": "nat-add-assoc", "informal_statement": "saved local case"}
            with patch.object(preview, "_current_case_context", return_value=context) as current, patch.object(preview, "_portable_case_library_item", side_effect=AssertionError("curated fallback displaced live data")):
                reopened = preview._local_library_item(root, "nat-add-assoc")
            current.assert_called_once_with(root, "nat-add-assoc")
            self.assertEqual(reopened["case_id"], "nat-add-assoc")

    def test_nat_case_clone_fallback_is_pinned_readonly_and_scoped(self) -> None:
        with tempfile.TemporaryDirectory() as temporary, ExitStack() as stack:
            root = Path(temporary)
            snapshot = root / preview.NAT_PUBLIC_SAVED_CHECK_PATH
            snapshot.parent.mkdir(parents=True)
            shutil.copyfile(samples.ROOT / preview.NAT_PUBLIC_SAVED_CHECK_PATH, snapshot)
            for target in ("subprocess.run", "subprocess.Popen", "urllib.request.urlopen"):
                stack.enter_context(patch(target, side_effect=AssertionError("saved clone reads must not execute or contact a provider")))

            context = preview._current_case_context(
                root, "nat-add-assoc", preview.NAT_PUBLIC_SAVED_CHECK_RUN_ID
            )
            self.assertEqual(context["case_id"], "nat-add-assoc")
            self.assertEqual(context["selected_run"]["evidence_kind"], "SAVED_LEAN_CHECK_SUMMARY")
            self.assertEqual(context["selected_run"]["receipt_sha256"], preview.NAT_PUBLIC_SAVED_CHECK_RECEIPT_SHA256)
            self.assertFalse(context["delivery_ready"])
            self.assertEqual(context["gates"]["M6"], "NOT_INCLUDED")
            self.assertEqual(context["gates"]["M7"], "NOT_INCLUDED")
            self.assertEqual(context["review_bindings"], {})
            self.assertEqual(context["source_statement_comparison"]["status"], "EMBEDDED_TEXT_MATCH")
            self.assertEqual(context["original_source"]["evidence_class"], "PORTABLE_SOURCE_METADATA")
            self.assertFalse(any("data/local" in json.dumps(value).lower() for value in context["sources"]))

            with self.assertRaisesRegex(ValueError, "not available in the portable saved record"):
                preview._current_case_context(root, "nat-add-assoc", "wrong-run")

            record = json.loads(snapshot.read_bytes())
            record["scope_note"] = "tampered"
            snapshot.write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "summary changed"):
                preview._current_case_context(root, "nat-add-assoc", preview.NAT_PUBLIC_SAVED_CHECK_RUN_ID)

    def test_evidence_and_item_tampering_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = self._fixture(root)
            artifact.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "evidence digest does not match"):
                preview._safe_local_artifact(root, "data/local/demo/math.txt")
            item = root / samples.PACKAGE_DIR / "items/demo-case-a.json"
            item.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "item digest does not match"):
                preview._local_library_item(root, "demo-case-a")
            with self.assertRaisesRegex(ValueError, "not included"):
                preview._local_library_item(root, "not-included")

    def test_manifest_tampering_and_path_escape_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._fixture(root)
            path = root / samples.PACKAGE_DIR / "manifest.json"
            manifest = json.loads(path.read_bytes())
            manifest["scope"]["note"] = "changed"
            path.write_bytes(samples.canonical(manifest))
            with self.assertRaisesRegex(ValueError, "manifest digest does not match"):
                preview._portable_case_manifest(root)
            for unsafe in ("../outside", "/outside", "C:/outside", "dir\\outside"):
                with self.assertRaisesRegex(ValueError, "unsafe"):
                    samples.checked_path(root, unsafe)

    @unittest.skipUnless(
        (samples.ROOT / samples.PACKAGE_DIR / "manifest.json").is_file(),
        "the installed case library is local data excluded from tracked builds",
    )
    def test_installed_samples_preserve_exact_raw_proof_artifacts(self) -> None:
        self.assertEqual(preview.PORTABLE_CASE_LIBRARY_DIR, samples.PACKAGE_DIR)
        result = samples.verify()
        self.assertEqual(result["case_count"], 2)
        self.assertEqual(result["evidence_file_count"], 7)
        expected_receipts = {"bootstrap-dossier-0000": "9c96e9720570478552683eca2828259a50cd2ca52018627bbc643dd2ab16d6d0",
                             "nat-add-assoc": "e4abfaac779a1508eda8534c3f20128c109c4e76575dd04ae63164170dbb4092"}
        manifest = json.loads((samples.ROOT / samples.PACKAGE_DIR / "manifest.json").read_bytes())
        self.assertEqual(set(manifest["items"]), samples.CASE_IDS)
        for case_id, expected in expected_receipts.items():
            item = preview._portable_case_library_item(samples.ROOT, case_id)
            receipt = preview._portable_case_artifact(samples.ROOT, item["selected_run"]["receipt_path"])
            raw = receipt.read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), expected)
            samples.check_proof(json.loads(raw), item["selected_run"], item["lean_statement"])
            self.assertFalse({"gates", "m0_catalog", "review_packet", "review_bindings", "expositor", "dossier"}.intersection(item))
        self.assertFalse(any(marker in entry["original_path"].lower() for entry in manifest["evidence"] for marker in samples.EXCLUDED_PATHS))

    @unittest.skipUnless(
        (samples.ROOT / samples.PACKAGE_DIR / "manifest.json").is_file(),
        "the installed case library is local data excluded from tracked builds",
    )
    def test_immutable_verification_needs_no_source_bank_and_refuses_directives(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            shutil.copytree(samples.ROOT / samples.PACKAGE_DIR, root / samples.PACKAGE_DIR)
            before = (root / samples.PACKAGE_DIR / "manifest.json").read_bytes()
            self.assertEqual(samples.build(root / "absent-source", root)["case_count"], 2)
            self.assertEqual((root / samples.PACKAGE_DIR / "manifest.json").read_bytes(), before)
        with self.assertRaisesRegex(ValueError, "development-directive"):
            samples.no_directive(b"Maintainer approved this run.")


if __name__ == "__main__":
    unittest.main()

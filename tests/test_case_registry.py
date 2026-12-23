"""The generated package registry is complete and safe to use for discovery."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest

from mathcase.connect import catalog, registry


class CaseRegistryTests(unittest.TestCase):
    def test_new_ramsey_alias_preserves_a_frozen_pipeline_discovery_checkpoint(self):
        from mathcase.connect import pipeline

        # Captured from the unchanged public 01864d3c implementation.
        packet = {
            "schema": "mathcase-pipeline-checkpoint-v1",
            "pipeline_id": "967d3dc1-a7d7-44a1-9e4f-9dfeb667f25f",
            "title": "Ramsey discovery",
            "original_claim": "Find saved R(6,6) evidence",
            "actions": [{"action": "clarify_claim", "note": '{"assumptions": [], "domain": "finite graphs", "meaning": "Find saved R(6,6) lower-bound evidence"}'}],
            "state_sha256": "41d59a3772a5a8d79dacf4393e8e86a8b4415e00ceaf84eb4149a7cb51803c97",
            "checkpoint_sha256": "a720170360f4e5965e313bdca6b07f32dc1817a5d7f5fc68e6dc4b0439997d03",
        }
        self.assertEqual(pipeline.pipeline_status(checkpoint=packet)["data"]["checkpoint"], packet)
        self.assertEqual(registry.search("R(6,6)", legacy=True), [])
        self.assertEqual(len(registry.search("R(6,6)")), 2)

    def test_ramsey_notation_search_keeps_both_parameters_and_spacing(self):
        for question in ("R(6,6)", "R(6, 6)", "r ( 6 , 6 )", "R(6,6) proof", "What is R(6,6)?", "Show the proof of R(6, 6)"):
            with self.subTest(question=question):
                expected = ["ramsey-r66-lean-v1", "ramsey-r66-paley101-v1"]
                self.assertEqual([row["id"] for row in registry.search(question)], expected)
                found = catalog.find_case(question)["data"]
                self.assertEqual([row["case_id"] for row in found["registry_matches"]], expected)
                self.assertEqual([row["case_id"] for row in found["matches"]], expected)
                self.assertEqual(found["question_routing"]["status"], "MATCHING_RECORDS_ONLY")
                self.assertEqual(
                    found["question_routing"]["next_step"],
                    "These records concern known lower bounds for R(6,6). They do not determine its exact value. No checker ran during this search.",
                )
                self.assertNotIn("receipt", found)
                self.assertNotIn("verdict", found)
        for question in ("R(5,5)", "R(5, 5)", "r ( 5 , 5 )", "What is R(5,5)?", "R(5,5) proof"):
            with self.subTest(question=question):
                self.assertEqual([row["id"] for row in registry.search(question)], ["ramsey-r55-lean-v1"])

    def test_ramsey_notation_does_not_substitute_another_pair(self):
        for question in ("R(7,7)", "R(6,5)", "R(6,60)", "R(66,66)", "Paley R(7,7) graph", "Paley R(5,5) graph",
                         "What is R(7,7)?", "R(7,7) proof", "R(6,6) and R(5,5) proof", "R(6,6) unicorn", "R(6,6) >= 103 proof", "R(7,7) collatz proof"):
            with self.subTest(question=question):
                self.assertEqual(registry.search(question), [])
                self.assertEqual(catalog.find_case(question)["data"]["registry_matches"], [])
                self.assertEqual(catalog.find_case(question)["data"]["matches"], [])
        for question in ("R(7,7) Riemann hypothesis proof", "R(6,6) sqrt(2) irrational proof"):
            with self.subTest(unrelated=question):
                routing = catalog.find_case(question)["data"].get("question_routing", {})
                self.assertNotEqual(routing.get("reason_code"), "RAMSEY_LOWER_BOUND_RECORDS")
        for question in ("Paley R(6,6) graph", "Paley R(6, 6) graph", "ramsey-r66-paley101-v1"):
            with self.subTest(question=question):
                self.assertEqual([row["id"] for row in registry.search(question)], ["ramsey-r66-paley101-v1"])
                self.assertEqual(
                    [row["case_id"] for row in catalog.find_case(question)["data"]["registry_matches"]],
                    ["ramsey-r66-paley101-v1"],
                )

    def test_ramsey_lower_bound_navigation_preserves_specific_qualifiers(self):
        for question in (
            "How do I verify the lower bound for R(6,6)?",
            "How can I check the lower bound for R(6, 6)?",
            "Where can I replay the saved R(6,6) lower-bound evidence?",
            "Can you reproduce the known lower bounds for R(6,6)?",
            "How do I validate the lower bound for R(6,6)?",
            "Recheck the R(6,6) lower-bound proof",
        ):
            with self.subTest(question=question):
                self.assertEqual(
                    [row["id"] for row in registry.search(question)],
                    ["ramsey-r66-lean-v1", "ramsey-r66-paley101-v1"],
                )
        for question in (
            "How do I verify the lower bound for R(7,7)?",
            "How do I verify the lower bound for R(6,6) and R(5,5)?",
            "How do I verify the unicorn lower bound for R(6,6)?",
            "How do I verify the lower bound R(6,6) >= 103?",
            "How do I check the upper bound for R(6,6)?",
            "verify lower bound",
        ):
            with self.subTest(nonmatching=question):
                self.assertEqual(registry.search(question), [])
        self.assertEqual(registry.search("How do I verify the lower bound for R(6,6)?", legacy=True), [])

    def test_public_summary_leaves_out_the_maintainers_audit_counters(self):
        self.assertEqual(
            set(registry.summary()) - {"schema", "source_revision"},
            {"packages", "runnable", "documented", "orphaned", "cataloged", "indexed", "runner_wired"},
        )
        self.assertEqual(registry.audit_counters()["package_manifest_id_mismatches"], 0)
        for question in ("collatz", "riemann", "prime"):
            text = json.dumps(catalog.find_case(question), sort_keys=True)
            for hidden in ("package_manifest_id_mismatches", "packages_without_native_receipts", "receiptless_with", "packages_without_root_readme", "package_manifests\""):
                self.assertNotIn(hidden, text)

    def test_production_package_counts_and_orphans_are_bound(self):
        summary = registry.audit_counters()
        self.assertEqual(summary["packages"], 86)
        self.assertEqual(summary["cataloged"], 50)
        self.assertEqual(summary["indexed"], 54)
        self.assertEqual(summary["runner_wired"], 25)
        self.assertEqual(summary["runnable"], 25)
        self.assertEqual(summary["orphaned"], 0)
        self.assertEqual(summary["packages_without_native_receipts"], 12)
        self.assertEqual(summary["receiptless_with_evidence"], 12)
        self.assertEqual(summary["receiptless_without_evidence"], 0)
        self.assertEqual(registry.entries(status="orphaned"), [])
        expected_receiptless = {
            "collatz-23-14-monotone-envelope-v1",
            "collatz-parity-basis-audit-v1",
            "collatz-window-atlas-v1",
            "egyptian-fractions-v9",
            "ising-fixed-cardinality-log-concavity-v1",
            "intake-antedb-v1",
            "intake-equational-theories-v1",
            "intake-fungrim-v1",
            "intake-leaps-in-bounds-v1",
            "ising-square-grid-data-comparison-v1",
            "mcp-question-coverage-v1",
            "riemann-source-audit-v1",
        }
        actual_receiptless = {
            row["id"] for row in registry.entries() if not row["pointers"]["receipts"]
        }
        self.assertEqual(actual_receiptless, expected_receiptless)

    def test_pointers_are_inside_the_checkout(self):
        root = registry.PROJECT_ROOT
        for row in registry.entries():
            with self.subTest(package=row["id"]):
                self.assertTrue((root / row["path"]).is_dir())
                pointers = row["pointers"]
                if pointers["readme"]:
                    self.assertTrue((root / pointers["readme"]).is_file())
                for pointer in (
                    pointers["entrypoints"]
                    + pointers["inputs"]
                    + pointers["receipts"]
                    + pointers["evidence"]
                ):
                    self.assertTrue((root / pointer).is_file(), pointer)
                receipt_format = pointers["receipt_format"]
                self.assertIn(receipt_format["kind"], {"package-native", "package-native-undisclosed"})
                self.assertIsInstance(receipt_format["extensions"], list)
                self.assertTrue(receipt_format["verification"])

    def test_package_contracts_bind_current_manifest_bytes(self):
        root = registry.PROJECT_ROOT
        contracts = [row for row in registry.entries() if row.get("package_contract") is not None]
        self.assertEqual(len(contracts), 63)
        visitor = registry.get("visitor-board-lean-check-v1")
        self.assertIsNotNone(visitor)
        contract = visitor["package_contract"]
        self.assertEqual(contract["schema"], "mathcase-package-v1")
        self.assertEqual(contract["execution_mode"], "EXPLICIT_OPT_IN_RECORDED_CHECKER")
        self.assertEqual(contract["path"], "reproduction/visitor-board-lean-check-v1/mathcase-package.json")
        self.assertTrue(contract["id_matches_directory"])
        for row in contracts:
            with self.subTest(package=row["id"]):
                metadata = row["package_contract"]
                manifest_path = root / metadata["path"]
                self.assertTrue(manifest_path.is_file())
                self.assertEqual(
                    hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                    metadata["sha256"],
                )
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                self.assertEqual(metadata["manifest_package_id"], manifest["package_id"])
                self.assertEqual(metadata["directory_id"], row["id"])
                self.assertEqual(metadata["id_matches_directory"], manifest["package_id"] == row["id"])
                self.assertEqual(metadata["claim_scope"], manifest["claim_scope"])
                self.assertEqual(metadata["evidence_class"], manifest["evidence_class"])
                self.assertEqual(metadata["input_count"], len(manifest["inputs"]))
                self.assertEqual(metadata["output_count"], len(manifest["outputs"]))

    def test_external_ids_name_the_statement_a_case_checks_and_nothing_about_status(self):
        crosswalk = json.loads((registry.PROJECT_ROOT / "reproduction" / "CASE_EXTERNAL_IDS.json").read_text(encoding="utf-8"))
        commit = crosswalk["formal_conjectures"]["commit"]
        self.assertRegex(commit, r"^[0-9a-f]{40}$")
        by_id = {row["id"]: row for row in registry.entries()}
        mapped = {package_id: row["external_ids"] for package_id, row in by_id.items() if "external_ids" in row}
        self.assertEqual(
            set(mapped),
            {"egyptian-fractions-v9", "ramsey-r55-lean-v1", "ramsey-r66-lean-v1", "ramsey-r66-paley101-v1", "riemann-source-audit-v1"},
        )
        self.assertEqual(mapped["egyptian-fractions-v9"]["erdos_problem"], 242)
        self.assertEqual(mapped["egyptian-fractions-v9"]["formal_conjectures"]["declaration"], "Erdos242.erdos_242")
        self.assertEqual(mapped["egyptian-fractions-v9"]["relation"], "finite-instances")
        self.assertEqual(mapped["riemann-source-audit-v1"]["relation"], "source-audit")
        for package_id, ids in mapped.items():
            with self.subTest(package_id):
                self.assertEqual(set(ids), {"erdos_problem", "formal_conjectures", "arxiv", "oeis", "relation"})
                self.assertEqual(ids["formal_conjectures"]["commit"], commit)
                self.assertEqual(ids["formal_conjectures"]["repository"], "google-deepmind/formal-conjectures")
                self.assertTrue(ids["formal_conjectures"]["file"].startswith("FormalConjectures/"))
                self.assertIn(ids["relation"], crosswalk["relation_vocabulary"])
                self.assertNotIn("status", json.dumps(ids).casefold())
                self.assertNotIn("solved", json.dumps(ids).casefold())

    def test_the_two_ramsey_r66_cases_name_the_same_declaration_as_the_lean_target(self):
        for package_id in ("ramsey-r66-lean-v1", "ramsey-r66-paley101-v1"):
            ids = next(row for row in registry.entries() if row["id"] == package_id)["external_ids"]
            self.assertEqual(ids["formal_conjectures"]["declaration"], "RamseyNumbers.ramsey_number_six_six_lower_bound")
            self.assertEqual(ids["relation"], "same-statement")

    def test_generator_is_deterministic_at_the_pinned_revision(self):
        result = subprocess.run(
            [sys.executable, "-B", "scripts/build_case_registry.py", "--check"],
            cwd=registry.PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS_CASE_REGISTRY 86 packages", result.stdout)

    def test_live_connector_exposes_registry_metadata_without_changing_wire_cases(self):
        result = catalog.find_case()
        self.assertEqual(result["data"]["registry"]["packages"], 86)
        evidence = catalog.get_evidence("kit-order")
        self.assertEqual(evidence["data"]["registry"]["kind"], "connector-only")
        self.assertEqual(evidence["data"]["case_id"], "kit-order")

    def test_claim_and_check_labels_are_separate_from_search_tags(self):
        allowed_claims = {"lean_kernel_checked", "bounded_computation"}
        allowed_checks = {"independently_recomputed", "historical_saved_receipt", "recorded_not_checked"}
        rows = {row["id"]: row for row in registry.entries()}
        for row in rows.values():
            self.assertIn(row["claim_class"], allowed_claims)
            self.assertIn(row["check_class"], allowed_checks)
            self.assertIsInstance(row["evidence_class"], list)
        # A saved Lean record must not be promoted merely by its old tag.
        self.assertEqual(rows["anthropic-nc-eval-one-line-v1"]["claim_class"], "bounded_computation")
        self.assertEqual(rows["anthropic-nc-eval-one-line-v1"]["check_class"], "historical_saved_receipt")
        # A pinned Lean executable route can carry the stronger claim and a
        # rerun check, without changing the native receipt.
        self.assertEqual(rows["collatz-twelve-of-twenty-v1"]["claim_class"], "lean_kernel_checked")
        self.assertEqual(rows["collatz-twelve-of-twenty-v1"]["check_class"], "independently_recomputed")
        self.assertNotIn("lean/formal-check", rows["mcp-question-coverage-v1"]["evidence_class"])

    def test_connector_and_tool_results_expose_the_same_labels(self):
        evidence = catalog.get_evidence("kit-order")["data"]
        self.assertEqual(evidence["registry"]["claim_class"], "bounded_computation")
        self.assertEqual(evidence["registry"]["check_class"], "independently_recomputed")
        result = catalog.check_case("rational-arithmetic", {"claim": "1/2 + 1/2 = 1"})["data"]
        self.assertEqual(result["claim_class"], "bounded_computation")
        self.assertEqual(result["check_class"], "independently_recomputed")
        self.assertNotIn("claim_class", result["receipt"])
        self.assertNotIn("check_class", result["receipt"])
        replayed = catalog.replay(result["receipt"])["data"]
        self.assertEqual(replayed["claim_class"], "bounded_computation")
        self.assertEqual(replayed["check_class"], "independently_recomputed")

        package_result = catalog.check_case("matrix-exponent-2x2-v1", {"action": "run"})["data"]
        package_replay = catalog.replay(package_result["receipt"])["data"]
        self.assertEqual(package_replay["claim_class"], "bounded_computation")
        self.assertEqual(package_replay["check_class"], "independently_recomputed")


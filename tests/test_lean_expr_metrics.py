import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.lean_expr_metrics import (
    find_project_root,
    instrument_source,
    measure,
    parse_metrics_output,
    parse_proof_dependency_output,
    validate_proof_dependency_metrics,
    validate_declaration,
    write_receipt,
)


def metrics_payload(declaration="sample", core_expr_depth=1, **kind_overrides):
    kinds = {
        "applications": 0,
        "lambdas": 0,
        "forall_expressions": 0,
        "let_expressions": 0,
        "metadata": 0,
        "projections": 0,
        "bound_variables": 0,
        "free_variables": 0,
        "metavariables": 0,
        "sorts": 0,
        "constants": 0,
        "literals": 0,
    }
    kinds.update(kind_overrides)
    return {
        "schema": "mathcase-lean-expr-metrics-v2",
        "declaration": declaration,
        "core_expr_nodes": sum(kinds.values()),
        "core_expr_depth": core_expr_depth,
        "core_expr_nodes_by_kind": kinds,
        "binder_nodes": kinds["lambdas"] + kinds["forall_expressions"],
        "constant_reference_nodes": kinds["constants"],
    }


def proof_dependencies_payload(declaration="sample", proof_value_occurrences=2):
    ref = {
        "name": "Nat.add",
        "declaration_type_occurrences": 1,
        "proof_value_occurrences": proof_value_occurrences,
        "total_occurrences": 1 + proof_value_occurrences,
        "resolution": "RESOLVED",
        "declaration_kind": "definition",
    }
    return {
        "schema": "mathcase-proof-dependencies-v1",
        "declaration": declaration,
        "traversal_scope": "declaration_type_and_stored_proof_value; recursive_core_expr_edges_including_binder_and_let_type_annotations; no_transitive_declaration_bodies",
        "declaration_type_occurrence_count": 1,
        "proof_value_occurrence_count": proof_value_occurrences,
        "total_occurrence_count": 1 + proof_value_occurrences,
        "unique_reference_count": 1,
        "references": [ref],
        "unresolved_entries": [],
        "transitive_bodies_expanded": False,
        "necessity_claim": False,
        "interpretation": "Direct constants appearing in this freshly elaborated declaration type and proof value; occurrence is not necessity or causal contribution.",
    }
class LeanExprMetricsTests(unittest.TestCase):
    def test_parse_metrics_record_from_lean_info_output(self):
        payload = metrics_payload(
            core_expr_depth=6,
            applications=6,
            lambdas=1,
            forall_expressions=2,
            constants=4,
            bound_variables=4,
        )
        output = "info: probe.lean:4:0: MATHCASE_EXPR_METRICS " + json.dumps(payload) + "\n"
        metrics = parse_metrics_output(output)
        self.assertEqual(metrics["declaration"], "sample")
        self.assertEqual(metrics["core_expr_nodes"], 17)
        self.assertEqual(metrics["binder_nodes"], 3)
        self.assertEqual(metrics["core_expr_nodes_by_kind"]["constants"], 4)

    def test_parser_refuses_missing_or_duplicate_records(self):
        with self.assertRaisesRegex(ValueError, "found 0"):
            parse_metrics_output("Lean built successfully")
        record = "MATHCASE_EXPR_METRICS " + json.dumps(metrics_payload(declaration="x", bound_variables=1))
        with self.assertRaisesRegex(ValueError, "found 2"):
            parse_metrics_output(record + "\n" + record)

    def test_parser_refuses_inconsistent_expression_node_breakdown(self):
        payload = metrics_payload(bound_variables=1)
        payload["core_expr_nodes"] = 2
        output = "MATHCASE_EXPR_METRICS " + json.dumps(payload)
        with self.assertRaisesRegex(ValueError, "breakdown does not match its total"):
            parse_metrics_output(output)

    def test_parser_refuses_unrecognized_metrics_fields(self):
        payload = metrics_payload(declaration="x", bound_variables=1)
        payload["proof_text"] = "must not be carried in a metrics artifact"
        with self.assertRaisesRegex(ValueError, "missing or unsupported fields"):
            parse_metrics_output("MATHCASE_EXPR_METRICS " + json.dumps(payload))

    def test_proof_dependency_parser_preserves_scopes_and_rejects_tampering(self):
        payload = proof_dependencies_payload()
        marker = "MATHCASE_PROOF_DEPENDENCIES_V1 " + json.dumps(payload, separators=(",", ":"))
        parsed = parse_proof_dependency_output(marker, "sample")
        self.assertEqual(parsed["references"][0]["total_occurrences"], 3)
        self.assertEqual(parsed["references"][0]["declaration_type_occurrences"], 1)
        self.assertFalse(parsed["necessity_claim"])
        with self.assertRaisesRegex(ValueError, "declaration does not match"):
            parse_proof_dependency_output(marker, "other")
        altered = proof_dependencies_payload()
        altered["references"][0]["total_occurrences"] = 2
        with self.assertRaisesRegex(ValueError, "counts are inconsistent"):
            parse_proof_dependency_output("MATHCASE_PROOF_DEPENDENCIES_V1 " + json.dumps(altered))

    def test_proof_dependency_parser_requires_unique_marker(self):
        marker = "MATHCASE_PROOF_DEPENDENCIES_V1 " + json.dumps(proof_dependencies_payload())
        with self.assertRaisesRegex(ValueError, "found 0"):
            parse_proof_dependency_output("no inventory")
        with self.assertRaisesRegex(ValueError, "found 2"):
            parse_proof_dependency_output(marker + "\n" + marker)

    def test_proof_dependency_value_count_matches_m6_constant_metric(self):
        dependency_payload = proof_dependencies_payload()
        metrics = metrics_payload(constants=2)
        validate_proof_dependency_metrics(metrics, dependency_payload)
        dependency_payload["proof_value_occurrence_count"] = 1
        with self.assertRaisesRegex(ValueError, "disagrees with the M6 expression metrics"):
            validate_proof_dependency_metrics(metrics, dependency_payload)

    def test_declaration_validation_accepts_names_and_rejects_commands(self):
        self.assertEqual(validate_declaration("MathCase.sample_1"), "MathCase.sample_1")
        self.assertEqual(validate_declaration("MathCase.α_lemma'"), "MathCase.α_lemma'")
        for invalid in ("", "x := by sorry", "a b", "#eval 1", "1abc", "Foo..bar"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_declaration(invalid)

    def test_instrumentation_accepts_the_selected_problem_without_r0b_names(self):
        source = "theorem selectedProblem (p q : Prop) (h : p ∧ q) : q ∧ p := ⟨h.2, h.1⟩\n"
        instrumented = instrument_source(source, "selectedProblem", "private def helper := 1")
        self.assertTrue(instrumented.startswith("import Lean\n"))
        self.assertIn(source, instrumented)
        self.assertTrue(instrumented.endswith("#mathcase_expr_metrics selectedProblem\n#mathcase_proof_dependencies selectedProblem\n"))
        self.assertNotIn("Nat.add_assoc", instrumented)
        self.assertNotIn("mathcaseNatAddAssoc", instrumented)

    def test_dependency_command_syntax_is_declared_in_lean_helper(self):
        helper = Path(__file__).resolve().parents[1] / "scripts" / "lean_expr_metrics_helper.lean"
        source = helper.read_text(encoding="utf-8")
        self.assertIn('syntax "#mathcase_proof_dependencies " ident : command', source)

    def test_instrumentation_preserves_prelude_and_comments(self):
        source = "/- outer /- nested -/ header -/\nprelude\n\ntheorem selected : True := trivial\n"
        instrumented = instrument_source(source, "selected", "private def helper := 1")
        self.assertTrue(instrumented.startswith(source.split("prelude", 1)[0] + "prelude\nimport Lean\n"))

    def test_instrumentation_refuses_an_existing_probe_command(self):
        with self.assertRaisesRegex(ValueError, "already contains"):
            instrument_source("#mathcase_expr_metrics selected\n", "selected", "helper")
        with self.assertRaisesRegex(ValueError, "already contains"):
            instrument_source("#mathcase_proof_dependencies selected\n", "selected", "helper")

    def test_project_root_is_selected_or_inferred_from_lakefile(self):
        root = Path(__file__).resolve().parents[1]
        source = root / "proofs" / "r0b" / "MathCaseR0b.lean"
        self.assertEqual(find_project_root(source), source.parent)
        self.assertEqual(find_project_root(source, source.parent), source.parent)

    def test_measure_refuses_host_lake_without_a_qualified_snapshot_executor(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            source = project / "MetricsTest.lean"
            source.write_text("theorem selected : True := trivial\n", encoding="utf-8")
            (project / "lakefile.toml").write_text('name = "metrics-test"\n', encoding="utf-8")
            (project / "lake-manifest.json").write_text("{}\n", encoding="utf-8")
            (project / "lean-toolchain").write_text("leanprover/lean4:v4.33.1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "requires --output-dir"):
                measure(source, "selected", timeout=1, project=project)

    def test_measure_builds_v4_receipt_from_reopened_pinned_runtime_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            source = project / "MetricsTest.lean"
            source_bytes = b"theorem selected : True := trivial\n"
            source.write_bytes(source_bytes)
            (project / "lakefile.toml").write_text('name = "metrics-test"\n', encoding="utf-8")
            (project / "lake-manifest.json").write_text("{}\n", encoding="utf-8")
            (project / "lean-toolchain").write_text("leanprover/lean4:v4.33.1\n", encoding="utf-8")
            output_dir = project / "verification" / "m6-run-r1"

            def fake_runtime(**kwargs):
                artifact_dir = kwargs["artifact_dir"]
                artifact_dir.mkdir(parents=True)
                (artifact_dir / "snapshot").mkdir()
                metrics = metrics_payload(declaration="selected", core_expr_depth=1, constants=1)
                dependency_payload = proof_dependencies_payload("selected", proof_value_occurrences=1)
                stdout = (
                    "MATHCASE_EXPR_METRICS " + json.dumps(metrics) + "\n"
                    + "MATHCASE_PROOF_DEPENDENCIES_V1 " + json.dumps(dependency_payload, separators=(",", ":")) + "\n"
                ).encode("utf-8")
                stderr = b""
                instrumented = kwargs["instrumented_bytes"]
                manifest = b'{"schema_version":"synthetic-test-snapshot"}\n'
                digest = lambda raw: hashlib.sha256(raw).hexdigest()
                snapshot_id = "a" * 64
                orchestrator_sha = digest(kwargs["orchestrator_bytes"])
                runtime_path = Path(__file__).resolve().parents[1] / "scripts" / "m6_pinned_lean_runtime.py"
                runtime_sha = digest(runtime_path.read_bytes())
                run_request = json.dumps({
                    "schema_version": "mathcase-m6-pinned-lean-run-request-v2",
                    "snapshot_id": snapshot_id,
                    "source_sha256": digest(source_bytes),
                    "orchestrator_script_sha256": orchestrator_sha,
                    "runtime_script_sha256": runtime_sha,
                    "runner_script_sha256": runtime_sha,
                }, sort_keys=True).encode("utf-8")
                run_receipt = json.dumps({
                    "schema_version": "mathcase-m6-pinned-lean-run-v2",
                    "status": "EXECUTED_PASS",
                    "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
                    "declaration": "selected",
                    "run_request_sha256": digest(run_request),
                    "orchestrator_script_sha256": orchestrator_sha,
                    "runtime_script_sha256": runtime_sha,
                    "runner_script_sha256": runtime_sha,
                }).encode("utf-8")
                (artifact_dir / "snapshot" / "instrumented.lean").write_bytes(instrumented)
                (artifact_dir / "snapshot" / "snapshot-manifest.json").write_bytes(manifest)
                (artifact_dir / "run-request.json").write_bytes(run_request)
                (artifact_dir / "run-receipt.json").write_bytes(run_receipt)
                (artifact_dir / "stdout.bin").write_bytes(stdout)
                (artifact_dir / "stderr.bin").write_bytes(stderr)
                return {
                    "metrics": metrics,
                    "axiom_observations": {"selected": []},
                    "lean_version": "Lean (version 4.33.1)",
                    "run_receipt_path": "run-receipt.json",
                    "run_receipt_sha256": digest(run_receipt),
                    "run_request_path": "run-request.json",
                    "run_request_sha256": digest(run_request),
                    "snapshot_manifest_path": "snapshot/snapshot-manifest.json",
                    "snapshot_manifest_sha256": digest(manifest),
                    "snapshot_id": snapshot_id,
                    "instrumented_source_path": "snapshot/instrumented.lean",
                    "instrumented_source_sha256": digest(instrumented),
                    "stdout_path": "stdout.bin",
                    "stdout_sha256": digest(stdout),
                    "stderr_path": "stderr.bin",
                    "stderr_sha256": digest(stderr),
                    "orchestrator_script_sha256": orchestrator_sha,
                    "runtime_script_sha256": runtime_sha,
                }

            receipt = measure(source, "selected", timeout=10, project=project, output_dir=output_dir, runtime_executor=fake_runtime)
            self.assertEqual(receipt["schema_version"], "mathcase-m6-lean-expr-metrics-v4")
            self.assertEqual(receipt["evidence_class"], "PINNED_ISOLATED_EXECUTION")
            self.assertEqual(receipt["metrics"]["core_expr_nodes"], 1)
            self.assertEqual(receipt["source_sha256"], hashlib.sha256(source_bytes).hexdigest())
            self.assertEqual(receipt["run_receipt_path"], "run-receipt.json")
            self.assertTrue((output_dir / "metrics-receipt.json").is_file())
            dependency_receipt = json.loads((output_dir / "proof-dependency-observation.json").read_text(encoding="utf-8"))
            self.assertEqual(dependency_receipt["schema_version"], "mathcase-m6-proof-dependency-observation-v1")
            self.assertEqual(dependency_receipt["dependency_payload"]["declaration"], "selected")
            self.assertTrue(dependency_receipt["fresh_elaboration"])
            self.assertFalse(dependency_receipt["historical_proof_term_identity_claimed"])
            self.assertFalse(dependency_receipt["necessity_claim"])
            with self.assertRaises(FileExistsError):
                measure(source, "selected", timeout=10, project=project, output_dir=output_dir, runtime_executor=fake_runtime)

    def test_measure_rejects_host_build_target(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            source = project / "MetricsTest.lean"
            source.write_text("theorem selected : True := trivial\n", encoding="utf-8")
            (project / "lakefile.toml").write_text('name = "metrics-test"\n', encoding="utf-8")
            (project / "lake-manifest.json").write_text("{}\n", encoding="utf-8")
            (project / "lean-toolchain").write_text("leanprover/lean4:v4.33.1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "--build-target is unsupported"):
                measure(source, "selected", timeout=1, project=project, build_target="MetricsTest")

    def test_receipt_output_is_project_relative_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            output = Path("metrics/receipt.json")
            write_receipt(output, {"status": "METRICS_RECORDED"}, project)
            receipt_path = project / output
            self.assertTrue(receipt_path.is_file())
            with self.assertRaises(FileExistsError):
                write_receipt(output, {"status": "REPLACEMENT"}, project)
            with self.assertRaisesRegex(ValueError, "inside the selected Lake project"):
                write_receipt(Path("../outside.json"), {"status": "BLOCKED"}, project)

    def test_r0b_metric_receipt_binds_to_the_passed_proof_source(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "proofs" / "r0b" / "MathCaseR0b.lean").read_bytes()
        receipt = json.loads((root / "proofs" / "r0b" / "m6_expr_metrics_receipt.json").read_text(encoding="utf-8"))
        passed = json.loads((root / "proofs" / "r0b" / "verification_receipt_r0b_passed.json").read_text(encoding="utf-8"))
        followup = json.loads((root / "proofs" / "r0b" / "verification_receipt_m6_complete.json").read_text(encoding="utf-8"))
        digest = hashlib.sha256(source).hexdigest()
        self.assertEqual(receipt["source_sha256"], digest)
        self.assertEqual(passed["proof_sha256"], digest)
        self.assertEqual(followup["proof_sha256"], digest)
        self.assertEqual(followup["r0b_gate_status"], "PASSED")
        self.assertEqual(receipt["metrics"]["core_expr_nodes"], 799)
        self.assertEqual(receipt["metrics"]["core_expr_depth"], 26)


if __name__ == "__main__":
    unittest.main()

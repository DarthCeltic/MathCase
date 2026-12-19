"""Focused tests for held-out split/evaluation contracts."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from m3_heldout_evaluation import (  # noqa: E402
    M3FreezeError,
    assign_splits,
    audit_leakage,
    build_blinding_map,
    canonical_config_sha256,
    derive_axis_outcomes,
    evaluate_frozen_locked_test,
    evaluate_per_axis,
    fit_majority_baselines,
    load_frozen_package,
    make_blinded_pair_view,
    prepare_blinded_challenge,
    _score_blinded_predictions,
    scope_of_validation,
    validate_case_collection,
    verify_split_membership,
)
from m3_evidence_eligibility import ALL_AXES, preflight_cases  # noqa: E402


def case(pair_id: str, source_id: str, vector: dict | None, family: str = "", *, source_path: str = "", theorem_key: str | None = None) -> dict:
    return {
        "pair_id": pair_id,
        "source_id": source_id,
        "source_path": source_path,
        "theorem_key": theorem_key or pair_id,
        "declared_leakage_group_id": family,
        "measurement_vector": vector,
    }


def vector(nodes: int, depth: int, before: list[str], after: list[str], tactics_before: list[str], tactics_after: list[str]) -> dict:
    return {
        "node_count_delta": nodes,
        "depth_delta": depth,
        "axiom_delta": {"before": before, "after": after},
        "tactic_family_change": {"before": tactics_before, "after": tactics_after},
    }


class M3HeldoutEvaluationTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / "data/local/verification").mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="m3-heldout-evaluator-", dir=ROOT / "data/local/verification")
        self.project_root = ROOT
        self.evidence_root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    class FixtureOwnerVerifier:
        """Test-only authority; it is not installed in the product runtime."""

        def verify_owner_receipt(self, raw: bytes, *, receipt_kind: str) -> dict:
            return {
                "authenticated": True,
                "subject": "ryan_owner",
                "receipt_sha256": hashlib.sha256(raw).hexdigest(),
                "revoked": False,
                "receipt_kind": receipt_kind,
            }

    @staticmethod
    def _write_json(path: Path, value: dict) -> str:
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def qualified_case(self, pair_id: str, source_id: str, measured: dict, family: str = "", *, source_path: str = "", theorem_key: str | None = None) -> dict:
        source_path = source_path or f"Mathlib/Synthetic/{pair_id}.lean"
        theorem_key = theorem_key or pair_id
        source_bytes = f"-- {pair_id}\ntheorem {theorem_key} : True := by trivial\n".encode("utf-8")
        source_sha = hashlib.sha256(source_bytes).hexdigest()
        source_artifact = self.evidence_root / f"{pair_id}-source.lean"
        source_artifact.write_bytes(source_bytes)
        source_ref = {"path": source_artifact.relative_to(ROOT).as_posix(), "sha256": source_sha}

        rights_id = f"rights-{pair_id}"
        rights_path = self.evidence_root / f"{pair_id}-rights.json"
        rights_sha = self._write_json(rights_path, {
            "schema_version": "mathcase-m3-source-rights-review-v1",
            "rights_evidence_id": rights_id,
            "source_id": source_id,
            "item_locator": source_path,
            "source_path": source_path,
            "item_sha256": source_sha,
            "source_revision": "synthetic-pinned-revision",
            "license": "Apache-2.0",
            "allowed_uses": ["LOCAL_STORAGE"],
            "owner_approval": True,
        })
        rights_ref = {"path": rights_path.relative_to(ROOT).as_posix(), "sha256": rights_sha}

        receipt_refs = []
        for attempt in (1, 2):
            receipt_path = self.evidence_root / f"{pair_id}-attempt-{attempt}.json"
            receipt_sha = self._write_json(receipt_path, {
                "schema_version": "mathcase-test-pinned-execution-v1",
                "pair_id": pair_id,
                "attempt": attempt,
                "status": "PASS",
                "exit_code": 0,
                "timed_out": False,
                "axiom_audit_pass": True,
                "observed_theorem_axioms": {"before": ["propext"], "after": ["propext"]},
                "image_id": "sha256:4369ceac887f69dfcc4b7247f1f70513da4dcdbb8dfb730f4fad399814b32b1d",
                "configuration": {"network_mode": "none", "image_id": "sha256:4369ceac887f69dfcc4b7247f1f70513da4dcdbb8dfb730f4fad399814b32b1d"},
            })
            receipt_refs.append({"path": receipt_path.relative_to(ROOT).as_posix(), "sha256": receipt_sha})

        tactic = measured["tactic_family_change"]
        method_complete = bool(tactic["before"]) and bool(tactic["after"])
        axes = {
            "node_count": ("OBSERVED_COMPUTED", "PINNED_ACCEPTANCE_EXECUTION", measured["node_count_delta"], "scripts/lean_expr_metrics_helper.lean", "PINNED_LEAN_EXECUTION"),
            "depth": ("OBSERVED_COMPUTED", "PINNED_ACCEPTANCE_EXECUTION", measured["depth_delta"], "scripts/lean_expr_metrics_helper.lean", "PINNED_LEAN_EXECUTION"),
            "axiom_delta": ("OBSERVED_COMPUTED", "PINNED_ACCEPTANCE_EXECUTION", measured["axiom_delta"], "scripts/lean_expr_metrics_helper.lean", "PINNED_LEAN_EXECUTION"),
            "tactic_family_change": (
                "AUTOMATED_CANDIDATE" if method_complete else "UNCLASSIFIED",
                "CANDIDATE_INFERRED" if method_complete else "UNCLASSIFIED",
                tactic,
                "scripts/build_bridge_method_candidates.py",
                "AUTOMATED_EXTRACTOR_CANDIDATE_ONLY",
            ),
        }
        axis_evidence = {}
        for axis, (state, evidence_class, value, producer_path, trust_class) in axes.items():
            producer_file = ROOT / producer_path
            axis_evidence[axis] = {
                "state": state,
                "evidence_class": evidence_class,
                "value": value,
                "source_artifacts": [source_ref],
                "producer": {
                    "path": producer_path,
                    "sha256": hashlib.sha256(producer_file.read_bytes()).hexdigest(),
                    "trust_class": trust_class,
                },
                "execution_receipts": receipt_refs,
                "review": {"state": "NOT_INDEPENDENTLY_REVIEWED"},
            }
        axis_evidence["tactic_family_change"]["classification_status"] = "CANDIDATE_TAGS_PRESENT" if method_complete else "UNCLASSIFIED_METHOD_SIDE"

        return {
            **case(pair_id, source_id, measured, family, source_path=source_path, theorem_key=theorem_key),
            "source_sha256": source_sha,
            "source_revision": "synthetic-pinned-revision",
            "measurement_vector_status": "COMPLETE",
            "axis_evidence": axis_evidence,
            "rights_use": {
                "rights_status": "CLEARED",
                "rights_evidence_id": rights_id,
                "rights_evidence_sha256": rights_sha,
                "license": "Apache-2.0",
                "allowed_uses": ["LOCAL_STORAGE"],
                "evidence_ref": rights_ref,
            },
        }

    def build_synthetic_freeze_package(self, *, with_producer_snapshot: bool = False) -> tuple[Path, str, list[dict], dict]:
        cases = [
            self.qualified_case("fixture-a", "fixture-source-a", vector(-3, -1, ["propext", "Classical.choice"], ["propext"], ["REWRITE"], ["SIMP"]), theorem_key="Fixture.A"),
            self.qualified_case("fixture-b", "fixture-source-b", vector(4, 2, ["propext"], ["propext", "Classical.choice"], ["SIMP"], ["REWRITE"]), theorem_key="Fixture.B"),
        ]
        chosen = None
        for index in range(5000):
            seed = f"synthetic-freeze-{index}"
            assigned, audit = assign_splits(cases, seed=seed)
            if sum(row["split"] == "locked_test" for row in assigned) == 1:
                chosen = (seed, assigned, audit)
                break
        if chosen is None:
            raise AssertionError("could not produce a synthetic one-item locked split")
        seed, assigned, audit = chosen
        evidence_snapshots = []
        snapshot_evidence = {}
        if with_producer_snapshot:
            historical_producer = b"-- immutable historical producer fixture\n"
            producer_sha = hashlib.sha256(historical_producer).hexdigest()
            snapshot_path = self.evidence_root / "synthetic-freeze" / "evidence-snapshots" / "lean_expr_metrics_helper.lean"
            snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            snapshot_path.write_bytes(historical_producer)
            for row in [*cases, *assigned]:
                for evidence in row["axis_evidence"].values():
                    producer = evidence.get("producer", {})
                    if producer.get("path") == "scripts/lean_expr_metrics_helper.lean":
                        producer["sha256"] = producer_sha
            evidence_snapshots = [{
                "reference_path": "scripts/lean_expr_metrics_helper.lean",
                "snapshot_path": snapshot_path.relative_to(ROOT).as_posix(),
                "sha256": producer_sha,
            }]
            snapshot_evidence["scripts/lean_expr_metrics_helper.lean"] = historical_producer
        assigned_by_id = {row["pair_id"]: row for row in assigned}
        manifest_rows = []
        for source_case in cases:
            manifest_rows.append({**source_case, **assigned_by_id[source_case["pair_id"]]})
        manifest = self.evidence_root / "synthetic-freeze" / "case-manifest.jsonl"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest_raw = b"".join(
            (json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
            for row in manifest_rows
        )
        manifest.write_bytes(manifest_raw)
        manifest_sha = hashlib.sha256(manifest_raw).hexdigest()
        composition = {
            **audit,
            "bank_membership_n": len(cases),
            "selection_algorithm": audit["algorithm"],
            "seed": seed,
        }
        eligible_preflight = preflight_cases(
            cases,
            ALL_AXES,
            purpose="PROPOSAL_PREPARATION",
            project_root=ROOT,
            evidence_snapshot=snapshot_evidence or None,
        )
        leakage = audit_leakage(assigned)
        composition_path = self.evidence_root / "synthetic-freeze" / "composition.json"
        eligibility_path = self.evidence_root / "synthetic-freeze" / "eligibility.json"
        leakage_path = self.evidence_root / "synthetic-freeze" / "leakage.json"
        composition_sha = self._write_json(composition_path, composition)
        eligibility_sha = self._write_json(eligibility_path, eligible_preflight)
        leakage_sha = self._write_json(leakage_path, leakage)
        def rel(path: Path) -> str:
            return path.relative_to(ROOT).as_posix()
        package = {
            "schema_version": "mathcase-m3-heldout-freeze-package-v3",
            "status": "PROPOSED_NOT_RATIFIED",
            "bank_membership_n": 2,
            "case_manifest_path": rel(manifest),
            "case_manifest_sha256": manifest_sha,
            "proposed_split_composition_path": rel(composition_path),
            "proposed_split_composition_sha256": composition_sha,
            "axis_eligibility_path": rel(eligibility_path),
            "axis_eligibility_sha256": eligibility_sha,
            "leakage_audit_path": rel(leakage_path),
            "leakage_audit_sha256": leakage_sha,
        }
        if evidence_snapshots:
            package["evidence_snapshots"] = evidence_snapshots
        package_path = self.evidence_root / "synthetic-freeze" / "freeze-package.json"
        package_sha = self._write_json(package_path, package)
        locked = [row for row in assigned if row["split"] == "locked_test"]
        return package_path, package_sha, locked, composition

    def test_assignments_keep_source_and_family_groups_together(self) -> None:
        cases = [
            case("p1", "source-a", None, "family-shared"),
            case("p2", "source-b", None, "family-shared"),
            case("p3", "source-a", None, "family-other"),
            case("p4", "source-c", None, "family-c"),
        ]
        assigned, audit = assign_splits(cases, seed="review-seed")
        split_by_id = {item["pair_id"]: item["split"] for item in assigned}
        self.assertEqual(split_by_id["p1"], split_by_id["p2"])
        self.assertEqual(split_by_id["p1"], split_by_id["p3"])
        self.assertEqual(audit["status"], "PASS")
        self.assertEqual(audit["records"], 4)

    def test_excluded_identity_still_participates_in_full_inventory_grouping(self) -> None:
        inventory = [
            case("included", "same-source", None, "family-a", source_path="Mathlib/A.lean"),
            case("excluded", "same-source", None, "family-a", source_path="Mathlib/A.lean"),
            case("other", "other-source", None, "family-b", source_path="Mathlib/B.lean"),
        ]
        assigned, audit = assign_splits(inventory, seed="all-identities-before-exclusions", eligible_ids={"included", "other"})
        self.assertEqual({row["pair_id"] for row in assigned}, {"included", "other"})
        self.assertEqual(audit["inventory_group_component_ids"]["included"], audit["inventory_group_component_ids"]["excluded"])
        self.assertEqual(audit["inventory_group_proposed_splits"]["included"], audit["inventory_group_proposed_splits"]["excluded"])
        self.assertEqual(audit["declared_inventory_n"], 3)
        self.assertEqual(audit["excluded_inventory_n"], 1)

    def test_frozen_membership_recomputes_excluded_bridge_before_assignment(self) -> None:
        inventory = [
            case("included-a", "shared-source", None, source_path="Mathlib/A.lean", theorem_key="A"),
            case("excluded-bridge", "shared-source", None, "bridge-family", source_path="Mathlib/Bridge.lean", theorem_key="Bridge"),
            case("included-b", "source-b", None, "bridge-family", source_path="Mathlib/B.lean", theorem_key="B"),
        ]
        eligible = {"included-a", "included-b"}
        assigned, audit = assign_splits(inventory, seed="frozen-membership", eligible_ids=eligible)
        assigned_by_id = {row["pair_id"]: row["split"] for row in assigned}
        manifest = [
            {**row, "split": assigned_by_id.get(row["pair_id"])}
            for row in inventory
        ]
        composition = {**audit, "selection_algorithm": audit["algorithm"]}
        verified, recomputed = verify_split_membership(manifest, composition, eligible)
        self.assertEqual(len(verified), 2)
        self.assertEqual(assigned_by_id["included-a"], assigned_by_id["included-b"])
        self.assertEqual(recomputed["declared_inventory_n"], 3)

        altered = [dict(row) for row in manifest]
        altered[0]["split"] = "locked_test" if altered[0]["split"] != "locked_test" else "development"
        with self.assertRaisesRegex(M3FreezeError, "split labels differ"):
            verify_split_membership(altered, composition, eligible)

        duplicated = [*manifest, dict(manifest[0])]
        with self.assertRaisesRegex(M3FreezeError, "duplicate pair_id"):
            verify_split_membership(duplicated, composition, eligible)

        unknown = [*manifest, case("unknown", "unknown-source", None)]
        with self.assertRaises(M3FreezeError):
            verify_split_membership(unknown, composition, eligible)

    def test_exact_file_and_theorem_identity_join_groups(self) -> None:
        cases = [
            case("p1", "source-a", None, source_path="Mathlib/Data/Fin/Basic.lean"),
            case("p2", "source-b", None, source_path="Mathlib/Data/Fin/Basic.lean"),
            case("p3", "source-c", None, theorem_key="Same.Theorem"),
            case("p4", "source-d", None, theorem_key="Same.Theorem"),
        ]
        assigned, _ = assign_splits(cases, seed="source-file-and-theorem")
        splits = {row["pair_id"]: row["split"] for row in assigned}
        self.assertEqual(splits["p1"], splits["p2"])
        self.assertEqual(splits["p3"], splits["p4"])

    def test_forbidden_membership_and_duplicate_ids_fail_closed(self) -> None:
        with self.assertRaisesRegex(M3FreezeError, "firewall overlap"):
            validate_case_collection([case("blocked", "source", None)], {"blocked"})
        with self.assertRaisesRegex(M3FreezeError, "duplicate pair_id"):
            validate_case_collection([case("same", "source", None), case("same", "other", None)])

    def test_mechanical_axis_outcomes_are_vector_valued(self) -> None:
        outcomes = derive_axis_outcomes(
            vector(-4, 2, ["propext"], ["propext"], ["REWRITE"], ["SIMP"]),
            "p1",
        )
        self.assertEqual(outcomes, {
            "node_count": "AFTER",
            "depth": "BEFORE",
            "axiom_safety": "TIE",
            "tactic_family_change": "CHANGED",
        })

    def test_per_axis_report_has_no_scalar_and_uses_chance_reference(self) -> None:
        cases = [
            self.qualified_case("p1", "s1", vector(-1, -1, ["propext"], ["propext"], ["REWRITE"], ["SIMP"])),
            self.qualified_case("p2", "s2", vector(1, 0, ["propext"], ["propext", "Classical.choice"], ["SIMP"], ["SIMP"])),
        ]
        predictions = {
            "p1": {"node_count": "AFTER", "depth": "AFTER"},
            "p2": {"node_count": "BEFORE", "axiom_safety": "BEFORE"},
        }
        result = evaluate_per_axis(cases, predictions, project_root=self.project_root)
        self.assertIsNone(result["aggregate_score"])
        self.assertEqual(result["axes"]["node_count"]["scored_n"], 2)
        self.assertEqual(result["axes"]["node_count"]["accuracy"], 1.0)
        self.assertEqual(result["axes"]["node_count"]["chance_accuracy"], 0.5)
        self.assertEqual(result["axes"]["depth"]["scored_n"], 1)
        self.assertEqual(result["axes"]["axiom_safety"]["scored_n"], 1)
        self.assertIsNone(result["axes"]["tactic_family_change"]["directional_score"])

    def test_scope_template_names_exclusions(self) -> None:
        text = scope_of_validation()
        self.assertIn("SCOPE OF VALIDATION", text)
        self.assertIn("does not validate", text.lower())
        self.assertIn("human taste", text.lower())
        self.assertIn("Functorial Router", text)

    def test_locked_test_scoring_requires_package_bound_entrypoint(self) -> None:
        locked = [{
            **case("p1", "s1", vector(-1, -1, ["p"], ["p"], ["SIMP"], ["SIMP"])),
            "split": "locked_test",
        }]
        forged_authorization = {"owner_id": "ryan_owner", "owner_go": True, "purpose": "LOCKED_TEST_SCORING"}
        with self.assertRaisesRegex(M3FreezeError, "evaluate_frozen_locked_test"):
            evaluate_per_axis(
                locked,
                {"p1": {"node_count": "AFTER"}},
                authorization_receipt_path="self-authored.json",
                authorization_receipt_sha256="0" * 64,
                expected_package_sha256="1" * 64,
            )

    def test_blinding_requires_a_long_secret_for_opaque_run_tokens(self) -> None:
        with self.assertRaisesRegex(M3FreezeError, "at least 32 bytes"):
            build_blinding_map(["p1"], seed="short")

    def test_blinding_round_trip_and_baselines_share_the_denominator(self) -> None:
        locked = [
            {**case("p1", "s1", vector(-1, -1, ["p", "q"], ["p"], ["SIMP"], ["SIMP"])), "split": "locked_test"},
            {**case("p2", "s2", vector(1, 1, ["p"], ["p", "q"], ["SIMP"], ["SIMP"])), "split": "locked_test"},
        ]
        train = [
            {**case("d1", "sd1", vector(-1, -1, ["p"], ["p"], ["SIMP"], ["SIMP"])), "split": "development"},
            {**case("c1", "sc1", vector(1, 1, ["p"], ["p"], ["SIMP"], ["SIMP"])), "split": "calibration"},
        ]
        majority = fit_majority_baselines(train)
        self.assertEqual(majority["node_count"]["majority_direction"], "AFTER")
        with self.assertRaisesRegex(M3FreezeError, "refuses locked-test"):
            fit_majority_baselines([*train, locked[0]])

        seed = "fixture-run-1-test-secret-0123456789abcdef"
        orientations = build_blinding_map((row["pair_id"] for row in locked), seed=seed)
        self.assertEqual(orientations, build_blinding_map((row["pair_id"] for row in locked), seed=seed))
        entry = orientations["p1"]
        case_token = entry["case_token"]
        self.assertNotEqual(case_token, "p1")
        view = make_blinded_pair_view(
            case_token,
            "before-proof",
            "after-proof",
            {side: entry[side] for side in ("A", "B")},
        )
        self.assertEqual(set(view), {"case_token", "A", "B"})
        self.assertEqual(view["case_token"], case_token)
        with self.assertRaisesRegex(M3FreezeError, "opaque case token"):
            make_blinded_pair_view("p1", "before-proof", "after-proof", {side: entry[side] for side in ("A", "B")})
        self.assertEqual({view[side]: orientations["p1"][side] for side in ("A", "B")}, {"before-proof": "BEFORE", "after-proof": "AFTER"})

        inverse = {direction: side for side, direction in orientations["p1"].items() if side in {"A", "B"}}
        predictions = {case_token: {axis: inverse["AFTER"] for axis in ("node_count", "depth", "axiom_safety")}}  # p2 is missing and counts as wrong.
        scored = _score_blinded_predictions(
            locked,
            predictions,
            orientations,
            majority,
            eligible_pair_ids_by_axis={axis: {"p1", "p2"} for axis in ("node_count", "depth", "axiom_safety")},
        )
        for axis in ("node_count", "depth", "axiom_safety"):
            self.assertEqual(scored["axes"][axis]["scored_n"], 2)
            self.assertEqual(scored["axes"][axis]["missing_model_predictions_n"], 1)
            self.assertTrue(scored["axes"][axis]["missing_predictions_count_as_wrong"])
        self.assertEqual(scored["axes"]["node_count"]["model_correct_n"], 1)
        self.assertEqual(scored["axes"]["node_count"]["always_after_correct_n"], 1)

    def test_trusted_challenge_uses_fresh_tokens_and_only_public_pair_fields(self) -> None:
        cases = [
            {**case("synthetic-one", "source-one", vector(-1, -1, ["p"], ["p"], ["SIMP"], ["SIMP"])), "split": "locked_test"},
            {**case("synthetic-two", "source-two", vector(1, 1, ["p"], ["p", "q"], ["SIMP"], ["RING"])), "split": "locked_test"},
        ]
        materials = {
            row["pair_id"]: {"before": "synthetic before proof", "after": "synthetic after proof"}
            for row in cases
        }
        package_sha = "a" * 64
        first = prepare_blinded_challenge(package_sha, cases, materials)
        second = prepare_blinded_challenge(package_sha, cases, materials)
        self.assertNotEqual(
            {row["case_token"] for row in first.scorer_payloads},
            {row["case_token"] for row in second.scorer_payloads},
        )
        self.assertEqual(first.pair_ids, ("synthetic-one", "synthetic-two"))
        for row in first.scorer_payloads:
            self.assertEqual(set(row), {"case_token", "A", "B"})
            self.assertNotIn("synthetic-one", json.dumps(dict(row)))
            self.assertNotIn("synthetic-two", json.dumps(dict(row)))
        self.assertEqual(set(first.blinding_map), {"synthetic-one", "synthetic-two"})
        self.assertEqual(first.blinding_map_sha256, canonical_config_sha256({key: dict(value) for key, value in first.blinding_map.items()}))

    def test_actual_entrypoint_uses_frozen_membership_and_separate_verified_receipts(self) -> None:
        from datetime import datetime, timedelta, timezone
        from m3_evidence_eligibility import membership_digest

        package_path, package_sha, locked, _ = self.build_synthetic_freeze_package()
        loaded = load_frozen_package(package_path, expected_package_sha256=package_sha, project_root=ROOT)
        self.assertEqual(len(loaded.cases), 2)
        self.assertEqual(len(loaded.assigned_cases), 2)
        locked_ids = [row["pair_id"] for row in locked]
        materials = {
            pair_id: {"before": "synthetic before proof", "after": "synthetic after proof"}
            for pair_id in locked_ids
        }
        challenge = prepare_blinded_challenge(package_sha, locked, materials)
        config = {"schema_version": "fixture-config-v1", "model": "synthetic", "budget": 1}
        config_sha = canonical_config_sha256(config)
        now = datetime.now(timezone.utc)
        validity = {
            "owner_id": "ryan_owner",
            "revoked": False,
            "not_before_utc": (now - timedelta(minutes=1)).isoformat(),
            "expires_at_utc": (now + timedelta(minutes=5)).isoformat(),
        }
        ratification_path = self.evidence_root / "synthetic-freeze" / "ratification.json"
        ratification = {
            **validity,
            "schema_version": "mathcase-m3-freeze-ratification-v1",
            "purpose": "FREEZE_RATIFICATION",
            "status": "RATIFIED",
            "package_sha256": package_sha,
        }
        ratification_sha = self._write_json(ratification_path, ratification)
        go_path = self.evidence_root / "synthetic-freeze" / "scoring-go.json"
        go = {
            **validity,
            "schema_version": "mathcase-m3-evaluation-authorization-v2",
            "purpose": "LOCKED_TEST_SCORING",
            "status": "APPROVED",
            "package_sha256": package_sha,
            "ratification_receipt_sha256": ratification_sha,
            "experiment_id": "synthetic-experiment",
            "run_id": "synthetic-evaluation-run",
            "config_sha256": config_sha,
            "partition": "locked_test",
            "authorized_pair_ids": locked_ids,
            "membership_sha256": membership_digest(locked_ids),
            "blinding_map_sha256": challenge.blinding_map_sha256,
        }
        go_sha = self._write_json(go_path, go)
        scorer_calls: list[list[dict]] = []

        def synthetic_scorer(payloads: list[dict]) -> dict[str, dict[str, str]]:
            scorer_calls.append(payloads)
            self.assertEqual(len(payloads), len(locked_ids))
            for payload in payloads:
                self.assertEqual(set(payload), {"case_token", "A", "B"})
                self.assertRegex(payload["case_token"], r"^case_[A-Za-z0-9_-]{24,}$")
                serialized = json.dumps(payload)
                for pair_id in locked_ids:
                    self.assertNotIn(pair_id, serialized)
                self.assertNotIn("BEFORE", serialized)
                self.assertNotIn("AFTER", serialized)
            return {
                payload["case_token"]: {axis: "A" for axis in ("node_count", "depth", "axiom_safety")}
                for payload in payloads
            }

        result = evaluate_frozen_locked_test(
            package_path,
            synthetic_scorer,
            package_sha256=package_sha,
            ratification_receipt_path=ratification_path,
            ratification_receipt_sha256=ratification_sha,
            scoring_authorization_path=go_path,
            scoring_authorization_sha256=go_sha,
            experiment_id="synthetic-experiment",
            run_id="synthetic-evaluation-run",
            evaluation_config=config,
            requested_pair_ids=locked_ids,
            challenge=challenge,
            owner_verifier=self.FixtureOwnerVerifier(),
            project_root=ROOT,
        )
        self.assertEqual(result["partition"], "locked_test")
        self.assertEqual(result["authorized_membership_n"], 1)
        self.assertEqual(result["package_sha256"], package_sha)
        self.assertEqual(result["axes"]["node_count"]["scored_n"], 1)
        self.assertEqual(result["axes"]["node_count"]["always_after_accuracy"], 1.0 if result["axes"]["node_count"]["always_after_correct_n"] else 0.0)
        self.assertEqual(len(scorer_calls), 1)
        self.assertEqual(set(result["owner_run_evidence"]["private_blinding_map"]), set(locked_ids))
        serialized_scorer_payloads = json.dumps(scorer_calls[0], sort_keys=True)
        serialized_private_map = json.dumps(
            {key: dict(value) for key, value in challenge.blinding_map.items()},
            sort_keys=True,
        )
        self.assertNotIn(serialized_private_map, serialized_scorer_payloads)
        for pair_id in locked_ids:
            self.assertNotIn(pair_id, serialized_scorer_payloads)

        evaluate_args = {
            "package_sha256": package_sha,
            "ratification_receipt_path": ratification_path,
            "ratification_receipt_sha256": ratification_sha,
            "scoring_authorization_path": go_path,
            "scoring_authorization_sha256": go_sha,
            "experiment_id": "synthetic-experiment",
            "run_id": "synthetic-evaluation-run",
            "evaluation_config": config,
            "requested_pair_ids": locked_ids,
            "challenge": challenge,
            "owner_verifier": self.FixtureOwnerVerifier(),
            "project_root": ROOT,
        }
        with self.assertRaisesRegex(M3FreezeError, "token-keyed prediction mapping"):
            evaluate_frozen_locked_test(package_path, lambda _payloads: [], **evaluate_args)
        with self.assertRaisesRegex(M3FreezeError, "outside the authorized locked-test subset"):
            evaluate_frozen_locked_test(
                package_path,
                lambda _payloads: {"case_" + "x" * 24: {"node_count": "A"}},
                **evaluate_args,
            )

    def test_freeze_reopens_hash_bound_historical_producer_snapshot_and_refuses_tampering(self) -> None:
        package_path, package_sha, _, _ = self.build_synthetic_freeze_package(with_producer_snapshot=True)
        loaded = load_frozen_package(package_path, expected_package_sha256=package_sha, project_root=ROOT)
        snapshot = loaded.package["evidence_snapshots"][0]
        snapshot_bytes = (ROOT / snapshot["snapshot_path"]).read_bytes()
        self.assertEqual(hashlib.sha256(snapshot_bytes).hexdigest(), snapshot["sha256"])
        self.assertEqual(loaded.evidence_snapshot["scripts/lean_expr_metrics_helper.lean"], snapshot_bytes)
        self.assertEqual(len(loaded.cases), 2)

        snapshot_path = ROOT / snapshot["snapshot_path"]
        original = snapshot_path.read_bytes()
        snapshot_path.write_bytes(original + b"tampered")
        try:
            with self.assertRaisesRegex(M3FreezeError, "source snapshot digest mismatch"):
                load_frozen_package(package_path, expected_package_sha256=package_sha, project_root=ROOT)
        finally:
            snapshot_path.write_bytes(original)

    def test_actual_entrypoint_denies_self_authored_receipt_when_trust_service_is_absent(self) -> None:
        package_path, package_sha, locked, _ = self.build_synthetic_freeze_package()
        pair_ids = [row["pair_id"] for row in locked]
        challenge = prepare_blinded_challenge(
            package_sha,
            locked,
            {pair_id: {"before": "synthetic before", "after": "synthetic after"} for pair_id in pair_ids},
        )
        with self.assertRaisesRegex(ValueError, "trusted owner authorization verifier"):
            evaluate_frozen_locked_test(
                package_path,
                lambda _payloads: self.fail("scorer must not run before authorization"),
                package_sha256=package_sha,
                ratification_receipt_path=self.evidence_root / "does-not-matter.json",
                ratification_receipt_sha256="0" * 64,
                scoring_authorization_path=self.evidence_root / "does-not-matter-go.json",
                scoring_authorization_sha256="1" * 64,
                experiment_id="fake",
                run_id="fake",
                evaluation_config={"schema_version": "fake"},
                requested_pair_ids=pair_ids,
                challenge=challenge,
                owner_verifier=None,
                project_root=ROOT,
            )

    def test_leakage_audit_refuses_cross_split_source(self) -> None:
        with self.assertRaisesRegex(M3FreezeError, "leakage audit failed"):
            audit_leakage([
                {**case("p1", "shared", None), "leakage_component_id": "source:shared", "split": "development"},
                {**case("p2", "shared", None), "leakage_component_id": "source:shared", "split": "locked_test"},
            ])


if __name__ == "__main__":
    unittest.main()

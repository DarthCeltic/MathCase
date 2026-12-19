#!/usr/bin/env python3
"""Focused structural checks for the first MathCase taxonomy contracts."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schemas" / "flywheel"
SHA = "a" * 64


def read_validator(name: str) -> tuple[Draft202012Validator, str]:
    path = SCHEMA_DIR / f"{name}.schema.json"
    raw = path.read_bytes()
    schema = json.loads(raw)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema), hashlib.sha256(raw).hexdigest()


def problem_record() -> dict[str, object]:
    features = {
        "domain_tags": ["COMBINATORICS"],
        "quantifier_shape": "EXISTS",
        "hypothesis_profile": ["FINITE", "NONEMPTY"],
        "claim_type": "EXISTENCE",
    }
    return {
        "schema_version": "mathcase-problem-taxonomy-record-v1",
        "record_id": "tax-1",
        "item": {
            "pool": "M3_QUEUE",
            "item_id": "Finset.Nontrivial.erase_nonempty",
            "statement_sha256": SHA,
        },
        "taxonomy": {"version": "mathcase-taxonomy-v1", "vocabulary_sha256": SHA},
        "problem_features": features,
        "tagging": {
            "statement_shape": features,
            "factor_profile": [],
            "structure_family_tags": [],
            "outcome_tags": ["CONTENT_SOURCE_CLOSED"],
            "tagger": {
                "method": "SYNTAX_RULE",
                "review_status": "UNREVIEWED_CANDIDATE",
                "recorded_at_utc": "2026-10-21T14:00:00Z",
            },
        },
        "forecast": {
            "forecast_id": "f1",
            "predicted_at_utc": "2026-10-21T14:00:00Z",
            "success_probability": 0.2,
            "solver_configuration_sha256": SHA,
            "feature_profile_at_prediction": features,
            "feature_profile_sha256": SHA,
        },
        "attempts": [
            {
                "attempt_id": "a1",
                "method_family_tags": ["SIMPA_NORMALIZATION"],
                "method_detail": "simp with normalization, then discharge the remaining assumption",
                "solver_configuration_sha256": SHA,
                "outcome_class": "REJECTED_PROOF",
                "evidence_ids": ["receipt-1"],
            }
        ],
        "measurement_vector": {
            "status": "NOT_APPLICABLE",
            "reason": "The source was rejected before a before/after proof pair existed.",
        },
        "judgments": [],
        "provenance": {
            "source_artifact_path": "source.lean",
            "source_artifact_sha256": SHA,
            "statement_sha256": SHA,
            "evidence_ids": ["m0"],
        },
    }


def pair_measurement() -> dict[str, object]:
    cache_record = {
        "provenance_class": "LOCAL_ISOLATED_SOURCE_BUILD",
        "cache_root_path": "C:/cache/lake-cache",
        "mathlib_revision": "0df444a360eaa60ab8c11dca51a86af692955474",
        "lean_toolchain": "Lean 4.33.1",
        "lake_manifest_sha256": SHA,
        "cache_run_receipt_sha256": SHA,
        "inventory_sha256": SHA,
        "module_olean_sha256": SHA,
    }
    return {
        "schema_version": "mathcase-m3-pair-measurement-v1",
        "pair_id": "pair-1",
        "taxonomy_version": "mathcase-taxonomy-v1",
        "source": {
            "source_id": "mathlib_finset_basic_v4331",
            "revision": "0df444a360eaa60ab8c11dca51a86af692955474",
            "source_sha256": SHA,
            "rights_evidence_id": "rights-1",
            "rights_evidence_sha256": SHA,
        },
        "proofs": {
            "before_sha256": SHA,
            "after_sha256": "b" * 64,
            "before_replay_receipt_id": "before-1",
            "after_replay_receipt_id": "after-1",
        },
        "measurements": {
            "node_count_delta": -2,
            "depth_delta": 0,
            "axiom_delta": {
                "before": ["propext"],
                "after": ["propext"],
                "added": [],
                "removed": [],
            },
            "tactic_family_change": {
                "before": ["SIMP_ALL"],
                "after": ["SIMPA_NORMALIZATION"],
                "introduced": ["SIMPA_NORMALIZATION"],
                "removed": ["SIMP_ALL"],
            },
        },
        "measurement_provenance": {
            "metrics_implementation_sha256": SHA,
            "snapshot_image_digest": "sha256:" + "c" * 64,
            "receipt_ids": ["m-before", "m-after"],
            "cache_provenance": {"before": cache_record, "after": dict(cache_record)},
        },
        "claim_boundary": "LEVEL_0_TAGGING_ONLY_NOT_HUMAN_TASTE_OR_MODEL_CAPABILITY",
    }


def cache_provenance_record() -> dict[str, object]:
    return {
        "schema_version": "mathcase-m3-cache-provenance-v1",
        "cache_root_path": "C:/cache/lake-cache",
        "cache_mount_path": "/mathcase/cache",
        "cache_mount_read_only": True,
        "provenance_class": "LOCAL_ISOLATED_SOURCE_BUILD",
        "mathlib_revision": "0df444a360eaa60ab8c11dca51a86af692955474",
        "lean_toolchain": "Lean 4.33.1",
        "lake_manifest_sha256": SHA,
        "cache_run_receipt_path": "C:/cache/cache-run-receipt.json",
        "cache_run_receipt_sha256": SHA,
        "inventory_path": "C:/cache/cache-inventory.jsonl",
        "inventory_sha256": SHA,
        "target_modules": [
            {
                "module": module,
                "relative_path": "build/lib/lean/" + module.replace(".", "/") + ".olean",
                "sha256": SHA,
            }
            for module in (
                "Mathlib.Analysis.SpecialFunctions.Pow.Real",
                "Mathlib.Geometry.Euclidean.Basic",
                "Mathlib.MeasureTheory.Measure.FiniteMeasure",
                "Mathlib.NumberTheory.Divisors",
                "Mathlib.Topology.Basic",
            )
        ],
        "module_olean": {
            "module": "Mathlib.Test.Sample",
            "relative_path": "build/lib/lean/Mathlib/Test/Sample.olean",
            "sha256": SHA,
        },
    }


def m7_record() -> dict[str, object]:
    return {
        "schema_version": "mathcase-m7-explanation-taxonomy-v1",
        "record_id": "m7-tax-1",
        "taxonomy_version": "mathcase-taxonomy-v1",
        "problem": {
            "problem_id": "p1",
            "statement_sha256": SHA,
            "problem_type_tags": ["FINITE_EXISTENCE"],
        },
        "author_output": {
            "output_sha256": SHA,
            "run_receipt_id": "run-1",
            "run_receipt_sha256": SHA,
        },
        "moves": [
            {
                "move_id": "move-1",
                "move_family": "PROOF_ROADMAP",
                "tier": "BACHELOR",
                "problem_type_tags": ["FINITE_EXISTENCE"],
                "tagging_evidence_ids": ["author-1"],
                "review_status": "UNREVIEWED_CANDIDATE",
            }
        ],
        "lift_observation": {"status": "NOT_MEASURED", "attribution_scope": "NONE"},
    }


def m7_v2_artifact() -> dict[str, object]:
    tiers = ["HIGH_SCHOOL", "ASSOCIATE", "BACHELOR", "MASTER", "DOCTORATE"]
    record = {
        "schema_version": "mathcase-m7-explanation-taxonomy-v2",
        "record_id": "m7-tax-v2-1",
        "taxonomy_version": "mathcase-taxonomy-v1",
        "problem": {
            "problem_id": "p1",
            "statement_sha256": SHA,
            "problem_type_tags": [{"tag": "FINITE_EXISTENCE", "evidence_source_ids": ["m0-source-1"]}],
        },
        "author_output": {
            "output_sha256": SHA,
            "run_id": "author-run-1",
            "tier_receipt_bindings": [
                {"tier": tier, "manifest_sha256": SHA, "run_receipt_sha256": SHA} for tier in tiers
            ],
        },
        "moves": [
            {
                "move_id": f"move-{tier.lower()}",
                "move_family": "PROOF_ROADMAP",
                "tier": tier,
                "problem_type_tags": ["FINITE_EXISTENCE"],
                "evidence_run_id": "author-run-1",
                "evidence_output_sha256": SHA,
                "evidence_excerpt": "The invariant guides the proof.",
                "evidence_excerpt_sha256": SHA,
                "review_status": "UNREVIEWED_CANDIDATE",
            }
            for tier in tiers
        ],
        "lift_observation": {"status": "NOT_MEASURED", "attribution_scope": "NONE"},
    }
    return {
        "record": record,
        "catalog_snapshot_bytes": [123],
        "clearance_register_bytes": [123],
        "source_item_bytes": {"source-1": [123]},
        "bundle": {},
        "reviews": {},
        "manifest_paths": {},
        "evidence_files": {"manifest.json": [123]},
        "policy": {},
        "word_limits": {},
    }


def m7_author_output() -> dict[str, object]:
    tiers = ["HIGH_SCHOOL", "ASSOCIATE", "BACHELOR", "MASTER", "DOCTORATE"]
    return {
        "schema_version": "mathcase-m7-observation-v1",
        "context": {
            "problem_id": "problem-1",
            "proof_sha256": SHA,
            "canon_snapshot_sha256": SHA,
            "policy_sha256": SHA,
            "word_limits_sha256": SHA,
        },
        "tiers": [
            {
                "tier": tier,
                "text": f"Explanation for {tier}",
                "core_insight_id": "core-1",
                "core_insight": "The same core idea supports each audience level.",
            }
            for tier in tiers
        ],
    }


def main() -> int:
    names = (
        "problem-taxonomy-record-v1",
        "m3-cache-provenance-v1",
        "mathlib-pair-measurement-v1",
        "m7-explanation-taxonomy-v1",
        "m7-explanation-taxonomy-v2",
        "m7-evidence-v1",
    )
    validators: dict[str, Draft202012Validator] = {}
    schema_hashes: dict[str, str] = {}
    for name in names:
        validators[name], schema_hashes[name] = read_validator(name)

    samples = (
        ("problem-taxonomy-record-v1", problem_record()),
        ("m3-cache-provenance-v1", cache_provenance_record()),
        ("mathlib-pair-measurement-v1", pair_measurement()),
        ("m7-explanation-taxonomy-v1", m7_record()),
        ("m7-explanation-taxonomy-v2", m7_v2_artifact()),
        ("m7-evidence-v1", m7_author_output()),
    )
    for name, record in samples:
        errors = list(validators[name].iter_errors(record))
        if errors:
            raise ValueError(f"{name} valid fixture rejected: {'; '.join(e.message for e in errors)}")

    missing_features = copy.deepcopy(problem_record())
    del missing_features["forecast"]["feature_profile_at_prediction"]
    if not list(validators["problem-taxonomy-record-v1"].iter_errors(missing_features)):
        raise ValueError("forecast without prediction-time features was accepted")

    missing_method_detail = copy.deepcopy(problem_record())
    del missing_method_detail["attempts"][0]["method_detail"]
    if not list(validators["problem-taxonomy-record-v1"].iter_errors(missing_method_detail)):
        raise ValueError("attempt without a human-readable method was accepted")

    missing_vector = copy.deepcopy(problem_record())
    del missing_vector["measurement_vector"]
    if not list(validators["problem-taxonomy-record-v1"].iter_errors(missing_vector)):
        raise ValueError("M3 case without an explicit measurement-vector disposition was accepted")

    missing_cache_provenance = copy.deepcopy(pair_measurement())
    del missing_cache_provenance["measurement_provenance"]["cache_provenance"]
    if not list(validators["mathlib-pair-measurement-v1"].iter_errors(missing_cache_provenance)):
        raise ValueError("M3 measurement without per-replay cache provenance was accepted")

    unknown_cache_provenance = copy.deepcopy(pair_measurement())
    unknown_cache_provenance["measurement_provenance"]["cache_provenance"]["before"]["provenance_class"] = "UNKNOWN"
    if not list(validators["mathlib-pair-measurement-v1"].iter_errors(unknown_cache_provenance)):
        raise ValueError("M3 measurement with unknown cache provenance was accepted")

    missing_attempts = copy.deepcopy(m7_record())
    missing_attempts["lift_observation"] = {
        "status": "MEASURED",
        "attribution_scope": "MOVE_ABLATION",
        "metric_id": "lift",
        "estimate": 0.2,
        "baseline_attempt_ids": [],
        "exposition_attempt_ids": ["t1"],
        "study_evidence_ids": ["study"],
    }
    if not list(validators["m7-explanation-taxonomy-v1"].iter_errors(missing_attempts)):
        raise ValueError("measured M7 lift without baseline attempts was accepted")

    promoted_move = copy.deepcopy(m7_v2_artifact())
    promoted_move["record"]["moves"][0]["review_status"] = "REVIEWED"
    if not list(validators["m7-explanation-taxonomy-v2"].iter_errors(promoted_move)):
        raise ValueError("M7 v2 move without a review reader was accepted")

    measured_lift = copy.deepcopy(m7_v2_artifact())
    measured_lift["record"]["lift_observation"] = {
        "status": "MEASURED",
        "attribution_scope": "WHOLE_EXPOSITION_ASSOCIATION",
        "tier_observations": [
            {
                "tier": tier,
                "metric_id": "M7_RECOMPUTED_PROGRESS_LIFT",
                "estimate": 0.2,
                "baseline_attempt_run_ids": [f"{tier}-base-1"],
                "exposition_attempt_run_ids": [f"{tier}-exposition-1"],
                "study_evidence_run_ids": [f"{tier}-base-1", f"{tier}-exposition-1"],
            }
            for tier in ["HIGH_SCHOOL", "ASSOCIATE", "BACHELOR", "MASTER", "DOCTORATE"]
        ],
    }
    if list(validators["m7-explanation-taxonomy-v2"].iter_errors(measured_lift)):
        raise ValueError("M7 v2 attempt-linked whole-exposition lift fixture was rejected")

    claimed_lift = copy.deepcopy(m7_v2_artifact())
    claimed_lift["record"]["lift_observation"] = {
        "status": "MEASURED",
        "attribution_scope": "WHOLE_EXPOSITION_ASSOCIATION",
        "metric_id": "lift",
    }
    if not list(validators["m7-explanation-taxonomy-v2"].iter_errors(claimed_lift)):
        raise ValueError("M7 v2 lift without the attempt-linked reader was accepted")

    duplicate_author_tier = copy.deepcopy(m7_author_output())
    duplicate_author_tier["tiers"][1]["tier"] = duplicate_author_tier["tiers"][0]["tier"]
    if not list(validators["m7-evidence-v1"].iter_errors(duplicate_author_tier)):
        raise ValueError("M7 author output with a duplicate tier and a missing tier was accepted")

    print(
        json.dumps(
            {
                "status": "PASS",
                "python_executable": sys.executable,
                "python_version": sys.version,
                "schemas_checked": schema_hashes,
                "valid_samples": 7,
                "required_refusals": 9,
                "failed": 0,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

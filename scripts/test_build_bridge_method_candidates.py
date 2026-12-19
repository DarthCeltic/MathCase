import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_bridge_method_candidates as builder  # noqa: E402


class BridgeMethodCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads(builder.RULES_PATH.read_text(encoding="utf-8"))
        cls.catalog_sha = builder.sha256(builder.RULES_PATH.read_bytes())

    def test_owner_named_bridge_examples_are_recorded_as_unreviewed_candidates(self):
        geometry_algebra = builder.candidate_rules_for_pair(
            ["GEOMETRY_GENERAL", "ALGEBRA_LINEAR"], self.catalog, self.catalog_sha
        )
        self.assertEqual({"coordinate embedding", "analytic identification"}, {x["name"] for x in geometry_algebra})
        self.assertTrue(all(x["candidate_grade"] == "UNREVIEWED" and not x["item_specific_support"] for x in geometry_algebra))

        algebra_analysis = builder.candidate_rules_for_pair(
            ["CALCULUS", "ALGEBRA_GENERAL"], self.catalog, self.catalog_sha
        )
        self.assertEqual({"generating-function encoding", "linearization"}, {x["name"] for x in algebra_analysis})

        nt_combinatorics = builder.candidate_rules_for_pair(
            ["NUMBER_THEORY", "COMBINATORICS"], self.catalog, self.catalog_sha
        )
        self.assertEqual({"counting argument", "bijection"}, {x["name"] for x in nt_combinatorics})

    def test_unknown_domain_pair_stays_unidentified(self):
        self.assertEqual([], builder.candidate_rules_for_pair(
            ["UNKNOWN", "ALGEBRA_GENERAL"], self.catalog, self.catalog_sha
        ))

    def test_same_family_subdomain_pair_has_explicit_specialization_candidates(self):
        candidates = builder.candidate_rules_for_pair(
            ["ALGEBRA_ABSTRACT", "ALGEBRA_COMMUTATIVE"], self.catalog, self.catalog_sha
        )
        self.assertEqual({"structure specialization", "representation change"}, {x["name"] for x in candidates})

    def test_method_parser_keeps_tactic_families_separate(self):
        self.assertEqual(["INTRODUCTION", "SIMPA_ONLY"], builder.extract_method_families("by\n  intro x\n  simpa only [map_id]"))
        self.assertEqual(["SIMP_ONLY"], builder.extract_method_families("by simp only [map_id]"))
        self.assertEqual(["SIMPA"], builder.extract_method_families("by simpa [map_id]"))
        self.assertEqual(["EXACT", "EXTENSIONALITY"], builder.extract_method_families("by\n  exact Fin.ext h"))
        self.assertEqual(["LIBRARY_LEMMA"], builder.extract_method_families("@Fin.eq_of_val_eq n"))
        self.assertEqual(["REFLEXIVITY"], builder.extract_method_families("by\n  rfl"))

    def test_registry_labels_do_not_populate_the_receipt_parsed_method_axis(self):
        self.assertTrue(builder.is_receipt_derived_method_observation({
            "source_kind": "RECEIPT_BOUND_REPLAY_SOURCE",
            "candidate_grade": "UNREVIEWED_RECEIPT_DERIVED_CANDIDATE",
        }))
        self.assertFalse(builder.is_receipt_derived_method_observation({
            "source_kind": "RUN_LINKED_REGISTRY_LABEL",
            "candidate_grade": "UNREVIEWED_RUN_LINKED_REGISTRY_LABEL",
        }))
        self.assertFalse(builder.is_receipt_derived_method_observation({
            "source_kind": "REGISTRY_SOURCE_PROOF_DISPOSITION",
            "candidate_grade": "UNREVIEWED_RECEIPT_DERIVED_CANDIDATE",
        }))

    def test_not_attempted_is_not_a_method_label(self):
        self.assertEqual([], builder.normalized_tags("NOT_ATTEMPTED"))
        self.assertEqual(["INDUCTION", "SIMP"], builder.normalized_tags("INDUCTION+SIMP"))

    def test_qualified_registry_identity_mismatch_is_rejected(self):
        row = {
            "theorem_name": "swap_leftInverse",
            "qualified_name_estimate": "Sum.swap_leftInverse",
            "source_id": "sum", "source_path": "Mathlib/Data/Sum/Basic.lean",
            "source_sha256": "a" * 64, "source_revision": "b" * 40,
        }
        counts = {(row["source_id"], row["source_path"], "swap_leftInverse"): 1}
        self.assertFalse(builder.event_identity_matches({
            "queue_identity": "Std.swap_leftInverse", "source_id": "sum",
            "source_path": row["source_path"], "source_sha256": row["source_sha256"],
        }, row, counts))
        self.assertTrue(builder.event_identity_matches({
            "queue_identity": "swap_leftInverse", "source_id": "sum",
            "source_path": row["source_path"], "source_sha256": row["source_sha256"],
        }, row, counts))

    def test_worklist_aliases_for_one_row_count_as_one_leaf(self):
        row = {
            "theorem_name": "map_injective'",
            "qualified_name_estimate": "CategoryTheory.Functor.map_injective'",
            "source_id": "functor", "source_path": "Mathlib/CategoryTheory/Functor/Basic.lean",
        }
        counts = builder.worklist_leaf_counts([row])
        self.assertEqual(1, counts[(row["source_id"], row["source_path"], "map_injective'")])
        self.assertTrue(builder.event_identity_matches({
            "queue_identity": "map_injective'", "source_id": row["source_id"],
            "source_path": row["source_path"],
        }, row, counts))

    def test_domain_set_keeps_unknown_for_pair_accounting(self):
        record = {"axes": {"domain_set": {"status": "UNREVIEWED_SOURCE_CANDIDATE",
            "primary_candidate": "UNKNOWN", "secondary_candidates": ["ALGEBRA_GENERAL"]}}}
        self.assertEqual(["ALGEBRA_GENERAL", "UNKNOWN"], builder.r8_domain_ids(record))


if __name__ == "__main__":
    unittest.main()

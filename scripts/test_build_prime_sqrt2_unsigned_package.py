import importlib.util
from pathlib import Path
import unittest


SCRIPT = Path(__file__).with_name("build_prime_sqrt2_unsigned_package.py")
SPEC = importlib.util.spec_from_file_location("prime_sqrt2_package", SCRIPT)
builder = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(builder)


RUN = "20261030T201232.952851300Z"
RECOVERY = "20261030T211427.966493800Z"
EVIDENCE_ROOT = builder.FOLLOWUP_ROOT


def role_paths():
    log_root = f"{EVIDENCE_ROOT}/logs/lean-snapshot-recovery/{RUN}-{RECOVERY}"
    manifest_root = f"{EVIDENCE_ROOT}/manifests"
    return {
        "snapshot_manifest": f"{manifest_root}/mathcase-lean-snapshot-recovered-{RUN}-{RECOVERY}.json",
        "build_receipt": f"{manifest_root}/mathcase-lean-snapshot-build-recovered-{RUN}-{RECOVERY}.json",
        "recovery_evidence": f"{manifest_root}/mathcase-lean-snapshot-recovery-{RUN}-{RECOVERY}.json",
        "failed_attempt": f"{manifest_root}/mathcase-lean-snapshot-attempt-{RUN}.json",
        "source_manifest": f"{manifest_root}/mathcase-lean-source-{'a' * 64}-{RUN}.jsonl",
        "source_stage_receipt": f"{manifest_root}/mathcase-lean-source-stage-{RUN}.json",
        "final_build_log": f"{log_root}/docker-build-stderr-final.log",
        "image_inspection": f"{log_root}/snapshot-image-inspect.json",
        "compiled_inventory": f"{log_root}/compiled-snapshot-inventory.jsonl",
        "post_build_summary": f"{log_root}/post-build-summary.json",
        "pre_build_summary": f"{log_root}/pre-build-summary.json",
        "replay_receipt_1": f"{EVIDENCE_ROOT}/standard-child-m4-receipts/lean-{'b' * 32}.json",
        "replay_receipt_2": f"{EVIDENCE_ROOT}/standard-child-m4-receipts/lean-{'c' * 32}.json",
    }


def typed_artifacts(paths=None):
    paths = paths or role_paths()
    return [{"role": role, "path": paths[role]} for role in builder.FOLLOWUP_ROLE_SUFFIXES]


def replay(evidence_id, container_name):
    source = "import MathCaseSqrtTwoInfiniteDescent\n\ntheorem mathcase_candidate : (P) := by\n  exact MathCaseInfiniteDescent.sqrt_two_irrational\n\n#print axioms mathcase_candidate\n"
    return {
        "schema_version": "mathcase-lean-verification-v3",
        "status": "TIMED_OUT",
        "evidence_id": evidence_id,
        "problem_id": "candidate-problem",
        "problem_statement_sha256": "statement-hash",
        "input_proof": builder.EXPECTED_CHILD_PROOF,
        "proof_sha256": builder.sha256(builder.EXPECTED_CHILD_PROOF.encode()),
        "generated_source": source,
        "generated_source_sha256": builder.sha256(source.encode()),
        "snapshot_id": "snapshot-id",
        "execution_image": "image-digest",
        "project_snapshot_sha256": "project-hash",
        "imports": [builder.EXPECTED_CHILD_IMPORT],
        "kernel_passed": False,
        "axioms_passed": False,
        "sandbox_execution": {"container_name": container_name, "timed_out": True, "cleanup_succeeded": True},
    }


class FollowupRoleAllowlistTests(unittest.TestCase):
    def test_accepts_only_the_typed_recovery_artifact_set(self):
        result = builder.validate_followup_role_entries(typed_artifacts())
        self.assertEqual(set(result), set(builder.FOLLOWUP_ROLE_SUFFIXES))

    def test_rejects_untyped_forbidden_and_unapproved_paths(self):
        cases = []
        missing_role = typed_artifacts()
        del missing_role[0]["role"]
        cases.append(missing_role)
        forbidden = role_paths()
        forbidden["replay_receipt_2"] = f"{EVIDENCE_ROOT}/standard-child-m4-receipts/m7-task-bank.json"
        cases.append(typed_artifacts(forbidden))
        unknown_role = typed_artifacts()
        unknown_role[0]["role"] = "answer_key"
        cases.append(unknown_role)
        duplicate_path = typed_artifacts()
        duplicate_path[-1]["path"] = duplicate_path[-2]["path"]
        cases.append(duplicate_path)
        for artifacts in cases:
            with self.subTest(artifacts=artifacts[0]):
                with self.assertRaises(ValueError):
                    builder.validate_followup_role_entries(artifacts)


class EvidenceBindingTests(unittest.TestCase):
    def test_problem_binding_rejects_jointly_relabelled_candidate_statement(self):
        problem = {
            "id": builder.EXPECTED_PROBLEM_ID,
            "statement": builder.EXPECTED_PROBLEM_STATEMENT,
            "lean_statement": builder.EXPECTED_LEAN_STATEMENT,
        }
        self.assertEqual(builder.validate_candidate_problem(problem)[0], builder.EXPECTED_PROBLEM_ID)
        for field in ("id", "statement", "lean_statement"):
            changed = dict(problem)
            changed[field] = "unrelated theorem target"
            with self.subTest(field=field), self.assertRaises(ValueError):
                builder.validate_candidate_problem(changed)

    def test_digest_chain_rejects_jointly_relabelled_paths_with_stale_hash(self):
        with self.assertRaises(ValueError):
            builder.check_artifact_binding(
                "data/local/verification/prime-sqrt2-child-m4-r1/manifests/other.json",
                "actual-role-digest",
                role_paths()["build_receipt"],
                "actual-role-digest",
                "manifest build receipt",
            )
        with self.assertRaises(ValueError):
            builder.check_artifact_binding(
                role_paths()["build_receipt"], "relabeled-digest", role_paths()["build_receipt"], "actual-role-digest", "manifest build receipt"
            )

    def test_replay_requires_exact_candidate_and_distinct_execution_identity(self):
        seen_evidence, seen_execution = set(), set()
        first_id, second_id = "lean-" + "b" * 32, "lean-" + "c" * 32
        first = replay(first_id, "container-one")
        builder.validate_replay_identity(first, f"{first_id}.json", "candidate-problem", "statement-hash", first["generated_source"], "snapshot-id", "image-digest", "project-hash", seen_evidence, seen_execution)
        second = replay(second_id, "container-two")
        builder.validate_replay_identity(second, f"{second_id}.json", "candidate-problem", "statement-hash", second["generated_source"], "snapshot-id", "image-digest", "project-hash", seen_evidence, seen_execution)
        with self.assertRaises(ValueError):
            builder.validate_replay_identity(first, f"{first_id}.json", "candidate-problem", "statement-hash", first["generated_source"], "snapshot-id", "image-digest", "project-hash", seen_evidence, seen_execution)

    def test_replay_rejects_timeout_for_wrong_problem_source_or_snapshot(self):
        base_id = "lean-" + "d" * 32
        for field, value in (("problem_id", "other-problem"), ("generated_source", "theorem unrelated := by sorry"), ("snapshot_id", "other-snapshot")):
            candidate = replay(base_id, "container-three")
            candidate[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                builder.validate_replay_identity(candidate, f"{base_id}.json", "candidate-problem", "statement-hash", replay(base_id, "container-three")["generated_source"], "snapshot-id", "image-digest", "project-hash", set(), set())

    def test_replay_rejects_malformed_execution_record(self):
        evidence_id = "lean-" + "e" * 32
        candidate = replay(evidence_id, "container-four")
        candidate["sandbox_execution"] = "not-an-execution-object"
        with self.assertRaises(ValueError):
            builder.validate_replay_identity(candidate, f"{evidence_id}.json", "candidate-problem", "statement-hash", replay(evidence_id, "container-four")["generated_source"], "snapshot-id", "image-digest", "project-hash", set(), set())


if __name__ == "__main__":
    unittest.main()

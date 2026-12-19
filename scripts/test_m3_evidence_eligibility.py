"""Adversarial tests for the shared M3 evidence/use-scope preflight."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from m3_evidence_eligibility import (  # noqa: E402
    VerifiedOwnerAuthorization,
    _producer_reference_qualifies,
    load_freeze_ratification_receipt,
    load_owner_go_receipt,
    membership_digest,
    preflight_axis,
)


PINNED_IMAGE = "sha256:4369ceac887f69dfcc4b7247f1f70513da4dcdbb8dfb730f4fad399814b32b1d"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class M3EvidenceEligibilityTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / "data/local/verification").mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="m3-eligibility-", dir=ROOT / "data/local/verification")
        self.directory = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_json(self, name: str, value: dict) -> tuple[str, str]:
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        path = self.directory / name
        path.write_bytes(raw)
        return path.relative_to(ROOT).as_posix(), sha(raw)

    class FixtureOwnerVerifier:
        """Synthetic authority for contract tests only; never configured by the app."""

        def verify_owner_receipt(self, raw: bytes, *, receipt_kind: str) -> dict:
            return {
                "authenticated": True,
                "subject": "ryan_owner",
                "receipt_sha256": sha(raw),
                "revoked": False,
                "receipt_kind": receipt_kind,
            }

    def valid_case(self, pair_id: str = "pair-1") -> dict:
        source_bytes = b"theorem T : True := by trivial\n"
        source_path = self.directory / f"{pair_id}-source.lean"
        source_path.write_bytes(source_bytes)
        source_ref = {"path": source_path.relative_to(ROOT).as_posix(), "sha256": sha(source_bytes)}
        rights_id = f"rights-{pair_id}"
        rights_path, rights_sha = self.write_json(f"{pair_id}-rights.json", {
            "schema_version": "mathcase-m3-source-rights-review-v1",
            "rights_evidence_id": rights_id,
            "source_id": f"source-{pair_id}",
            "item_locator": f"Mathlib/Synthetic/{pair_id}.lean",
            "source_path": f"Mathlib/Synthetic/{pair_id}.lean",
            "item_sha256": sha(source_bytes),
            "source_revision": "revision-1",
            "license": "Apache-2.0",
            "allowed_uses": ["LOCAL_STORAGE"],
            "owner_approval": True,
        })
        receipt_path, receipt_sha = self.write_json(f"{pair_id}-run.json", {
            "pair_id": pair_id,
            "status": "PASS",
            "exit_code": 0,
            "timed_out": False,
            "axiom_audit_pass": True,
            "observed_theorem_axioms": {"before": ["propext"], "after": ["propext"]},
            "image_id": PINNED_IMAGE,
            "configuration": {"network_mode": "none", "image_id": PINNED_IMAGE},
        })
        helper = ROOT / "scripts/lean_expr_metrics_helper.lean"
        producer = {"path": helper.relative_to(ROOT).as_posix(), "sha256": sha(helper.read_bytes()), "trust_class": "PINNED_LEAN_EXECUTION"}
        return {
            "pair_id": pair_id,
            "source_id": f"source-{pair_id}",
            "source_path": f"Mathlib/Synthetic/{pair_id}.lean",
            "source_sha256": sha(source_bytes),
            "source_revision": "revision-1",
            "measurement_vector_status": "COMPLETE",
            "rights_use": {
                "rights_status": "CLEARED",
                "rights_evidence_id": rights_id,
                "rights_evidence_sha256": rights_sha,
                "license": "Apache-2.0",
                "allowed_uses": ["LOCAL_STORAGE"],
                "evidence_ref": {"path": rights_path, "sha256": rights_sha},
            },
            "axis_evidence": {
                "node_count": {
                    "state": "OBSERVED_COMPUTED",
                    "evidence_class": "PINNED_ACCEPTANCE_EXECUTION",
                    "value": -1,
                    "source_artifacts": [source_ref],
                    "producer": producer,
                    "execution_receipts": [{"path": receipt_path, "sha256": receipt_sha}],
                }
            },
        }

    def test_proof_excluded_metrics_prefix_is_reopened_as_a_typed_boundary(self) -> None:
        path = self.directory / "generated-replay.lean"
        prefix = "import Mathlib\n-- exact metrics instrumentation\n"
        marker = "\nuniverse u\nsection"
        suffix = " Metrics\ntheorem BeforeProof : True := by trivial\ntheorem AfterProof : True := by exact True.intro\n"
        raw = (prefix + marker + suffix).encode("utf-8")
        path.write_bytes(raw)
        producer = {
            "path": path.relative_to(ROOT).as_posix(),
            "sha256": sha(prefix.encode("utf-8")),
            "artifact_sha256": sha(raw),
            "hash_scope": "LEAN_METRICS_HELPER_PREFIX",
            "boundary_marker": marker,
            "candidate_declarations": ["Test.BeforeProof", "Test.AfterProof"],
        }
        self.assertEqual(_producer_reference_qualifies(ROOT, producer), (True, "PROOF_EXCLUDED_PRODUCER_PREFIX_REOPENED"))

    def test_producer_boundary_rejects_candidate_bytes_and_nonunique_boundary(self) -> None:
        path = self.directory / "generated-replay.lean"
        marker = "\nuniverse u\nsection"
        prefix = "import Mathlib\n-- metrics\n"
        bad = (prefix + "theorem BeforeProof := by trivial" + marker + " X\ntheorem AfterProof := by trivial").encode()
        path.write_bytes(bad)
        producer = {
            "path": path.relative_to(ROOT).as_posix(),
            "sha256": sha(prefix.encode()),
            "artifact_sha256": sha(bad),
            "hash_scope": "LEAN_METRICS_HELPER_PREFIX",
            "boundary_marker": marker,
            "candidate_declarations": ["Test.BeforeProof", "Test.AfterProof"],
        }
        self.assertEqual(_producer_reference_qualifies(ROOT, producer)[1], "PRODUCER_BOUNDARY_INCLUDES_OR_MISSES_CANDIDATE_DECLARATION")
        duplicated = (prefix + marker + " X\n" + marker + " Y\ntheorem BeforeProof := by trivial\ntheorem AfterProof := by trivial").encode()
        path.write_bytes(duplicated)
        producer["artifact_sha256"] = sha(duplicated)
        self.assertEqual(_producer_reference_qualifies(ROOT, producer)[1], "PRODUCER_BOUNDARY_MARKER_NOT_UNIQUE")

    def test_preflight_reopens_receipt_rights_and_producer_not_only_hashes(self) -> None:
        item = self.valid_case()
        result = preflight_axis(item, "node_count", purpose="PROPOSAL_PREPARATION", project_root=ROOT)
        self.assertTrue(result["eligible"])
        self.assertTrue(result["execution_receipts_qualify"])
        self.assertTrue(result["rights_evidence_integrity"])

        wrong_pair = self.valid_case("pair-2")
        receipt_path = ROOT / wrong_pair["axis_evidence"]["node_count"]["execution_receipts"][0]["path"]
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        receipt["pair_id"] = "different-pair"
        receipt_sha = self.write_json("pair-2-misbound-run.json", receipt)[1]
        wrong_pair["axis_evidence"]["node_count"]["execution_receipts"] = [{
            "path": (self.directory / "pair-2-misbound-run.json").relative_to(ROOT).as_posix(),
            "sha256": receipt_sha,
        }]
        rejected = preflight_axis(wrong_pair, "node_count", purpose="PROPOSAL_PREPARATION", project_root=ROOT)
        self.assertFalse(rejected["eligible"])
        self.assertFalse(rejected["execution_receipts_qualify"])

    def test_hash_only_substitute_does_not_qualify_an_axis(self) -> None:
        item = self.valid_case("pair-3")
        item["axis_evidence"]["node_count"]["execution_receipts"] = []
        result = preflight_axis(item, "node_count", purpose="PROPOSAL_PREPARATION", project_root=ROOT)
        self.assertFalse(result["eligible"])
        self.assertFalse(result["execution_receipts_qualify"])

    def test_registry_event_reference_checks_whole_file_and_exact_jsonl_record(self) -> None:
        path = self.directory / "registry.jsonl"
        event = {"pair_id": "p1", "accepted_pair_count_delta": 1}
        line = (json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        path.write_bytes(line)
        ref = {
            "path": path.relative_to(ROOT).as_posix(),
            "sha256": sha(line),
            "record_kind": "APPEND_ONLY_JSONL_EVENT",
            "record_sha256": sha(line.rstrip(b"\r\n")),
            "line_number": 1,
            "pair_id": "p1",
        }
        from m3_evidence_eligibility import _read_bound_reference

        self.assertEqual(_read_bound_reference(ROOT, ref), (True, "PASS"))
        changed = (json.dumps({**event, "accepted_pair_count_delta": 0}, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        path.write_bytes(changed)
        ref["sha256"] = sha(changed)
        self.assertEqual(_read_bound_reference(ROOT, ref)[1], "JSONL_EVENT_RECORD_DIGEST_MISMATCH")

    def test_owner_receipts_require_external_authentication_and_separate_ratification(self) -> None:
        from datetime import datetime, timedelta, timezone

        now = datetime.now(timezone.utc)
        common_time = {
            "not_before_utc": (now - timedelta(minutes=1)).isoformat(),
            "expires_at_utc": (now + timedelta(minutes=5)).isoformat(),
            "owner_id": "ryan_owner",
            "revoked": False,
        }
        package_sha = "a" * 64
        config_sha = "b" * 64
        ratification_rel, ratification_sha = self.write_json("ratification.json", {
            **common_time,
            "schema_version": "mathcase-m3-freeze-ratification-v1",
            "purpose": "FREEZE_RATIFICATION",
            "status": "RATIFIED",
            "package_sha256": package_sha,
        })
        ratification_path = ROOT / ratification_rel

        with self.assertRaisesRegex(ValueError, "trusted owner authorization verifier"):
            load_freeze_ratification_receipt(
                ratification_path,
                expected_sha256=ratification_sha,
                expected_package_sha256=package_sha,
                verifier=None,
            )

        verifier = self.FixtureOwnerVerifier()
        ratification = load_freeze_ratification_receipt(
            ratification_path,
            expected_sha256=ratification_sha,
            expected_package_sha256=package_sha,
            verifier=verifier,
        )
        authorized_ids = ["locked-a", "locked-b"]
        go_receipt = {
            **common_time,
            "schema_version": "mathcase-m3-evaluation-authorization-v2",
            "purpose": "LOCKED_TEST_SCORING",
            "status": "APPROVED",
            "package_sha256": package_sha,
            "ratification_receipt_sha256": ratification.receipt_sha256,
            "experiment_id": "exp-1",
            "run_id": "run-1",
            "config_sha256": config_sha,
            "partition": "locked_test",
            "authorized_pair_ids": authorized_ids,
            "membership_sha256": membership_digest(authorized_ids),
        }
        go_rel, go_sha = self.write_json("scoring-go.json", go_receipt)
        go_path = ROOT / go_rel
        expected_scope = {
            "package_sha256": package_sha,
            "experiment_id": "exp-1",
            "run_id": "run-1",
            "config_sha256": config_sha,
            "partition": "locked_test",
            "authorized_pair_ids": authorized_ids,
            "membership_sha256": membership_digest(authorized_ids),
        }
        with self.assertRaisesRegex(ValueError, "trusted owner authorization verifier"):
            load_owner_go_receipt(
                go_path,
                expected_sha256=go_sha,
                expected_scope=expected_scope,
                verifier=None,
                ratification=ratification,
            )
        verified = load_owner_go_receipt(
            go_path,
            expected_sha256=go_sha,
            expected_scope=expected_scope,
            verifier=verifier,
            ratification=ratification,
        )
        self.assertIsInstance(verified, VerifiedOwnerAuthorization)
        self.assertEqual(verified.authorized_pair_ids, tuple(authorized_ids))
        self.assertEqual(verified.partition, "locked_test")

        with self.assertRaisesRegex(ValueError, "config_sha256"):
            load_owner_go_receipt(
                go_path,
                expected_sha256=go_sha,
                expected_scope={**expected_scope, "config_sha256": "c" * 64},
                verifier=verifier,
                ratification=ratification,
            )

        for field, replacement in (
            ("package_sha256", "c" * 64),
            ("experiment_id", "other-experiment"),
            ("run_id", "other-run"),
            ("purpose", "PROPOSAL_PREPARATION"),
            ("partition", "development"),
            ("authorized_pair_ids", ["locked-a"]),
        ):
            changed_go = {**go_receipt, field: replacement}
            changed_rel, changed_sha = self.write_json(f"scope-mismatch-{field}.json", changed_go)
            with self.assertRaises(ValueError, msg=f"expected rejection for {field}"):
                load_owner_go_receipt(
                    ROOT / changed_rel,
                    expected_sha256=changed_sha,
                    expected_scope=expected_scope,
                    verifier=verifier,
                    ratification=ratification,
                )

        expired_go = {
            **go_receipt,
            "expires_at_utc": (now - timedelta(seconds=1)).isoformat(),
        }
        expired_rel, expired_sha = self.write_json("expired-scoring-go.json", expired_go)
        with self.assertRaisesRegex(ValueError, "stale"):
            load_owner_go_receipt(
                ROOT / expired_rel,
                expected_sha256=expired_sha,
                expected_scope=expected_scope,
                verifier=verifier,
                ratification=ratification,
            )

        forged_verifier = self.FixtureOwnerVerifier()
        forged_verifier.verify_owner_receipt = lambda raw, *, receipt_kind: {
            "authenticated": False,
            "subject": "ryan_owner",
            "receipt_sha256": sha(raw),
            "revoked": False,
        }
        with self.assertRaisesRegex(ValueError, "not authenticated"):
            load_owner_go_receipt(
                go_path,
                expected_sha256=go_sha,
                expected_scope=expected_scope,
                verifier=forged_verifier,
                ratification=ratification,
            )


if __name__ == "__main__":
    unittest.main()

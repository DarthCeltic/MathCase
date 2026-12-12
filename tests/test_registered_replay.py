import json
import importlib.util
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import json
from tempfile import TemporaryDirectory
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from mathcase.connect import catalog, registered_replay
from mathcase.connect.projection import ConnectRefusal


class RegisteredReplayTests(unittest.TestCase):
    def _skip_if_shallow(self, revision):
        git_env = os.environ.copy()
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
            git_env.pop(key, None)
        for key in tuple(git_env):
            if key == "GIT_CONFIG_COUNT" or key.startswith("GIT_CONFIG_KEY_") or key.startswith("GIT_CONFIG_VALUE_"):
                git_env.pop(key, None)
        shallow = subprocess.run(
            ["git", "rev-parse", "--is-shallow-repository"],
            cwd=registered_replay.ROOT,
            capture_output=True,
            text=True,
            env=git_env,
            check=False,
        )
        self.assertEqual(shallow.returncode, 0, shallow.stderr)
        revision_check = subprocess.run(
            ["git", "cat-file", "-e", f"{revision}^{{commit}}"],
            cwd=registered_replay.ROOT,
            capture_output=True,
            text=True,
            env=git_env,
            check=False,
        )
        if revision_check.returncode != 0:
            if shallow.stdout.strip().lower() == "true":
                self.skipTest(f"needs full history: source revision {revision}")
            self.fail(revision_check.stderr)

    def test_flagships_are_real_registry_entries(self):
        rows = registered_replay.describe()
        self.assertEqual(len(rows), 34)
        self.assertEqual({row["package_id"] for row in rows}, set(registered_replay.FLAGSHIPS))
        for row in rows:
            self.assertTrue((registered_replay.ROOT / row["registry"]["path"]).is_dir())
            self.assertTrue(row["claim_boundary"])
        self.assertEqual(len(registered_replay.summary()), 34)

    def test_every_runnable_registry_entry_is_record_driven(self):
        runnable = {
            entry["id"]
            for entry in registered_replay.registry.entries()
            if entry["status"] == "runnable"
        }
        self.assertEqual(runnable, set(registered_replay.BRIDGE_RECORDS) & runnable)

    def test_declared_native_receipts_are_tracked_files(self):
        """A visitor card must never advertise a receipt path absent from Git."""
        for package_id, record in registered_replay.BRIDGE_RECORDS.items():
            receipt_format = record.get("receipt_format", {})
            paths = []
            for key in ("native_receipt", "saved_native_receipt"):
                value = receipt_format.get(key)
                if isinstance(value, str):
                    paths.append(value)
            for key in ("native_receipts", "saved_native_receipts"):
                value = receipt_format.get(key, [])
                if isinstance(value, list):
                    paths.extend(item for item in value if isinstance(item, str))
            for relative in paths:
                with self.subTest(package_id=package_id, path=relative):
                    self.assertTrue((registered_replay.ROOT / relative).is_file(), relative)

    def test_d28_documented_replay_is_not_live(self):
        package_id = "ising-d28-transition-v1"
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "package-replay")
        self.assertFalse(evidence["live_checker"])

    def test_d28_algebraic_audit_is_not_live(self):
        package_id = "ising-d28-sign-audit-v1"
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "package-replay")
        self.assertFalse(evidence["live_checker"])

    def test_declared_bridge_record_carries_contract_metadata(self):
        row = registered_replay.describe("ising-d28-sign-audit-v1")
        self.assertTrue(registered_replay.BRIDGE_RECORD_PATH.is_file())
        self.assertEqual(row["input_schema"]["type"], "object")
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-ising-d28-sign-audit-v1")
        self.assertEqual(row["source"]["revision"], "6f4668a6")
        self.assertEqual(row["toolchain"]["dependencies"], [])

    def test_vp_vnp_route_is_record_driven_without_flagship_entry(self):
        row = registered_replay.describe("vp-vnp-source-audit-v1")
        self.assertIn("vp-vnp-source-audit-v1", registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-vp-vnp-pinned-source-audit-v1")
        self.assertEqual(row["source"]["revision"], "11b6c7e3c927df2658f513b6b68ea7f8929c62c5")
        packet = registered_replay.run("vp-vnp-source-audit-v1")
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")

    def test_riemann_source_audit_record_preserves_network_boundary(self):
        row = registered_replay.describe("riemann-source-audit-v1")
        self.assertIn("riemann-source-audit-v1", registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-riemann-source-audit-v1")
        self.assertEqual(row["receipt_format"]["kind"], "package-evidence-json")
        self.assertIsNone(row["receipt_format"]["native_receipt"])
        self.assertEqual(row["stdout_normalization"], ["checked_utc"])
        self.assertIn("no proof compilation", row["claim_boundary"])

    def test_ising_first_cycle_route_is_record_driven(self):
        package_id = "ising-first-cycle-cubic-archive-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-first-girth-cut-counts-v1")
        self.assertEqual(row["source"]["revision"], "5579b4738e39c7d9d6334a0f153bc6340434cea2")
        self.assertIn("four-vertex", row["claim_boundary"])
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")

    def test_cubic_source_revision_and_blobs_resolve_in_git(self):
        row = registered_replay.describe("ising-first-cycle-cubic-archive-v1")
        revision = row["source"]["revision"]
        self._skip_if_shallow(revision)
        git_env = os.environ.copy()
        for key in tuple(git_env):
            if key == "GIT_CONFIG_COUNT" or key.startswith("GIT_CONFIG_KEY_") or key.startswith("GIT_CONFIG_VALUE_"):
                git_env.pop(key, None)
        resolved = subprocess.run(
            ["git", "cat-file", "-e", f"{revision}^{{commit}}"],
            cwd=registered_replay.ROOT,
            env=git_env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(resolved.returncode, 0, resolved.stderr)
        for relative in (
            "reproduction/ising-first-cycle-cubic-archive-v1/verify.py",
            "reproduction/ising-first-cycle-cubic-archive-v1/receipt.json",
        ):
            expected = subprocess.check_output(
                ["git", "cat-file", "blob", f"{revision}:{relative}"],
                cwd=registered_replay.ROOT,
                env=git_env,
            )
            self.assertEqual(expected, (registered_replay.ROOT / relative).read_bytes(), relative)

    def test_anthropic_lean_record_is_record_driven(self):
        package_id = "anthropic-nc-eval-one-line-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["kind"], "package-evidence-json")
        self.assertIsNone(row["receipt_format"]["native_receipt"])
        self.assertEqual(row["source"]["revision"], "11b6c7e3c927df2658f513b6b68ea7f8929c62c5")
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")

    def test_hadamard_gate_is_record_driven(self):
        package_id = "hadamard-2396-legendre-gate-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-hadamard-2396-legendre-gate-v1")
        self.assertEqual(row["source"]["revision"], "4d1aea2f1124e60371a50265e739b740f03bcdbe")
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")

    def test_d5_route_is_record_driven_and_not_live(self):
        package_id = "kissing-5d-d5-local-max-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-kissing-5d-d5-local-max-v1")
        self.assertEqual(row["source"]["revision"], "4d1aea2f1124e60371a50265e739b740f03bcdbe")
        self.assertIn("fixed D5 configuration", row["claim_boundary"])
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "package-replay")
        self.assertFalse(evidence["live_checker"])

    def test_matrix_route_is_record_driven_and_live(self):
        package_id = "matrix-exponent-2x2-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-registered-replay-v1")
        self.assertEqual(row["source"]["repository"], "openai/math")
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "live")
        self.assertTrue(evidence["live_checker"])

    def test_paley_route_is_record_driven_and_live(self):
        package_id = "ramsey-r66-paley101-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-r66-paley101-v1")
        self.assertEqual(row["source"]["revision"], "558625c51c3a083826681222728ae0b296906da7")
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "live")
        self.assertTrue(evidence["live_checker"])

    def test_r55_route_is_record_driven_and_live(self):
        package_id = "ramsey-r55-lean-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-r55-exoo42-graph6-v1")
        self.assertEqual(row["source"]["revision"], "de78adeac5ea52ad9b307b2b3ff27fdb7ae9a190")
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "live")
        self.assertTrue(evidence["live_checker"])

    def test_d5_source_revision_and_receipt_blob_resolve_in_git(self):
        row = registered_replay.describe("kissing-5d-d5-local-max-v1")
        revision = row["source"]["revision"]
        self._skip_if_shallow(revision)
        git_env = os.environ.copy()
        for key in tuple(git_env):
            if key == "GIT_CONFIG_COUNT" or key.startswith("GIT_CONFIG_KEY_") or key.startswith("GIT_CONFIG_VALUE_"):
                git_env.pop(key, None)
        resolved = subprocess.run(
            ["git", "cat-file", "-e", f"{revision}^{{commit}}"],
            cwd=registered_replay.ROOT,
            env=git_env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(resolved.returncode, 0, resolved.stderr)
        for relative in (
            "reproduction/kissing-5d-d5-local-max-v1/verify.py",
            "reproduction/kissing-5d-d5-local-max-v1/result.json",
        ):
            expected = subprocess.check_output(
                ["git", "cat-file", "blob", f"{revision}:{relative}"],
                cwd=registered_replay.ROOT,
                env=git_env,
            )
            self.assertEqual(expected, (registered_replay.ROOT / relative).read_bytes(), relative)

    def test_second_compatible_case_can_be_added_by_record_only(self):
        payload = {"schema": "mathcase-case-bridge-v1", "entries": []}
        added = {
            "package_id": "ramsey-r55-lean-v1",
            "title": "Temporary record-only Ramsey replay",
            "category": "formal-research",
            "command": ["reproduction/ramsey-r55-lean-v1/check_exoo42_graph6.py"],
            "input_schema": {"type": "object"},
            "receipt_format": {
                "schema": "temporary",
                "verification_command": ["python", "verify.py"],
            },
            "evidence_class": ["source-replay"],
            "source": {
                "repository": "DarthCeltic/MathCase",
                "revision": "de78ade",
                "readme": "reproduction/ramsey-r55-lean-v1/README.md",
            },
            "toolchain": {"runtime": "Python 3.11+", "dependencies": []},
            "claim_boundary": "Temporary record-only test.",
        }
        payload["entries"] = [added]
        with TemporaryDirectory() as temp:
            path = Path(temp) / "CASE_BRIDGE.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with patch.object(registered_replay, "BRIDGE_RECORD_PATH", path), patch.object(registered_replay, "FLAGSHIPS", {}):
                loaded = registered_replay._load_bridge_records()
        self.assertIn("ramsey-r55-lean-v1", loaded)
        self.assertEqual(loaded["ramsey-r55-lean-v1"]["claim_boundary"], added["claim_boundary"])

    def test_bridge_record_missing_provenance_is_rejected(self):
        payload = {"schema": "mathcase-case-bridge-v1", "entries": [{
            "package_id": "ramsey-r55-lean-v1",
            "title": "Incomplete record",
            "category": "formal-research",
            "command": ["verify.py"],
            "input_schema": {"type": "object"},
            "receipt_format": {"schema": "temporary", "verification_command": ["python", "verify.py"]},
            "evidence_class": ["source-replay"],
            "source": {"repository": "DarthCeltic/MathCase", "revision": "de78ade"},
            "toolchain": {"runtime": "Python 3.11+", "dependencies": []},
            "claim_boundary": "Incomplete test record.",
        }]}
        with TemporaryDirectory() as temp:
            path = Path(temp) / "CASE_BRIDGE.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with patch.object(registered_replay, "BRIDGE_RECORD_PATH", path), patch.object(registered_replay, "FLAGSHIPS", {}):
                with self.assertRaises(RuntimeError):
                    registered_replay._load_bridge_records()

    def test_prime_saved_native_receipt_stays_package_replay(self):
        package_id = "prime-sqrt2-source-replay-v1"
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(
            registered_replay.describe(package_id)["receipt_format"]["schema"],
            "mathcase-public-prime-sqrt2-source-replay-v1",
        )
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["replay_mode"], "saved-native-receipt")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "package-replay")
        self.assertFalse(evidence["live_checker"])
        with self.assertRaises(ConnectRefusal) as error:
            catalog.check_case(package_id, {"action": "run"})
        self.assertEqual(error.exception.code, "PACKAGE_NOT_LIVE")

    def test_a_package_whose_checker_script_is_not_in_this_deployment_is_not_live_and_refuses_truthfully(self):
        package_id = "riemann-source-audit-v1"
        self.assertTrue(registered_replay.is_live(package_id))
        with TemporaryDirectory() as empty, patch.object(registered_replay, "ROOT", Path(empty)):
            self.assertFalse(registered_replay.is_live(package_id))
            self.assertEqual(
                next(item for item in registered_replay.summary() if item["package_id"] == package_id)["availability"],
                "package-replay",
            )
            with self.assertRaises(ConnectRefusal) as error:
                registered_replay.run(package_id)
        self.assertEqual(error.exception.code, "REGISTERED_RUNTIME_MISSING")
        self.assertIn("reproduction/riemann-source-audit-v1/check_sources.py", str(error.exception))
        self.assertNotIn("normalized", str(error.exception))

    def test_coordinate_midpoint_package_replay_is_not_advertised_live(self):
        package_id = "coordinate-right-triangle-midpoint-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(row["package_replay_only"])
        self.assertFalse(registered_replay.is_live(package_id))
        self.assertEqual(
            next(item for item in registered_replay.summary() if item["package_id"] == package_id)["availability"],
            "package-replay",
        )
        with self.assertRaises(ConnectRefusal) as error:
            catalog.check_case(package_id, {"action": "run"})
        self.assertEqual(error.exception.code, "PACKAGE_NOT_LIVE")

    def test_coordinate_midpoint_general_is_record_driven_and_live(self):
        package_id = "coordinate-right-triangle-midpoint-general-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertFalse(row.get("package_replay_only", False))
        self.assertTrue(registered_replay.is_live(package_id))
        self.assertEqual(
            next(item for item in registered_replay.summary() if item["package_id"] == package_id)["availability"],
            "live",
        )
        packet = registered_replay.run(package_id, timeout_seconds=30)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["exit_code"], 0)

    def test_ising_fixed_density_is_record_driven_and_finite(self):
        package_id = "ising-fixed-density-log-concavity-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-ising-fixed-density-replay-v1")
        packet = registered_replay.run(package_id, timeout_seconds=30)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["exit_code"], 0)
        self.assertIn("finite", packet["claim_boundary"])

    def test_m20_bridge_is_record_driven_and_finite(self):
        package_id = "collatz-m20-twelve-of-twenty-bridge-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-m20-twelve-of-twenty-finite-bridge-v1")
        packet = registered_replay.run(package_id, timeout_seconds=30)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["exit_code"], 0)
        self.assertIn("2,652", packet["claim_boundary"])
        self.assertEqual(registered_replay.verify(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")

    def test_kissing_5d_certificate_is_record_driven_replay_only(self):
        package_id = "kissing-5d-antipodal-lp-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(row["package_replay_only"])
        self.assertFalse(registered_replay.is_live(package_id))
        self.assertEqual(
            next(item for item in registered_replay.summary() if item["package_id"] == package_id)["availability"],
            "package-replay",
        )
        packet = registered_replay.run(package_id, timeout_seconds=30)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["exit_code"], 0)

    def test_ising_width6_is_record_driven_and_finite(self):
        package_id = "ising-width6-joint-density-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        packet = registered_replay.run(package_id, timeout_seconds=30)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["exit_code"], 0)
        self.assertEqual(packet["output_files"][0]["name"], "receipt.json")
        self.assertIn("finite", packet["claim_boundary"])

    def test_ising_width7_is_record_driven_and_finite(self):
        package_id = "ising-width7-joint-density-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        packet = registered_replay.run(package_id, timeout_seconds=30)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["exit_code"], 0)
        self.assertEqual(packet["output_files"][0]["name"], "receipt.json")

    def test_ising_width8_is_record_driven_and_finite(self):
        package_id = "ising-width8-joint-density-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        packet = registered_replay.run(package_id, timeout_seconds=30)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["exit_code"], 0)
        self.assertEqual(packet["output_files"][0]["name"], "receipt.json")

    def test_ising_width9_is_record_driven_and_finite(self):
        package_id = "ising-width9-joint-density-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-ising-9x3-joint-density-v1")
        self.assertEqual(row["command"][-2:], ["--output", "{output}/receipt.json"])

    def test_ising_width5_is_record_driven_and_finite(self):
        package_id = "ising-width5-joint-density-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        packet = registered_replay.run(package_id, timeout_seconds=30)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["exit_code"], 0)
        self.assertEqual(packet["output_files"][0]["name"], "receipt.json")

    def test_ising_width10_is_record_driven_with_finite_boundary(self):
        package_id = "ising-width10-transfer-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        self.assertIn("7 through 40", row["claim_boundary"])
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-ising-width10-transfer-formula-v1")

    def test_collatz_parity_release_is_record_driven(self):
        package_id = "collatz-parity-envelopes-2026-11-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        packet = registered_replay.run(package_id, timeout_seconds=30)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(packet["exit_code"], 0)
        self.assertEqual(packet["stderr_sha256"], registered_replay._digest(b""))

    def test_collatz_twelve_of_twenty_declares_pinned_lean(self):
        package_id = "collatz-twelve-of-twenty-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertTrue(registered_replay.is_live(package_id))
        self.assertTrue(row["requires_pinned_lean"])
        self.assertIn("PATH_TO_LEAN_4_33_1", row["receipt_format"]["verification_command"][0])

    def test_remaining_collatz_records_declare_pinned_runtime(self):
        packages = [
            "collatz-at-most-twelve-v1",
            "collatz-at-most-seventeen-of-twenty-seven-v1",
            "collatz-at-most-thirteen-of-twenty-one-v1",
            "collatz-at-most-thirteen-of-twenty-two-v2",
            "collatz-six-of-ten-lean-v1",
            "collatz-affine-family-replay-v1",
        ]
        for package_id in packages:
            with self.subTest(package_id=package_id):
                row = registered_replay.describe(package_id)
                self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
                self.assertTrue(row["requires_pinned_lean"])
                self.assertTrue(registered_replay.is_live(package_id))
                self.assertIn("Lean 4.33.1", row["toolchain"]["runtime"])

    def test_documented_flagships_stay_package_replay(self):
        documented = [
            row["package_id"]
            for row in registered_replay.summary()
            if row["status"] != "runnable"
        ]
        self.assertGreaterEqual(len(documented), 1)
        for package_id in documented:
            row = next(item for item in registered_replay.summary() if item["package_id"] == package_id)
            self.assertEqual(row["availability"], "package-replay")
            self.assertFalse(registered_replay.is_live(package_id))

    def test_second_wave_commands_bind_inputs_and_claim_limits(self):
        for package_id in (
            "ramsey-r66-paley101-v1",
            "vp-vnp-source-audit-v1",
            "riemann-source-audit-v1",
            "collatz-twelve-of-twenty-v1",
            "collatz-m31-lift-v1",
            "collatz-at-most-seventeen-of-twenty-seven-v1",
            "collatz-at-most-thirteen-of-twenty-one-v1",
            "collatz-at-most-thirteen-of-twenty-two-v2",
            "collatz-six-of-ten-lean-v1",
            "collatz-parity-envelopes-2026-11-v1",
        ):
            with self.subTest(package_id=package_id):
                row = registered_replay.describe(package_id)
                self.assertTrue(row["command"])
                self.assertTrue(row["claim_boundary"])
                self.assertEqual(row["registry"]["status"], "runnable")

    def test_m31_selection_route_is_record_driven_and_saved_data_only(self):
        package_id = "collatz-m31-lift-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-m31-selection-v1")
        self.assertEqual(row["source"]["revision"], "de78adeac5ea52ad9b307b2b3ff27fdb7ae9a190")
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "live")
        self.assertTrue(evidence["live_checker"])

    def test_cubic_six_mark_census_is_record_driven_and_finite(self):
        package_id = "ising-cubic-k6-n28-census-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-ising-cubic-k6-n28-census-v1")
        self.assertEqual(row["source"]["revision"], "cubic_no4_8_n28.g6:b161afb05e68fa083ed2e5c3b66b562f019a7bf56a03dfec79b9259971983e13")
        packet = registered_replay.run(package_id)
        # This archived derived-data replay intentionally declares NumPy as a
        # package dependency.  The MCP test environment is dependency-light;
        # in that environment a truthful subprocess failure is still a
        # record-driven, non-live package replay rather than a false PASS.
        if importlib.util.find_spec("numpy") is None:
            self.assertEqual(packet["status"], "FAIL")
            self.assertEqual(packet["exit_code"], 1)
        else:
            self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "package-replay")
        self.assertFalse(evidence["live_checker"])

    def test_cycle_chain_operator_packet_is_record_driven_and_finite(self):
        package_id = "ising-cycle-chain-k6-v1"
        row = registered_replay.describe(package_id)
        self.assertIn(package_id, registered_replay.BRIDGE_RECORDS)
        self.assertEqual(row["receipt_format"]["schema"], "mathcase-cycle-chain-k6-operator-certificates-v1")
        self.assertEqual(row["source"]["revision"], "28d1edcc88061b1883f978fdbceb230ad996cdb5")
        packet = registered_replay.run(package_id)
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["availability"], "package-replay")
        self.assertFalse(evidence["live_checker"])

    def test_matrix_replay_creates_and_replays_shared_envelope(self):
        packet = registered_replay.run("matrix-exponent-2x2-v1")
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")

    def test_rehashed_changed_result_is_rejected(self):
        packet = registered_replay.run("matrix-exponent-2x2-v1")
        changed = deepcopy(packet)
        changed["status"] = "FAIL"
        changed["receipt_sha256"] = registered_replay._digest(
            registered_replay._canonical({key: value for key, value in changed.items() if key != "receipt_sha256"})
        )
        with self.assertRaises(ConnectRefusal) as error:
            catalog.replay(changed)
        self.assertEqual(error.exception.code, "REGISTERED_REPLAY_MISMATCH")

    def test_rehashed_boolean_or_float_exit_code_is_not_an_integer_receipt(self):
        packet = registered_replay.run("matrix-exponent-2x2-v1")
        self.assertEqual(type(packet["exit_code"]), int)
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")
        for altered_code in (False, 0.0):
            with self.subTest(altered_code=repr(altered_code)):
                changed = deepcopy(packet)
                changed["exit_code"] = altered_code
                changed["receipt_sha256"] = registered_replay._digest(registered_replay._canonical({key: value for key, value in changed.items() if key != "receipt_sha256"}))
                with self.assertRaises(ConnectRefusal) as refusal:
                    catalog.replay(changed)
                self.assertEqual(refusal.exception.code, "REGISTERED_REPLAY_MISMATCH")

    def test_declared_timing_normalization_is_explicit_and_content_bound(self):
        raw = json.dumps({
            "elapsed_seconds": 1.0,
            "rows": [{"value": 7, "seconds": 0.2}],
        }).encode("utf-8")
        normalized, description = registered_replay._stable_output_bytes(
            "ising-width10-transfer-v1", "receipt.json", raw
        )
        self.assertEqual(json.loads(normalized), {"rows": [{"value": 7, "seconds": 0.2}]})
        self.assertEqual(description["schema"], "json-canonical-v1")
        changed = raw.replace(b"7", b"8")
        changed_normalized, _ = registered_replay._stable_output_bytes(
            "ising-width10-transfer-v1", "receipt.json", changed
        )
        self.assertNotEqual(normalized, changed_normalized)

    def test_text_output_normalization_is_cross_platform(self):
        directory = Path("C:/work/run")
        cases = [
            (b"C:\\work\\run\\receipt.json", b"<run-output>\\receipt.json"),
            (b"C:/work/run/nested/log.txt", b"<run-output>/nested/log.txt"),
            (b"C:/work\\run/other.json", b"<run-output>/other.json"),
            (b"c:\\WORK\\Run\\second.json", b"<run-output>\\second.json"),
            (b"C:\\work\\run-old\\receipt.json", b"<path>"),
            (b"C:/work/run.json", b"<path>"),
        ]
        for printed, expected in cases:
            with self.subTest(printed=printed):
                self.assertEqual(registered_replay._normalize(b"PASS\r\n" + printed + b"\r\n", directory),
                                 b"PASS\n" + expected + b"\n")

    def test_native_output_preserves_distinct_file_names(self):
        with tempfile.TemporaryDirectory(prefix="registered replay ") as temp:
            output_dir = Path(temp) / "run"
            for name in ("receipt.json", "second.json"):
                printed = str(output_dir / name).encode()
                expected = b"<run-output>" + printed[len(str(output_dir).encode()):]
                self.assertEqual(registered_replay._normalize(printed, output_dir), expected)

    def test_declared_nested_dict_wildcard_normalization_is_explicit(self):
        raw = json.dumps({
            "timing_seconds": {"direct": 1.0, "transfer": 0.5},
            "results": {"first": {"direct_seconds": 0.2, "value": 7}},
        }).encode("utf-8")
        normalized, description = registered_replay._stable_output_bytes(
            "ising-width6-joint-density-v1", "receipt.json", raw
        )
        self.assertEqual(json.loads(normalized), {
            "results": {"first": {"direct_seconds": 0.2, "value": 7}},
            "timing_seconds": {},
        })
        self.assertEqual(description["removed_fields"], ["receipt", "timing_seconds.*"])

    def test_declared_json_suffix_stdout_normalization_keeps_text_prefix(self):
        raw = b'PASS\n{"elapsed_seconds":1.0,"value":7}\n'
        with patch(
            "mathcase.connect.registered_replay.describe",
            return_value={"stdout_json_suffix_normalization": ["elapsed_seconds"]},
        ):
            normalized = registered_replay._stable_stdout_bytes("test-suffix", raw)
        self.assertEqual(normalized, b'PASS\n{"value":7}\n')

    def test_declared_json_suffix_stdout_normalization_is_cross_platform(self):
        with patch(
            "mathcase.connect.registered_replay.describe",
            return_value={"stdout_json_suffix_normalization": ["elapsed_seconds"]},
        ):
            lf = registered_replay._stable_stdout_bytes(
                "test-suffix", b"PASS\n{\"elapsed_seconds\":1.0,\"value\":7}\n"
            )
            crlf = registered_replay._stable_stdout_bytes(
                "test-suffix", b"PASS\r\n{\"elapsed_seconds\":1.0,\"value\":7}\r\n"
            )
        self.assertEqual(lf, crlf)

    def test_raw_stdout_routes_use_path_and_newline_normalization(self):
        raw_stdout = [
            row for row in registered_replay.BRIDGE_RECORDS.values()
            if not row.get("stdout_normalization") and not row.get("stdout_json_suffix_normalization")
        ]
        self.assertEqual(len(raw_stdout), 21)
        output_dir = Path("C:/work/run")
        self.assertEqual(
            registered_replay._normalize(b"PASS\n", output_dir),
            registered_replay._normalize(b"PASS\r\n", output_dir),
        )

    def test_runner_refuses_unknown_receipt_without_running_code(self):
        with self.assertRaises(ConnectRefusal) as error:
            registered_replay.verify({"schema": registered_replay.SCHEMA, "package_id": "nope"})
        self.assertEqual(error.exception.code, "REGISTERED_REPLAY_MISMATCH")

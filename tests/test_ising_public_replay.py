"""Keep the public Ising Python and Lean replays separately reproducible."""

import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
ISING = ROOT / "reproduction" / "ising-fixed-density-log-concavity-v1"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


launcher = load_module("ising_public_launcher", ROOT / "scripts/run_public_case.py")
lean_replay = load_module("ising_package_replay", ISING / "replay_lean.py")


class IsingPublicReplayTests(unittest.TestCase):
    def test_python_launcher_writes_the_exact_finite_receipt(self):
        with tempfile.TemporaryDirectory() as parent, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(launcher.main(["ising-fixed-density-python", "--out", parent]), 0)
            receipt, = Path(parent).glob("*/python-receipt.json")
            self.assertEqual(receipt.read_bytes(), (ISING / "receipt.json").read_bytes())
            self.assertFalse((receipt.parent / "lean-receipt.json").exists())

    def test_lean_launcher_uses_a_separate_receipt(self):
        output = Path("unused")
        command, = launcher.commands("ising-fixed-density-lean", None, output)
        self.assertEqual(
            command,
            (
                "reproduction/ising-fixed-density-log-concavity-v1/replay_lean.py",
                "--verify", "reproduction/ising-fixed-density-log-concavity-v1/lean-receipt.json",
                "--output", output / "lean-receipt.json",
            ),
        )

    def test_published_lean_receipt_binds_the_source_and_command_logs(self):
        saved = json.loads((ISING / "lean-receipt.json").read_bytes())
        version = saved["commands"]["version"]["stdout"]
        # A replay on Linux reports a different target from the saved Windows run.
        linux_version = version.replace("x86_64-w64-windows-gnu", "x86_64-unknown-linux-gnu")
        compile_log = saved["commands"]["compile"]["stdout"]
        outputs = [
            subprocess.CompletedProcess([], 0, stdout=linux_version, stderr=""),
            subprocess.CompletedProcess([], 0, stdout=compile_log, stderr=""),
        ]
        with patch.object(lean_replay.subprocess, "run", side_effect=outputs):
            replayed = lean_replay.replay()
        lean_replay.verify(saved, replayed)

        damaged = copy.deepcopy(saved)
        damaged["commands"]["compile"]["stdout_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Lean receipt does not match"):
            lean_replay.verify(damaged, replayed)

    def test_package_manifest_binds_both_receipts(self):
        listed = set()
        for line in (ISING / "SHA256SUMS").read_text(encoding="ascii").splitlines():
            digest, filename = line.split(maxsplit=1)
            with self.subTest(filename=filename):
                self.assertNotIn(filename, listed)
                self.assertEqual(hashlib.sha256((ISING / filename).read_bytes()).hexdigest(), digest)
            listed.add(filename)
        self.assertTrue({"receipt.json", "lean-receipt.json", "verify.py", "replay_lean.py"} <= listed)

    def test_replay_rejects_sorry_in_printed_axioms(self):
        saved = json.loads((ISING / "lean-receipt.json").read_bytes())
        compile_log = saved["commands"]["compile"]["stdout"].replace("Quot.sound]", "Quot.sound, sorryAx]", 1)
        outputs = [
            subprocess.CompletedProcess([], 0, stdout=saved["commands"]["version"]["stdout"], stderr=""),
            subprocess.CompletedProcess([], 0, stdout=compile_log, stderr=""),
        ]
        with patch.object(lean_replay.subprocess, "run", side_effect=outputs):
            with self.assertRaisesRegex(ValueError, "unexpected axiom report"):
                lean_replay.replay()


if __name__ == "__main__":
    unittest.main()

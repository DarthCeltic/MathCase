import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mathcase.connect import lean_revision


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "proofs" / "r0b" / "MathCaseR0b.lean").read_text(encoding="utf-8")


class LeanRevisionTests(unittest.TestCase):
    def test_case_info_freezes_target_and_helper(self):
        info = lean_revision.case_info()
        self.assertEqual(info["case_id"], "r0b-nat-add-assoc-v1")
        self.assertEqual(info["helper_lemmas"], ["Nat.add_succ"])
        self.assertIn("all natural numbers", info["target_description"])

    def test_flawed_and_corrected_attempts_return_real_lean_diagnostic(self):
        flawed = SOURCE.replace("rw [ih]", "exact ih")
        rejected = lean_revision.check_lean_revision(flawed, attempt_label="flawed-induction-step")
        self.assertEqual(rejected["status"], "target_rejected")
        self.assertIn("Type mismatch", rejected["diagnostics"])
        accepted = lean_revision.check_lean_revision(SOURCE, attempt_label="corrected-induction-step")
        self.assertEqual(accepted["status"], "target_accepted")
        self.assertEqual(accepted["helper_lemmas"], ["Nat.add_succ"])
        self.assertEqual(lean_revision.replay_lean_revision(accepted)["status"], "REPLAY_MATCH")
        self.assertEqual(lean_revision.replay_lean_revision(rejected)["status"], "REPLAY_MATCH")

    def test_a_toolchains_folder_supplies_the_pinned_lean_without_path(self):
        pinned = "leanprover--lean4---v4.33.1"
        with tempfile.TemporaryDirectory() as raw:
            folder = Path(raw)
            binary = folder / pinned / "bin" / "lean"
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"")
            with patch.dict(os.environ, {lean_revision.TOOLCHAINS_ENV: str(folder)}), \
                    patch.object(lean_revision.shutil, "which", side_effect=AssertionError("PATH must not be consulted")):
                self.assertEqual(lean_revision._lean_command(), [str(binary), "--stdin"])

    def test_a_windows_executable_name_is_found_in_the_folder(self):
        with tempfile.TemporaryDirectory() as raw:
            binary = Path(raw) / "leanprover--lean4---v4.33.1" / "bin" / "lean.exe"
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"")
            with patch.dict(os.environ, {lean_revision.TOOLCHAINS_ENV: raw}):
                self.assertEqual(lean_revision._lean_command(), [str(binary), "--stdin"])

    def test_a_missing_folder_or_version_is_a_true_refusal_naming_both(self):
        with tempfile.TemporaryDirectory() as raw:
            other = Path(raw) / "leanprover--lean4---v4.29.1" / "bin" / "lean"
            other.parent.mkdir(parents=True)
            other.write_bytes(b"")
            for folder in (str(Path(raw) / "nowhere"), raw):
                with self.subTest(folder=folder), patch.dict(os.environ, {lean_revision.TOOLCHAINS_ENV: folder}), \
                    patch.object(lean_revision.shutil, "which", return_value="/usr/bin/lean"):
                    with self.assertRaises(lean_revision.LeanRevisionError) as caught:
                        lean_revision.check_lean_revision(SOURCE)
                    message = str(caught.exception)
                    self.assertTrue(message.startswith("LEAN_TOOLCHAIN_UNAVAILABLE"))
                    self.assertIn(folder, message)
                    self.assertIn("leanprover--lean4---v4.33.1", message)
                    self.assertIn("leanprover/lean4:v4.33.1", message)

    def test_without_the_variable_the_executable_comes_from_path_as_before(self):
        with patch.dict(os.environ, {}, clear=False) as environment:
            environment.pop(lean_revision.TOOLCHAINS_ENV, None)
            with patch.object(lean_revision.shutil, "which", return_value="/usr/bin/lean"):
                self.assertEqual(lean_revision._lean_command(), ["/usr/bin/lean", "--stdin"])
            with patch.object(lean_revision.shutil, "which", return_value=None):
                with self.assertRaisesRegex(lean_revision.LeanRevisionError, "LEAN_EXECUTABLE_UNAVAILABLE"):
                    lean_revision._lean_command()
        with patch.dict(os.environ, {lean_revision.TOOLCHAINS_ENV: "   "}), \
                    patch.object(lean_revision.shutil, "which", return_value="/usr/bin/lean"):
            self.assertEqual(lean_revision._lean_command(), ["/usr/bin/lean", "--stdin"])

    def test_the_version_check_stays_exact_for_a_binary_from_the_folder(self):
        with tempfile.TemporaryDirectory() as raw:
            binary = Path(raw) / "leanprover--lean4---v4.33.1" / "bin" / "lean"
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"")
            wrong = type("Completed", (), {"returncode": 0, "stdout": b"Lean (version 4.29.1, x86_64)" + chr(10).encode(), "stderr": b""})()
            with patch.dict(os.environ, {lean_revision.TOOLCHAINS_ENV: raw}), \
                    patch.object(lean_revision.subprocess, "run", return_value=wrong):
                with self.assertRaisesRegex(lean_revision.LeanRevisionError, "LEAN_VERSION_MISMATCH"):
                    lean_revision.check_lean_revision(SOURCE)

    def test_changed_target_and_rehashed_receipt_are_rejected(self):
        with self.assertRaisesRegex(lean_revision.LeanRevisionError, "TARGET_MISMATCH"):
            lean_revision.check_lean_revision(SOURCE, "(n m k : Nat), (n + m) + k = n + (k + m)")
        accepted = lean_revision.check_lean_revision(SOURCE)
        altered = copy.deepcopy(accepted)
        altered["status"] = "target_rejected"
        altered["receipt_sha256"] = lean_revision._sha_value({k: v for k, v in altered.items() if k != "receipt_sha256"})
        self.assertEqual(lean_revision.replay_lean_revision(altered)["status"], "REPLAY_MISMATCH")


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts.lean_toolchain import LEAN_VERSION_PROBE_TIMEOUT_SECONDS, resolve_lean_bin_dir


class ResolveLeanBinDirTests(unittest.TestCase):
    def test_uses_sysroot_and_checks_exact_version(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binary = root / "bin"
            binary.mkdir()
            suffix = ".exe" if os.name == "nt" else ""
            (binary / f"lean{suffix}").write_text("lean", encoding="utf-8")
            (binary / f"lake{suffix}").write_text("lake", encoding="utf-8")
            completed = subprocess.CompletedProcess(
                args=[str(binary / f"lean{suffix}"), "--version"],
                returncode=0,
                stdout="Lean (version 4.33.1, x86_64-unknown-linux-gnu, commit abc)\n",
                stderr="",
            )
            with patch.dict(os.environ, {"LEAN_SYSROOT": str(root)}), patch(
                "scripts.lean_toolchain.subprocess.run", return_value=completed
            ) as run:
                self.assertEqual(
                    resolve_lean_bin_dir("leanprover/lean4:v4.33.1"),
                    binary.resolve(strict=True),
                )
            run.assert_called_once()
            self.assertEqual(run.call_args.kwargs["timeout"], LEAN_VERSION_PROBE_TIMEOUT_SECONDS)

    def test_allows_an_explicit_phase_timeout_and_rejects_unbounded_values(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binary = root / "bin"
            binary.mkdir()
            suffix = ".exe" if os.name == "nt" else ""
            (binary / f"lean{suffix}").write_text("lean", encoding="utf-8")
            (binary / f"lake{suffix}").write_text("lake", encoding="utf-8")
            completed = subprocess.CompletedProcess(
                args=[], returncode=0,
                stdout="Lean (version 4.33.1, x86_64-unknown-linux-gnu, commit abc)\n", stderr="",
            )
            with patch.dict(os.environ, {"LEAN_SYSROOT": str(root)}), patch(
                "scripts.lean_toolchain.subprocess.run", return_value=completed
            ) as run:
                self.assertEqual(
                    resolve_lean_bin_dir("leanprover/lean4:v4.33.1", timeout_seconds=7),
                    binary.resolve(strict=True),
                )
            self.assertEqual(run.call_args.kwargs["timeout"], 7)
            for invalid in (0, -1, True, 1.5):
                with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "positive integer"):
                    resolve_lean_bin_dir("leanprover/lean4:v4.33.1", timeout_seconds=invalid)

    def test_rejects_mismatched_release(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binary = root / "bin"
            binary.mkdir()
            suffix = ".exe" if os.name == "nt" else ""
            (binary / f"lean{suffix}").write_text("lean", encoding="utf-8")
            (binary / f"lake{suffix}").write_text("lake", encoding="utf-8")
            completed = subprocess.CompletedProcess(
                args=[], returncode=0, stdout="Lean (version 4.32.0, x86_64-unknown-linux-gnu)", stderr=""
            )
            with patch.dict(os.environ, {"LEAN_SYSROOT": str(root)}), patch(
                "scripts.lean_toolchain.subprocess.run", return_value=completed
            ):
                with self.assertRaisesRegex(RuntimeError, "does not match"):
                    resolve_lean_bin_dir("leanprover/lean4:v4.33.1")

    def test_invalid_configured_sysroot_does_not_fall_back(self) -> None:
        with patch.dict(os.environ, {"LEAN_SYSROOT": os.path.join(os.getcwd(), "missing-lean-root")}):
            with self.assertRaises(FileNotFoundError):
                resolve_lean_bin_dir("leanprover/lean4:v4.33.1")


if __name__ == "__main__":
    unittest.main()

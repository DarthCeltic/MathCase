"""The five flagged-paper checks run alone, reproduce their findings, and fail loudly on a mismatch."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reproduction" / "flagged-paper-checks-v1"
# script -> (arXiv id, a figure in the script that, changed, must make the replay fail)
CHECKS = {
    "check_arxiv_2107_07912_ball_dixon.py": ("2107.07912v1", "tested == 162", "tested == 161"),
    "check_arxiv_2205_13752_lyndon.py": ("2205.13752v1", "7: (860, 99,", "7: (860, 98,"),
    "check_arxiv_2212_08288_ppt.py": ("2212.08288v1", "holds == [False, True, True]", "holds == [True, True, True]"),
    "check_arxiv_2302_09660_ksymplectic.py": ("2302.09660v1", "ranks == (4, 4, 6)", "ranks == (4, 4, 5)"),
    "check_arxiv_2304_04001_padic.py": ("2304.04001v1", "max(maxval.values()) <= 1", "max(maxval.values()) <= 0"),
}


def run(script: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(script)],
        cwd=tempfile.gettempdir(), capture_output=True, text=True, timeout=120, check=False,
    )


class FlaggedPaperCheckTests(unittest.TestCase):
    def test_the_package_holds_exactly_these_scripts(self):
        self.assertEqual({path.name for path in PACKAGE.glob("*.py")}, set(CHECKS))

    def test_each_check_reproduces_its_finding_and_exits_zero(self):
        for name in CHECKS:
            with self.subTest(name):
                result = run(PACKAGE / name)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("REPRODUCED", result.stdout.splitlines()[-1])
                self.assertNotIn("MISMATCH", result.stdout)

    def test_the_saved_receipt_matches_a_fresh_run(self):
        receipt = json.loads((PACKAGE / "receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["schema"], "mathcase-flagged-paper-checks-receipt-v1")
        self.assertEqual([row["script"] for row in receipt["checks"]], sorted(CHECKS))
        for row in receipt["checks"]:
            with self.subTest(row["script"]):
                result = run(PACKAGE / row["script"])
                stdout = result.stdout.replace("\r\n", "\n")
                self.assertEqual(result.returncode, row["exit_code"])
                self.assertEqual(stdout.splitlines()[-1], row["verdict"])
                self.assertEqual(hashlib.sha256(stdout.encode("utf-8")).hexdigest(), row["stdout_sha256"])
                self.assertEqual(row["arxiv"], CHECKS[row["script"]][0].split("v")[0])

    def test_each_header_names_the_paper_version_provenance_and_replay_command(self):
        for name, (arxiv, _old, _new) in CHECKS.items():
            with self.subTest(name):
                header = (PACKAGE / name).read_text(encoding="utf-8").split('"""')[1]
                self.assertIn(f"arXiv:{arxiv.split('v')[0]}, version {arxiv.split('v')[1]}", header)
                self.assertIn("Statement checked:", header)
                self.assertIn("found by DeepMind's Formal Papers corpus; confirmed here by an independent check", header)
                self.assertIn(f"python -I -B reproduction/flagged-paper-checks-v1/{name}", header)
                self.assertIn("Exit status: 0 when the check reproduces the finding, 1 on any mismatch", header)

    def test_no_script_uses_an_absolute_path_a_network_or_a_third_party_module(self):
        allowed = {"fractions", "itertools", "math", "sys"}
        for name in CHECKS:
            with self.subTest(name):
                source = (PACKAGE / name).read_text(encoding="utf-8")
                imported = {line.split()[1] for line in source.splitlines() if line.startswith(("import ", "from "))}
                self.assertLessEqual(imported, allowed)
                for forbidden in ("open(", "socket", "urllib", "subprocess", "C:\\", "/home/", "T:\\"):
                    self.assertNotIn(forbidden, source)

    def test_a_changed_figure_makes_the_replay_exit_nonzero(self):
        for name, (_arxiv, old, new) in CHECKS.items():
            with self.subTest(name):
                source = (PACKAGE / name).read_text(encoding="utf-8")
                self.assertEqual(source.count(old), 1)
                with tempfile.TemporaryDirectory() as raw:
                    mutated = Path(raw) / name
                    mutated.write_text(source.replace(old, new), encoding="utf-8")
                    result = run(mutated)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("MISMATCH", result.stdout.splitlines()[-1])


if __name__ == "__main__":
    unittest.main()

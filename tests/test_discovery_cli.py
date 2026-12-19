"""The command line: a kept ledger carries its head, and a report refuses a ledger that no
longer matches it."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mathcase.discovery.cli import main

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.ledger = self.dir / "demo.ledger.jsonl"
        self.head_file = self.dir / "demo.ledger.jsonl.head"
        self.script = self.dir / "script.json"
        self.script.write_text(json.dumps(["0102"]), encoding="utf-8")

    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(list(args))
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def run_demo(self):
        return self.call("run", "--problem", "sumfree", "--n", "4", "--k", "3",
                         "--script", str(self.script), "--ledger", str(self.ledger))

    def test_a_run_writes_its_head_beside_the_ledger_and_reports_it(self):
        code, out, _ = self.run_demo()
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(self.head_file.read_text(encoding="utf-8"), report["ledger_head"] + "\n")
        self.assertEqual(len(report["ledger_head"]), 64)
        self.assertNotIn(b"\r", self.head_file.read_bytes())

    def test_report_checks_the_recorded_head_and_says_so(self):
        self.run_demo()
        code, out, _ = self.call("report", "--ledger", str(self.ledger))
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertTrue(data["head_checked"])
        self.assertEqual(data["ledger_head"], self.head_file.read_text(encoding="utf-8").strip())

    def test_report_refuses_a_ledger_with_lines_cut_off_the_end(self):
        self.run_demo()
        lines = self.ledger.read_bytes().split(b"\n")
        self.ledger.write_bytes(b"\n".join(lines[:-2]) + b"\n")
        code, out, err = self.call("report", "--ledger", str(self.ledger))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("does not match the recorded head", err)

    def test_a_cut_ledger_with_its_head_file_rewritten_passes_alone_but_not_against_the_kept_head(self):
        code, out, err = self.run_demo()
        kept = json.loads(out)["ledger_head"]
        self.assertIn(kept, err)  # printed at run time, to be kept outside the run folder
        lines = self.ledger.read_bytes().split(b"\n")
        self.ledger.write_bytes(b"\n".join(lines[:-2]) + b"\n")
        self.head_file.write_text(self._head_of_cut_ledger() + "\n", encoding="utf-8", newline="\n")
        code, out, _ = self.call("report", "--ledger", str(self.ledger))
        self.assertEqual(code, 0)  # the hole: the head file was rewritten to match
        data = json.loads(out)
        self.assertEqual(data["head_source"], "head file")
        self.assertIn("--expect-head", data["head_note"])
        code, out, err = self.call("report", "--ledger", str(self.ledger), "--expect-head", kept)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("does not match the recorded head", err)

    def _head_of_cut_ledger(self):
        from mathcase.discovery.ledger import FileLedger
        return FileLedger(self.ledger).head()

    def test_report_with_the_head_kept_outside_says_so_and_has_no_note(self):
        _, out, _ = self.run_demo()
        kept = json.loads(out)["ledger_head"]
        code, out, _ = self.call("report", "--ledger", str(self.ledger), "--expect-head", kept)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual((data["head_checked"], data["head_source"]), (True, "argument"))
        self.assertNotIn("head_note", data)

    def test_a_report_with_no_head_at_all_says_where_the_check_stands(self):
        self.run_demo()
        self.head_file.unlink()
        data = json.loads(self.call("report", "--ledger", str(self.ledger))[1])
        self.assertEqual((data["head_checked"], data["head_source"]), (False, "none"))
        self.assertIn("head_note", data)

    def test_a_run_with_the_wrong_expected_head_is_refused_and_changes_nothing(self):
        _, out, _ = self.run_demo()
        kept = json.loads(out)["ledger_head"]
        lines = self.ledger.read_bytes().split(b"\n")
        self.ledger.write_bytes(b"\n".join(lines[:-2]) + b"\n")
        self.head_file.write_text(self._head_of_cut_ledger() + "\n", encoding="utf-8", newline="\n")
        before = self.ledger.read_bytes()
        code, _, err = self.call("run", "--problem", "sumfree", "--n", "4", "--k", "3", "--script",
                                 str(self.script), "--ledger", str(self.ledger), "--expect-head", kept)
        self.assertEqual(code, 2)
        self.assertIn("--expect-head", err)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_report_with_an_explicit_head_uses_it_and_a_wrong_one_is_refused(self):
        _, out, _ = self.run_demo()
        head = json.loads(out)["ledger_head"]
        self.head_file.unlink()
        code, out, _ = self.call("report", "--ledger", str(self.ledger), "--head", head)
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["head_checked"])
        code, _, err = self.call("report", "--ledger", str(self.ledger), "--head", "0" * 64)
        self.assertEqual(code, 2)
        self.assertIn("does not match", err)
        code, _, err = self.call("report", "--ledger", str(self.ledger), "--head", "not-a-head")
        self.assertEqual(code, 2)

    def test_without_any_recorded_head_the_report_says_it_was_not_checked(self):
        self.run_demo()
        self.head_file.unlink()
        code, out, _ = self.call("report", "--ledger", str(self.ledger))
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(out)["head_checked"])

    def test_report_refuses_a_ledger_converted_to_windows_line_ends(self):
        self.run_demo()
        self.ledger.write_bytes(self.ledger.read_bytes().replace(b"\n", b"\r\n"))
        code, _, err = self.call("report", "--ledger", str(self.ledger))
        self.assertEqual(code, 2)
        self.assertIn("carriage return", err)

    def test_a_second_run_on_a_truncated_ledger_is_refused_and_changes_nothing(self):
        self.run_demo()
        lines = self.ledger.read_bytes().split(b"\n")
        cut = b"\n".join(lines[:-2]) + b"\n"
        self.ledger.write_bytes(cut)
        head_before = self.head_file.read_bytes()
        code, _, err = self.run_demo()
        self.assertEqual(code, 2)
        self.assertIn("recorded head", err)
        self.assertEqual(self.ledger.read_bytes(), cut)
        self.assertEqual(self.head_file.read_bytes(), head_before)

    def test_a_missing_ledger_is_refused_by_report(self):
        code, _, err = self.call("report", "--ledger", str(self.dir / "none.ledger.jsonl"))
        self.assertEqual(code, 2)

    def test_the_documented_command_form_imports_from_the_repository_root(self):
        done = subprocess.run([sys.executable, "-B", "-m", "mathcase.discovery.cli", "--help"],
                              cwd=str(ROOT), capture_output=True, text=True, timeout=60,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("run", done.stdout)
        docs = (ROOT / "docs" / "DISCOVERY-RUNBOOK.md").read_text(encoding="utf-8")
        readme = (ROOT / "mathcase" / "discovery" / "README.md").read_text(encoding="utf-8")
        self.assertIn("python -B -m mathcase.discovery.cli", docs + readme)
        self.assertNotIn("python -B -m discovery.cli", docs + readme)
        self.assertNotIn("tools/discovery", docs + readme)


    def test_the_runbook_commands_run_as_written_and_print_what_the_runbook_shows(self):
        text = (ROOT / "docs" / "DISCOVERY-RUNBOOK.md").read_text(encoding="utf-8")
        prefix = "    python -B -m mathcase.discovery.cli "
        commands = [line[len(prefix):] for line in text.splitlines() if line.startswith(prefix)][:2]
        self.assertEqual([c.split()[0] for c in commands], ["run", "report"])
        shown = [line.strip() for line in text.splitlines()
                 if line.startswith(("    {", "    ledger head ("))]
        self.assertEqual(len(shown), 3)
        for command in commands:
            args = command.split()
            self.assertIn("demo.ledger.jsonl", args)
            args[args.index("demo.ledger.jsonl")] = str(self.ledger)
            done = subprocess.run([sys.executable, "-B", "-m", "mathcase.discovery.cli", *args],
                                  cwd=str(ROOT), capture_output=True, text=True, timeout=120,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(done.returncode, 0, done.stderr)
            if args[0] == "run":
                self.assertEqual(json.loads(done.stdout), json.loads(shown[0]))
                self.assertEqual(done.stderr.strip(), shown[1])
            else:
                self.assertEqual(json.loads(done.stdout), json.loads(shown[2]))
        example = json.loads((ROOT / "mathcase" / "discovery" / "examples"
                              / "sumfree-13-3-proposals.json").read_text(encoding="utf-8"))
        self.assertEqual(len(example), 4)
        run_result = json.loads(shown[0])
        self.assertEqual(run_result["tallies"], {"fail": 2, "invalid": 1, "pass_candidate": 1})


if __name__ == "__main__":
    unittest.main()

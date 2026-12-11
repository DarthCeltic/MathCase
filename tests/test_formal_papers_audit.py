"""The formal-papers audit package replays from a clean checkout, its draws rebuild, and its text stays public-safe."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reproduction" / "formal-papers-audit-v1"
README_FIRST_PARAGRAPH = (
    "The corpus contains Lean proofs of the negations of the statements its notes name. The project says its notes "
    "should not be read as claims of errors in the papers (formal-papers README at `b7acf701`). "
    "This folder checks a sample of those notes independently. Where we compared a formalization with the printed statement "
    "line by line, the comparison is recorded in `fidelity/`; the results are not a random sample. "
    "The rest is a sort of the sample by how much each discrepancy matters."
)
ALLOWED_IMPORTS = {"builtins", "re", "collections", "fractions", "functools", "itertools", "math", "sys"}
FORBIDDEN_IN_SCRIPTS = ("open(", "socket", "urllib", "subprocess", "requests", "input(")
# Wording and private-path rules for every text file in the package.
FORBIDDEN_TEXT = ("errors found", "we found", "scratch", "C:\\", "T:\\", "/Users/", "/home/")
TEXT_SUFFIXES = {".md", ".json", ".jsonl", ".csv", ".txt", ".py", ".lean", ".out", ".tsv"}


LABEL_PREFIXES = (
    "COMPUTED:", "ARGUED:", "READING:", "CONTROL:", "CONTROL RESULT:", "CONTROL FAILED:", "VERDICT:", "NOT CHECKED:", "FINGERPRINT FAILED:",
)
# The only lines a script may print without a label: these exact heading lines, nothing that merely resembles one.
HEADING_LINES = frozenset((
    '=== m = 0 ===',
    '=== m = 1 ===',
    '=== m = 2 ===',
    '=== m = 3 ===',
    '=== CONTROL: a non-symmetric operator is detected (m=0, phi=1/(4-z), psi=1) ===',
    '=== exact area, homogeneity and the case rho=varrho=id ===',
    '=== m = 1, n = 2: for every fixed C1 the inequality FAILS once lambda is large (s=t=lambda) ===',
    '=== m = 3 > n = 2: fails for small lambda (s=t=lambda), for every fixed C1 ===',
    '=== CONTROL: m = n = 2 (the genuine reverse Brunn-Minkowski degree) holds with C1 = 1 for the same data ===',
    "=== Paper's own weights (60,40), ONE item, both agents bid 1 ===",
    '=== (60,40), TWO items, both bid on both ===',
    '=== SWEEP over all 0/1 bid profiles ===',
    '--- Lemma 2.1 / base case f(t,t) = P(L=t):  E[X(t) 1(L=l)] for (l,t)=(1,1) ---',
    '--- brute-force bracket of P(script-L=t | L=l) for p=(1/4,1/2,1/4), l<=8, all t; V<=130 ---',
    "--- CONTROL: binary law (1/2,0,1/2): exact DP vs paper's Theorem 1.1(i) machinery, l<=8 ---",
    '--- the claim of Theorem 1.2(i) against the exact values (law p=(1/4,1/2,1/4)) ---',
    "="*100,
    'MAIN CONFIGURATION (12-cube path)',
    '---- main: 12 cubes ----',
    '---- control-tall: 12 cubes ----',
    'TEST: Paley tournament QR_7 on Z_7 (arc i->j iff j-i in {1,2,4} mod 7)',
    '=== COUNTEREXAMPLE 1: H=C^1, T=I, U=-I ===',
    '=== COUNTEREXAMPLE 2: H=C^2, T=Q diag(1,0)Q^T, U=Q diag(-1,0)Q^T ===',
    '=== CONTROL 1: H=C^1, T=I, U=2I, V=I ===',
    '=== CONTROL 2: H=C^2, T=Q diag(1,0)Q^T, U=Q diag(2,0)Q^T ===',
    'START-STATE BREAKDOWN, gamma=1 (Gamma3)',
))


def unlabelled_lines(output: str) -> list[str]:
    """Every non-blank line that has no label prefix and is not one of the exact heading lines."""
    return [line for line in output.splitlines() if line.strip() and not line.startswith(LABEL_PREFIXES) and line not in HEADING_LINES]


def run_script(script: Path) -> subprocess.CompletedProcess[str]:
    import os
    env = {"PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"}
    for key in ("SYSTEMROOT", "SystemDrive", "TEMP", "TMP", "PATH"):
        if key in os.environ:
            env[key] = os.environ[key]
    with tempfile.TemporaryDirectory() as cwd:
        return subprocess.run([sys.executable, "-B", "-s", "-X", "utf8", str(script)], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", timeout=900, check=False)


def run(args: list[str], cwd: Path, timeout: int = 1800) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)


def text_files() -> list[Path]:
    return [p for p in sorted(PACKAGE.rglob("*")) if p.is_file() and p.suffix in TEXT_SUFFIXES and "__pycache__" not in p.parts]


class FormalPapersAuditTests(unittest.TestCase):
    def test_run_all_reports_every_script_matching_and_the_sums_verify(self):
        result = run(["-I", "-B", str(PACKAGE / "run_all.py"), "--all"], ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("SHA256SUMS: all files match", result.stdout)
        self.assertIn("ALL Lean axioms: PASS", result.stdout)
        rows = [r for r in json.loads((PACKAGE / "include.json").read_text(encoding="utf-8"))["rows"] if r["script"]]
        self.assertIn(f"{len(rows)} of {len(rows)} scripts match", result.stdout)
        self.assertEqual(len(rows), 20)

    def test_the_draws_rebuild_from_the_pool_and_the_keyword_rule_selects_674_of_2007(self):
        result = run(["-I", "-B", str(PACKAGE / "sample" / "reproduce_draw.py")], ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("the keyword rule selects 674 of 2007 notes", result.stdout)
        self.assertIn("reproduce_draw: all checks pass", result.stdout)
        rule = run(["-I", "-B", str(PACKAGE / "sample" / "key_rule.py")], ROOT)
        self.assertEqual(rule.returncode, 0, rule.stdout + rule.stderr)
        self.assertIn("rows where the rule differs from the record 0", rule.stdout)

    def test_include_json_receipt_scripts_and_expected_outputs_agree(self):
        include = json.loads((PACKAGE / "include.json").read_text(encoding="utf-8"))
        receipt = json.loads((PACKAGE / "receipt.json").read_text(encoding="utf-8"))
        rows = include["rows"]
        ids = [r["arxiv"] for r in rows]
        self.assertEqual(len(ids), len(set(ids)))
        scripted = sorted(r["arxiv"] for r in rows if r["script"])
        self.assertEqual(scripted, [r["arxiv"] for r in receipt["rows"]])
        self.assertEqual(scripted, sorted(p.stem for p in (PACKAGE / "scripts").glob("*.py")))
        self.assertEqual(scripted, sorted(p.stem for p in (PACKAGE / "expected").glob("*.txt")))
        for entry in receipt["rows"]:
            with self.subTest(entry["arxiv"]):
                self.assertEqual(entry["script_sha256"], hashlib.sha256((PACKAGE / entry["script"]).read_bytes()).hexdigest())
                self.assertEqual(entry["expected_sha256"], hashlib.sha256((PACKAGE / entry["expected"]).read_bytes()).hexdigest())
                self.assertEqual(entry["exit_code"], 0)
        for row in rows:
            with self.subTest(row["arxiv"]):
                self.assertEqual(row["handed_off"], row["label"].lower().startswith("handed off"))
                self.assertFalse(row["handed_off"], "no row is handed off until all five checks are done")
                if row["script"]:
                    self.assertEqual(row["script"], f"scripts/{row['arxiv']}.py")
        by_id = {r["arxiv"]: r for r in rows}
        self.assertEqual(by_id["2312.07566"]["label"], "did not survive comparison")
        self.assertIsNone(by_id["2312.07566"]["script"])

    def test_every_printed_line_of_every_script_is_labelled(self):
        scripts = sorted((PACKAGE / "scripts").glob("*.py"))
        self.assertEqual(len(scripts), 20)
        for script in scripts:
            with self.subTest(script=script.name):
                result = run_script(script)
                self.assertEqual(result.returncode, 0, result.stderr[-300:])
                self.assertEqual(unlabelled_lines(result.stdout), [])

    def test_the_label_check_rejects_an_unlabelled_line_and_a_look_alike_heading(self):
        self.assertEqual(unlabelled_lines("COMPUTED: x = 1" + chr(10) + "=== m = 0 ===" + chr(10)), [])
        self.assertEqual(unlabelled_lines("COMPUTED: x = 1" + chr(10) + "x = 2" + chr(10)), ["x = 2"])
        self.assertEqual(unlabelled_lines("=== m = 5 ===" + chr(10)), ["=== m = 5 ==="])
        self.assertEqual(unlabelled_lines("  indented continuation" + chr(10)), ["  indented continuation"])

    def test_final_record_is_generated_from_readers_settled_rows_and_rulings(self):
        def load(name: str) -> list[dict]:
            return [json.loads(line) for line in (PACKAGE / "rows" / name).read_text(encoding="utf-8").splitlines() if line.strip()]
        first, second = load("settled.jsonl"), load("settled-second-draw.jsonl")
        self.assertEqual((len(first), len(second)), (40, 60))
        final = {}
        for row in first:
            final[row["arxiv"]] = {"arxiv": row["arxiv"], "batch": "random-40", "readers_settled": row["settled"]}
        for row in second:
            self.assertNotIn(row["arxiv"], final)
            final[row["arxiv"]] = {"arxiv": row["arxiv"], "batch": "next-60", "readers_settled": row["settled"]}
        for row in final.values():
            row["final"], row["rulings"] = row["readers_settled"], []
        for index, ruling in enumerate(load("rulings.jsonl")):
            for key in ("date", "ruled_by", "evidence", "reason"):
                self.assertTrue(ruling.get(key), (index, key))
            row = final[ruling["arxiv"]]
            if "to" in ruling:
                self.assertEqual(ruling["from"], row["final"], ruling["arxiv"])
                row["final"] = ruling["to"]
            else:
                row.update(ruling["set"])
            row["rulings"].append(index)
        self.assertEqual([final[a] for a in sorted(final)], load("final.jsonl"))
        self.assertEqual([r["arxiv"] for r in load("final.jsonl")], sorted(final))

    def test_figures_regenerate_from_the_final_record_and_each_row_lists_the_eight_checks(self):
        result = run(["-I", "-B", str(PACKAGE / "rows" / "build_figures.py"), "--check"], ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("figures.md reproduces from final.jsonl: yes", result.stdout)
        keys = ["lean_replay", "independent_check", "fidelity", "journal", "defence", "later_correction", "prior_notice_by_others", "rerun"]
        for row in json.loads((PACKAGE / "include.json").read_text(encoding="utf-8"))["rows"]:
            with self.subTest(row["arxiv"]):
                if row["checks"] is not None:
                    self.assertEqual(list(row["checks"]), keys)
                    self.assertTrue(all(isinstance(v, str) and v for v in row["checks"].values()))
        method = (PACKAGE / "METHOD.md").read_text(encoding="utf-8")
        self.assertIn("## The eight checks", method)
        self.assertIn("As of the date of this release, no row had been sent to the paper's authors", method)

    def test_blind_family_figures_are_computed_and_match_the_scorecard(self):
        import importlib.util

        module_path = PACKAGE / "rows" / "build_figures.py"
        spec = importlib.util.spec_from_file_location("formal_audit_figures", module_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        first = module.load_jsonl(PACKAGE / "rows" / "first-family-blind.jsonl")
        second = module.load_jsonl(PACKAGE / "rows" / "second-family.jsonl")
        rows = module.load_jsonl(PACKAGE / "rows" / "final.jsonl")
        values, _ = module._figure_values(rows, first, second)
        self.assertEqual((len(first), len(second)), (29, 25))
        self.assertEqual((values["headline_s1"], values["headline_s2"], values["headline_s3"], values["repeat_read_disagree_rows"]), ("46", "47", "48", "4"))
        figures = (PACKAGE / "rows" / "figures.md").read_text(encoding="utf-8")
        for name in module.FIGURE_NAMES:
            self.assertIsNotNone(re.search(rf"^{name}: .+$", figures, re.MULTILINE), name)
        source = module_path.read_text(encoding="utf-8")
        self.assertNotRegex(source, r"headline_s[123]\s*[:=]\s*['\"]?(?:46|47|48)")
        self.assertNotRegex(source, r"repeat_read_disagree_rows\s*[:=]\s*['\"]?4")
        self.assertNotIn("51 to 47", source)
        self.assertIn("pending second read", figures)
        self.assertIn("A family whose own blind reads of a row disagree has no class for that row, so the row is a split.", figures)
        self.assertIn("split (Amendment 1) | 5", figures)
        self.assertIn("pending second-family read | 9", figures)
        self.assertIn("Historical settled class counts (before the blind re-read; not the S1 headline)", figures)
        method = (PACKAGE / "METHOD.md").read_text(encoding="utf-8")
        readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
        for text in (method, readme):
            self.assertIn("A family whose own blind reads of a row disagree has no class for that row, so the row is a split", text)
            self.assertIn("added after the second family's results were seen", text)
            self.assertIn("most conservative", text)

    def test_a_row_in_the_sample_of_100_has_the_class_of_the_final_record(self):
        final = {json.loads(line)["arxiv"]: json.loads(line)["final"] for line in (PACKAGE / "rows" / "final.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()}
        rows = json.loads((PACKAGE / "include.json").read_text(encoding="utf-8"))["rows"]
        shared = [r for r in rows if r["arxiv"] in final]
        self.assertEqual(len(shared), 8)
        for row in shared:
            with self.subTest(row["arxiv"]):
                self.assertEqual(row["class"], final[row["arxiv"]])
        for row in rows:
            if row["arxiv"] not in final and row["class"] is not None:
                self.assertNotIn("*", row["class"])
                self.assertNotIn("see ", row["class"])

    def test_sha256sums_cover_every_file_but_themselves_and_the_manifest(self):
        listed = {line.split("  ", 1)[1] for line in (PACKAGE / "SHA256SUMS").read_text(encoding="utf-8").splitlines()}
        present = {p.relative_to(PACKAGE).as_posix() for p in PACKAGE.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
        self.assertEqual(listed, present - {"SHA256SUMS", "mathcase-package.json"})

    def test_a_changed_expected_output_or_script_makes_the_replay_fail(self):
        with tempfile.TemporaryDirectory() as raw:
            copy = Path(raw) / "formal-papers-audit-v1"
            shutil.copytree(PACKAGE, copy)
            target = copy / "expected" / "2102.03576.txt"
            target.write_bytes(target.read_bytes().replace(b"True", b"False", 1))
            result = run(["-I", "-B", str(copy / "run_all.py")], copy)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn("FAIL 2102.03576", result.stdout)
            self.assertRegex(result.stdout.splitlines()[-1], r"^19 of 20 scripts match$")
            shutil.copyfile(PACKAGE / "expected" / "2102.03576.txt", target)
            script = copy / "scripts" / "2102.10836.py"
            script.write_bytes(script.read_bytes() + b"\nprint('tampered')\n")
            sums = run(["-I", "-B", str(copy / "run_all.py"), "--verify-sums"], copy)
            self.assertEqual(sums.returncode, 1, sums.stdout)
            self.assertIn("SUM MISMATCH scripts/2102.10836.py", sums.stdout)

    def test_the_readme_opens_with_the_agreed_paragraph_and_credits_the_corpus(self):
        readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
        paragraphs = [p for p in readme.split("\n\n") if p.strip()]
        self.assertTrue(paragraphs[0].startswith("# "))
        self.assertEqual(paragraphs[1], README_FIRST_PARAGRAPH)
        for needle in ("No Lean file and no note is copied here", "Apache-2.0", "among notes our rule selects",
                       "2609.38417", "2606.12462", "2607.21276", "fails for three letters",
                       "As of the date of this release, no row had been sent to the paper's authors"):
            self.assertIn(needle, readme)
        method = (PACKAGE / "METHOD.md").read_text(encoding="utf-8")
        self.assertIn("The eight, in order: Lean replay, independent check, fidelity, journal version, defence of the authors, later correction by the authors, prior notice by others, rerun.", method)
        self.assertIn("should not be read as claims of errors in the papers", method)
        self.assertNotIn("no disproved statement behind", readme + method)

    def test_no_text_file_has_a_private_path_an_email_address_or_forbidden_wording(self):
        email = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
        for path in text_files():
            text = path.read_text(encoding="utf-8")
            with self.subTest(path.relative_to(PACKAGE).as_posix()):
                self.assertNotIn("\r", text)
                self.assertIsNone(email.search(text))
                for needle in FORBIDDEN_TEXT:
                    self.assertNotIn(needle, text)

    def test_derived_view_contains_no_model_or_vendor_names(self):
        forbidden = re.compile(r"claude|sonnet|opus|anthropic", re.I)
        for path in text_files():
            with self.subTest(path.relative_to(PACKAGE).as_posix()):
                self.assertIsNone(forbidden.search(path.read_text(encoding="utf-8")))

    def test_readme_hash_table_is_self_consistent(self):
        readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| ([^|]+) \| ([0-9a-f]{64}) \| ([0-9a-f]{64}) \|$", readme, re.M)
        self.assertEqual(len(rows), 21)
        for relative, _original, derived in rows:
            self.assertEqual(len(derived), 64, relative)
            if relative == "README.md":
                continue
            path = PACKAGE / relative
            self.assertTrue(path.is_file(), relative)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), derived, relative)

    def test_lean_results_and_sources_are_complete_and_axioms_are_exact(self):
        results = sorted((PACKAGE / "lean" / "results").glob("*.out"))
        self.assertEqual(len(results), 32)
        source_lines = (PACKAGE / "lean" / "lean-sources.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(source_lines), 33)
        self.assertEqual(source_lines[0], "arxiv,repository,commit,path,sha256")
        source_rows = [line.split(",", 4) for line in source_lines[1:]]
        self.assertEqual(len({tuple(row[1:4]) for row in source_rows}), len(source_rows))
        legacy = next(row for row in source_rows if row[0] == "2102.03576")
        self.assertEqual(legacy[1], "formal-papers-2021")
        self.assertTrue(legacy[2].startswith("004978f6"))
        self.assertEqual(legacy[3], "Intertwiner.lean")
        for arxiv, _repository, _commit, path, _sha256 in source_rows:
            if arxiv != "2102.03576":
                self.assertIn("arxiv_" + arxiv.replace(".", "_"), path)
        joined = "\n".join(p.read_text(encoding="utf-8") for p in results)
        self.assertEqual(len(re.findall(r"depends on axioms:\s*\[\s*propext\s*,\s*Classical\.choice\s*,\s*Quot\.sound\s*\]", joined)), 184)
        self.assertNotRegex(joined, r"depends on axioms:\s*\[(?!\s*propext\s*,\s*Classical\.choice\s*,\s*Quot\.sound\s*\])")

    def test_all_100_rows_have_a_snapshot_readme_pin(self):
        with (PACKAGE / "rows" / "pins.csv").open(encoding="utf-8", newline="") as stream:
            pins = list(__import__("csv").DictReader(stream))
        final = [json.loads(line)["arxiv"] for line in (PACKAGE / "rows" / "final.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(pins), 100)
        self.assertEqual([row["arxiv"] for row in pins], final)
        for row in pins:
            with self.subTest(row=row["arxiv"]):
                self.assertRegex(row["repository"], r"^formal-papers(?:-\d{4})?$")
                self.assertRegex(row["snapshot_commit"], r"^[0-9a-f]{40}$")
            self.assertTrue(row["path"].endswith("README.md"), row["arxiv"])

    def test_sample_pins_record_snapshot_and_pinned_commits_and_removed_rows(self):
        import csv

        with (PACKAGE / "rows" / "pins.csv").open(encoding="utf-8", newline="") as stream:
            pins = list(csv.DictReader(stream))
        self.assertEqual(
            list(pins[0]),
            ["arxiv", "repository", "snapshot_commit", "pinned_commit", "path", "same_bytes", "removed_in", "changed_commits", "status"],
        )
        self.assertEqual(len(pins), 100)
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{40}", row["snapshot_commit"]) for row in pins))
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{40}", row["pinned_commit"]) for row in pins))
        removed = {row["arxiv"]: row for row in pins if row["removed_in"]}
        self.assertEqual(set(removed), {"2606.27041", "2610.16323"})
        for row in removed.values():
            self.assertEqual(row["snapshot_commit"], row["pinned_commit"])
            self.assertEqual(row["same_bytes"], "yes")
            self.assertTrue(row["status"].startswith("removed upstream 2026-12-09"))
            self.assertIn("b2d9128b4da902729bf0aec3df36784667cc8305", row["changed_commits"])
        changed = {row["arxiv"]: row for row in pins if row["changed_commits"] and not row["removed_in"]}
        self.assertEqual(set(changed), {"2302.07151", "2304.04847", "2307.00587", "2307.05352", "2307.14365", "2308.07786", "2308.08422", "2310.06610", "2310.08406"})
        self.assertTrue(all(row["status"] == "README link path edited upstream 2026-12-08 (09f408b0); statement files unchanged" for row in changed.values()))
        self.assertTrue(all("09f408b0d6873cef9935e7c48e509897f2ad6c49" in row["changed_commits"] for row in changed.values()))
        for arxiv in ("2412.19174", "2412.20604", "2609.38417", "2610.00738"):
            row = next(item for item in pins if item["arxiv"] == arxiv)
            self.assertTrue(row["path"].startswith(f"arxiv/{arxiv}/"))
            self.assertNotEqual(row["path"], "README.md")

    def test_named_items_table_and_rerunner_are_present(self):
        import csv

        with (PACKAGE / "rows" / "named-items.csv").open(encoding="utf-8", newline="") as stream:
            named = list(csv.DictReader(stream))
        self.assertEqual(len(named), 39)
        self.assertEqual(list(named[0]), ["arxiv", "repository", "read_commit", "scope", "status"])
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{40}", row["read_commit"]) for row in named))
        self.assertTrue(all(row["scope"].startswith(f"arxiv/{row['arxiv']}/") for row in named))
        self.assertEqual(next(row["status"] for row in named if row["arxiv"] == "2211.06645"), "changed upstream 2026-12-09 (5f521154), already the subject of the metadata item")
        runner = (PACKAGE / "rows" / "check_pins.py").read_text(encoding="utf-8")
        self.assertIn("--named", runner)
        self.assertIn("same_bytes", runner)
        self.assertIn("removed upstream", runner)
        self.assertIn("changed files:", runner)

    def test_public_reader_control_excludes_the_key_and_planted_text(self):
        control = PACKAGE / "control"
        self.assertFalse((control / "key.json").exists())
        texts = "\n".join(p.read_text(encoding="utf-8") for p in control.rglob("*") if p.is_file())
        self.assertNotIn("CONTROL TEXT WRITTEN FOR THIS TEST", texts)
        self.assertIn("21 caught, 1 caught as", texts)

    def test_metadata_sweep_expectations_are_reproducible_offline(self):
        result = run(["-I", "-B", str(PACKAGE / "metadata-sweep" / "sweep.py"), "--expect-only"], ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("3 version faults, 1 withdrawal, 15 DOI rows", result.stdout)

    def test_scripts_with_crlf_line_endings_are_marked_so_git_keeps_their_bytes(self):
        crlf = sorted(p.name for p in (PACKAGE / "scripts").glob("*.py") if bytes([13, 10]) in p.read_bytes())
        attrs = (PACKAGE / ".gitattributes").read_text(encoding="utf-8") if crlf else ""
        marked = sorted(Path(line.split()[0]).name for line in attrs.splitlines() if line and not line.startswith("#") and line.split()[0] != "*")
        self.assertEqual(crlf, marked)

    def test_every_script_is_standard_library_only_and_never_touches_files_or_the_network(self):
        for path in sorted((PACKAGE / "scripts").glob("*.py")):
            source = path.read_text(encoding="utf-8")
            imported = {line.split()[1].split(".")[0] for line in source.splitlines() if line.startswith(("import ", "from "))}
            with self.subTest(path.name):
                self.assertLessEqual(imported, ALLOWED_IMPORTS)
                for needle in FORBIDDEN_IN_SCRIPTS:
                    self.assertNotIn(needle, source)

    def test_the_ledger_pins_every_period_repository_it_cites_and_keeps_only_recorded_lean_results(self):
        ledger = (PACKAGE / "lean" / "LEDGER.md").read_text(encoding="utf-8")
        for year in re.findall(r"formal-papers-(\d{4}) at `", ledger):
            self.assertRegex(ledger, rf"\| \[google-deepmind/formal-papers-{year}\]\(https://github.com/google-deepmind/formal-papers-{year}/tree/[0-9a-f]{{40}}\)")
        self.assertIn("formal-papers-2024", ledger)
        lean_files = sorted(p.relative_to(PACKAGE).as_posix() for p in PACKAGE.rglob("*.lean"))
        self.assertEqual(len(lean_files), 32)
        self.assertEqual(
            lean_files,
            [f"lean/results/{p.stem}.lean" for p in sorted((PACKAGE / "lean" / "results").glob("*.out"))],
        )
        fidelity = sorted(p.stem for p in (PACKAGE / "fidelity").glob("*.md"))
        self.assertEqual(len(fidelity), 14)
        for rid in fidelity:
            self.assertIn(f"arXiv {rid}", ledger)


if __name__ == "__main__":
    unittest.main()

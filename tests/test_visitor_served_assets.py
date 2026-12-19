"""The board front end has one source: visitor/. The published copy is that source plus one mechanical stamp."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("build_visitor_manifest", ROOT / "scripts" / "build_visitor_manifest.py")
manifest_tool = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(manifest_tool)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class VisitorServedAssetsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = json.loads((ROOT / manifest_tool.MANIFEST).read_text(encoding="utf-8"))
        cls.served = manifest_tool.expected_served(ROOT)

    def test_committed_manifest_is_what_the_tree_produces(self) -> None:
        provenance = self.manifest["import_provenance"]
        rebuilt = manifest_tool.build(ROOT, self.manifest["engine_pin"], provenance)[0]
        self.assertEqual(rebuilt, self.manifest)
        self.assertEqual((ROOT / manifest_tool.MANIFEST).read_bytes(), manifest_tool._render(rebuilt))

    def test_stamp_is_the_only_difference_between_source_and_served_bytes(self) -> None:
        provenance = self.manifest["import_provenance"]["served_sha256"]
        changed = {item["path"] for item in self.manifest["changes_since_import"]}
        self.assertEqual(set(self.served), set(provenance))
        self.assertEqual(len(provenance), 33)
        for name, data in self.served.items():
            with self.subTest(name=name):
                source = (ROOT / name).read_bytes()
                self.assertEqual(manifest_tool.to_source(data), source, "strip(served) must give the source bytes")
                self.assertNotRegex(source, rb"\?v=[0-9a-f]{40}-[0-9a-f]{16}", "source holds the placeholder, never a stamp")
                if name not in changed:
                    self.assertEqual(_sha(data), provenance[name], "stamp(source) must reproduce the imported served file")

    def test_changes_since_import_are_exactly_the_files_that_differ_from_the_import(self) -> None:
        provenance = self.manifest["import_provenance"]
        differ = {name for name, data in self.served.items() if _sha(data) != provenance["served_sha256"][name]}
        entries = {item["path"]: item for item in self.manifest["changes_since_import"]}
        self.assertEqual(set(entries), differ)
        edited = {name for name, item in entries.items() if item["kind"] == "edited"}
        self.assertEqual(edited, {"visitor/pyodide-engine.js", "visitor/pyodide-worker.js", "visitor/workbench.js"})
        for name, item in entries.items():
            with self.subTest(name=name):
                self.assertEqual(item["imported_served_sha256"], provenance["served_sha256"][name])
                self.assertEqual(item["served_sha256"], _sha(self.served[name]))
                self.assertTrue(item["note"])
                same_source = _sha((ROOT / name).read_bytes()) == provenance["source_sha256"][name]
                self.assertEqual(item["kind"] == "restamped", same_source)

    def test_every_imported_file_has_its_imported_source_hash_recorded(self) -> None:
        provenance = self.manifest["import_provenance"]
        self.assertEqual(set(provenance["source_sha256"]), set(provenance["served_sha256"]))

    def test_the_live_comparison_is_not_part_of_the_per_commit_gate(self) -> None:
        gate = (ROOT / "scripts" / "check_all.py").read_text(encoding="utf-8")
        self.assertIn("build_visitor_manifest.py", gate)
        self.assertNotIn("--compare-live", gate)
        self.assertNotIn("--compare-site-root", gate)

    def test_import_is_recorded_with_its_site_commit(self) -> None:
        provenance = self.manifest["import_provenance"]
        self.assertRegex(provenance["site_commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(provenance["site_repository"], "DarthCeltic/DarthCeltic.github.io")
        changed = {item["path"] for item in self.manifest["changes_since_import"]}
        for item in self.manifest["served"]:
            if item["path"] not in changed:
                self.assertEqual(item["served_sha256"], provenance["served_sha256"][item["path"]])

    def test_engine_pin_matches_the_file_that_loads_the_engine(self) -> None:
        pin = self.manifest["engine_pin"]
        self.assertRegex(pin, r"^[0-9a-f]{40}$")
        self.assertEqual(self.manifest["engine_pin_files"], ["visitor/pyodide-engine.js"])
        literal = manifest_tool.ENGINE_PIN_LITERAL.search((ROOT / "visitor/pyodide-engine.js").read_bytes())
        self.assertIsNotNone(literal)
        self.assertEqual(literal.group(1).decode("ascii"), pin)

    def test_engine_pin_is_an_ancestor_of_this_checkout(self) -> None:
        outcome = manifest_tool.check_pin_ancestry(ROOT, self.manifest["engine_pin"])
        if outcome == "unavailable":
            if os.environ.get("MATHCASE_REQUIRE_FULL_HISTORY"):
                self.fail("the engine pin cannot be checked here: the job that sets MATHCASE_REQUIRE_FULL_HISTORY "
                          "needs a checkout with full history")
            self.skipTest("needs full history: engine pin revision")
        self.assertEqual(outcome, "ok")

    def test_no_file_in_visitor_is_unaccounted_for(self) -> None:
        tracked = {name for name in manifest_tool._tracked_visitor(ROOT)}
        listed = {item["path"] for item in self.manifest["served"]} | set(self.manifest["repository_only"]) | {manifest_tool.MANIFEST}
        self.assertEqual(tracked, listed)

    def test_every_local_reference_in_a_served_page_resolves(self) -> None:
        reference = re.compile(r"""(?:src|href)=["']([^"'#?]+)""")
        known = set(self.served) | {item["path"] for item in self.manifest["site_owned_outside_visitor"]} | {
            item["path"] for item in self.manifest["repository_assets"]}
        for name in sorted(self.served):
            if not name.endswith(".html"):
                continue
            page = self.served[name].decode("utf-8")
            for target in reference.findall(page):
                if target.startswith(("http:", "https:", "mailto:", "data:", "/")) or target.endswith("/") or target.endswith(".html") and target.startswith(".."):
                    continue
                key = manifest_tool._resolve(name, target)
                with self.subTest(page=name, target=target):
                    self.assertIn(key, known)

    def test_site_owned_files_are_presentation_only_and_listed(self) -> None:
        owned = {item["path"]: item for item in self.manifest["site_owned_outside_visitor"]}
        self.assertEqual(set(owned), {"board-view.js", "board-view.css"})
        for item in owned.values():
            self.assertTrue(item["kind"].startswith("presentation only"))
            self.assertEqual(item["sha256"], self.manifest["import_provenance"]["site_owned_sha256"][item["path"]])


class BoardLoaderModulesTests(unittest.TestCase):
    """The browser loads a fixed list of Python modules; that list must match the repository."""

    LIST = re.compile(r"""["'](mathcase/[A-Za-z0-9_/]+\.py)["']""")
    # The Python the board runs is what the worker imports; no other served file starts Python.
    WORKER_IMPORT = re.compile(r"from (mathcase(?:\.[a-z_0-9]+)+) import")

    @classmethod
    def setUpClass(cls) -> None:
        cls.lists = {name: cls.LIST.findall((ROOT / name).read_text(encoding="utf-8"))
                     for name in ("visitor/pyodide-engine.js", "visitor/pyodide-worker.js")}
        tracked = subprocess.run(["git", "ls-files", "-z", "mathcase"], cwd=ROOT, capture_output=True, check=True).stdout
        cls.tracked = {name for name in tracked.decode("utf-8").split("\0") if name}

    def test_the_engine_and_the_worker_name_the_same_modules_in_the_same_order(self) -> None:
        engine, worker = self.lists["visitor/pyodide-engine.js"], self.lists["visitor/pyodide-worker.js"]
        self.assertGreater(len(engine), 40)
        self.assertEqual(engine, worker)
        self.assertEqual(len(engine), len(set(engine)))

    def test_every_named_module_is_in_the_repository_at_head(self) -> None:
        for name in self.lists["visitor/pyodide-worker.js"]:
            with self.subTest(module=name):
                self.assertIn(name, self.tracked)
                self.assertTrue((ROOT / name).is_file())

    def test_the_removed_lean_revision_module_is_not_named(self) -> None:
        for names in self.lists.values():
            self.assertNotIn("mathcase/connect/lean_revision.py", names)

    def test_the_worker_hash_the_engine_expects_is_the_hash_of_the_worker(self) -> None:
        engine = (ROOT / "visitor/pyodide-engine.js").read_text(encoding="utf-8")
        literal = re.search(r'WORKER_EXPECTED_SHA256\s*=\s*"([0-9a-f]{64})"', engine)
        self.assertIsNotNone(literal)
        self.assertEqual(literal.group(1), _sha((ROOT / "visitor/pyodide-worker.js").read_bytes()))

    def _entry_points(self) -> tuple[str, ...]:
        worker = (ROOT / "visitor/pyodide-worker.js").read_text(encoding="utf-8")
        return tuple(sorted(set(self.WORKER_IMPORT.findall(worker))))

    def test_only_the_worker_starts_python_and_its_entry_points_are_the_pipeline_catalog_and_projection(self) -> None:
        self.assertEqual(self._entry_points(), ("mathcase.connect.catalog", "mathcase.connect.pipeline", "mathcase.connect.projection"))
        for name in manifest_tool._served_files(ROOT):
            if name in ("visitor/pyodide-worker.js", "visitor/pyodide-engine.js") or not name.endswith((".js", ".html")):
                continue
            text = (ROOT / name).read_text(encoding="utf-8")
            with self.subTest(name=name):
                self.assertNotRegex(text, r"runPython|loadPyodide|pyodide\.FS")

    def _static_closure(self) -> set[str]:
        """Files of every mathcase module the entry points import, directly or through other modules."""
        def module_file(module: str) -> Path | None:
            plain = ROOT / (module.replace(".", "/") + ".py")
            package = ROOT / module.replace(".", "/") / "__init__.py"
            return plain if plain.is_file() else package if package.is_file() else None

        def imported(path: Path) -> set[str]:
            found: set[str] = set()
            package = list(path.relative_to(ROOT).with_suffix("").parts)
            if path.name != "__init__.py":
                package = package[:-1]
            else:
                package = package[:-1]
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    found.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    base = node.module or ""
                    if node.level:
                        head = package[: len(package) - (node.level - 1)]
                        base = ".".join(head + ([node.module] if node.module else []))
                    found.add(base)
                    found.update(base + "." + alias.name for alias in node.names)
            return {name for name in found if name.split(".")[0] == "mathcase"}

        seen: set[str] = set()
        pending = list(self._entry_points())
        while pending:
            module = pending.pop()
            path = module_file(module)
            if path is None or module in seen:
                continue
            seen.add(module)
            parts = module.split(".")
            pending.extend(".".join(parts[:index]) for index in range(1, len(parts)))
            pending.extend(imported(path))
        return {module_file(module).relative_to(ROOT).as_posix() for module in seen}  # type: ignore[union-attr]

    def test_the_loader_names_every_module_the_pipeline_imports(self) -> None:
        needed = self._static_closure()
        self.assertGreater(len(needed), 30)
        self.assertEqual(sorted(needed - set(self.lists["visitor/pyodide-worker.js"])), [])

    def test_the_loader_names_nothing_the_pipeline_does_not_reach(self) -> None:
        """A browser should not download server code it never runs."""
        self.assertEqual(sorted(set(self.lists["visitor/pyodide-worker.js"]) - self._static_closure()), [])

    DATA = re.compile(r"""["']((?:reproduction|config|research)/[A-Za-z0-9_./-]+\.json)["']""")

    def test_the_engine_and_the_worker_name_the_same_data_files_and_they_exist(self) -> None:
        lists = {name: self.DATA.findall((ROOT / name).read_text(encoding="utf-8"))
                 for name in ("visitor/pyodide-engine.js", "visitor/pyodide-worker.js")}
        self.assertEqual(lists["visitor/pyodide-engine.js"], lists["visitor/pyodide-worker.js"])
        self.assertEqual(len(lists["visitor/pyodide-worker.js"]), 5)
        for name in lists["visitor/pyodide-worker.js"]:
            with self.subTest(data=name):
                self.assertTrue((ROOT / name).is_file())
                self.assertIn(name, subprocess.run(["git", "ls-files", name], cwd=ROOT, capture_output=True,
                                                   text=True, check=True).stdout.split())

    # Records every .json file the program opens, relative to its working directory. Both sides are resolved
    # first, so a short Windows form of the temporary folder and its long form name the same file.
    OPEN_RECORDER = (
        "import sys, os, json, re\n"
        "sys.path.insert(0, '.')\n"
        "attempted = set()\n"
        "def hook(event, args):\n"
        "    if event == 'open' and isinstance(args[0], (str, os.PathLike)):\n"
        "        name = os.fspath(args[0])\n"
        "        if name.endswith('.json'):\n"
        "            try:\n"
        "                attempted.add(os.path.relpath(os.path.realpath(name), os.path.realpath(os.getcwd())).replace(os.sep, '/'))\n"
        "            except ValueError:\n"
        "                pass\n"
        "sys.addaudithook(hook)\n"
    )

    def test_a_json_file_outside_the_named_list_is_reported_by_the_recorder(self) -> None:
        """The check above must still fail when something opens a file that the browser is not given."""
        program = self.OPEN_RECORDER + (
            "open('not-in-the-list.json', 'w').close()\n"
            "print('LOADER_RUN_OK ' + json.dumps(sorted(attempted)))\n"
        )
        with tempfile.TemporaryDirectory() as raw:
            done = subprocess.run([sys.executable, "-I", "-B", "-c", program], cwd=raw, capture_output=True, text=True,
                                  env={"PYTHONIOENCODING": "utf-8", **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if "SYSTEMROOT" in os.environ else {})})
        self.assertEqual(done.returncode, 0, done.stderr[-1500:])
        marker = next(line for line in done.stdout.splitlines() if line.startswith("LOADER_RUN_OK "))
        attempted = set(json.loads(marker[len("LOADER_RUN_OK "):]))
        data = self.DATA.findall((ROOT / "visitor/pyodide-worker.js").read_text(encoding="utf-8"))
        self.assertEqual(sorted(attempted), ["not-in-the-list.json"])
        self.assertEqual(sorted(attempted - set(data)), ["not-in-the-list.json"])

    def test_the_pipeline_runs_from_only_the_named_files(self) -> None:
        """Copy only the named files and the named data files, then run the browser's own entry calls there.

        Besides the pipeline itself this runs the case search and the question guidance on real questions and
        asserts that nothing says a pinned file is unavailable and that no short question is turned away with the
        500-character message (which is what a missing data file used to cause on the live board).
        """
        worker = (ROOT / "visitor/pyodide-worker.js").read_text(encoding="utf-8")
        data = self.DATA.findall(worker)
        self.assertGreaterEqual(len(data), 3)
        program = (
            self.OPEN_RECORDER +
            "from mathcase.connect.pipeline import start_pipeline, continue_pipeline\n"
            "from mathcase.connect.catalog import replay, find_case\n"
            "from mathcase.connect.projection import ConnectRefusal\n"
            "out = start_pipeline('What is 2 + 2?')\n"
            "assert out['contract'] == 'mathcase-connect-v1', out\n"
            "assert out['data']['pipeline'] and out['data']['next_actions'], list(out['data'])\n"
            "questions = ['Is the Ramsey number R(6,6) at least 102?', 'Show that the square root of 2 is irrational',\n"
            "             'Is every even number the sum of two primes?', 'Find the midpoint of (1,2) and (3,6)',\n"
            "             'Is 1/2 + 1/3 = 5/6?', 'Tell me something about triangles']\n"
            "for question in questions:\n"
            "    found = find_case(question)\n"
            "    started = start_pipeline(question)\n"
            "    guidance = started['data']['question_guidance']\n"
            "    text = json.dumps([found, started])\n"
            "    assert not re.search(r'[A-Z_]+_UNAVAILABLE', text), (question, re.findall(r'[A-Z_]+_UNAVAILABLE', text))\n"
            "    assert 'at most 500 characters' not in text and 'QUESTION_OUTSIDE_DISCOVERY_LIMIT' not in text, question\n"
            "    assert guidance['status'] != 'QUESTION_OUTSIDE_DISCOVERY_LIMIT', (question, guidance)\n"
            "print('LOADER_RUN_OK ' + json.dumps(sorted(attempted)))\n"
        )
        with tempfile.TemporaryDirectory() as raw:
            target = Path(raw)
            for name in [*self.lists["visitor/pyodide-worker.js"], *data]:
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target / name)
            # in the order listed: every named source compiles, one after another
            for name in self.lists["visitor/pyodide-worker.js"]:
                compile((target / name).read_text(encoding="utf-8"), name, "exec")
            done = subprocess.run([sys.executable, "-I", "-B", "-c", program], cwd=target, capture_output=True, text=True,
                                  env={"PYTHONIOENCODING": "utf-8", **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if "SYSTEMROOT" in os.environ else {})})
        self.assertEqual(done.returncode, 0, done.stderr[-1500:])
        marker = next(line for line in done.stdout.splitlines() if line.startswith("LOADER_RUN_OK "))
        attempted = set(json.loads(marker[len("LOADER_RUN_OK "):]))
        # every JSON file the code tried to read is one the browser is given
        self.assertEqual(sorted(attempted - set(data)), [])


class PinAncestryTests(unittest.TestCase):
    """check_pin_ancestry in throwaway repositories shaped like the hosted checkouts.

    A shallow checkout can prove that the pin is an ancestor but not that it is not one, so
    only a full repository answers 'not-ancestor'."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.origin = self.base / "origin"
        self.origin.mkdir()
        self.git(self.origin, "init", "-q", "-b", "main")
        self.git(self.origin, "config", "uploadpack.allowAnySHA1InWant", "true")
        self.git(self.origin, "config", "user.name", "Test")
        self.git(self.origin, "config", "user.email", "test@example.invalid")
        self.pin = self.commit("pin")                       # the revision the pin names
        self.commit("second")
        self.main_tip = self.commit("third")
        self.git(self.origin, "checkout", "-q", "-b", "side", self.pin)
        self.side = self.commit("on a side branch only")    # not an ancestor of main
        self.git(self.origin, "checkout", "-q", "-b", "topic", "main")
        topic = self.commit("topic work")
        self.git(self.origin, "checkout", "-q", "main")
        self.git(self.origin, "merge", "-q", "--no-ff", "-m", "merge ref", "topic")   # first parent is main
        self.merge = self.git(self.origin, "rev-parse", "HEAD")
        self.assertEqual(self.git(self.origin, "rev-parse", self.merge + "^1"), self.main_tip)
        self.assertNotEqual(topic, self.merge)
        self.git(self.origin, "update-ref", "refs/pull/1/merge", self.merge)
        self.url = self.origin.as_uri()

    def git(self, cwd: Path, *args: str) -> str:
        done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def commit(self, name: str) -> str:
        (self.origin / (name.replace(" ", "-") + ".txt")).write_text(name + "\n", encoding="utf-8")
        self.git(self.origin, "add", "-A")
        self.git(self.origin, "commit", "-q", "-m", name)
        return self.git(self.origin, "rev-parse", "HEAD")

    def runner_checkout(self, name: str, *fetch_pins: str, depth: int | None = 1) -> Path:
        """What actions/checkout does for a pull request (the merge ref), then the workflow's fetch line."""
        work = self.base / name
        work.mkdir()
        self.git(work, "init", "-q")
        self.git(work, "remote", "add", "origin", self.url)
        depth_args = ["--depth=" + str(depth)] if depth else []
        self.git(work, "fetch", "--no-tags", *depth_args, "origin", "+refs/pull/1/merge:refs/remotes/pull/1/merge")
        self.git(work, "checkout", "-q", "--detach", "refs/remotes/pull/1/merge")
        if fetch_pins:
            self.git(work, "fetch", "--no-tags", "--depth=1", "origin", *fetch_pins)
        return work

    def test_a_full_checkout_where_the_pin_is_an_ancestor_is_ok(self) -> None:
        work = self.runner_checkout("full-ok", depth=None)
        self.assertEqual(self.git(work, "rev-parse", "--is-shallow-repository"), "false")
        self.assertEqual(manifest_tool.check_pin_ancestry(work, self.pin), "ok")

    def test_a_full_checkout_where_the_pin_is_not_an_ancestor_is_not_ancestor(self) -> None:
        work = self.runner_checkout("full-no", depth=None)
        self.git(work, "fetch", "--no-tags", "origin", self.side)
        self.assertEqual(manifest_tool.check_pin_ancestry(work, self.side), "not-ancestor")

    def test_a_depth_one_checkout_with_the_pin_fetched_at_depth_one_is_unavailable(self) -> None:
        work = self.runner_checkout("shallow-pin", self.pin)
        self.assertEqual(self.git(work, "rev-parse", "--is-shallow-repository"), "true")
        self.git(work, "cat-file", "-e", self.pin + "^{commit}")        # the object is there: the old code asked git
        self.assertEqual(manifest_tool.check_pin_ancestry(work, self.pin), "unavailable")

    def test_a_depth_one_checkout_without_the_pin_is_unavailable(self) -> None:
        work = self.runner_checkout("shallow-nopin")
        self.assertEqual(manifest_tool.check_pin_ancestry(work, self.pin), "unavailable")

    def test_a_shallow_checkout_that_can_see_the_pin_in_its_history_is_ok(self) -> None:
        work = self.runner_checkout("shallow-deep", depth=10)
        self.assertEqual(self.git(work, "rev-parse", "--is-shallow-repository"), "false")  # the whole history fits
        self.assertEqual(manifest_tool.check_pin_ancestry(work, self.pin), "ok")
        work = self.runner_checkout("shallow-cut", depth=3)
        self.assertEqual(self.git(work, "rev-parse", "--is-shallow-repository"), "true")
        self.git(work, "fetch", "--no-tags", "--depth=3", "origin", self.main_tip)
        self.assertEqual(manifest_tool.check_pin_ancestry(work, self.main_tip), "ok")   # a yes from a shallow one stays ok

    def test_the_workflow_runs_the_check_on_full_history_and_does_not_fetch_the_pin_at_depth_one(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        pin = json.loads((ROOT / "visitor" / "SERVED-ASSETS.json").read_text(encoding="utf-8"))["engine_pin"]
        self.assertNotIn(pin, workflow)
        job = workflow.split("  engine-pin:\n", 1)[1].split("\n  lean:\n", 1)[0]
        self.assertIn("fetch-depth: 0", job)
        self.assertIn("MATHCASE_REQUIRE_FULL_HISTORY", job)

    def test_the_required_history_variable_turns_a_skip_into_a_failure(self) -> None:
        code = ("import unittest; import tests.test_visitor_served_assets as t; "
                "t.manifest_tool.check_pin_ancestry = lambda root, pin: 'unavailable'; "
                "r = unittest.TextTestRunner(verbosity=0).run(unittest.defaultTestLoader.loadTestsFromName("
                "'tests.test_visitor_served_assets.VisitorServedAssetsTests.test_engine_pin_is_an_ancestor_of_this_checkout')); "
                "print('RESULT', len(r.failures), len(r.skipped))")
        env = {key: value for key, value in os.environ.items() if key != "MATHCASE_REQUIRE_FULL_HISTORY"}
        done = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True, text=True,
                              env={**env, "MATHCASE_REQUIRE_FULL_HISTORY": "1"})
        self.assertIn("RESULT 1 0", done.stdout + done.stderr)
        done = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True, text=True, env=env)
        self.assertIn("RESULT 0 1", done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()

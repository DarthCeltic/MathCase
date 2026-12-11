from __future__ import annotations
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, unittest
from html.parser import HTMLParser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from verify_ramsey_r55_public_bundle import validate
from verify_trufflehog_history_exceptions import verify_scan_bytes


class _ButtonTextParser(HTMLParser):
    def __init__(self, ids):
        super().__init__()
        self.ids = set(ids)
        self.current = None
        self.text = {button_id: [] for button_id in self.ids}

    def handle_starttag(self, tag, attrs):
        if tag != 'button':
            return
        button_id = dict(attrs).get('id')
        if button_id in self.ids:
            self.current = button_id

    def handle_endtag(self, tag):
        if tag == 'button':
            self.current = None

    def handle_data(self, data):
        if self.current is not None:
            self.text[self.current].append(data)


class PublicReleaseArtifactTests(unittest.TestCase):
    def test_static_visitor_case_index_is_bound_to_registry(self):
        registry_path = ROOT / "reproduction" / "CASE_REGISTRY.json"
        index_path = ROOT / "visitor" / "case-index.js"
        raw = registry_path.read_bytes()
        text = index_path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("window.MathCaseRegistryIndex = "))
        payload = json.loads(text.split(" = ", 1)[1].rstrip(";\n"))
        registry = json.loads(raw.decode("utf-8"))
        from mathcase.connect.registered_replay import is_live
        self.assertEqual(payload["schema"], "mathcase-visitor-case-index-v1")
        self.assertEqual(payload["registry_schema"], registry["schema"])
        self.assertEqual(payload["source_revision"], registry["source_revision"])
        self.assertEqual(payload["registry_sha256"], hashlib.sha256(raw).hexdigest())
        from build_visitor_case_index import CONNECTOR_CASES
        self.assertEqual(len(payload["entries"]), len(registry["entries"]) + len(CONNECTOR_CASES))
        self.assertEqual({row["id"] for row in payload["entries"]},
                         {row["id"] for row in registry["entries"]} | set(CONNECTOR_CASES))
        expected_live = {
            row["id"] for row in registry["entries"]
            if is_live(row["id"]) and row["status"] == "runnable"
        }
        expected_live |= set(CONNECTOR_CASES)
        actual_live = {row["id"] for row in payload["entries"] if row["live_checker"]}
        self.assertEqual(actual_live, expected_live)
        connector_rows = {row["id"]: row for row in payload["entries"] if row.get("kind") == "connector-only"}
        self.assertEqual(set(connector_rows), set(CONNECTOR_CASES))
        for row in connector_rows.values():
            self.assertTrue(row["example_input"])
            self.assertIn("mathcase_case_cli.py check", row["cli_command"])

        rows = {row["id"]: row for row in payload["entries"]}
        for row in rows.values():
            self.assertIn(row["claim_class"], {"lean_kernel_checked", "bounded_computation"})
            self.assertIn(row["check_class"], {"independently_recomputed", "historical_saved_receipt"})
        self.assertEqual(rows["anthropic-nc-eval-one-line-v1"]["claim_class"], "bounded_computation")
        self.assertEqual(rows["anthropic-nc-eval-one-line-v1"]["check_class"], "historical_saved_receipt")
        self.assertEqual(
            rows["ising-cubic-k6-n28-census-v1"]["source_url"],
            "https://github.com/DarthCeltic/MathCase/tree/"
            "839fdde23132312bf064f407a1caea774bf77b74/"
            "reproduction/ising-cubic-k6-n28-census-v1",
        )
        self.assertEqual(
            rows["ising-cycle-chain-k6-v1"]["source_url"],
            "https://github.com/DarthCeltic/MathCase/tree/"
            "28d1edcc88061b1883f978fdbceb230ad996cdb5/"
            "reproduction/ising-cycle-chain-k6-v1",
        )

    def test_every_visitor_source_url_resolves_at_its_pinned_git_revision(self):
        index_path = ROOT / "visitor" / "case-index.js"
        payload = json.loads(index_path.read_text(encoding="utf-8").split(" = ", 1)[1].rstrip(";\n"))
        git_env = os.environ.copy()
        for key in tuple(git_env):
            if key == "GIT_CONFIG_COUNT" or key.startswith("GIT_CONFIG_KEY_") or key.startswith("GIT_CONFIG_VALUE_"):
                git_env.pop(key, None)
        shallow = subprocess.run(
            ["git", "rev-parse", "--is-shallow-repository"],
            cwd=ROOT,
            env=git_env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(shallow.returncode, 0, shallow.stderr)
        is_shallow = shallow.stdout.strip().lower() == "true"
        pattern = re.compile(
            r"^https://github\.com/DarthCeltic/MathCase/(?:tree|blob)/([^/]+)/(.+)$"
        )
        for row in payload["entries"]:
            with self.subTest(case_id=row["id"], source_url=row.get("source_url")):
                match = pattern.fullmatch(row.get("source_url", ""))
                self.assertIsNotNone(match, row.get("source_url"))
                revision, relative = match.groups()
                if revision == "formal-papers-audit-v1":
                    self.assertTrue((ROOT / relative).exists(), relative)
                    continue
                revision_check = subprocess.run(
                    ["git", "cat-file", "-e", f"{revision}^{{commit}}"],
                    cwd=ROOT,
                    env=git_env,
                    capture_output=True,
                    text=True,
                )
                if revision_check.returncode != 0 and is_shallow:
                    self.skipTest(f"needs full history: pinned visitor source revision {revision}")
                self.assertEqual(revision_check.returncode, 0, revision_check.stderr)
                resolved = subprocess.run(
                    ["git", "cat-file", "-e", f"{revision}:{relative}"],
                    cwd=ROOT,
                    env=git_env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(resolved.returncode, 0, resolved.stderr)

    def test_ramsey_bundle_bindings(self):
        result=validate(ROOT/'reproduction/ramsey-r55-lean-v1')
        self.assertEqual(result['sources'],29)
        self.assertEqual(result['chunk_receipts'],27)
        self.assertTrue(result['candidate_only'])

    def test_ramsey_bundle_rejects_changed_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'bundle'
            shutil.copytree(ROOT/'reproduction/ramsey-r55-lean-v1',target)
            source=target/'MathCase/Ramsey/R55/FoundationV4.lean'
            source.write_bytes(source.read_bytes()+b'\n-- mutation\n')
            with self.assertRaisesRegex(ValueError,'source binding mismatch'):
                validate(target)

    def test_workbench_labels_match_public_readme(self):
        html=(ROOT/'visitor'/'index.html').read_text(encoding='utf-8')
        readme=(ROOT/'README.md').read_text(encoding='utf-8')
        parser = _ButtonTextParser(('export-case', 'import-receipt'))
        parser.feed(html)
        buttons = {key: ''.join(value).strip() for key, value in parser.text.items()}
        self.assertEqual(buttons['export-case'], 'Save the whole claim')
        self.assertEqual(buttons['import-receipt'], 'Load checker receipt')
        for label in ('Save the whole claim', 'Load checker receipt'):
            self.assertIn(label, html)
            self.assertIn(label, readme)
        self.assertIn('id="import-catalog-receipt"', html)
        self.assertIn('id="catalog-receipt-panel"', html)
        self.assertIn('static board does not silently recompute', html)
        self.assertNotIn('Export full case', html)
        self.assertNotIn('Import checker receipt', html)

        button_only_drift = html.replace(
            'id="export-case" type="button">Save the whole claim',
            'id="export-case" type="button">Save draft',
        )
        drift_parser = _ButtonTextParser(('export-case',))
        drift_parser.feed(button_only_drift)
        self.assertNotEqual(''.join(drift_parser.text['export-case']).strip(),
                            'Save the whole claim')

    def _finding(self, raw, line=602, verified=False):
        return {'DetectorName':'URI','DetectorType':17,'Verified':verified,'Raw':raw,'SourceMetadata':{'Data':{'Git':{'commit':'historical-test-commit','file':'fixture_test.go','line':line}}}}

    def test_history_exception_requires_exact_two_findings(self):
        expected=[]
        for raw,line in [('fixture-value-a',602),('fixture-value-b',242)]:
            expected.append({'detector_name':'URI','detector_type':17,'verified':False,'git_commit':'historical-test-commit','file':'fixture_test.go','line':line,'raw_value_sha256':hashlib.sha256(raw.encode()).hexdigest()})
        data='\n'.join(json.dumps(x) for x in [self._finding('fixture-value-a',602),self._finding('fixture-value-b',242)]).encode()
        self.assertEqual(verify_scan_bytes(data,expected),2)

    def test_history_exception_rejects_added_or_changed_finding(self):
        raw='fixture-value-a'; other='fixture-value-b'
        expected=[{'detector_name':'URI','detector_type':17,'verified':False,'git_commit':'historical-test-commit','file':'fixture_test.go','line':602,'raw_value_sha256':hashlib.sha256(raw.encode()).hexdigest()}]
        with self.assertRaisesRegex(ValueError,'finding set mismatch'):
            verify_scan_bytes(json.dumps(self._finding(raw,602)).encode()+b'\n'+json.dumps(self._finding(other,242)).encode(),expected)
        with self.assertRaisesRegex(ValueError,'finding set mismatch'):
            verify_scan_bytes(json.dumps(self._finding(raw,603)).encode(),expected)
        with self.assertRaisesRegex(ValueError,'finding set mismatch'):
            verify_scan_bytes(json.dumps(self._finding(raw,602,True)).encode(),expected)

    def test_history_exception_rejects_malformed_jsonl(self):
        with self.assertRaisesRegex(ValueError,'invalid scanner JSONL'):
            verify_scan_bytes(b'{broken',[])

if __name__=='__main__': unittest.main()

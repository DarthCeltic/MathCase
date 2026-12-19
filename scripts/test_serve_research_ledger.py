from __future__ import annotations

import http.client
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from scripts import serve_research_ledger


class FakeRunner:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def __call__(self, command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        self.calls.append({"command": command, **kwargs})
        if command[5] == "list":
            output = {
                "schema_version": "mathcase-research-case-cli-v1",
                "action": "LIST",
                "count": 0,
                "cases": [],
            }
        else:
            output = {
                "schema_version": "mathcase-research-case-export-v1",
                "action": "EXPORT",
                "record": {},
                "event_hash_preimages_base64": [],
            }
        return subprocess.CompletedProcess(command, 0, json.dumps(output), "")


class ResearchLedgerBridgeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.runner = FakeRunner()
        self.server = serve_research_ledger.make_server(self.root, port=0, runner=self.runner)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:" + str(self.server.server_port)

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.temporary.cleanup()

    def test_static_page_and_assets_are_served_from_fixed_allowlist(self) -> None:
        with urlopen(self.base + "/", timeout=5) as response:
            self.assertEqual(response.status, 200)
            page = response.read()
            self.assertIn(b"Connect to local evidence", page)
            self.assertNotIn(b'href="index.html"', page)
        with urlopen(self.base + "/research-ledger.js", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"api/research-cases", response.read())
        with self.assertRaises(HTTPError) as traversal:
            urlopen(self.base + "/%2e%2e/scripts/serve_ui_preview.py", timeout=5)
        self.assertEqual(traversal.exception.code, 404)
        traversal.exception.close()

    def test_list_and_export_use_bounded_offline_cli_and_exact_case_id(self) -> None:
        with urlopen(self.base + "/api/research-cases", timeout=5) as response:
            listing = json.loads(response.read())
        self.assertEqual(listing["count"], 0)
        case_id = "mc-" + "a" * 64
        with urlopen(self.base + "/api/research-case-export?case_id=" + case_id, timeout=5) as response:
            export = json.loads(response.read())
        self.assertEqual(export["schema_version"], "mathcase-research-case-export-v1")
        self.assertEqual(len(self.runner.calls), 2)
        for call in self.runner.calls:
            self.assertEqual(call["cwd"], serve_research_ledger.ROOT)
            self.assertEqual(call["timeout"], 30)
            self.assertEqual(call["env"]["GOPROXY"], "off")
            self.assertEqual(call["env"]["GOSUMDB"], "off")
            self.assertEqual(call["env"]["GOTOOLCHAIN"], "local")
            self.assertNotIn("OPENAI_API_KEY", call["env"])
            self.assertNotIn("TAVILY_API_KEY", call["env"])
        self.assertEqual(self.runner.calls[0]["command"][5], "list")
        self.assertEqual(self.runner.calls[1]["command"][5], "export")
        self.assertEqual(self.runner.calls[1]["command"][-1], case_id)

    def test_rejects_bad_case_id_cross_origin_and_writes(self) -> None:
        with self.assertRaises(HTTPError) as invalid:
            urlopen(self.base + "/api/research-case-export?case_id=../../secret", timeout=5)
        self.assertEqual(invalid.exception.code, 400)
        invalid.exception.close()

        request = Request(self.base + "/api/research-cases", headers={"Origin": "https://example.invalid"})
        with self.assertRaises(HTTPError) as cross_origin:
            urlopen(request, timeout=5)
        self.assertEqual(cross_origin.exception.code, 403)
        cross_origin.exception.close()

        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        connection.request("POST", "/api/research-cases", body=b"{}", headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        self.assertEqual(response.status, 405)
        connection.close()
        self.assertEqual(len(self.runner.calls), 0)

    def test_requires_existing_absolute_non_symlink_root(self) -> None:
        with self.assertRaises(ValueError):
            serve_research_ledger.validate_evidence_root("relative-path")
        with self.assertRaises(ValueError):
            serve_research_ledger.validate_evidence_root(str(self.root / "missing"))


if __name__ == "__main__":
    unittest.main()

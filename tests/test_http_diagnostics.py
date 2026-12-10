import hashlib
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from importlib.util import find_spec

if find_spec("mcp") is None:
    raise unittest.SkipTest("HTTP diagnostics tests require requirements-mcp.txt.")

from starlette.testclient import TestClient
from starlette.routing import Route
from mathcase.connect import research_evidence
from mathcase.connect.http_diagnostics import LOG, MAX_COUNT, _increment, _rpc_outcome
from mathcase.connect.mcp_http import create_app


class DiagnosticsTests(unittest.TestCase):
    def client(self, token, toolset="core"):
        with patch.dict(os.environ, {"MATHCASE_DEBUG_TOKEN": token}):
            app = create_app("operator.test", toolset=toolset)
        return TestClient(app, base_url="https://operator.test")

    def test_disabled_and_public_health(self):
        with self.client("") as client, self.assertNoLogs(LOG, level="INFO"):
            health = client.get("/healthz", headers={"X-Request-ID": "caller-supplied"})
            body = health.json()
            self.assertEqual(set(body.pop("catalog")), {
                "typed_cases", "registry_packages", "runnable_packages", "documented_packages", "cataloged_packages", "note",
            })
            self.assertEqual(body, {
                "status": "ok", "version": "1.21.0", "engine_revision": "2026-12-10-domain-surd-r3", "commit": "",
                "formal_index": {"status": "not-fetched", "revision": "8edf4b349ed4476820f1a7a5e1d73efe135ebf5a"},
            })
            self.assertRegex(health.headers["x-request-id"], r"^[0-9a-f]{32}$")
            hidden = client.get("/diagnostics", headers={"Authorization": "Bearer any"})
            self.assertEqual((hidden.status_code, hidden.content), (404, b""))

    def test_health_reports_a_fetched_index_only_when_every_pinned_file_matches(self):
        payloads = {
            "SOURCES.json": json.dumps({"counts": {"upstream_works": 25024, "distinct_axioms_beyond_standard": 183}}).encode(),
            "works.jsonl.gz": b"works",
            "mathcase.jsonl": b"packages",
            "axioms.jsonl": b"axioms",
        }
        pins = {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()}
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            for name, data in payloads.items():
                (directory / name).write_bytes(data)
            with patch.object(research_evidence, "FORMAL_INDEX_DIRECTORY", directory),                     patch.object(research_evidence, "FORMAL_INDEX_FILES", pins):
                with self.client("") as client:
                    self.assertEqual(client.get("/healthz").json()["formal_index"], {
                        "status": "fetched",
                        "revision": research_evidence.FORMAL_INDEX_REVISION,
                        "counts": {"upstream_works": 25024, "distinct_axioms_beyond_standard": 183},
                    })
                (directory / "axioms.jsonl").write_bytes(b"axiomS")
                with self.client("") as client:
                    self.assertEqual(client.get("/healthz").json()["formal_index"], {
                        "status": "not-fetched", "revision": research_evidence.FORMAL_INDEX_REVISION,
                    })

    def test_operator_auth_and_ip_independent_measurements(self):
        token = token_urlsafe(32)
        canary = "client-value-must-never-appear"
        diag_headers = {"Authorization": "Bearer " + token}
        with self.client(token, "extended") as client, self.assertLogs(LOG, level="INFO") as capture:
            self.assertEqual(client.get("/diagnostics").status_code, 401)
            self.assertEqual(client.get("/diagnostics", headers={"Authorization": "Bearer " + canary}).status_code, 401)
            self.assertEqual(client.post("/diagnostics", headers=diag_headers).status_code, 405)

            def rpc(method, params):
                response = client.post("/mcp", json={"jsonrpc": "2.0", "id": canary, "method": method, "params": params},
                                       headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                                                "MCP-Protocol-Version": "2025-11-25", "X-Request-ID": canary,
                                                "X-Forwarded-For": "192.0.2.123"})
                self.assertEqual(response.status_code, 200)
                return response

            ok = rpc("tools/call", {"name": "mathcase_check_fraction", "arguments":
                     {"n": "157", "denominators": ["40", "2094", "6575160"]}})
            receipt = ok.json()["result"]["structuredContent"]["data"]["receipt"]["receipt_sha256"]
            blocked = rpc("tools/call", {"name": "mathcase_check_arithmetic", "arguments": {"claim": canary}})
            self.assertTrue(blocked.json()["result"]["structuredContent"]["refused"])
            malformed = rpc("tools/call", {"name": canary, "arguments": {}}).json()
            self.assertTrue("error" in malformed or malformed["result"]["isError"])
            unknown = client.get("/" + canary)
            self.assertEqual(unknown.status_code, 404)
            view = client.get("/diagnostics", headers=diag_headers)
            self.assertEqual(view.headers["cache-control"], "no-store")
            snapshot = view.json()
            self.assertEqual(snapshot["toolset"], "extended")
            self.assertEqual(snapshot["outcomes"]["ok"], 1)
            self.assertEqual(snapshot["outcomes"]["refused"], 1)
            self.assertEqual(snapshot["outcomes"]["rpc_error"] + snapshot["outcomes"]["tool_error"], 1)
            self.assertEqual(snapshot["requests_total"], sum(snapshot["latency_buckets"].values()))
            self.assertEqual(snapshot["http_status_classes"]["2xx"], 3)

        lines = [json.loads(record.getMessage()) for record in capture.records]
        by_id = {line["request_id"]: line for line in lines}
        self.assertEqual(len(lines), len(by_id))
        self.assertEqual(by_id[ok.headers["x-request-id"]]["outcome"], "ok")
        self.assertEqual(by_id[blocked.headers["x-request-id"]]["outcome"], "refused")
        self.assertEqual(by_id[unknown.headers["x-request-id"]]["route"], "other")
        for line in lines:
            self.assertEqual(set(line), {"event", "request_id", "route", "outcome", "status", "duration_ms"})
        for private_value in (canary, receipt, token, "192.0.2.123", "6575160"):
            self.assertNotIn(private_value, json.dumps([lines, snapshot]))

    def test_caps_and_error_labels(self):
        counters = {"ok": MAX_COUNT}
        _increment(counters, "ok")
        self.assertEqual(counters["ok"], MAX_COUNT)
        self.assertEqual(_rpc_outcome(b'{"error":{"message":"sensitive"}}'), "rpc_error")
        self.assertEqual(_rpc_outcome(b'{"result":{"isError":true}}'), "tool_error")
        self.assertEqual(_rpc_outcome(b'[]'), "unclassified")

    def test_unhandled_exception_has_request_id_and_safe_error(self):
        async def broken(_request):
            raise ValueError("unreported exception detail")

        with patch.dict(os.environ, {"MATHCASE_DEBUG_TOKEN": token_urlsafe(32)}):
            app = create_app("operator.test")
        app.router.routes.insert(0, Route("/broken", broken))
        with TestClient(app, base_url="https://operator.test") as client, self.assertLogs(LOG, level="INFO") as capture:
            response = client.get("/broken")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"error": "INTERNAL_ERROR"})
        event = json.loads(capture.records[0].getMessage())
        self.assertEqual(event["request_id"], response.headers["x-request-id"])
        self.assertEqual(event["outcome"], "server_error")
        self.assertNotIn("unreported", str(capture.output))

    def test_deployment_logging_drops_sdk_messages(self):
        # The SDK normally includes the unknown tool name in its error log.
        # Exercise the actual process logging configuration independently.
        root = Path(__file__).resolve().parents[1]
        program = """
import json, logging.config, os
from pathlib import Path
from secrets import token_urlsafe
logging.config.dictConfig(json.loads(Path("deploy/mcp-http/logging.json").read_bytes()))
os.environ["MATHCASE_DEBUG_TOKEN"] = token_urlsafe(32)
from mathcase.connect.mcp_http import create_app
from starlette.testclient import TestClient
with TestClient(create_app("operator.test"), base_url="https://operator.test") as c:
    response = c.post("/mcp", headers={"Accept": "application/json, text/event-stream",
                      "MCP-Protocol-Version": "2025-11-25"},
                      json={"jsonrpc": "2.0", "id": "ID-MARKER", "method": "tools/call",
                            "params": {"name": "PRIVATE-TOOL", "arguments": {"private": "PRIVATE-ARG"}}})
    if response.status_code != 200:
        raise RuntimeError("expected protocol reply")
"""
        proc = subprocess.run([sys.executable, "-B", "-c", program], cwd=root,
                              text=True, capture_output=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr.strip(), "")
        records = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual(len(records), 1)
        self.assertIn(records[0]["outcome"], ("tool_error", "rpc_error"))
        for value in ("PRIVATE-TOOL", "PRIVATE-ARG", "ID-MARKER"):
            self.assertNotIn(value, proc.stdout)

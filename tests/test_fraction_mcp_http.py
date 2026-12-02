import json
from http.client import HTTPConnection
from importlib.util import find_spec
import socket
import sys
from threading import Thread
import time
import unittest

if find_spec('mcp') is None:
    raise unittest.SkipTest('HTTP transport tests require requirements-mcp.txt.')

import anyio
from mcp import Client, StdioServerParameters
import uvicorn

from mathcase.connect import fractions
from mathcase.connect.mcp_http import MAX_REQUEST_BYTES, create_app


PUBLIC_TOOLS = {
    "mathcase_find_fraction_case",
    "mathcase_get_fraction_evidence",
    "mathcase_check_fraction",
    "mathcase_start_pipeline",
    "mathcase_continue_pipeline",
    "mathcase_pipeline_status",
}
PIPELINE_ACTION_TOOLS = {"mathcase_start_pipeline", "mathcase_continue_pipeline"}
INPUT = {"n": "157", "denominators": ["6575160", "40", "2094"]}
LEGACY_VERSION = "2025-11-25"
PROXY_HOST = "mathcase.audit.example"
REQUEST_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
    "MCP-Protocol-Version": LEGACY_VERSION,
}


class FractionHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        cls.port = listener.getsockname()[1]
        cls.addClassCleanup(listener.close)
        server = uvicorn.Server(uvicorn.Config(create_app(PROXY_HOST), log_level="critical"))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()

        def stop():
            server.should_exit = True
            thread.join(5)
            if thread.is_alive():
                raise RuntimeError("Loopback MCP server did not stop.")

        cls.addClassCleanup(stop)
        deadline = time.monotonic() + 5
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        if not server.started:
            raise RuntimeError("Loopback MCP server did not start.")

    def request(self, method, path="/mcp", *, body=None, headers=None, chunked=False):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {}, encode_chunked=chunked)
            response = conn.getresponse()
            return response.status, response.getheaders(), response.read()
        finally:
            conn.close()

    def rpc(self, method, params=None, *, notification=False):
        message = {"jsonrpc": "2.0", "method": method}
        if not notification:
            message["id"] = 1
        if params is not None:
            message["params"] = params
        status, headers, body = self.request(
            "POST", body=json.dumps(message), headers=REQUEST_HEADERS,
        )
        return status, dict(headers), json.loads(body) if body else None

    def test_legacy_initialization_and_public_tool_allowlist(self):
        status, headers, response = self.rpc("initialize", {
            "protocolVersion": LEGACY_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "mathcase-http-test", "version": "1.0.0"},
        })
        self.assertEqual(status, 200)
        self.assertEqual(response["result"]["protocolVersion"], LEGACY_VERSION)
        self.assertEqual(response["result"]["serverInfo"]["name"], "mathcase-fractions")
        self.assertNotIn("mcp-session-id", {name.lower() for name in headers})
        self.assertEqual(self.rpc("notifications/initialized", notification=True)[0], 202)
        status, _headers, response = self.rpc("tools/list")
        self.assertEqual(status, 200)
        self.assertEqual({tool["name"] for tool in response["result"]["tools"]}, PUBLIC_TOOLS)
        for tool in response["result"]["tools"]:
            self.assertEqual(tool["annotations"]["readOnlyHint"], tool["name"] not in PIPELINE_ACTION_TOOLS)
            self.assertFalse(tool["annotations"]["openWorldHint"])

    def test_current_sdk_runs_fraction_and_pipeline_tools(self):
        async def check():
            url = f"http://127.0.0.1:{self.port}/mcp"
            async with Client(url, read_timeout_seconds=4) as client:
                self.assertEqual(str(client.protocol_version), "2026-07-28")
                self.assertEqual({tool.name for tool in (await client.list_tools()).tools}, PUBLIC_TOOLS)
                question = "Can you check three unit fractions for 4/157?"
                discovery = await client.call_tool("mathcase_find_fraction_case", {"question": question})
                self.assertEqual(discovery.structured_content, fractions.find_case(question))
                self.assertFalse(discovery.is_error)

                case_id = discovery.structured_content["data"]["matches"][0]["case_id"]
                evidence = await client.call_tool("mathcase_get_fraction_evidence", {"case_id": case_id})
                self.assertEqual(evidence.structured_content, fractions.get_evidence(case_id))
                self.assertFalse(evidence.is_error)

                result = await client.call_tool("mathcase_check_fraction", INPUT)
                self.assertFalse(result.is_error)
                self.assertEqual(result.structured_content, fractions.check_fraction(**INPUT))
                self.assertEqual(result.structured_content["data"]["verdict"], "IDENTITY_VERIFIED")

                wrong = await client.call_tool(
                    "mathcase_check_fraction", {"n": "157", "denominators": ["40", "2094", "6575161"]},
                )
                self.assertFalse(wrong.is_error)
                self.assertEqual(wrong.structured_content["data"]["verdict"], "IDENTITY_FALSE")
                self.assertNotEqual(
                    wrong.structured_content["data"]["receipt"]["receipt_sha256"],
                    result.structured_content["data"]["receipt"]["receipt_sha256"],
                )

                started = await client.call_tool("mathcase_start_pipeline", {"claim": "2 + 2 = 4"})
                self.assertFalse(started.is_error)
                pipeline_data = started.structured_content["data"]["pipeline"]
                self.assertEqual(pipeline_data["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_TRUE")
                continued = await client.call_tool(
                    "mathcase_continue_pipeline",
                    {"pipeline_id": pipeline_data["pipeline_id"], "action": "add_result", "note": "checked"},
                )
                self.assertEqual(continued.structured_content["data"]["pipeline"]["status"], "USER_RESULT_ATTACHED")
                status = await client.call_tool(
                    "mathcase_pipeline_status", {"pipeline_id": pipeline_data["pipeline_id"]},
                )
                self.assertEqual(status.structured_content, continued.structured_content)

            stdio = StdioServerParameters(
                command=sys.executable,
                args=["-B", "-m", "mathcase.connect.mcp_server"],
            )
            async with Client(stdio, read_timeout_seconds=4) as client:
                local = await client.call_tool("mathcase_check_fraction", INPUT)
                self.assertFalse(local.is_error)
                self.assertEqual(local.structured_content, result.structured_content)
                local_pipeline = await client.call_tool(
                    "mathcase_start_pipeline", {"claim": "Every prime divides a square"}
                )
                self.assertEqual(
                    local_pipeline.structured_content["data"]["pipeline"]["status"],
                    "NEEDS_FORMALIZATION_REVIEW",
                )

        anyio.run(check)

    def test_apps_client_receives_fraction_card_over_http(self):
        async def check():
            from mcp.client import advertise
            from mcp.server.apps import APP_MIME_TYPE, EXTENSION_ID

            from mathcase.connect.fraction_app import URI

            apps = advertise(EXTENSION_ID, {"mimeTypes": [APP_MIME_TYPE]})
            url = f"http://127.0.0.1:{self.port}/mcp"
            async with Client(url, read_timeout_seconds=4, extensions=[apps]) as client:
                tools = (await client.list_tools()).tools
                fraction_tool = next(tool for tool in tools if tool.name == "mathcase_check_fraction")
                self.assertEqual(fraction_tool.meta["ui"]["resourceUri"], URI)
                resources = (await client.list_resources()).resources
                self.assertIn(URI, {str(resource.uri) for resource in resources})
                result = await client.call_tool("mathcase_check_fraction", INPUT)
                self.assertFalse(result.is_error)
                self.assertEqual(result.structured_content["data"]["verdict"], "IDENTITY_VERIFIED")

        anyio.run(check)

    def test_domain_validation_and_unknown_tool(self):
        cases = [
            ("mathcase_find_fraction_case", {"question": " "}, "QUESTION_INVALID"),
            ("mathcase_find_fraction_case", {"question": "a" * 501}, "QUESTION_INVALID"),
            ("mathcase_get_fraction_evidence", {"case_id": "unlisted"}, "CASE_NOT_FOUND"),
            ("mathcase_check_fraction", {"n": "1", "denominators": ["40", "41", "42"]}, "FRACTION_INPUT_INVALID"),
            ("mathcase_check_fraction", {"n": "157", "denominators": ["40", "40", "42"]}, "FRACTION_INPUT_INVALID"),
            ("mathcase_check_fraction", {"n": "157", "denominators": ["40", "41"]}, "FRACTION_INPUT_INVALID"),
            ("mathcase_check_fraction", {"n": "157", "denominators": ["40", "41", "1" * 81]}, "FRACTION_INPUT_INVALID"),
            ("mathcase_start_pipeline", {"claim": "x" * 4001}, "PIPELINE_INPUT_INVALID"),
            ("mathcase_continue_pipeline", {"pipeline_id": "00000000-0000-0000-0000-000000000000", "action": "run_check"}, "PIPELINE_NOT_FOUND"),
        ]
        for name, arguments, code in cases:
            with self.subTest(name=name, code=code):
                status, _headers, response = self.rpc("tools/call", {"name": name, "arguments": arguments})
                self.assertEqual(status, 200)
                refusal = response["result"]["structuredContent"]
                self.assertTrue(refusal["refused"])
                self.assertEqual(refusal["code"], code)
                self.assertNotIn("data", refusal)

        for name, arguments in [
            ("mathcase_system_map", {}),
            ("mathcase_r0b_receipt", {}),
            ("mathcase_check_fraction", {"n": 157, "denominators": INPUT["denominators"]}),
        ]:
            with self.subTest(name=name):
                _status, _headers, response = self.rpc("tools/call", {"name": name, "arguments": arguments})
                self.assertTrue("error" in response or response["result"].get("isError"))

    def test_request_size_capped_with_length_or_chunked(self):
        request = b'{"jsonrpc":"2.0","method":"ping","id":1}'
        padded = request + b" " * (MAX_REQUEST_BYTES - len(request))
        self.assertEqual(self.request("POST", body=padded, headers=REQUEST_HEADERS)[0], 200)
        too_large = padded + b" "
        self.assertEqual(self.request("POST", body=too_large, headers=REQUEST_HEADERS)[0], 413)
        self.assertEqual(
            self.request("POST", body=iter([padded, b" "]), headers=REQUEST_HEADERS, chunked=True)[0],
            413,
        )

    def test_public_host_and_origin_validation(self):
        content = b'{"jsonrpc":"2.0","method":"ping","id":1}'
        allowed = {"Host": PROXY_HOST, "Origin": f"https://{PROXY_HOST}"}
        self.assertEqual(self.request("POST", body=content, headers=REQUEST_HEADERS | allowed)[0], 200)
        wrong_host = {"Host": "unlisted.example"}
        self.assertEqual(self.request("POST", body=content, headers=REQUEST_HEADERS | wrong_host)[0], 421)
        wrong_origin = {"Origin": "https://unlisted.example"}
        self.assertEqual(self.request("POST", body=content, headers=REQUEST_HEADERS | allowed | wrong_origin)[0], 403)
        with self.assertRaises(ValueError):
            create_app("*.example.com")

    def test_health_without_sse_or_session(self):
        status, _headers, body = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"status": "ok"})
        status, headers, _body = self.request("GET", headers={"Accept": "text/event-stream"})
        self.assertEqual(status, 405)
        self.assertEqual(dict(headers)["allow"], "POST")
        self.assertEqual(self.request("GET", headers={"Origin": "https://unlisted.example"})[0], 403)


if __name__ == "__main__":
    unittest.main()

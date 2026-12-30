import json
import os
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from importlib.util import find_spec, module_from_spec, spec_from_file_location
from pathlib import Path
import socket
import sys
from threading import Thread
import time
import unittest
from unittest.mock import patch

if find_spec('mcp') is None:
    raise unittest.SkipTest('HTTP transport tests require requirements-mcp.txt.')

import anyio
from mcp import Client, StdioServerParameters
import uvicorn

from mathcase.connect import catalog, fraction_server, fractions, projection
from mathcase.connect.mcp_http import MAX_HTTP_TRANSITIONS, MAX_REQUEST_BYTES, create_app


_VERIFIER_SPEC = spec_from_file_location(
    "hosted_verifier", Path(__file__).resolve().parents[1] / "deploy/mcp-http/verify_hosted.py",
)
verifier = module_from_spec(_VERIFIER_SPEC)
_VERIFIER_SPEC.loader.exec_module(verifier)

# Twenty claims of up to 200 characters: native checks, false and true
# equalities, primality, calculus, open problems and proof requests.
SPREAD_CLAIMS = (
    "What is 1/2 + 1/3?", "What is 5/6 - 1/4?", "What is 3/4 + 5/6 + 7/12?", "1/2 + 1/3 = 5/6",
    "1/2 + 1/3 = 1/5", "Is 91 prime?", "Is 97 prime?",
    "Is every even number greater than 2 the sum of two primes?",
    "Prove that the square root of 2 is irrational.", "Prove that there are infinitely many primes.",
    "What happens to 7 under the Collatz map?", "Is the Riemann hypothesis true?",
    "Solve x^2 - 5x + 6 = 0", "What is the derivative of x^3?", "What is 15% of 80?",
    "A rectangle has length 6 and width 4. What is the perimeter?", "Is 3 1/2 = 7/2?",
    "What is 2^10?", "hello", "x" * 200,
)
STEP_CYCLE = (
    ("accept_formalization", {}), ("run_check", {}), ("request_explanation", {}),
    ("add_result", {"note": "checked by hand"}), ("report_issue", {"note": "the wording is unclear"}),
)
PUBLIC_TOOLS = {
    "mathcase_find_fraction_case",
    "mathcase_get_fraction_evidence",
    "mathcase_check_fraction",
    "mathcase_check_case",
    "mathcase_start_pipeline",
    "mathcase_continue_pipeline",
    "mathcase_guided_step",
    "mathcase_get_guided_prompt",
    "mathcase_pipeline_status",
    "mathcase_plain_question",
    "mathcase_check_math",
}
PIPELINE_ACTION_TOOLS = {"mathcase_start_pipeline", "mathcase_continue_pipeline", "mathcase_guided_step"}
INPUT = {"n": "157", "denominators": ["6575160", "40", "2094"]}
LEGACY_VERSION = "2025-11-25"
PROXY_HOST = "mathcase.audit.example"
REQUEST_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
    "MCP-Protocol-Version": LEGACY_VERSION,
}


def _without_pipeline_id(result):
    """Compare engine payloads while ignoring the intentionally fresh session ID."""
    normalized = json.loads(json.dumps(result))
    normalized.get("data", {}).pop("pipeline_id", None)
    return normalized


class FractionHTTPTests(unittest.TestCase):
    toolset = "core"
    expected_tools = PUBLIC_TOOLS
    rpc_headers = REQUEST_HEADERS

    @classmethod
    def setUpClass(cls):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        cls.port = listener.getsockname()[1]
        cls.addClassCleanup(listener.close)
        app = create_app(PROXY_HOST, toolset=cls.toolset) if cls.toolset != "core" else create_app(PROXY_HOST)
        server = uvicorn.Server(uvicorn.Config(app, log_level="critical"))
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
            "POST", body=json.dumps(message), headers=self.rpc_headers,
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
        self.assertEqual(response["result"]["serverInfo"]["name"], "mathcase")
        self.assertEqual(response["result"]["serverInfo"]["icons"], [{
            "src": f"https://{PROXY_HOST}/mathcase-icon.png",
            "mimeType": "image/png",
            "sizes": ["256x256"],
        }])
        self.assertNotIn("mcp-session-id", {name.lower() for name in headers})
        self.assertEqual(self.rpc("notifications/initialized", notification=True)[0], 202)
        status, _headers, response = self.rpc("tools/list")
        self.assertEqual(status, 200)
        self.assertEqual({tool["name"] for tool in response["result"]["tools"]}, self.expected_tools)
        for tool in response["result"]["tools"]:
            self.assertEqual(tool["annotations"]["readOnlyHint"], tool["name"] not in PIPELINE_ACTION_TOOLS)
            self.assertFalse(tool["annotations"]["openWorldHint"])

    def test_current_sdk_runs_fraction_and_pipeline_tools(self):
        async def check():
            url = f"http://127.0.0.1:{self.port}/mcp"
            async with Client(url, read_timeout_seconds=4) as client:
                self.assertEqual(str(client.protocol_version), "2026-07-28")
                self.assertEqual(client.server_info.icons[0].src, f"https://{PROXY_HOST}/mathcase-icon.png")
                self.assertEqual({tool.name for tool in (await client.list_tools()).tools}, self.expected_tools)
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

                structured = await client.call_tool(
                    "mathcase_check_math",
                    {"kind": "evaluate", "problem": "1/2 + 1/3", "answer": "5/6"},
                )
                self.assertFalse(structured.is_error)
                self.assertEqual(structured.structured_content["data"]["verdict"], "STRUCTURED_TRUE")
                if "mathcase_replay" in self.expected_tools:
                    structured_receipt = structured.structured_content["data"]["receipt"]
                    replayed_structured = await client.call_tool(
                        "mathcase_replay", {"packet": structured_receipt},
                    )
                    self.assertFalse(replayed_structured.is_error)
                    self.assertEqual(replayed_structured.structured_content["data"]["verdict"], "RECEIPT_VERIFIED")

                algebra = await client.call_tool(
                    "mathcase_check_math",
                    {"kind": "roots", "problem": "x^2 - 5*x + 6", "answer": "2, 3"},
                )
                self.assertFalse(algebra.is_error)
                self.assertEqual(algebra.structured_content["data"]["verdict"], "ALGEBRA_TRUE")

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

    def test_plain_question_tools_call_matches_direct_engine(self):
        """Every HTTP profile exposes the same plain-question result as source."""
        async def check():
            url = f"http://127.0.0.1:{self.port}/mcp"
            claim = "What is 2 + 2 = 5?"
            direct = fraction_server.mathcase_plain_question(claim)
            async with Client(url, read_timeout_seconds=4) as client:
                response = await client.call_tool("mathcase_plain_question", {"claim": claim})
                self.assertFalse(response.is_error)
                self.assertEqual(_without_pipeline_id(response.structured_content), _without_pipeline_id(direct))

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

    def test_concurrent_http_history_boundary_and_status(self):
        def call(name, **arguments):
            status, _, answer = self.rpc("tools/call", {"name": "mathcase_" + name, "arguments": arguments})
            self.assertEqual(status, 200)
            return answer["result"]["structuredContent"]

        started = call("start_pipeline", claim="2 + 2 = 4")
        run_id = started["data"]["pipeline"]["pipeline_id"]
        for _ in range(MAX_HTTP_TRANSITIONS - 1):
            self.assertIn("data", call("continue_pipeline", pipeline_id=run_id, action="request_explanation"))
        self.assertEqual(call("continue_pipeline", pipeline_id=run_id, action="add_result")["code"], "PIPELINE_RESULT_REQUIRED")
        def add_note(index):
            return call("continue_pipeline", pipeline_id=run_id, action="add_result", note=f"review {index}")
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(add_note, range(4)))
        self.assertEqual(sum("data" in result for result in results), 1)
        self.assertEqual([r["code"] for r in results if r.get("refused")], ["PIPELINE_HISTORY_LIMIT"] * 3)
        snapshot = call("pipeline_status", pipeline_id=run_id)
        self.assertEqual(snapshot["data"]["http_transitions_remaining"], 0)
        self.assertEqual(snapshot["data"]["next_actions"], [])
        self.assertEqual(len(snapshot["data"]["pipeline"]["events"]), MAX_HTTP_TRANSITIONS + 1)
        self.assertEqual(len(snapshot["data"]["pipeline"]["results"]), 1)
        self.assertEqual(call("continue_pipeline", pipeline_id=run_id, action="report_issue", note="extra")["code"], "PIPELINE_HISTORY_LIMIT")
        self.assertEqual(call("pipeline_status", pipeline_id=run_id), snapshot)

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

    def test_connector_artwork_is_served_as_public_images(self):
        brand_dir = Path(__file__).resolve().parents[1] / "assets" / "mathcase-branding-kit"
        for route, filename, mime in (
            ("/mathcase-icon.png", "mathcase-icon-256.png", "image/png"),
            ("/favicon.ico", "favicon.ico", "image/x-icon"),
        ):
            with self.subTest(route=route):
                status, headers, body = self.request("GET", route)
                self.assertEqual(status, 200)
                self.assertEqual(dict(headers)["content-type"], mime)
                self.assertEqual(body, (brand_dir / filename).read_bytes())

    def test_health_without_sse_or_session(self):
        with patch.dict(os.environ, {"RENDER_GIT_COMMIT": "a" * 40}):
            status, _headers, body = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        health = json.loads(body)
        counts = health.pop("catalog")
        self.assertEqual(health, {
            "status": "ok", "version": fraction_server.VERSION, "engine_revision": projection.ENGINE_REVISION, "commit": "a" * 40,
            "formal_index": {"status": "not-fetched", "revision": "8edf4b349ed4476820f1a7a5e1d73efe135ebf5a"},
        })
        listed = catalog.find_case("")["data"]
        self.assertEqual(counts, listed["counts"])
        self.assertEqual(counts["typed_cases"], len(listed["matches"]))
        self.assertEqual(counts["registry_packages"], listed["registry"]["packages"])
        self.assertGreater(counts["registry_packages"], counts["typed_cases"])
        with patch.dict(os.environ, {"RENDER_GIT_COMMIT": "not-a-commit"}):
            status, _headers, body = self.request("GET", "/healthz")
        health = json.loads(body)
        health.pop("catalog")
        self.assertEqual(health, {
            "status": "ok", "version": fraction_server.VERSION, "engine_revision": projection.ENGINE_REVISION, "commit": "",
            "formal_index": {"status": "not-fetched", "revision": "8edf4b349ed4476820f1a7a5e1d73efe135ebf5a"},
        })
        status, headers, _body = self.request("GET", headers={"Accept": "text/event-stream"})
        self.assertEqual(status, 405)
        self.assertEqual(dict(headers)["allow"], "POST")
        self.assertEqual(self.request("GET", headers={"Origin": "https://unlisted.example"})[0], 403)

    def test_connector_root_is_a_static_favicon_discovery_page(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertTrue(dict(headers)["content-type"].startswith("text/html"))
        page = body.decode("utf-8")
        for fragment in (
            "<title>MathCase</title>",
            "This is the MathCase MCP endpoint at",
            "href='/mcp'",
            "href='/favicon.ico'",
            "href='/mathcase-icon.png'",
            "href='https://darthceltic.github.io/mathcase/'",
        ):
            self.assertIn(fragment, page)
        self.assertNotIn("<script", page.casefold())
        status, headers, body = self.request("HEAD", "/")
        self.assertEqual(status, 200)
        self.assertTrue(dict(headers)["content-type"].startswith("text/html"))
        self.assertEqual(body, b"")


class ExtendedHTTPTests(FractionHTTPTests):
    toolset = "legacy-extended"
    expected_tools = PUBLIC_TOOLS | {
        "mathcase_find_midpoint_case", "mathcase_get_midpoint_evidence", "mathcase_check_midpoint",
        "mathcase_check_arithmetic", "mathcase_verify_arithmetic_receipt", "mathcase_verify_case",
    }
    rpc_headers = REQUEST_HEADERS | {"Host": PROXY_HOST, "Origin": f"https://{PROXY_HOST}"}

    def test_invalid_toolset_does_not_enable_tools(self):
        with self.assertRaisesRegex(ValueError, "MATHCASE_MCP_TOOLSET"):
            create_app(PROXY_HOST, toolset="typo")

    def test_extended_exact_checks_through_proxy_headers(self):
        def call(name, **arguments):
            status, _, response = self.rpc("tools/call", {"name": "mathcase_" + name, "arguments": arguments})
            self.assertEqual(status, 200)
            self.assertFalse(response["result"].get("isError"))
            return response["result"]["structuredContent"]

        match = call("find_midpoint_case", question="Check the midpoint of a right triangle")
        case_id = match["data"]["matches"][0]["case_id"]
        self.assertEqual(call("get_midpoint_evidence", case_id=case_id)["data"]["case_id"], "right-triangle-midpoint")
        triangle = call("check_midpoint", A=[0, 0], B=[1, 0], C=[0, 2])["data"]
        self.assertEqual(triangle["status"], "RIGHT_ANGLE_EQUAL_DISTANCES")
        self.assertEqual(triangle["receipt"]["receipt_sha256"], "22b1ddfa8bea62d22b332ff8f33e6704816812a2a8463ca888f9afd467239bcf")
        self.assertEqual(call("check_midpoint", A=[0, 0], B=[1, 0], C=[1, 2])["data"]["status"], "NOT_RIGHT_ANGLE")
        exact = call("check_arithmetic", claim="(7/12 + 5/18) * 36 = 31")["data"]
        self.assertEqual(exact["verdict"], "ARITHMETIC_TRUE")
        leading = call("check_arithmetic", claim=".5 * 2 = 1")["data"]
        self.assertEqual((leading["verdict"], leading["receipt"]["schema"], leading["receipt"]["left"]),
                         ("ARITHMETIC_TRUE", "mathcase-decimal-rational-equality-v2", "1"))
        self.assertEqual(call("check_arithmetic", claim=".5 * 2 = 10")["data"]["verdict"], "ARITHMETIC_FALSE")
        self.assertEqual(call("check_arithmetic", claim="3 = 3!")["code"], "ARITHMETIC_UNSUPPORTED_NOTATION")
        self.assertEqual(call("check_arithmetic", claim="1/0 = 0")["code"], "ARITHMETIC_DIVISION_BY_ZERO")
        system = call(
            "check_math",
            kind="linear_systems",
            problem='{"matrix":[[2,1],[1,-1]],"rhs":[5,1],"variables":["x","y"]}',
            answer='{"x":"2","y":"1"}',
        )["data"]
        self.assertEqual(system["verdict"], "LINEAR_SYSTEM_TRUE")
        self.assertEqual(system["receipt"]["schema"], "mathcase-linear-systems-v1")
        receipt = exact["receipt"]
        self.assertEqual(call("verify_arithmetic_receipt", receipt=receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        self.assertEqual(call("verify_arithmetic_receipt", receipt={**receipt, "right": "32"})["code"], "ARITHMETIC_RECEIPT_MISMATCH")
        packet_file = Path(__file__).resolve().parents[1] / "examples" / "exact-case-v1" / "midpoint-oblique.json"
        packet = json.loads(packet_file.read_bytes())
        replay = call("verify_case", packet=packet)["data"]
        self.assertEqual((replay["status"], replay["verdict"]), ("REPLAY_MATCH", "NOT_RIGHT_ANGLE"))
        self.assertEqual(replay["receipt"]["receipt_sha256"], packet["expected"]["receipt_sha256"])
        packet["expected"]["receipt_sha256"] = "0" * 64
        self.assertEqual(call("verify_case", packet=packet)["code"], "CASE_REPLAY_MISMATCH")

    def test_legacy_extended_pipeline_advertises_guided_actions_when_enabled(self):
        status, _headers, response = self.rpc("tools/call", {
            "name": "mathcase_start_pipeline", "arguments": {"claim": "Check a guided claim."},
        })
        self.assertEqual(status, 200)
        data = response["result"]["structuredContent"]["data"]
        self.assertIn("guided_pose", data["next_actions"])
        self.assertNotIn("guided_try_small_cases", data["next_actions"])
        self.assertNotIn("guided_conjecture", data["next_actions"])
        self.assertNotIn("guided_attack", data["next_actions"])
        self.assertNotIn("guided_choose_method", data["next_actions"])
        self.assertNotIn("guided_check", data["next_actions"])
        self.assertNotIn("guided_write_up", data["next_actions"])


class CatalogHTTPTests(FractionHTTPTests):
    """Exercise the catalog-enabled Streamable HTTP deployment profile locally."""
    toolset = "extended"
    expected_tools = {
        "mathcase_find_case", "mathcase_get_evidence", "mathcase_check_case", "mathcase_replay",
        "mathcase_check_fraction", "mathcase_start_pipeline", "mathcase_continue_pipeline",
        "mathcase_pipeline_status", "mathcase_get_coverage", "mathcase_plain_question",
        "mathcase_check_math",
    }

    def test_saved_associativity_over_http_has_three_recorded_goals(self):
        status, _, reply = self.rpc("tools/call", {
            "name": "mathcase_get_evidence", "arguments": {"case_id": "r0b-nat-add-assoc-v1"},
        })
        self.assertEqual(status, 200)
        result = reply["result"]["structuredContent"]
        self.assertIn("data", result, result.get("code"))
        data = result["data"]
        self.assertEqual(data["execution_status"], "SAVED_RECORD_READ")
        self.assertEqual(data["lean_status"], "NOT_RUN_ON_HOST")
        goals = data["trace_receipt"]["runs"]["R0bTrace.lean"]["checkpoints"]
        self.assertEqual([(row["label"], row["original_line"]) for row in goals], [
            ("before-induction", 10), ("successor-before-simp", 13), ("successor-before-rewrite", 14),
        ])
        self.assertEqual(data["verified_controls"]["broken_control"]["error_line"], 17)
        self.assertEqual(verifier.check_saved_trace(data)["checkpoints"], 3)

    def test_typed_factorization_over_http_explains_the_divisor(self):
        status, _, reply = self.rpc("tools/call", {
            "name": "mathcase_check_case",
            "arguments": {"case_id": "integer-primality-factorization", "inputs": {"n": "91"}},
        })
        self.assertEqual(status, 200)
        result = reply["result"]
        self.assertEqual(result["structuredContent"]["data"]["verdict"], "COMPOSITE")
        text = result["content"][0]["text"]
        self.assertIn("**Question:** Is 91 prime?", text)
        self.assertIn("91 = 7 × 13", text)
        self.assertIn("**Working:**\n- 91 ÷ 7 = 13.", text)

    def test_registered_check_printout_over_tools_call_keeps_status_scope_and_link(self):
        # Transport/projection controls, not substitutes for a package replay.
        from mathcase.connect import registered_replay, registry
        import hashlib

        package_id = "riemann-source-audit-v1"
        record = registered_replay.BRIDGE_RECORDS[package_id]
        for status, code, phrase in (("PASS", 0, "check passed"), ("FAIL", 1, "check failed"), ("TIMEOUT", 124, "check timed out")):
            with self.subTest(status=status):
                receipt = {"schema": registered_replay.SCHEMA, "adapter_version": registered_replay.VERSION, "package_id": package_id,
                           "status": status, "exit_code": code, "command": record["command"],
                           "source_revision": registry.summary()["source_revision"], "elapsed_seconds": 0,
                           "stdout_sha256": "a" * 64, "stderr_sha256": "b" * 64, "output_files": [],
                           "claim_boundary": record["claim_boundary"], "evidence_class": record["evidence_class"]}
                receipt["receipt_sha256"] = hashlib.sha256(registered_replay._canonical(receipt)).hexdigest()
                with patch.object(registered_replay, "is_live", return_value=True), patch.object(registered_replay, "run", return_value=receipt) as runner:
                    http_status, _, response = self.rpc("tools/call", {
                        "name": "mathcase_check_case", "arguments": {"case_id": package_id, "inputs": {"action": "run"}},
                    })
                self.assertEqual(http_status, 200)
                runner.assert_called_once_with(package_id)
                result = response["result"]
                self.assertFalse(result.get("isError", False))
                self.assertEqual(result["structuredContent"]["data"]["receipt"], receipt)
                text = result["content"][0]["text"]
                self.assertIn(phrase, text)
                self.assertIn(record["title"], text)
                self.assertIn(record["claim_boundary"], text)
                self.assertNotIn("**Question:** \n", text)
                self.assertNotIn("#answer-receipt=", text)
                self.assertIn(f"/blob/{registry.summary()['source_revision']}/reproduction/{package_id}/README.md", text)
        with patch.object(registered_replay, "is_live", return_value=True), patch.object(registered_replay, "run") as runner:
            _, _, invalid = self.rpc("tools/call", {
                "name": "mathcase_check_case", "arguments": {"case_id": package_id, "inputs": {"action": "wrong"}},
            })
        runner.assert_not_called()
        self.assertEqual(invalid["result"]["structuredContent"]["code"], "REGISTERED_INPUT_INVALID")

    def test_catalog_exact_decimal_question_over_streamable_http(self):
        async def check():
            from mcp import Client

            url = f"http://127.0.0.1:{self.port}/mcp"
            async with Client(url, read_timeout_seconds=4) as client:
                listed = {tool.name for tool in (await client.list_tools()).tools}
                self.assertEqual(listed, self.expected_tools)
                discovered = await client.call_tool("mathcase_find_case", {"question": "0.1 + 0.2 = 0.3"})
                self.assertFalse(discovered.is_error)
                self.assertEqual(
                    [row["case_id"] for row in discovered.structured_content["data"]["matches"]],
                    ["rational-arithmetic"],
                )
                evidence = await client.call_tool("mathcase_get_evidence", {"case_id": "rational-arithmetic"})
                self.assertFalse(evidence.is_error)
                checked = await client.call_tool(
                    "mathcase_check_case", {"case_id": "rational-arithmetic", "inputs": {"claim": "0.1 + 0.2 = 0.3"}},
                )
                self.assertFalse(checked.is_error)
                receipt = checked.structured_content["data"]["receipt"]
                self.assertEqual((receipt["left"], receipt["right"]), ("3/10", "3/10"))
                replayed = await client.call_tool("mathcase_replay", {"packet": receipt})
                self.assertEqual(replayed.structured_content["data"]["verdict"], "RECEIPT_VERIFIED")
                altered = {**receipt, "claim": "0.1 + 0.2 = 0.30000000000000004"}
                refused = await client.call_tool("mathcase_replay", {"packet": altered})
                self.assertEqual(refused.structured_content["code"], "ARITHMETIC_RECEIPT_MISMATCH")

                false_question = "Is 2 + 2 = 5?"
                false_match = await client.call_tool("mathcase_find_case", {"question": false_question})
                self.assertEqual(
                    false_match.structured_content["data"]["matches"][0]["case_id"],
                    "rational-arithmetic",
                )
                self.assertNotIn("bounded_check", false_match.structured_content["data"])
                false_check = await client.call_tool("mathcase_check_case", {
                    "case_id": "rational-arithmetic", "inputs": {"claim": false_question},
                })
                self.assertEqual(false_check.structured_content["data"]["verdict"], "ARITHMETIC_FALSE")
                pipeline_result = await client.call_tool(
                    "mathcase_start_pipeline", {"claim": false_question},
                )
                pipeline_data = pipeline_result.structured_content["data"]
                self.assertEqual(pipeline_data["bounded_check"]["verdict"], "ARITHMETIC_FALSE")
                bounded_replay = await client.call_tool(
                    "mathcase_replay", {"packet": pipeline_data["bounded_check"]["receipt"]},
                )
                self.assertEqual(bounded_replay.structured_content["data"]["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(
                    pipeline_data["pipeline"]["formalization"]["deterministic_verdict"],
                    "DETERMINISTIC_CHECKED_FALSE",
                )
                self.assertEqual(pipeline_data["pipeline"]["formalization"]["lean_source"], "")

                equation_match = await client.call_tool(
                    "mathcase_find_case", {"question": "Solve x^2 - 5x + 6 = 0"},
                )
                self.assertIn("quadratic-rational-roots", {
                    row["case_id"] for row in equation_match.structured_content["data"]["matches"]
                })
                equation = await client.call_tool("mathcase_check_case", {
                    "case_id": "quadratic-rational-roots", "inputs": {"coefficients": [1, -5, 6]},
                })
                equation_data = equation.structured_content["data"]
                equation_receipt = equation_data["receipt"]
                self.assertEqual(equation_receipt["roots"], ["2", "3"])
                self.assertEqual(equation_receipt["witness"]["discriminant"], "1")
                self.assertEqual(equation_data["explanation"]["receipt_sha256"], equation_receipt["receipt_sha256"])
                self.assertEqual((await client.call_tool(
                    "mathcase_replay", {"packet": equation_receipt},
                )).structured_content["data"]["verdict"], "RECEIPT_VERIFIED")

                factor_match = await client.call_tool("mathcase_find_case", {"question": "Is 97 prime?"})
                self.assertIn("integer-primality-factorization", {
                    row["case_id"] for row in factor_match.structured_content["data"]["matches"]
                })
                factor = await client.call_tool("mathcase_check_case", {
                    "case_id": "integer-primality-factorization", "inputs": {"n": "97"},
                })
                factor_receipt = factor.structured_content["data"]["receipt"]
                self.assertEqual(factor_receipt["verdict"], "PRIME")
                self.assertEqual((await client.call_tool(
                    "mathcase_replay", {"packet": factor_receipt},
                )).structured_content["data"]["verdict"], "RECEIPT_VERIFIED")

        anyio.run(check)

    def test_domain_validation_and_unknown_tool(self):
        result = self.rpc("tools/call", {
            "name": "mathcase_check_case",
            "arguments": {"case_id": "rational-arithmetic", "inputs": {"claim": "0.1 + 0.2 = 0.3"}},
        })
        self.assertFalse(result[2]["result"].get("isError"))
        unknown = self.rpc("tools/call", {"name": "mathcase_not_a_tool", "arguments": {}})
        self.assertTrue(unknown[2]["result"].get("isError"))

    def test_extended_profile_gates_guided_actions_with_the_tool_switch(self):
        status, _headers, response = self.rpc("tools/call", {
            "name": "mathcase_start_pipeline", "arguments": {"claim": "Check a guided claim."},
        })
        self.assertEqual(status, 200)
        structured = response["result"]["structuredContent"]
        pipeline_data = structured["data"]
        self.assertFalse(any(action.startswith("guided_") for action in pipeline_data["next_actions"]))
        refused = self.rpc("tools/call", {
            "name": "mathcase_continue_pipeline",
            "arguments": {
                "pipeline_id": pipeline_data["pipeline"]["pipeline_id"],
                "action": "guided_pose",
                "note": "{}",
            },
        })[2]["result"]["structuredContent"]
        self.assertEqual(refused["code"], "GUIDED_ACTIONS_DISABLED")

    def call(self, name, **arguments):
        """Return the wire bytes and the parsed result of one tool call."""
        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        status, _headers, body = self.request("POST", body=json.dumps(message), headers=self.rpc_headers)
        self.assertEqual(status, 200)
        return len(body), json.loads(body)["result"]

    def test_every_hosted_reply_is_inside_its_wire_budget(self):
        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        _status, _headers, body = self.request("POST", body=json.dumps(message), headers=self.rpc_headers)
        self.assertLessEqual(len(body), verifier.TOOLS_LIST_WIRE_BUDGET)
        for question in verifier.FIND_CASE_QUESTIONS:
            with self.subTest(find_case=question):
                size, result = self.call("mathcase_find_case", **({"question": question} if question else {}))
                self.assertFalse(result["isError"])
                self.assertLessEqual(size, verifier.FIND_CASE_WIRE_BUDGET)
        for claim, steps in verifier.PIPELINE_WALKS:
            with self.subTest(pipeline=claim):
                start, result = self.call("mathcase_start_pipeline", claim=claim)
                self.assertLessEqual(start, verifier.PIPELINE_START_BUDGET)
                pipeline_id = result["structuredContent"]["data"]["pipeline"]["pipeline_id"]
                last, _ = start, None
                status, _ = self.call("mathcase_pipeline_status", pipeline_id=pipeline_id)
                self.assertLessEqual(status - last, verifier.PIPELINE_STEP_GROWTH)
                last = status
                for action, extra in steps:
                    size, step = self.call("mathcase_continue_pipeline", pipeline_id=pipeline_id, action=action, **extra)
                    self.assertIn("data", step["structuredContent"], action)
                    self.assertLessEqual(size - last, verifier.PIPELINE_STEP_GROWTH, action)
                    last = size

    def test_intake_records_stay_inside_the_hosted_budgets_and_add_no_tool(self):
        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        _status, _headers, body = self.request("POST", body=json.dumps(message), headers=self.rpc_headers)
        self.assertEqual(len(json.loads(body)["result"]["tools"]), 11)
        for question in ("number", "sin", "equation", "exponent pair", "identity"):
            with self.subTest(find_case=question):
                size, result = self.call("mathcase_find_case", question=question)
                self.assertLessEqual(size, verifier.FIND_CASE_WIRE_BUDGET)
                self.assertTrue(result["structuredContent"]["data"]["intake_records"])
        _size, result = self.call("mathcase_get_coverage")
        state = result["structuredContent"]["data"]["intake"]
        self.assertEqual((state["reader"], state["packages_rejected"]), ("present", {}))
        self.assertEqual(len(state["packages_loaded"]), 4)
        # The largest reply of each pilot package.
        for case_id in ("intake:leaps-in-bounds:minimum-overlap", "intake:leaps-in-bounds:ramsey-5-5"):
            with self.subTest(case_id=case_id):
                size, result = self.call("mathcase_get_evidence", case_id=case_id)
                self.assertFalse(result["isError"])
                self.assertEqual(result["structuredContent"]["data"]["tier"], "as recorded")
                self.assertLessEqual(size, verifier.FIND_CASE_WIRE_BUDGET)
        for case_id in ("intake:antedb:30", "intake:equational-theories:33", "intake:fungrim:190"):
            with self.subTest(case_id=case_id):
                size, result = self.call("mathcase_get_evidence", case_id=case_id)
                self.assertFalse(result["isError"])
                self.assertIn(result["structuredContent"]["data"]["tier"], ("checked here", "partly checked"))
                self.assertLessEqual(size, verifier.FIND_CASE_WIRE_BUDGET)

    def test_broad_searches_return_at_most_25_registry_rows_and_say_how_many_matched(self):
        for question in ("collatz", "ising", "number", "lean"):
            with self.subTest(question=question):
                size, result = self.call("mathcase_find_case", question=question)
                data = result["structuredContent"]["data"]
                self.assertLessEqual(len(data["registry_matches"]), 25)
                self.assertGreaterEqual(data["registry_matches_total"], len(data["registry_matches"]))
                self.assertLess(size, 24_000)

    def test_text_copy_parses_to_exactly_the_structured_content(self):
        started = self.call("mathcase_start_pipeline", claim="What is 1/2 + 1/3?")[1]
        pipeline_id = started["structuredContent"]["data"]["pipeline"]["pipeline_id"]
        calls = [
            ("mathcase_find_case", {}), ("mathcase_find_case", {"question": "collatz"}),
            ("mathcase_get_evidence", {"case_id": "rational-arithmetic"}),
            ("mathcase_get_evidence", {"case_id": "not-a-case"}),
            ("mathcase_check_case", {"case_id": "rational-arithmetic", "inputs": {"claim": "1/2 + 1/3 = 5/6"}}),
            ("mathcase_get_coverage", {}), ("mathcase_get_coverage", {"section": "registry"}),
            ("mathcase_get_coverage", {"section": "session"}), ("mathcase_get_coverage", {"section": "nope"}),
            ("mathcase_start_pipeline", {"claim": "Is 91 prime?"}),
            ("mathcase_pipeline_status", {"pipeline_id": pipeline_id}),
            ("mathcase_continue_pipeline", {"pipeline_id": pipeline_id, "action": "run_check"}),
            ("mathcase_continue_pipeline", {"pipeline_id": pipeline_id, "action": "clarify_claim"}),
        ]
        for name, arguments in calls:
            with self.subTest(name=name, arguments=arguments):
                _size, result = self.call(name, **arguments)
                blocks = [block["text"] for block in result["content"]]
                # Answer tools lead with a human printout; every tool ends with the JSON copy.
                self.assertEqual(len(blocks), 2 if name == "mathcase_check_case" else 1)
                text = blocks[-1]
                self.assertEqual(json.loads(text), result["structuredContent"])
                self.assertNotIn("\n", text)

    def test_get_coverage_sections_reach_everything_find_case_no_longer_repeats(self):
        pages = {"registry": [], "replays": []}
        for section in pages:
            offset = 0
            while offset is not None:
                size, result = self.call("mathcase_get_coverage", section=section, offset=offset)
                data = result["structuredContent"]["data"]
                self.assertLess(size, 20_000)
                pages[section].extend(data["rows"])
                offset = data.get("next_offset")
        from mathcase.connect import catalog, registered_replay
        self.assertEqual(pages["registry"], catalog._registry_cases())
        self.assertEqual(pages["replays"], registered_replay.summary())
        session = self.call("mathcase_get_coverage", section="session")[1]["structuredContent"]["data"]
        self.assertEqual(set(session["ai_roles"]), {"proposer", "formalizer", "critic", "explainer"})
        coverage_map = self.call("mathcase_get_coverage")[1]["structuredContent"]["data"]
        self.assertIn("entries", coverage_map)
        refusal = self.call("mathcase_get_coverage", section="registry", offset=-1)[1]["structuredContent"]
        self.assertEqual(refusal["code"], "COVERAGE_OFFSET_INVALID")

    def test_pipeline_start_is_capped_and_each_step_adds_a_bounded_amount(self):
        largest = (0, "")
        for claim in SPREAD_CLAIMS:
            with self.subTest(claim=claim[:40]):
                start, result = self.call("mathcase_start_pipeline", claim=claim)
                self.assertLessEqual(start, verifier.PIPELINE_START_BUDGET)
                largest = max(largest, (start, claim))
                pipeline_id = result["structuredContent"]["data"]["pipeline"]["pipeline_id"]
                status, _ = self.call("mathcase_pipeline_status", pipeline_id=pipeline_id)
                self.assertLessEqual(status, verifier.PIPELINE_START_BUDGET)
                self.assertLessEqual(status - start, verifier.PIPELINE_STEP_GROWTH)
                last = status
                for action, extra in STEP_CYCLE:
                    size, step = self.call("mathcase_continue_pipeline", pipeline_id=pipeline_id, action=action, **extra)
                    if "data" not in step["structuredContent"]:
                        continue  # a refused step is not a reply to grow from
                    self.assertLessEqual(size - last, verifier.PIPELINE_STEP_GROWTH, (claim[:30], action))
                    last = size
        self.assertEqual(largest[1], "What is the derivative of x^3?")

    def test_a_session_driven_to_the_transition_limit_never_grows_by_more_than_the_step_allowance(self):
        claim = "What is the derivative of x^3?"
        start, result = self.call("mathcase_start_pipeline", claim=claim)
        pipeline_id = result["structuredContent"]["data"]["pipeline"]["pipeline_id"]
        last, steps, index = start, 0, 0
        while steps < MAX_HTTP_TRANSITIONS and index < 4 * MAX_HTTP_TRANSITIONS:
            action, extra = STEP_CYCLE[index % len(STEP_CYCLE)]
            index += 1
            size, step = self.call("mathcase_continue_pipeline", pipeline_id=pipeline_id, action=action, **extra)
            data = step["structuredContent"].get("data")
            if data is None:
                continue
            steps += 1
            self.assertLessEqual(size - last, verifier.PIPELINE_STEP_GROWTH, (steps, action))
            last = size
        self.assertEqual(steps, MAX_HTTP_TRANSITIONS)
        self.assertEqual(data["http_transitions_remaining"], 0)
        self.assertEqual(data["next_actions"], [])
        status, _ = self.call("mathcase_pipeline_status", pipeline_id=pipeline_id)
        self.assertLessEqual(status - last, verifier.PIPELINE_STEP_GROWTH)


if __name__ == "__main__":
    unittest.main()

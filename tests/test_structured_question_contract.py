"""Run the structured question contract through direct and HTTP surfaces."""

from __future__ import annotations

import json
from http.client import HTTPConnection
from importlib.util import find_spec
from pathlib import Path
import socket
from threading import Thread
import time
import unittest

if find_spec("mcp") is None:
    raise unittest.SkipTest("structured HTTP contract requires requirements-mcp.txt")

import uvicorn

from mathcase.connect import catalog, fraction_server
from mathcase.connect.mcp_http import create_app


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = json.loads((ROOT / "config" / "structured_question_contract.json").read_text(encoding="utf-8"))
PROTOCOL = "2025-11-25"


def _expected(row):
    expected = row["expected"]
    if "verdict" in expected:
        return ("verdict", expected["verdict"])
    return ("refusal", expected["code"])


class StructuredQuestionContractTests(unittest.TestCase):
    def _assert_contract_result(self, row, observed):
        kind, expected = _expected(row)
        if kind == "verdict":
            self.assertFalse(observed.get("refused"), observed)
            data = observed.get("data")
            self.assertIsInstance(data, dict)
            self.assertEqual(data.get("verdict"), expected)
            receipt = data.get("receipt")
            self.assertIsInstance(receipt, dict)
            self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        else:
            self.assertTrue(observed.get("refused"), observed)
            self.assertEqual(observed.get("code"), expected)

    def _direct(self, row):
        return fraction_server.mathcase_check_math(
            row["kind"], row["problem"], row["answer"]
        )

    def _start_server(self, toolset):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        app = create_app("contract.test", toolset=toolset)
        server = uvicorn.Server(uvicorn.Config(app, log_level="critical"))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        deadline = time.monotonic() + 5
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        if not server.started:
            raise RuntimeError(f"HTTP contract server did not start for {toolset}")
        return server, thread, port

    def _rpc(self, port, method, params, request_id):
        message = {"jsonrpc": "2.0", "method": method, "params": params, "id": request_id}
        connection = HTTPConnection("127.0.0.1", port, timeout=30)
        try:
            connection.request(
                "POST", "/mcp", body=json.dumps(message), headers={
                    "Accept": "application/json, text/event-stream",
                    "Content-Type": "application/json",
                    "MCP-Protocol-Version": PROTOCOL,
                },
            )
            response = connection.getresponse()
            body = response.read()
        finally:
            connection.close()
        self.assertEqual(response.status, 200)
        return json.loads(body)

    def test_direct_contract_is_large_and_replayable(self):
        self.assertEqual(CONTRACT["schema"], "mathcase-structured-question-contract-v1")
        self.assertGreaterEqual(len(CONTRACT["questions"]), 60)
        checked = refused = 0
        for row in CONTRACT["questions"]:
            with self.subTest(kind=row["kind"], problem=row["problem"], answer=row["answer"]):
                observed = self._direct(row)
                self._assert_contract_result(row, observed)
                if "verdict" in row["expected"]:
                    checked += 1
                else:
                    refused += 1
        self.assertGreaterEqual(checked, 40)
        self.assertGreaterEqual(refused, 8)

    def test_each_http_profile_matches_direct_contract(self):
        for toolset in ("core", "extended", "legacy-extended"):
            with self.subTest(toolset=toolset):
                server, thread, port = self._start_server(toolset)
                try:
                    initialized = self._rpc(
                        port, "initialize", {
                            "protocolVersion": PROTOCOL,
                            "capabilities": {},
                            "clientInfo": {"name": "structured-contract", "version": "1"},
                        }, 1,
                    )
                    self.assertEqual(initialized["result"]["protocolVersion"], PROTOCOL)
                    listed = self._rpc(port, "tools/list", {}, 2)
                    self.assertIn("mathcase_check_math", {item["name"] for item in listed["result"]["tools"]})
                    for index, row in enumerate(CONTRACT["questions"], start=3):
                        with self.subTest(kind=row["kind"], problem=row["problem"], answer=row["answer"]):
                            direct = self._direct(row)
                            wire = self._rpc(
                                port,
                                "tools/call",
                                {"name": "mathcase_check_math", "arguments": {
                                    "kind": row["kind"], "problem": row["problem"], "answer": row["answer"],
                                }},
                                index,
                            )
                            observed = wire["result"]["structuredContent"]
                            self.assertFalse(wire["result"].get("isError"), observed)
                            # JSON-RPC legitimately normalises Python tuples in
                            # symbolic AST details to arrays; compare the wire
                            # value with the JSON-normalised direct envelope.
                            self.assertEqual(observed, json.loads(json.dumps(direct)))
                            self._assert_contract_result(row, observed)
                finally:
                    server.should_exit = True
                    thread.join(10)
                    if thread.is_alive():
                        raise RuntimeError(f"HTTP contract server did not stop for {toolset}")


if __name__ == "__main__":
    unittest.main()

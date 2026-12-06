"""Check the checked-in question contract through direct and HTTP surfaces."""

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
    raise unittest.SkipTest("plain-question HTTP contract requires requirements-mcp.txt")

import uvicorn

from mathcase.connect import catalog, fraction_server
from mathcase.connect.mcp_http import create_app


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = json.loads((ROOT / "config" / "plain_question_contract.json").read_text(encoding="utf-8"))
PROTOCOL = "2025-11-25"


def _stable(data):
    return {
        key: data.get(key)
        for key in ("answer_sentence", "status", "receipt_sha256")
    }


class PlainQuestionContractTests(unittest.TestCase):
    def _direct(self, row):
        data = fraction_server.mathcase_plain_question(row["question"])["data"]
        self.assertEqual(data["answer_sentence"], row["answer_sentence"])
        self.assertEqual(data["status"], row["status"])
        receipt = data.get("receipt")
        observed = receipt.get("verdict") if isinstance(receipt, dict) else None
        self.assertEqual(observed, row["verdict"])
        if receipt is not None:
            self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        return data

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

    def _rpc(self, port, method, params, request_id=None):
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if request_id is not None:
            message["id"] = request_id
        connection = HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            connection.request(
                "POST",
                "/mcp",
                body=json.dumps(message),
                headers={
                    "Accept": "application/json, text/event-stream",
                    "Content-Type": "application/json",
                    "MCP-Protocol-Version": PROTOCOL,
                },
            )
            response = connection.getresponse()
            body = response.read()
        finally:
            connection.close()
        self.assertEqual(response.status, 200 if request_id is not None else 202)
        return json.loads(body) if body else None

    def test_direct_contract_has_expected_sentences_and_verdicts(self):
        self.assertEqual(CONTRACT["schema"], "mathcase-question-contract-v1")
        self.assertEqual(len(CONTRACT["questions"]), 40)
        for row in CONTRACT["questions"]:
            with self.subTest(question=row["question"]):
                self._direct(row)

    def test_each_http_profile_matches_direct_contract(self):
        for toolset in ("core", "extended", "legacy-extended"):
            with self.subTest(toolset=toolset):
                server, thread, port = self._start_server(toolset)
                try:
                    initialized = self._rpc(
                        port,
                        "initialize",
                        {
                            "protocolVersion": PROTOCOL,
                            "capabilities": {},
                            "clientInfo": {"name": "plain-question-contract", "version": "1"},
                        },
                        1,
                    )
                    self.assertEqual(initialized["result"]["protocolVersion"], PROTOCOL)
                    self._rpc(port, "notifications/initialized", {}, None)
                    listed = self._rpc(port, "tools/list", {}, 2)
                    self.assertIn("mathcase_plain_question", {
                        item["name"] for item in listed["result"]["tools"]
                    })
                    for index, row in enumerate(CONTRACT["questions"], start=3):
                        with self.subTest(question=row["question"]):
                            direct = self._direct(row)
                            wire = self._rpc(
                                port,
                                "tools/call",
                                {"name": "mathcase_plain_question", "arguments": {"claim": row["question"]}},
                                index,
                            )
                            result = wire["result"]
                            self.assertFalse(result.get("isError"))
                            self.assertEqual(_stable(result["structuredContent"]["data"]), _stable(direct))
                finally:
                    server.should_exit = True
                    thread.join(5)
                    if thread.is_alive():
                        raise RuntimeError(f"HTTP contract server did not stop for {toolset}")


if __name__ == "__main__":
    unittest.main()

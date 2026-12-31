"""Run the same receipt checks through the real local MCP transports."""
from importlib.util import find_spec
if find_spec("mcp") is None:
    import unittest
    raise unittest.SkipTest("MCP transport tests require the existing MCP extra.")

import asyncio
from pathlib import Path
import socket
import sys
import tempfile
from threading import Thread
import time
import unittest

from mcp import Client, StdioServerParameters
import uvicorn

from mathcase.client import CaseLog, ClientRefusal, ReceiptClient, formal_claim
from mathcase.connect.mcp_http import create_app


class TransportTests(unittest.TestCase):
    async def exercise(self, destination, path):
        log = CaseLog(path)
        try:
            async with Client(destination, read_timeout_seconds=15) as sdk:
                client = ReceiptClient(sdk.call_tool, log, local=True)
                for args, truth, restricted in (
                    ({"kind": "evaluate", "problem": "1/2+1/3", "answer": "1/5"}, "false", False),
                    ({"kind": "identity", "problem": "x/x", "answer": "1"}, "true", True),
                ):
                    with self.subTest(args=args):
                        claim = formal_claim("mathcase_check_math", args)
                        result = await client.check(project="synthetic", task="transport", claim=claim,
                            tool="mathcase_check_math", arguments=args, candidate=b"synthetic artifact")
                        self.assertEqual(result["claim_truth"], truth)
                        self.assertEqual(result["domain_argument_required"], restricted)
                        self.assertEqual(result["replay_outcome"], "match")
                        self.assertIs(result["recomputed"], True)
                        original = log.resolve(result["reference"], "synthetic", "transport")
                        changed = {**original, "receipt": {**original["receipt"], "verdict": "STRUCTURED_TRUE"}}
                        if changed["receipt"] != original["receipt"]:
                            with self.assertRaises(ClientRefusal):
                                await client.replay(reference=result["reference"], project="synthetic",
                                                    task="transport", claim=claim, packet=changed)
        finally:
            log.close()

    def test_private_stdio_omits_claim_links_from_the_wire(self):
        async def inspect():
            params = StdioServerParameters(command=sys.executable,
                args=["-B", "-m", "mathcase.connect.fraction_server"],
                env={"MATHCASE_PRIVATE_STDIO": "1"})
            async with Client(params, read_timeout_seconds=15) as sdk:
                result = await sdk.call_tool("mathcase_check_math",
                                             {"kind": "evaluate", "problem": "6*8", "answer": "48"})
                data = result.structured_content["data"]
                self.assertIn("receipt", data)
                self.assertFalse(data.get("board_url"))
                self.assertEqual(len(result.content), 1)
                self.assertIn("display prefix", result.content[0].text)
                self.assertNotIn("#pipeline=", str(result))
                for tool, args in (("mathcase_check_arithmetic", {"claim": "2+2=4"}),
                                   ("mathcase_check_fraction", {"n": "3", "denominators": ["1", "4", "12"]})):
                    result = await sdk.call_tool(tool, args)
                    data = result.structured_content["data"]
                    self.assertTrue(data["engine_revision"])
                    self.assertFalse(data.get("board_url"))
                    self.assertNotIn("#pipeline=", str(result))
        asyncio.run(inspect())

    def test_stdio(self):
        params = StdioServerParameters(command=sys.executable,
            args=["-B", "-m", "mathcase.connect.fraction_server"])
        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(self.exercise(params, Path(tmp) / "log.sqlite"))

    def test_loopback_http(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(create_app(toolset="extended"), log_level="critical"))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(server.started)
            with tempfile.TemporaryDirectory() as tmp:
                asyncio.run(self.exercise(f"http://127.0.0.1:{port}/mcp", Path(tmp) / "log.sqlite"))
        finally:
            server.should_exit = True
            thread.join(10)
            listener.close()
            self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()

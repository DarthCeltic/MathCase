from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import unittest
from urllib.request import urlopen

from mathcase.connect import pipeline as p
from mathcase.connect.projection import ConnectRefusal


ROOT = Path(__file__).resolve().parents[1]


class CheckpointTests(unittest.TestCase):
    def test_replay_binds_actions_and_independently_recomputes(self):
        data = p.start_pipeline("What is 2+3?", "My audit")["data"]
        original = data["checkpoint"]
        for step in ({"action": "accept_formalization"}, {"action": "run_check"},
                     {"action": "report_issue", "note": "Check inputs."},
                     {"action": "revise_claim", "revision": "2 + 3 = 6"},
                     {"action": "request_explanation"}, {"action": "add_result", "note": "My own observation."}):
            data = p.continue_pipeline(checkpoint=data["checkpoint"], **step)["data"]
        cp = data["checkpoint"]
        self.assertEqual(p.pipeline_status(checkpoint=cp)["data"], data)
        self.assertEqual(data["pipeline"]["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_FALSE")
        self.assertEqual(p.pipeline_status(original["pipeline_id"])["data"]["checkpoint"], original)
        for refresh_outer_digest in (False, True):
            bad = deepcopy(cp)
            bad["actions"][3]["revision"] = "2 + 3 = 5"
            if refresh_outer_digest:
                core = {k: v for k, v in bad.items() if k != "checkpoint_sha256"}
                bad["checkpoint_sha256"] = sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            with self.assertRaises(ConnectRefusal) as rejected:
                p.continue_pipeline(checkpoint=bad, action="run_check")
            self.assertEqual(rejected.exception.code, "PIPELINE_CHECKPOINT_MISMATCH")
        for bad in ({**cp, "schema":"unknown"}, {**cp, "formalization":{}},
                    {**cp, "actions":[{"action":"run_check"}] * (p.MAX_TRANSITIONS+1)}):
            with self.assertRaises(ConnectRefusal):
                p.pipeline_status(checkpoint=bad)
        with self.assertRaises(ConnectRefusal) as mismatch:
            p.pipeline_status("00000000-0000-0000-0000-000000000000", cp)
        self.assertEqual(mismatch.exception.code, "PIPELINE_CHECKPOINT_MISMATCH")

    def test_bound_rejection_leaves_last_good_state(self):
        data = p.start_pipeline("2 = 2")["data"]
        pid = data["pipeline"]["pipeline_id"]
        with self.assertRaises(ConnectRefusal) as rejected:
            for _ in range(p.MAX_TRANSITIONS):
                data = p.continue_pipeline(pid, "add_result", note="n" * p.MAX_EVENT_CHARS)["data"]
        self.assertEqual(rejected.exception.code, "PIPELINE_CHECKPOINT_LIMIT")
        self.assertEqual(p.pipeline_status(pid)["data"], data)
        self.assertEqual(p.pipeline_status(checkpoint=data["checkpoint"])["data"], data)


@contextmanager
def hosted_process():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1",0))
        port = probe.getsockname()[1]
    env = {**os.environ, "MATHCASE_MCP_TOOLSET":"extended", "MATHCASE_MCP_PUBLIC_HOST":""}
    command = [sys.executable, "-B", "-m", "uvicorn", "mathcase.connect.mcp_http:app",
               "--host", "127.0.0.1", "--port", str(port), "--log-level", "critical"]
    proc = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        url = f"http://127.0.0.1:{port}"
        deadline = time.monotonic()+15
        while time.monotonic() < deadline:
            try:
                with urlopen(url+"/healthz", timeout=.5) as r:
                    if r.status == 200:
                        break
            except OSError:
                if proc.poll() is not None:
                    raise RuntimeError("Hosted test process exited before startup.")
                time.sleep(.05)
        else:
            raise RuntimeError("Hosted test service did not become ready.")
        yield url+"/mcp"
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@unittest.skipUnless(find_spec("mcp"), "Install requirements-mcp.txt for transport tests.")
class CrossProcessTests(unittest.TestCase):
    def test_cross_transport_and_hosted_restart(self):
        import anyio
        from mcp import Client, StdioServerParameters

        async def exercise():
            local = StdioServerParameters(command=sys.executable, args=["-B", "-m", "mathcase.connect.mcp_server"], cwd=ROOT)
            async with Client(local) as c:
                started = await c.call_tool("mathcase_start_pipeline", {"claim":"2+3=5"})
                cp = started.structured_content["data"]["checkpoint"]
                pid = cp["pipeline_id"]
                # This history exceeds the legacy 8 KiB HTTP request allowance.
                for label in ("first", "second", "third"):
                    step = await c.call_tool("mathcase_continue_pipeline", {
                        "pipeline_id":pid, "action":"add_result", "note":label+"x"*3000})
                    cp = step.structured_content["data"]["checkpoint"]
            with hosted_process() as url:
                async with Client(url) as c:
                    absent = await c.call_tool("mathcase_pipeline_status", {"pipeline_id":pid})
                    self.assertEqual(absent.structured_content["code"], "PIPELINE_NOT_FOUND")
                    forward = await c.call_tool("mathcase_continue_pipeline", {
                        "checkpoint":cp, "action":"revise_claim", "revision":"2+3=6"})
                    final = forward.structured_content["data"]
            with hosted_process() as url:
                async with Client(url) as c:
                    rebound = await c.call_tool("mathcase_pipeline_status", {"checkpoint":final["checkpoint"]})
                    self.assertEqual(rebound.structured_content["data"], final)
                    bad = {**final["checkpoint"], "title":"Changed"}
                    refused = await c.call_tool("mathcase_pipeline_status", {"checkpoint":bad})
                    self.assertEqual(refused.structured_content["code"], "PIPELINE_CHECKPOINT_MISMATCH")
            async with Client(local) as c:
                rebound = await c.call_tool("mathcase_pipeline_status", {"checkpoint":final["checkpoint"]})
                self.assertEqual(rebound.structured_content["data"]["pipeline"], final["pipeline"])

        anyio.run(exercise)

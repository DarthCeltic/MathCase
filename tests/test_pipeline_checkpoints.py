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
import tempfile
import time
import unittest
from urllib.request import urlopen

from mathcase.connect import pipeline as p
from mathcase.connect.projection import ConnectRefusal


ROOT = Path(__file__).resolve().parents[1]

# Frozen from public main 47288da6 before intent routing changed. Checkpoint v1
# suggestions are replayed with that historical projection to preserve this hash.
LEGACY_DISCOVERY_CHECKPOINT = {
    "schema": "mathcase-pipeline-checkpoint-v1",
    "pipeline_id": "f7adedaf-c51b-41db-b2ed-b9b6abb39e74",
    "title": "legacy discovery checkpoint",
    "original_claim": "Check whether x^2 - 5x + 6 = 0",
    "actions": [{
        "action": "clarify_claim",
        "note": '{"assumptions": [], "domain": "integers", "meaning": "The integer roots of x^2 - 5x + 6 = 0"}',
    }],
    "state_sha256": "f5ae872f107f28fd99917f84cef2e1b18045b677dab87cdb7ffc2583893b03c4",
    "checkpoint_sha256": "56f17f0f25ea11ef645d11fd4f614c778b8a9fd058e7d4c0b0cb6f423f037b0c",
}

# Captured from the hosted MCP 1.5.0 release after an ordinary add_result.
# Keep this source-side cross-runtime fixture byte-for-byte stable.
HOSTED_15_ADD_RESULT_CHECKPOINT = {
    "schema": "mathcase-pipeline-checkpoint-v1",
    "pipeline_id": "0f0e01cd-8aea-4286-b946-7fb3431257c3",
    "title": "MathCase pipeline",
    "original_claim": "What is 2 + 2?",
    "actions": [{"action": "add_result", "note": "Deterministic arithmetic pre-check gave 4."}],
    "state_sha256": "61a6f9614e2fcafa35dd5cf0c4749d1947e7bd3a5fa8a738572801a824eb0502",
    "checkpoint_sha256": "04309d79fca3eb872b845c880e39ff20091d8365fa5107fae150eee1edf24bb4",
}
HOSTED_15_ADD_RESULT_RECEIPT = {
    "schema": "mathcase-plain-pipeline-v1",
    "pipeline_id": "0f0e01cd-8aea-4286-b946-7fb3431257c3",
    "iteration": 0,
    "claim_sha256": "fb3eb78712d637f5c5de0af099420c985837877a3761ea3f66fe2e246a430069",
    "status": "USER_RESULT_ATTACHED",
    "formalization_status": "READY_FOR_LEAN_CHECK",
    "deterministic_verdict": "DETERMINISTIC_CHECKED_TRUE",
    "formal_target_sha256": "f7d298975378f3ecac1742bbc0da174d3dfe3469e40e5b70b5cbb82adf0b1946",
    "lean_source_sha256": "9428278629b4d82fb8bfc369dc130ff76361ee25265b271a4d92fd82433a1147",
    "receipt_sha256": "11065fe563dc08a57ca86007fdc37d8ea79b400c6751f337d7286cff1b364211",
}
CANONICAL_DDEB11E_ADD_RESULT_CHECKPOINT = {
    "schema": "mathcase-pipeline-checkpoint-v1",
    "pipeline_id": "0f0e01cd-8aea-4286-b946-7fb3431257c3",
    "title": "MathCase pipeline",
    "original_claim": "What is 2 + 2?",
    "actions": [{"action": "add_result", "note": "Deterministic arithmetic pre-check gave 4."}],
    "state_sha256": "ec33bbd6e70cca8c671042770f99f4bada86ae7e457971790fd347fae4136ea6",
    "checkpoint_sha256": "3e3e5ab00720d2359c306bdb7a095bf65589e790926588a0989aa14f135e2f2f",
}
CANONICAL_DDEB11E_ADD_RESULT_RECEIPT = {
    **HOSTED_15_ADD_RESULT_RECEIPT,
    "case_suggestion_status": "NOT_REQUESTED",
    "case_suggestion_explanation_sha256": "8c6619dc12ebb25bec2682462ce8c9a8eda257fd3e5b57bd5b233e18aef3457c",
    "receipt_sha256": "b8800b2efa862a09e39d1ec6ba476c99c6ea1c86f8430bb448776c469f408c22",
}


class PipelineCliPortableFileTests(unittest.TestCase):
    def test_saved_checkpoint_reopens_across_processes_and_rejects_mutation(self):
        with tempfile.TemporaryDirectory(prefix="mathcase-pipeline-cli-") as temporary:
            folder = Path(temporary)
            start_path = folder / "start.json"
            step_path = folder / "step.json"
            bad_path = folder / "bad.json"
            start = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "start", "What is 2+3?", "--output", str(start_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(start.returncode, 0, start.stdout + start.stderr)
            self.assertTrue(start_path.is_file())
            continued = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "continue", "accept_formalization", "--checkpoint-file", str(start_path),
                 "--output", str(step_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(continued.returncode, 0, continued.stdout + continued.stderr)
            resumed = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "status", "--checkpoint-file", str(step_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
            state = json.loads(resumed.stdout)
            self.assertEqual(state["data"]["checkpoint"]["schema"], p.CHECKPOINT_SCHEMA)
            self.assertEqual(state["data"]["checkpoint"]["actions"], [
                {"action": "accept_formalization"},
            ])

            bad = json.loads(step_path.read_text(encoding="utf-8"))
            bad["data"]["checkpoint"]["title"] = "Changed on another device"
            bad_path.write_text(json.dumps(bad, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
            rejected = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "status", "--checkpoint-file", str(bad_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(rejected.returncode, 2)
            refusal = json.loads(rejected.stdout)
            self.assertEqual(refusal["code"], "PIPELINE_CHECKPOINT_MISMATCH")

    def test_cli_continues_case_selection_and_evidence_reuse(self):
        with tempfile.TemporaryDirectory(prefix="mathcase-pipeline-cli-actions-") as temporary:
            folder = Path(temporary)
            first_path = folder / "first.json"
            second_path = folder / "second.json"
            selected_path = folder / "selected.json"
            reused_path = folder / "reused.json"

            first = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "start", "2 + 2 = 4", "--output", str(first_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            first_data = json.loads(first.stdout)["data"]
            first_receipt = first_data["pipeline"]["formalization"]["native_receipt"]
            first_target = first_data["pipeline"]["formalization"]["native_inputs"]["claim"]

            second = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "start", "Can the saved matrix case be reused?", "--output", str(second_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)

            selected = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "continue", "--checkpoint-file", str(second_path), "select_case",
                 "--note", "matrix-exponent-2x2-v1",
                 "--output", str(selected_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(selected.returncode, 0, selected.stdout + selected.stderr)
            selected_data = json.loads(selected.stdout)["data"]
            self.assertEqual(
                selected_data["pipeline"]["selected_case"]["case_id"],
                "matrix-exponent-2x2-v1",
            )

            clarified = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "continue", "--checkpoint-file", str(selected_path), "clarify_claim",
                 "--note", json.dumps({
                     "meaning": "Use the selected matrix case as the next bounded check.",
                     "domain": "finite integer matrices",
                     "assumptions": ["Use the committed example inputs."],
                 }, sort_keys=True), "--output", str(selected_path.with_name("clarified.json"))],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(clarified.returncode, 0, clarified.stdout + clarified.stderr)
            selected_path = selected_path.with_name("clarified.json")

            reuse_note = json.dumps({
                "source_case": first_data["pipeline"]["pipeline_id"],
                "step_id": "arithmetic-result",
                "source_receipt_sha256": first_receipt["receipt_sha256"],
                "source_receipt": first_receipt,
                "source_target": first_target,
                "source_target_sha256": p._sha(first_target),
            }, sort_keys=True)
            reused = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "continue", "--checkpoint-file", str(selected_path), "reuse_checked_step",
                 "--note", reuse_note, "--output", str(reused_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(reused.returncode, 0, reused.stdout + reused.stderr)
            reused_data = json.loads(reused.stdout)["data"]
            self.assertEqual(reused_data["pipeline"]["status"], "STEP_REUSED")
            self.assertEqual(
                reused_data["claim_tree"][-1]["evidence"]["source_receipt_sha256"],
                first_receipt["receipt_sha256"],
            )
            self.assertEqual(reused_data["claim_tree"][-1]["status"], "REUSED_CHECKED_RECEIPT")

    def test_cli_clarification_cannot_reuse_old_arithmetic_verdict(self):
        with tempfile.TemporaryDirectory(prefix="mathcase-pipeline-cli-clarify-") as temporary:
            folder = Path(temporary)
            start_path = folder / "start.json"
            clarified_path = folder / "clarified.json"
            start = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "start", "What is 2 + 2?", "--output", str(start_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(start.returncode, 0, start.stdout + start.stderr)
            clarified = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "continue", "--checkpoint-file", str(start_path), "clarify_claim",
                 "--note", json.dumps({
                     "meaning": "Review a user-supplied arithmetic target.",
                     "domain": "natural-number arithmetic",
                     "assumptions": ["The target is a proposal."],
                     "exact_target": "2 + 2 = 5",
                 }, sort_keys=True), "--output", str(clarified_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(clarified.returncode, 0, clarified.stdout + clarified.stderr)
            data = json.loads(clarified.stdout)["data"]
            self.assertEqual(data["pipeline"]["formalization"]["formal_target"], "")
            self.assertEqual(data["pipeline"]["formalization"]["deterministic_verdict"], "NOT_INTERPRETED")
            resumed = subprocess.run(
                [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli",
                 "status", "--checkpoint-file", str(clarified_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
            restored = json.loads(resumed.stdout)["data"]
            self.assertEqual(restored["pipeline"]["receipt"]["evidence_status"], "INVALIDATED")
            self.assertEqual(restored["pipeline"]["formalization"]["deterministic_verdict"], "NOT_INTERPRETED")


class CheckpointTests(unittest.TestCase):
    def test_canonical_ddeb11e_default_receipt_profile_remains_exact(self):
        restored = p.pipeline_status(checkpoint=CANONICAL_DDEB11E_ADD_RESULT_CHECKPOINT)["data"]
        self.assertEqual(restored["checkpoint"], CANONICAL_DDEB11E_ADD_RESULT_CHECKPOINT)
        self.assertEqual(restored["pipeline"]["receipt"], CANONICAL_DDEB11E_ADD_RESULT_RECEIPT)
        self.assertNotIn("_checkpoint_receipt_profile", restored["pipeline"])

    def test_hosted_15_add_result_checkpoint_imports_with_exact_receipt(self):
        restored = p.pipeline_status(checkpoint=HOSTED_15_ADD_RESULT_CHECKPOINT)["data"]
        self.assertEqual(restored["checkpoint"], HOSTED_15_ADD_RESULT_CHECKPOINT)
        self.assertEqual(restored["pipeline"]["receipt"], HOSTED_15_ADD_RESULT_RECEIPT)
        self.assertEqual(restored["pipeline"]["formalization"]["case_suggestion_status"], "NOT_REQUESTED")

        updated = p.continue_pipeline(
            checkpoint=restored["checkpoint"], action="request_explanation",
        )["data"]
        self.assertEqual(p.pipeline_status(checkpoint=updated["checkpoint"])["data"], updated)
        self.assertNotIn("case_suggestion_status", updated["pipeline"]["receipt"])
        self.assertNotIn("_checkpoint_receipt_profile", updated["pipeline"])

        damaged = deepcopy(HOSTED_15_ADD_RESULT_CHECKPOINT)
        damaged["actions"][0]["note"] = "Deterministic arithmetic pre-check gave 5."
        core = {key: value for key, value in damaged.items() if key != "checkpoint_sha256"}
        damaged["checkpoint_sha256"] = sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        with self.assertRaises(ConnectRefusal) as rejected:
            p.pipeline_status(checkpoint=damaged)
        self.assertEqual(rejected.exception.code, "PIPELINE_CHECKPOINT_MISMATCH")

    def test_historic_discovery_checkpoint_keeps_its_v1_fingerprint(self):
        data = p.pipeline_status(checkpoint=LEGACY_DISCOVERY_CHECKPOINT)["data"]
        self.assertEqual(data["checkpoint"], LEGACY_DISCOVERY_CHECKPOINT)
        self.assertEqual(
            [row["case_id"] for row in data["pipeline"]["formalization"]["case_suggestions"]],
            ["rational-arithmetic"],
        )
        self.assertEqual(data["pipeline"]["formalization"]["deterministic_verdict"], "NOT_INTERPRETED")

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
def hosted_process(store_root=None):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1",0))
        port = probe.getsockname()[1]
    env = {**os.environ, "MATHCASE_MCP_TOOLSET":"extended", "MATHCASE_MCP_PUBLIC_HOST":""}
    if store_root is not None:
        env["MATHCASE_PIPELINE_STORE"] = str(store_root)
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
    def test_opt_in_hosted_store_reopens_id_after_restart(self):
        import anyio
        from mcp import Client

        async def exercise():
            with tempfile.TemporaryDirectory(prefix="mathcase-hosted-pipeline-store-") as temporary:
                with hosted_process(temporary) as url:
                    async with Client(url) as client:
                        started = await client.call_tool(
                            "mathcase_start_pipeline", {"claim": "7 + 1 = 8", "title": "Hosted durable"}
                        )
                        data = started.structured_content["data"]
                        pipeline_id = data["pipeline"]["pipeline_id"]
                        continued = await client.call_tool(
                            "mathcase_continue_pipeline",
                            {"pipeline_id": pipeline_id, "action": "add_result", "note": "hosted"},
                        )
                        self.assertEqual(
                            continued.structured_content["data"]["pipeline"]["status"],
                            "USER_RESULT_ATTACHED",
                        )
                with hosted_process(temporary) as url:
                    async with Client(url) as client:
                        restored = await client.call_tool(
                            "mathcase_pipeline_status", {"pipeline_id": pipeline_id}
                        )
                        restored_data = restored.structured_content["data"]
                        self.assertEqual(restored_data["pipeline"]["pipeline_id"], pipeline_id)
                        self.assertEqual(restored_data["pipeline"]["status"], "USER_RESULT_ATTACHED")
                        self.assertEqual(restored_data["checkpoint"], continued.structured_content["data"]["checkpoint"])

        anyio.run(exercise)

    def test_cross_transport_and_hosted_restart(self):
        import anyio
        from mcp import Client, StdioServerParameters

        async def exercise():
            local = StdioServerParameters(command=sys.executable, args=["-B", "-m", "mathcase.connect.mcp_server"], cwd=ROOT)
            async with Client(local) as c:
                started = await c.call_tool("mathcase_start_pipeline", {"claim":"2+3=5"})
                cp = started.structured_content["data"]["checkpoint"]
                midpoint_started = await c.call_tool(
                    "mathcase_start_pipeline", {"claim": "Can the midpoint of this triangle be checked?"}
                )
                clarification = json.dumps({
                    "meaning": "Check the right-triangle midpoint relation for one supplied coordinate triangle.",
                    "domain": "integer-coordinate Euclidean geometry",
                    "assumptions": ["The triangle is right-angled."],
                }, sort_keys=True)
                midpoint_clarified = await c.call_tool("mathcase_continue_pipeline", {
                    "checkpoint": midpoint_started.structured_content["data"]["checkpoint"],
                    "action": "clarify_claim",
                    "note": clarification,
                })
                midpoint_accepted = await c.call_tool("mathcase_continue_pipeline", {
                    "checkpoint": midpoint_clarified.structured_content["data"]["checkpoint"],
                    "action": "accept_case",
                })
                self.assertEqual(
                    midpoint_accepted.structured_content["data"]["pipeline"]["selected_case"]["case_id"],
                    "right-triangle-midpoint",
                )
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

import copy
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mathcase import case
from mathcase.connect import projection


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples" / "exact-case-v1"
FRACTION = EXAMPLES / "fraction-157-true.json"
MIDPOINT = EXAMPLES / "midpoint-oblique.json"


def run_cli(*args):
    optimize = ["-O"] if sys.flags.optimize else []
    process = subprocess.run(
        [sys.executable, *optimize, "-B", "-m", "mathcase.case", *map(str, args)],
        cwd=ROOT, timeout=10, capture_output=True, text=True,
    )
    return process.returncode, json.loads(process.stdout)


class ExactCaseTests(unittest.TestCase):
    def test_both_packet_types_recompute_and_use_their_native_board_receipts(self):
        for file, verdict, fragment in (
            (FRACTION, "IDENTITY_VERIFIED", "#fraction-receipt="),
            (MIDPOINT, "NOT_RIGHT_ANGLE", "#midpoint-receipt="),
        ):
            with self.subTest(file=file.name):
                packet = json.loads(file.read_bytes())
                verified = case.verify_case(packet)
                created = case.create_case(packet["case_id"], packet["input"])
                self.assertEqual(created["case_id"], packet["case_id"])
                self.assertEqual(created["input"], packet["input"])
                self.assertEqual(created["expected"]["verdict"], packet["expected"]["verdict"])
                self.assertNotEqual(created["expected"]["checker_sha256"], "")
                self.assertEqual(run_cli("verify", file), (0, verified))
                data = verified["data"]
                self.assertEqual((data["status"], data["verdict"]), ("REPLAY_MATCH", verdict))
                self.assertIn(fragment, data["board_url"])
                self.assertEqual(data["checker"]["sha256"], packet["expected"]["checker_sha256"])
                self.assertEqual(data["receipt"]["receipt_sha256"], packet["expected"]["receipt_sha256"])

    def test_create_then_replay_new_input_and_reject_changes(self):
        inputs = {"A": [2, 3], "B": [5, 3], "C": [2, 7]}
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "inputs.json"
            file.write_text(json.dumps(inputs), encoding="utf-8")
            code, packet = run_cli("create", "right-triangle-midpoint", file)
            self.assertEqual(code, 0)
            self.assertEqual(packet["expected"]["verdict"], "RIGHT_ANGLE_EQUAL_DISTANCES")
            file.write_text(json.dumps(packet), encoding="utf-8")
            self.assertEqual(run_cli("verify", file)[0], 0)
            for field in ("checker_sha256", "receipt_sha256", "verdict"):
                damaged = copy.deepcopy(packet)
                damaged["expected"][field] = "NOT_RIGHT_ANGLE" if field == "verdict" else "0" * 64
                file.write_text(json.dumps(damaged), encoding="utf-8")
                code, refusal = run_cli("verify", file)
                self.assertEqual((code, refusal["code"]), (1, "CASE_REPLAY_MISMATCH"))
                self.assertIn(field, refusal["why"])
            packet["input"]["C"] = [3, 7]
            file.write_text(json.dumps(packet), encoding="utf-8")
            self.assertEqual(run_cli("verify", file)[1]["code"], "CASE_REPLAY_MISMATCH")

    def test_refusals_cover_unsupported_schema_case_and_invalid_shape(self):
        packet = json.loads(FRACTION.read_bytes())
        for change, code in (
            ({"schema": "other-v2"}, "CASE_SCHEMA_UNSUPPORTED"),
            ({"case_id": "../../another.py"}, "CASE_UNSUPPORTED"),
            ({"command": "ignored"}, "CASE_PACKET_INVALID"),
            ({"input": {"n": "157", "denominators": "123"}}, "FRACTION_INPUT_INVALID"),
            ({"expected": {"verdict": "REPLAY_MATCH"}}, "CASE_PACKET_INVALID"),
        ):
            with self.subTest(change=change), self.assertRaises(projection.ConnectRefusal) as caught:
                case.verify_case({**packet, **change})
            self.assertEqual(caught.exception.code, code)

    def test_file_parser_refuses_duplicate_fields_and_oversized_packets(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "packet.json"
            for raw in (b'{"schema":1,"schema":2}', b" " * (case.MAX_FILE_BYTES + 1)):
                file.write_bytes(raw)
                code, result = run_cli("verify", file)
                self.assertEqual((code, result["code"]), (2, "CASE_PACKET_INVALID"))


@unittest.skipUnless(find_spec("mcp") is not None, "requires the pinned MCP SDK")
class ExactCaseWireTests(unittest.IsolatedAsyncioTestCase):
    async def test_source_client_replays_both_domains_and_refuses_altered_packet(self):
        from mcp import Client, StdioServerParameters

        optimize = ["-O"] if sys.flags.optimize else []
        params = StdioServerParameters(command=sys.executable, args=[*optimize, "-B", "-m", "mathcase.connect.mcp_server"])
        async with Client(params, read_timeout_seconds=10) as client:
            listing = await client.list_tools()
            names = {tool.name for tool in listing.tools}
            expected = {
                "mathcase_check_fraction", "mathcase_check_case", "mathcase_continue_pipeline",
                "mathcase_find_case", "mathcase_get_evidence", "mathcase_overview",
                "mathcase_pipeline_status", "mathcase_r0b_receipt", "mathcase_replay",
                "mathcase_start_pipeline", "mathcase_system_map", "mathcase_check_lean_revision",
                "mathcase_get_lean_revision_case", "mathcase_replay_lean_revision",
                "mathcase_get_coverage", "mathcase_plain_question",
                "mathcase_check_math",
                "mathcase_guided_step", "mathcase_get_guided_prompt",
            }
            self.assertEqual(names, expected)
            for path in (FRACTION, MIDPOINT):
                packet = json.loads(path.read_bytes())
                # ``mathcase_verify_case`` is a legacy compatibility alias and
                # is intentionally hidden from the compact/source listing.
                # Exercise the declared catalog replay tool so this test is
                # validating the advertised wire contract rather than relying
                # on an unlisted compatibility call.
                result = await client.call_tool("mathcase_replay", {"packet": packet})
                self.assertFalse(result.is_error)
                expected = case.verify_case(packet)
                expected["data"].update({
                    "claim_class": "bounded_computation",
                    "check_class": "independently_recomputed",
                })
                self.assertEqual(result.structured_content, expected)
            packet["input"]["A"] = [1, 1]
            result = await client.call_tool("mathcase_replay", {"packet": packet})
            self.assertEqual(result.structured_content["code"], "CASE_REPLAY_MISMATCH")
            result = await client.call_tool("mathcase_replay", {"packet": str(MIDPOINT)})
            self.assertEqual(result.structured_content["code"], "REPLAY_INVALID")

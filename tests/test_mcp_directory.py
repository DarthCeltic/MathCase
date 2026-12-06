from __future__ import annotations

import asyncio
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

from mathcase.connect import fraction_server, mcp_server


TOOL_INVALID_INPUTS = {
    "mathcase_check_fraction": lambda: fraction_server.mathcase_check_fraction("x", ["1", "2", "3"]),
    "mathcase_find_case": lambda: fraction_server.mathcase_find_case("x" * 501),
    "mathcase_get_evidence": lambda: fraction_server.mathcase_get_evidence("missing-case"),
    "mathcase_check_case": lambda: fraction_server.mathcase_check_case("missing-case", "{}"),
    "mathcase_replay": lambda: fraction_server.mathcase_replay({}),
    "mathcase_get_coverage": lambda: fraction_server.mathcase_get_coverage(unexpected=1),
    "mathcase_plain_question": lambda: fraction_server.mathcase_plain_question(""),
    "mathcase_check_math": lambda: fraction_server.mathcase_check_math("evaluate", "x", "1"),
    "mathcase_get_guided_prompt": lambda: fraction_server.mathcase_get_guided_prompt(unexpected=1),
    "mathcase_overview": lambda: mcp_server.mathcase_overview(unexpected=1),
    "mathcase_r0b_receipt": lambda: mcp_server.mathcase_r0b_receipt(unexpected=1),
    "mathcase_system_map": lambda: mcp_server.mathcase_system_map(unexpected=1),
    "mathcase_start_pipeline": lambda: mcp_server.mathcase_start_pipeline(""),
    "mathcase_continue_pipeline": lambda: mcp_server.mathcase_continue_pipeline(action=""),
    "mathcase_guided_step": lambda: mcp_server.mathcase_guided_step(step=""),
    "mathcase_pipeline_status": lambda: mcp_server.mathcase_pipeline_status(checkpoint={}),
    "mathcase_get_lean_revision_case": lambda: mcp_server.mathcase_get_lean_revision_case(unexpected=1),
    "mathcase_check_lean_revision": lambda: mcp_server.mathcase_check_lean_revision(""),
    "mathcase_replay_lean_revision": lambda: mcp_server.mathcase_replay_lean_revision({}),
}

SOURCE_INVALID_INPUTS = {
    "mathcase_find_fraction_case": lambda: fraction_server.mathcase_find_fraction_case(""),
    "mathcase_get_fraction_evidence": lambda: fraction_server.mathcase_get_fraction_evidence("missing-case"),
    "mathcase_find_midpoint_case": lambda: fraction_server.mathcase_find_midpoint_case(""),
    "mathcase_get_midpoint_evidence": lambda: fraction_server.mathcase_get_midpoint_evidence("missing-case"),
    "mathcase_check_midpoint": lambda: fraction_server.mathcase_check_midpoint([], [], []),
    "mathcase_check_arithmetic": lambda: fraction_server.mathcase_check_arithmetic(""),
    "mathcase_verify_arithmetic_receipt": lambda: fraction_server.mathcase_verify_arithmetic_receipt({}),
}


class McpDirectoryTests(unittest.TestCase):
    def test_every_registered_tool_has_directory_metadata(self):
        hosted_tools = asyncio.run(mcp_server.mcp.list_tools())
        self.assertEqual({tool.name for tool in hosted_tools}, set(TOOL_INVALID_INPUTS))
        self._assert_metadata(hosted_tools)

        for compact in (False, True):
            source_tools = asyncio.run(
                fraction_server.create_server(include_local=True, compact=compact).list_tools()
            )
            self._assert_metadata(source_tools)

    def _assert_metadata(self, tools):
        for tool in tools:
            with self.subTest(tool=tool.name):
                self.assertTrue(tool.title and tool.title.strip())
                annotations = tool.annotations
                self.assertTrue(annotations.read_only_hint or annotations.destructive_hint)
                self.assertNotRegex(tool.description or "", r"(?i)\bcall\s+mathcase_|\buse\s+mathcase_")
                self.assertNotRegex(tool.description or "", r"(?i)\bpromot(?:e|ion)\b")

    def test_server_instructions_describe_the_surface_without_client_routing(self):
        for instructions in (
            mcp_server.INSTRUCTIONS,
            fraction_server.create_server(include_local=True, compact=True).instructions,
        ):
            self.assertIn("bounded mathematical checks", instructions)
            self.assertIn("no provider calls", instructions)
            self.assertNotRegex(instructions, r"(?i)\bcall\s+mathcase_|\buse\s+mathcase_")
            self.assertNotRegex(instructions, r"(?i)\bpromot(?:e|ion)\b")

    def test_each_registered_tool_returns_a_structured_invalid_input(self):
        for name, invoke in TOOL_INVALID_INPUTS.items():
            with self.subTest(tool=name):
                result = invoke()
                self.assertIsInstance(result, dict)
                self.assertIn("code", result)
                self.assertNotEqual(result["code"], "INTERNAL_SERVER_ERROR")
                self.assertTrue(result.get("reason") or result.get("why"))

    def test_each_legacy_source_tool_returns_a_structured_invalid_input(self):
        for name, invoke in SOURCE_INVALID_INPUTS.items():
            with self.subTest(tool=name):
                result = invoke()
                self.assertIsInstance(result, dict)
                self.assertIn("code", result)
                self.assertNotEqual(result["code"], "INTERNAL_SERVER_ERROR")
                self.assertTrue(result.get("reason") or result.get("why"))

    @unittest.skipUnless(find_spec("mcp") is not None, "requires the pinned MCP SDK")
    def test_protocol_call_for_every_tool_returns_a_useful_invalid_input(self):
        """Exercise the advertised wire surface, not only Python wrappers."""
        invalid = {
            "mathcase_check_fraction": {"n": "not-an-integer", "denominators": []},
            "mathcase_find_case": {"question": 3},
            "mathcase_get_evidence": {"case_id": 3},
            "mathcase_check_case": {"case_id": 3, "inputs": []},
            "mathcase_replay": {"packet": "not-json"},
            "mathcase_get_coverage": {"unexpected": True},
            "mathcase_plain_question": {"claim": 3},
            "mathcase_check_math": {"kind": "evaluate", "problem": 3, "answer": "1"},
            "mathcase_get_guided_prompt": {"unexpected": True},
            "mathcase_overview": {"unexpected": True},
            "mathcase_r0b_receipt": {"unexpected": True},
            "mathcase_system_map": {"unexpected": True},
            "mathcase_start_pipeline": {"claim": 3},
            "mathcase_continue_pipeline": {"pipeline_id": 3, "action": 3},
            "mathcase_guided_step": {"pipeline_id": 3, "step": 3},
            "mathcase_pipeline_status": {"pipeline_id": 3},
            "mathcase_get_lean_revision_case": {"unexpected": True},
            "mathcase_check_lean_revision": {"source": 3},
            "mathcase_replay_lean_revision": {"receipt": "not-json"},
        }
        no_input_tools = {
            "mathcase_get_coverage", "mathcase_get_guided_prompt", "mathcase_overview",
            "mathcase_r0b_receipt", "mathcase_system_map", "mathcase_get_lean_revision_case",
        }

        async def exercise():
            import anyio
            from mcp import Client, StdioServerParameters

            params = StdioServerParameters(
                command=sys.executable,
                cwd=str(Path(__file__).resolve().parents[1]),
                args=["-B", "-m", "mathcase.connect.mcp_server"],
            )
            async with Client(params, read_timeout_seconds=10) as client:
                names = {tool.name for tool in (await client.list_tools()).tools}
                self.assertEqual(names, set(invalid))
                for name, arguments in invalid.items():
                    with self.subTest(tool=name):
                        try:
                            result = await client.call_tool(name, arguments)
                        except Exception as exc:  # SDK-side schema rejection is still a useful protocol error.
                            self.assertTrue(str(exc).strip())
                            continue
                        if result.is_error:
                            continue
                        content = result.structured_content or {}
                        if name in no_input_tools:
                            # These tools have no user input to validate; the wire
                            # call is intentionally a successful read-only call.
                            self.assertNotEqual(content.get("code"), "INTERNAL_SERVER_ERROR")
                            continue
                        self.assertIn("code", content)
                        self.assertNotEqual(content.get("code"), "INTERNAL_SERVER_ERROR")
                        self.assertTrue(content.get("reason") or content.get("why"))

            await anyio.sleep(0)

        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()

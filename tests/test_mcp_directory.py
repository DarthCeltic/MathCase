from __future__ import annotations

import asyncio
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


if __name__ == "__main__":
    unittest.main()

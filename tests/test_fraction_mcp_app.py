from __future__ import annotations

from importlib.util import find_spec
import json
import unittest

from mathcase.connect.fractions import check_fraction


HAS_MCP = find_spec("mcp") is not None
WITNESS = {"n": "157", "denominators": ["40", "2094", "6575160"]}
ALTERED = {"n": "157", "denominators": ["40", "2094", "6575161"]}


@unittest.skipUnless(HAS_MCP, "requires the pinned requirements-mcp.txt dependency")
class FractionMCPAppTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        from mcp.server import MCPServer

        from mathcase.connect.fraction_app import build_fraction_app
        from mathcase.connect.mcp_server import READ_ONLY, mathcase_check_fraction

        app = build_fraction_app(mathcase_check_fraction, annotations=READ_ONLY)
        self.server = MCPServer("mathcase-fraction-app-test", extensions=[app])

    async def test_app_client_discovers_and_reads_self_contained_resource(self):
        from mcp import Client
        from mcp.client import advertise
        from mcp.server.apps import APP_MIME_TYPE, EXTENSION_ID

        from mathcase.connect.fraction_app import CHECK_TOOL, HTML_PATH, URI

        apps_client = advertise(EXTENSION_ID, {"mimeTypes": [APP_MIME_TYPE]})
        async with Client(self.server, extensions=[apps_client]) as client:
            self.assertIn(EXTENSION_ID, client.server_capabilities.extensions)
            tool, = (await client.list_tools()).tools
            self.assertEqual(tool.name, CHECK_TOOL)
            self.assertTrue(tool.annotations.read_only_hint)
            self.assertEqual(tool.meta["ui"]["resourceUri"], URI)
            resource, = (await client.list_resources()).resources
            self.assertEqual(str(resource.uri), URI)
            self.assertEqual(resource.mime_type, APP_MIME_TYPE)
            html, = (await client.read_resource(URI)).contents
            self.assertEqual(str(html.uri), URI)
            self.assertEqual(html.mime_type, APP_MIME_TYPE)
            self.assertEqual(html.text, HTML_PATH.read_text(encoding="utf-8"))
            self.assertEqual(html.meta["ui"], {"prefersBorder": False})

    async def test_tool_result_is_identical_with_and_without_app_support(self):
        from mcp import Client
        from mcp.client import advertise
        from mcp.server.apps import APP_MIME_TYPE, EXTENSION_ID
        from mcp.types import TextContent

        from mathcase.connect.fraction_app import CHECK_TOOL
        from mathcase.connect.mcp_server import mathcase_check_fraction
        from mathcase.connect.projection import CONTRACT

        supports_apps = advertise(EXTENSION_ID, {"mimeTypes": [APP_MIME_TYPE]})
        for mode, extensions in (("legacy", []), ("auto", []), ("auto", [supports_apps])):
            with self.subTest(mode=mode, apps=bool(extensions)):
                async with Client(self.server, mode=mode, extensions=extensions) as client:
                    for inputs in (WITNESS, ALTERED):
                        result = await client.call_tool(CHECK_TOOL, inputs)
                        expected = mathcase_check_fraction(**inputs)
                        self.assertFalse(result.is_error)
                        self.assertEqual(result.structured_content, expected)
                        self.assertEqual(len(result.content), 2)
                        printout, content = result.content
                        self.assertIsInstance(printout, TextContent)
                        self.assertIn("# MathCase", printout.text)
                        self.assertIsInstance(content, TextContent)
                        self.assertEqual(json.loads(content.text), expected)
                    refused = await client.call_tool(
                        CHECK_TOOL, {"n": "157", "denominators": ["40", "40", "6575160"]}
                    )
                    self.assertFalse(refused.is_error)
                    self.assertEqual(refused.structured_content["contract"], CONTRACT)
                    self.assertEqual(refused.structured_content["code"], "FRACTION_INPUT_INVALID")

    async def test_answer_app_is_bound_and_renders_refusal_without_html_interpretation(self):
        from mcp import Client
        from mcp.client import advertise
        from mcp.server.apps import APP_MIME_TYPE, EXTENSION_ID

        from mathcase.connect import fraction_server
        from mathcase.connect.answer_printout import ANSWER_APP_URI

        app = fraction_server.create_server(include_local=True, compact=True)
        supports_apps = advertise(EXTENSION_ID, {"mimeTypes": [APP_MIME_TYPE]})
        async with Client(app, extensions=[supports_apps]) as client:
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
            for name in ("mathcase_plain_question", "mathcase_check_math", "mathcase_check_case"):
                self.assertEqual(tools[name].meta["ui"]["resourceUri"], ANSWER_APP_URI)
            resource, = [resource for resource in (await client.list_resources()).resources if str(resource.uri) == ANSWER_APP_URI]
            html, = (await client.read_resource(ANSWER_APP_URI)).contents
            self.assertIn("textContent", html.text)
            answer = await client.call_tool("mathcase_plain_question", {"claim": "Is 7 times 8 equal to 54?"})
            self.assertIn("False", answer.content[0].text)
            refused = await client.call_tool("mathcase_check_math", {"kind": "evaluate", "problem": "1/0", "answer": "0"})
            self.assertIn("did not certify", refused.content[0].text)

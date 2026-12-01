from __future__ import annotations

import hashlib
import json
import base64
from importlib.util import find_spec
import sys
import unittest

from mathcase.connect import midpoint, projection


class MidpointMCPTests(unittest.TestCase):
    def test_right_angle_receipt_matches_board_contract(self):
        result = midpoint.check_midpoint([0, 0], [1, 0], [0, 2])["data"]
        self.assertEqual(result["status"], "RIGHT_ANGLE_EQUAL_DISTANCES")
        self.assertEqual(result["computed"]["dot_product"], "0")
        self.assertEqual(result["computed"]["four_squared_distances"], ["5", "5", "5"])
        receipt = result["receipt"]
        core = dict(receipt)
        digest = core.pop("receipt_sha256")
        expected = hashlib.sha256(
            json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest()
        self.assertEqual(digest, expected)
        self.assertEqual(receipt["theorem"]["source_sha256"], midpoint.SOURCE_SHA256)
        self.assertTrue(result["board_url"].startswith(midpoint.BOARD_URL + "#midpoint-receipt="))
        token = result["board_url"].split("=", 1)[1]
        linked = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        self.assertEqual(linked, receipt)

    def test_changed_condition_is_false_and_has_a_new_receipt(self):
        right = midpoint.check_midpoint([0, 0], [1, 0], [0, 2])["data"]
        changed = midpoint.check_midpoint([0, 0], [1, 0], [1, 2])["data"]
        self.assertEqual(changed["status"], "NOT_RIGHT_ANGLE")
        self.assertEqual(changed["computed"]["dot_product"], "1")
        self.assertNotEqual(
            changed["receipt"]["receipt_sha256"], right["receipt"]["receipt_sha256"]
        )

    def test_translation_does_not_change_the_exact_result(self):
        original = midpoint.check_midpoint([0, 0], [1, 0], [0, 2])["data"]
        shifted = midpoint.check_midpoint([7, -3], [8, -3], [7, -1])["data"]
        self.assertEqual(shifted["status"], original["status"])
        self.assertEqual(shifted["computed"]["dot_product"], original["computed"]["dot_product"])
        self.assertEqual(
            shifted["computed"]["four_squared_distances"],
            original["computed"]["four_squared_distances"],
        )

    def test_invalid_coordinates_are_refused(self):
        invalid = [
            ([0, 0], [1, 0], ["0", 2]),
            ([0, 0], [1], [0, 2]),
            ([0, 0], [1, 0], [0, 1_000_001]),
            ([True, 0], [1, 0], [0, 2]),
        ]
        for A, B, C in invalid:
            with self.subTest(A=A, B=B, C=C):
                with self.assertRaises(projection.ConnectRefusal) as refused:
                    midpoint.check_midpoint(A, B, C)
                self.assertEqual(refused.exception.code, "MIDPOINT_INPUT_INVALID")

    def test_catalog_discovery_and_evidence(self):
        result = midpoint.find_case("Can the midpoint of a right triangle be equally far?")
        self.assertEqual(result["data"]["matches"][0]["case_id"], midpoint.CASE_ID)
        evidence = midpoint.get_evidence(midpoint.CASE_ID)
        self.assertIn("integer-coordinate", evidence["data"]["scope"])
        self.assertEqual(
            midpoint.find_case("What is a prime graph coloring?")["data"]["matches"], []
        )
        with self.assertRaises(projection.ConnectRefusal):
            midpoint.get_evidence("unlisted-case")


@unittest.skipUnless(find_spec("mcp") is not None, "requires the pinned requirements-mcp.txt dependency")
class MidpointMCPWireTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_preserves_raw_coordinate_types_at_the_tool_boundary(self):
        from mcp import Client, StdioServerParameters

        params = StdioServerParameters(
            command=sys.executable,
            args=["-B", "-m", "mathcase.connect.mcp_server"],
        )

        async with Client(params, read_timeout_seconds=5) as client:
            tools = await client.list_tools()
            midpoint_tool = next(tool for tool in tools.tools if tool.name == "mathcase_check_midpoint")
            for name in ("A", "B", "C"):
                with self.subTest(schema=name):
                    self.assertEqual(
                        midpoint_tool.input_schema["properties"][name],
                        {
                            "items": {"type": "integer"},
                            "maxItems": 2,
                            "minItems": 2,
                            "title": name,
                            "type": "array",
                        },
                    )
            valid = await client.call_tool(
                "mathcase_check_midpoint", {"A": [0, 0], "B": [1, 0], "C": [0, 2]}
            )
            self.assertFalse(valid.is_error)
            self.assertEqual(valid.structured_content["data"]["status"], "RIGHT_ANGLE_EQUAL_DISTANCES")

            for bad in (
                {"A": [True, 0], "B": [1, 0], "C": [0, 2]},
                {"A": [0, 0], "B": [1, 0], "C": ["0", 2]},
                {"A": [0, 0], "B": [1, 0], "C": [0.0, 2]},
                # The pinned SDK must not turn a JSON-text container into a
                # coordinate list before the checker sees it.
                {"A": "[0,0]", "B": [1, 0], "C": [0, 2]},
            ):
                with self.subTest(bad=bad):
                    refused = await client.call_tool("mathcase_check_midpoint", bad)
                    self.assertFalse(refused.is_error)
                    self.assertTrue(refused.structured_content["refused"])
                    self.assertEqual(refused.structured_content["code"], "MIDPOINT_INPUT_INVALID")


if __name__ == "__main__":
    unittest.main()

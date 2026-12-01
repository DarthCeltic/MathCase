from __future__ import annotations

import hashlib
import json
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
        self.assertEqual(result["board_url"], midpoint.BOARD_URL)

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


if __name__ == "__main__":
    unittest.main()

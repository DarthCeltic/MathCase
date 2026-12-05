import unittest

from mathcase.connect import coverage


class CoverageMapTests(unittest.TestCase):
    def test_engine_map_has_states_examples_and_boundaries(self):
        result = coverage.get_map()
        data = result["data"]
        self.assertEqual(data["schema"], "mathcase-coverage-map-v1")
        self.assertGreaterEqual(len(data["entries"]), 8)
        self.assertEqual({row["state"] for row in data["entries"]}, {
            "answers", "recognised_not_yet_checkable", "not_yet",
        })
        for row in data["entries"]:
            self.assertTrue(row["kind"])
            self.assertTrue(row["examples"])
            self.assertTrue(row["checked_by"])
            self.assertTrue(row["boundary"])

    def test_map_is_copy_safe_and_keeps_open_claims_bounded(self):
        first = coverage.get_map()["data"]
        first["entries"][0]["examples"].append("tampered")
        second = coverage.get_map()["data"]
        self.assertNotIn("tampered", second["entries"][0]["examples"])
        open_rows = [row for row in second["entries"] if row["state"] == "not_yet"]
        self.assertTrue(any("Explore" in row["checked_by"] for row in open_rows))


if __name__ == "__main__":
    unittest.main()

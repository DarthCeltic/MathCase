import unittest

from mathcase.connect import catalog, recorded_lean, research_evidence


class ResearchEvidenceAndWorkerTests(unittest.TestCase):
    def test_empty_catalog_points_to_live_finite_and_saved_research_records(self):
        rows = catalog.find_case()["data"]["matches"]
        self.assertEqual(rows[0]["case_id"], "ising-fixed-eight-by-eight-cut-counts")
        self.assertIn("r0b-nat-add-assoc-v1", [row["case_id"] for row in rows])
        self.assertIn("ramsey-r66-paley101-v1", [row["case_id"] for row in rows])

    def test_named_research_handoffs_are_pinned_and_not_live_checkers(self):
        for prompt, case_id in (
            ("Find the saved proof of the known Ramsey bound R(6,6) >= 102.", "ramsey-r66-paley101-v1"),
            ("Who constructed the 101-vertex graph used in the known lower bound R(6,6) >= 102, and what source can I inspect?", "ramsey-r66-paley101-v1"),
            ("Is sqrt(2) rational?", "prime-sqrt2-source-replay-v1"),
            ("Show saved fixed-density Ising log-concavity checks.", "ising-fixed-density-log-concavity-v1"),
        ):
            with self.subTest(prompt=prompt):
                first = catalog.find_case(prompt)["data"]["matches"][0]
                self.assertEqual(first["case_id"], case_id)
                self.assertEqual(first["tool"], "mathcase_get_evidence")
                evidence = catalog.get_evidence(case_id)["data"]
                self.assertEqual(evidence["availability"], "package-replay")
                self.assertEqual(evidence["checker_status"], "NOT_EXECUTED_BY_HOSTED_SERVICE")
                self.assertEqual(evidence["fresh_compilation_status"], "NOT_RUN")
                self.assertEqual(evidence["lean_status"], "NOT_RUN_ON_HOST")
                self.assertEqual(evidence["source_revision"], research_evidence._records()[case_id]["source"]["revision"])
                self.assertTrue(evidence["replay_command"])
                self.assertTrue(evidence["source_readme"].startswith("https://github.com/"))

        self.assertEqual(catalog.find_case("What is R(5,5)?")["data"]["matches"], [])

    def test_r66_source_and_public_snapshot_links_are_distinct_and_pinned(self):
        evidence = research_evidence.get_evidence("ramsey-r66-paley101-v1")["data"]
        self.assertEqual(evidence["source_revision"], "558625c51c3a083826681222728ae0b296906da7")
        self.assertEqual(evidence["source_readme"], "https://github.com/DarthCeltic/DarthCeltic.github.io/blob/558625c51c3a083826681222728ae0b296906da7/evidence/finite-graphs/ramsey-r66-paley101/README.md")
        self.assertEqual(evidence["public_artifact_snapshot"], {
            "repository": "DarthCeltic/MathCase",
            "revision": "9d44cbe937d0c55149c80e004c72b0caa9dc46f8",
            "readme": "reproduction/ramsey-r66-paley101-v1/README.md",
            "url": "https://github.com/DarthCeltic/MathCase/blob/9d44cbe937d0c55149c80e004c72b0caa9dc46f8/reproduction/ramsey-r66-paley101-v1/README.md",
        })

    def test_r0b_control_error_and_fresh_worker_are_verified_before_exposure(self):
        evidence = recorded_lean.get_evidence()["data"]
        controls = evidence["verified_controls"]
        broken = controls["broken_control"]
        self.assertEqual(controls["saved_trace_replay"], "PASS_SAVED_R0B_TEACHING_TRACE")
        self.assertEqual(broken["changed_line"], 17)
        self.assertEqual((broken["replaces"], broken["replacement"]), ("rw [ih]", "rfl"))
        self.assertEqual(broken["error_line"], 17)
        self.assertIn("Tactic `rfl` failed", broken["raw_diagnostic"])
        self.assertEqual(broken["diagnostic_utf8_sha256"], "7573743b3a9ecac8d34dc7cca8e4100d3b399f4c388d76723e8c06fe552d66f7")
        worker = controls["fresh_local_worker"]
        self.assertEqual(worker["status"], "FRESH_WORKER_PASS_LOCAL_OFFLINE")
        self.assertEqual(worker["host_execution_status"], "NOT_RUN_ON_HOST")
        self.assertEqual(worker["exit_code"], 0)
        self.assertEqual(worker["worker_limits"]["process_memory_bytes"], 512 * 1024 * 1024)
        self.assertIn("rw [ih]", worker["rewrite_step"])
        self.assertEqual(worker["post_rewrite_trace_data"], "")
        self.assertEqual(worker["fresh_negative_control"]["status"], "FRESH_WORKER_NEGATIVE_CONTROL_PASS")
        self.assertTrue(worker["fresh_negative_control"]["matches_saved_stdout"])
        self.assertEqual(worker["fresh_negative_control"]["diagnostic_utf8_sha256"], broken["diagnostic_utf8_sha256"])
        self.assertTrue(controls["worker_source_url"].endswith("R0bRewrite.lean"))


if __name__ == "__main__":
    unittest.main()

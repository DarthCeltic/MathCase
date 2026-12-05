import unittest

from mathcase.connect import catalog, recorded_lean, research_evidence


class ResearchEvidenceAndWorkerTests(unittest.TestCase):
    def test_empty_catalog_lists_all_ported_ids(self):
        rows = catalog.find_case()["data"]["matches"]
        ids = {row["case_id"] for row in rows}
        self.assertTrue({
            "ising-fixed-eight-by-eight-cut-counts",
            "diagonal-quadratic-modular-descent",
            "odd-sum-parity",
            "r0b-nat-add-assoc-v1",
            "ramsey-r66-paley101-v1",
            "prime-sqrt2-source-replay-v1",
            "ising-fixed-density-log-concavity-v1",
        } <= ids)
        self.assertEqual(len(rows), 18)

    def test_named_research_handoffs_keep_their_boundaries(self):
        for prompt, case_id in (
            ("Find the saved proof of the known Ramsey bound R(6,6) >= 102.", "ramsey-r66-paley101-v1"),
            ("Who constructed the 101-vertex graph used in the known lower bound R(6,6) >= 102, and what source can I inspect?", "ramsey-r66-paley101-v1"),
            ("Is sqrt(2) rational?", "prime-sqrt2-source-replay-v1"),
            ("Show saved fixed-density Ising log-concavity checks.", "ising-fixed-density-log-concavity-v1"),
        ):
            with self.subTest(prompt=prompt):
                first = catalog.find_case(prompt)["data"]["matches"][0]
                self.assertEqual(first["case_id"], case_id)
                if case_id == "prime-sqrt2-source-replay-v1":
                    self.assertEqual(first["tool"], "mathcase_get_evidence")
                    evidence = catalog.get_evidence(case_id)["data"]
                    self.assertEqual(evidence["availability"], "package-replay")
                    self.assertFalse(evidence["live_checker"])
                else:
                    self.assertEqual(first["tool"], "mathcase_check_case")
                    self.assertIn(first["availability"], {"live", "package-replay"})

        self.assertEqual(catalog.find_case("What is R(5,5)?")["data"]["matches"], [])

    def test_allowlist_and_package_records_are_distinct(self):
        rows = research_evidence._records()
        self.assertEqual(set(rows), research_evidence.ALLOWED_IDS)
        for case_id in rows:
            direct = research_evidence.get_evidence(case_id)["data"]
            self.assertEqual(direct["availability"], "package-replay")
            self.assertEqual(direct["checker_status"], "NOT_EXECUTED_BY_HOSTED_SERVICE")
            self.assertEqual(direct["fresh_compilation_status"], "NOT_RUN")
            self.assertEqual(direct["lean_status"], "NOT_RUN_ON_HOST")
            self.assertTrue(direct["replay_command"])

    def test_r0b_control_error_and_fresh_worker_are_verified_before_exposure(self):
        evidence = recorded_lean.get_evidence()["data"]
        controls = evidence["verified_controls"]
        broken = controls["broken_control"]
        self.assertEqual(controls["saved_trace_replay"], "PASS_SAVED_R0B_TEACHING_TRACE")
        self.assertEqual(broken["changed_line"], 17)
        self.assertEqual((broken["replaces"], broken["replacement"]), ("rw [ih]", "rfl"))
        self.assertEqual(broken["error_line"], 17)
        self.assertIn("rfl", broken["raw_diagnostic"])
        worker = controls["fresh_local_worker"]
        self.assertEqual(worker["status"], "FRESH_WORKER_PASS_LOCAL_OFFLINE")
        self.assertEqual(worker["host_execution_status"], "NOT_RUN_ON_HOST")
        self.assertEqual(worker["exit_code"], 0)
        self.assertEqual(worker["worker_limits"]["process_memory_bytes"], 512 * 1024 * 1024)
        self.assertTrue(controls["worker_source_url"].endswith("R0bRewrite.lean"))


if __name__ == "__main__":
    unittest.main()


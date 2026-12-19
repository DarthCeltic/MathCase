"""Saved-pilot reopening checks using copies of actual local receipts.

These pilots are deliberately owner-local. A clean clone without them skips this
module; it retains the original packaged hero through its separate tests.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import prime_pilot_records as pilot


class SavedDispatcher:
    def __init__(self, runs):
        self.runs = deepcopy(runs)

    def get_run(self, run_id):
        if run_id not in self.runs:
            raise ValueError("Saved run is unavailable")
        return deepcopy(self.runs[run_id])


class PrimePilotRecordsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(__file__).resolve().parents[1]
        if not (cls.source / pilot.RESULTS_PATH).is_file():
            raise unittest.SkipTest("Owner-local matched-pilot receipts are absent")
        # get_run validates completion artifacts and original per-run cost rows;
        # this is a read only receipt lookup, never a dispatch or checker action.
        from proofdesk_dispatch import ProofDeskDispatcher
        import serve_ui_preview
        dispatcher = ProofDeskDispatcher(cls.source)
        cls.base = serve_ui_preview._prime_model_case_context(cls.source, dispatcher)
        cls.actual_runs = {run_id: dispatcher.get_run(run_id) for run_id in pilot.PILOT_MODELS}

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="mathcase-pilot-read-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.dispatcher = SavedDispatcher(self.actual_runs)
        self.base_copy = deepcopy(self.base)
        paths = {pilot.RESULTS_PATH, pilot.PILOT_DIR + "/forecast.json", pilot.PILOT_DIR + "/frozen-provider-context.json"}
        linkage = self.base["saved_run_linkage"]
        paths.add(linkage["source_binding_path"])
        binding = json.loads((self.source / linkage["source_binding_path"]).read_bytes())
        paths.add(binding["source_path"])
        for run in self.actual_runs.values():
            paths.update(item["path"] for item in run["artifacts"])
            paths.update([run["launch_receipt"], run["completion_receipt"]])
        for path in paths:
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.source / path, destination)
        self.nemotron, self.qwen, self.deepseek = pilot.PILOT_MODELS

    def test_actual_qwen_and_deepseek_reopen_their_own_passes(self):
        for run_id, cost in ((self.qwen, 490), (self.deepseek, 1860)):
            with self.subTest(run_id=run_id):
                value = pilot.read_pilot_context(self.root, self.dispatcher, self.base_copy, run_id)
                selected = value["selected_run"]
                self.assertEqual(selected["run_id"], run_id)
                self.assertEqual(selected["model_id"], pilot.PILOT_MODELS[run_id])
                self.assertEqual(selected["status"], "PASSED")
                self.assertTrue(selected["kernel_passed"])
                self.assertTrue(selected["axioms_passed"])
                self.assertEqual(value["case_cost_micros"], cost)
                self.assertEqual(value["case_revision_sha256"], self.base["case_revision_sha256"])
                self.assertNotEqual(value["provider_context"]["sha256"], self.base["provider_context"]["sha256"])
                self.assertIsNone(value["child_reuse"])
                self.assertIsNone(value["expositor"])
                self.assertEqual(value["historical_attempt_label"], "Historical attempt")
                self.assertEqual(len(value["runs"]), 4)
                self.assertTrue(all(self.base["selected_run"]["run_id"] not in item["path"] for item in value["sources"]))
        self.assertEqual(self.base_copy, self.base, "Selecting history must not mutate the original result")

    def test_actual_nemotron_no_candidate_never_inherits_original_pass(self):
        value = pilot.read_pilot_context(self.root, self.dispatcher, self.base_copy, self.nemotron)
        self.assertEqual(value["selected_run"]["status"], "NO_PROOF_PROPOSED")
        self.assertEqual(value["selected_run"]["proof"], "")
        self.assertFalse(value["selected_run"]["kernel_passed"])
        self.assertIsNone(value["selected_run"]["lean_receipt_path"])
        self.assertEqual(value["case_cost_micros"], 435)
        self.assertEqual(value["provider_attempts"][0]["lean_status"], "NOT_CHECKED_NO_CANDIDATE")

    def test_missing_historical_launch_binding_is_labeled_not_fabricated(self):
        value = pilot.read_pilot_context(self.root, self.dispatcher, self.base_copy, self.qwen)
        self.assertEqual(value["pilot_binding_status"], "RETROSPECTIVE_EXACT_STATEMENT_SOURCE_CONTEXT_BINDING")
        self.assertIsNone(value["saved_run_linkage"]["dispatch_case_id"])
        self.assertIn("No launch binding was created", " ".join(value["pilot_summary_notes"]))

    def test_deepseek_summary_typo_does_not_replace_original_response(self):
        value = pilot.read_pilot_context(self.root, self.dispatcher, self.base_copy, self.deepseek)
        self.assertEqual(value["pilot_binding_status"], "EXACT_DISPATCH_CASE_BINDING_V2")
        self.assertIn("summary response digest differs", " ".join(value["pilot_summary_notes"]))
        self.assertEqual(value["provider_attempts"][0]["provider_response_sha256"], "58787c131d25ae9caf385acde05ca2cc5dbe1cfb5d0ffc380aee29ae2f17e50a")

    def test_wrong_original_revision_and_wrong_launch_binding_fail(self):
        self.base_copy["case_revision_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "different original case"):
            pilot.read_pilot_context(self.root, self.dispatcher, self.base_copy, self.qwen)
        self.dispatcher.runs[self.deepseek]["case_binding"]["case_id"] = "unrelated-case"
        with self.assertRaisesRegex(ValueError, "different case/revision"):
            pilot.read_pilot_context(self.root, self.dispatcher, self.base, self.deepseek)

    def test_changed_problem_context_and_missing_receipt_fail_closed(self):
        path = self.root / ("data/local/verification/proofdesk-ui-dispatch-r1/" + self.qwen + "/problem.json")
        path.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "digest"):
            pilot.read_pilot_context(self.root, self.dispatcher, self.base, self.qwen)
        self.dispatcher.runs.pop(self.deepseek)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            pilot.read_pilot_context(self.root, self.dispatcher, self.base, self.deepseek)
        histories = pilot.available_pilot_runs(self.root, self.dispatcher, self.base)
        self.assertEqual([item["run_id"] for item in histories], [pilot.ORIGINAL_RUN, self.nemotron])

    def test_changed_kernel_state_is_rejected_even_if_fixture_ref_is_updated(self):
        run = self.dispatcher.runs[self.qwen]
        evidence_id = run["attempts"][0]["evidence_ids"][0]
        path = "data/local/verification/proofdesk-ui-dispatch-r1/" + self.qwen + "/lean-receipts/" + evidence_id + ".json"
        receipt = json.loads((self.root / path).read_bytes())
        receipt["kernel_passed"] = False
        raw = json.dumps(receipt).encode()
        (self.root / path).write_bytes(raw)
        next(item for item in run["artifacts"] if item["path"] == path)["sha256"] = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError, "passing kernel"):
            pilot.read_pilot_context(self.root, self.dispatcher, self.base, self.qwen)

    def test_unknown_run_and_changed_index_are_refused(self):
        with self.assertRaisesRegex(ValueError, "not an approved"):
            pilot.read_pilot_context(self.root, self.dispatcher, self.base, self.qwen + "-other")
        path = self.root / pilot.RESULTS_PATH
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "digest"):
            pilot.read_pilot_context(self.root, self.dispatcher, self.base, self.qwen)


if __name__ == "__main__":
    unittest.main()

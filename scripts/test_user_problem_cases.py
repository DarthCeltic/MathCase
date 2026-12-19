from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import serve_ui_preview
import user_problem_cases
from problem_drafts import ProblemDraftStore, REQUEST_SCHEMA
from proofdesk_dispatch import PROFILE_DIR_REL, ProofDeskDispatcher, _build_user_case_provider_context
from serve_ui_preview import _case_context_revision_sha256, _enforce_case_provider_input_source, _prime_model_case_context, _prepared_user_problem_case_context, _problem_statement_digest
from problem_queue import ProblemQueue
from user_problem_cases import PREPARE_SCHEMA, UserProblemCaseStore


class UserProblemCaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="mathcase-user-cases-")
        self.root = Path(self.temporary.name).resolve()
        self.drafts = ProblemDraftStore(self.root)
        self.cases = UserProblemCaseStore(self.root)
        saved = self.drafts.create({
            "schema_version": REQUEST_SCHEMA,
            "action": "create",
            "title": "Natural numbers are equal to themselves",
            "informal_statement": "For every natural number n, n equals itself.",
            "lean_statement": "theorem owner_case (n : Nat) : n = n := by rfl",
            "idempotency_key": "a" * 32,
        })
        self.draft = saved["record"]
        self.payload = {
            "schema_version": PREPARE_SCHEMA,
            "action": "prepare",
            "draft_id": self.draft["draft_id"],
            "statement_sha256": self.draft["statement_sha256"],
            "profile_id": "nebius-nemotron-lightning",
            "source_review": {
                "source_kind": "OWNER_AUTHORED",
                "exact_text_authored_or_rights_cleared": True,
                "local_verification_authorized": True,
                "provider_input_authorized": True,
                "locked_evaluation_material_absent": True,
                "training_authorized": False,
                "public_export_authorized": False,
            },
            "idempotency_key": "b" * 32,
        }

    def tearDown(self) -> None:
        self.temporary.cleanup()


    def test_prepare_reopens_exact_revision_and_unsigned_use_scope(self) -> None:
        prepared = self.cases.prepare(self.payload, self.drafts)
        record = prepared["record"]
        class PreviewDispatcher:
            def prepared_user_case_provider_context(_self, case_id):
                profile = {
                    "imports": ["Mathlib.Data.Nat.Basic"],
                    "toolchain": "leanprover/lean4:v4.33.1",
                    "lean_snapshot_manifest_sha256": "f" * 64,
                    "max_output_tokens": 512,
                    "run_ceiling_micros": 10_000,
                }
                raw = _build_user_case_provider_context(self.root, record, profile)
                return {
                    "state": "PREPARED_NOT_SENT",
                    "case_id": case_id,
                    "context_sha256": hashlib.sha256(raw).hexdigest(),
                    "context_path": "data/local/verification/user-problem-cases/context.json",
                    "context_byte_count": len(raw),
                    "content": raw.decode("utf-8"),
                }

        context = _prepared_user_problem_case_context(self.root, self.cases, PreviewDispatcher(), record["case_id"])

        self.assertEqual(prepared["record_count"], 1)
        self.assertFalse(prepared["duplicate"])
        self.assertEqual(_case_context_revision_sha256(context), record["case_revision_sha256"])
        self.assertEqual(context["source_provider_input_status"], "PERMITTED_BY_OWNER_SELF_ATTESTATION")
        self.assertEqual(context["signature_status"], "NONE")
        self.assertIsNone(context["selected_run"])
        self.assertIn(self.draft["informal_statement"], context["prepared_provider_context"]["content"])
        _enforce_case_provider_input_source(context)

        retry = self.cases.prepare({**self.payload, "idempotency_key": "c" * 32}, self.drafts)
        self.assertTrue(retry["duplicate"])
        self.assertEqual(self.cases.read()["record_count"], 1)

    def test_catalog_view_derives_legacy_source_kind_only_from_pinned_review(self) -> None:
        prepared = self.cases.prepare(self.payload, self.drafts)
        events, _head = self.cases._read_preparations()
        event = dict(events[0])
        legacy_record = dict(event["record"])
        legacy_record.pop("source_kind")
        event["record"] = legacy_record
        event_body = {key: value for key, value in event.items() if key != "event_sha256"}
        event["event_sha256"] = hashlib.sha256(user_problem_cases._canonical(event_body)).hexdigest()
        self.cases.path.write_bytes(user_problem_cases._canonical(event) + b"\n")
        legacy_record = self.cases.read()["records"][0]
        self.assertNotIn("source_kind", legacy_record)

        view = self.cases.catalog_record_view(legacy_record)

        self.assertEqual(view["source_kind"], "OWNER_AUTHORED")
        self.assertNotIn("source_kind", self.cases.read()["records"][0], "catalog compatibility does not rewrite the append-only journal")
        tampered = {**legacy_record, "source_review_sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "changed after preparation"):
            self.cases.catalog_record_view(tampered)

    def test_record_run_accepts_canonical_timestamped_dispatch_identity(self) -> None:
        prepared = self.cases.prepare(self.payload, self.drafts)
        case_id = prepared["record"]["case_id"]
        run_id = f"proofdesk-ui-{case_id}-20261028T233643Z-f7b28ee23f12"
        request_id = "1" * 32

        self.cases.record_run(case_id, run_id, request_id)

        records = self.cases.runs_for(case_id)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["run_id"], run_id)
        self.assertEqual(records[0]["request_id"], request_id)
        with self.assertRaisesRegex(ValueError, "run identity is invalid"):
            self.cases.record_run(case_id, "not-a-proofdesk-run", "2" * 32)

    def test_agent_authored_control_stays_truthful_and_is_bound_to_one_short_lived_call(self) -> None:
        statement = "theorem agent_add_zero (n : Nat) : n + 0 = n"
        draft = self.drafts.create({
            "schema_version": REQUEST_SCHEMA,
            "action": "create",
            "title": "Agent-authored integration control: natural addition by zero",
            "informal_statement": "For any natural number n, adding zero on the right leaves n unchanged.",
            "lean_statement": statement,
            "idempotency_key": "d" * 32,
        })["record"]
        authorization = {
            "schema_version": user_problem_cases.AGENT_TEST_AUTHORIZATION_SCHEMA,
            "authorization_reference": user_problem_cases.AGENT_TEST_AUTHORIZATION_REFERENCE,
            "authorization_status": "OWNER_TASK_SCOPE_NOT_HUMAN_SIGNATURE",
            "case_statement_sha256": draft["statement_sha256"],
            "profile_id": user_problem_cases.AGENT_TEST_PROFILE_ID,
            "provider_id": "nebius-token-factory",
            "model_id": "nvidia/Nemotron-3_5-Lightning",
            "pricing_source_url": user_problem_cases.AGENT_TEST_PRICING_SOURCE,
            "input_price_micros_per_million_tokens": 60_000,
            "output_price_micros_per_million_tokens": 240_000,
            "max_per_call_cost_micros": 5_000,
            "max_run_cost_micros": 10_000,
            "max_total_pilot_cost_micros": 100_000,
            "max_provider_runs": 1,
            "max_provider_calls": 1,
            "max_output_tokens": 512,
            "expires_at_utc": (user_problem_cases.datetime.now(user_problem_cases.timezone.utc) + user_problem_cases.timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
            "training_authorized": False,
            "public_export_authorized": False,
            "locked_evaluation_material": False,
            "signature_status": "NONE",
        }
        authorization_raw = user_problem_cases._canonical(authorization) + b"\n"
        authorization_path = self.root / user_problem_cases.AGENT_TEST_AUTHORIZATION_PATH
        authorization_path.parent.mkdir(parents=True, exist_ok=True)
        authorization_path.write_bytes(authorization_raw)
        auth_sha = hashlib.sha256(authorization_raw).hexdigest()
        payload = {
            "schema_version": PREPARE_SCHEMA,
            "action": "prepare",
            "draft_id": draft["draft_id"],
            "statement_sha256": draft["statement_sha256"],
            "profile_id": user_problem_cases.AGENT_TEST_PROFILE_ID,
            "source_review": {
                "source_kind": "AGENT_AUTHORED_INTEGRATION_CONTROL",
                "authorization_path": user_problem_cases.AGENT_TEST_AUTHORIZATION_PATH,
                "authorization_sha256": auth_sha,
            },
            "idempotency_key": "e" * 32,
        }
        prepared = self.cases.prepare(payload, self.drafts)
        record = prepared["record"]
        self.assertEqual(record["source_kind"], "AGENT_AUTHORED_INTEGRATION_CONTROL")
        self.assertEqual(record["review_status"], "AGENT_AUTHORED_TEST_CONTROL_NOT_HUMAN_REVIEWED")
        self.assertEqual(record["signature_status"], "NONE")
        self.assertEqual(user_problem_cases.verify_agent_test_authorization(
            self.root, record, payload["profile_id"],
        ), authorization)

        class PreviewDispatcher:
            def prepared_user_case_provider_context(_self, case_id):
                profile = {
                    "imports": ["Mathlib.Data.Nat.Basic"],
                    "toolchain": "leanprover/lean4:v4.33.1",
                    "lean_snapshot_manifest_sha256": "f" * 64,
                    "max_output_tokens": 512,
                    "run_ceiling_micros": 10_000,
                }
                raw = _build_user_case_provider_context(self.root, record, profile)
                return {
                    "state": "PREPARED_NOT_SENT",
                    "case_id": case_id,
                    "context_sha256": hashlib.sha256(raw).hexdigest(),
                    "context_path": "data/local/verification/user-problem-cases/context.json",
                    "context_byte_count": len(raw),
                    "content": raw.decode("utf-8"),
                }

        context = _prepared_user_problem_case_context(self.root, self.cases, PreviewDispatcher(), record["case_id"])
        self.assertEqual(context["claim_class"], "AGENT_AUTHORED_INTEGRATION_TEST")
        self.assertEqual(context["source_provider_input_status"], "PERMITTED_BY_AGENT_TASK_SCOPE")
        self.assertEqual(context["signature_status"], "NONE")
        _enforce_case_provider_input_source(context)

        template = {
            "profile_id": payload["profile_id"],
            "display_name": "Nebius integration control",
            "provider_id": "nebius-token-factory",
            "protocol_id": "openai-chat-completions-v1",
            "base_url": "https://api.tokenfactory.nebius.com/v1",
            "model_id": "nvidia/Nemotron-3_5-Lightning",
            "api_key_env": "NEBIUS_API_KEY",
            "pricing_source_url": user_problem_cases.AGENT_TEST_PRICING_SOURCE,
            "pricing_checked_at_utc": user_problem_cases.datetime.now(user_problem_cases.timezone.utc).isoformat().replace("+00:00", "Z"),
            "per_call_ceiling_micros": 5_000,
            "run_ceiling_micros": 10_000,
            "max_output_tokens": 512,
            "imports": ["Mathlib.Data.Nat.Basic"],
            "toolchain": "leanprover/lean4:v4.33.1",
            "lean_snapshot_manifest": "data/local/config/test-lean-snapshot.json",
            "lean_snapshot_manifest_sha256": "f" * 64,
            "lean_sandbox_image": "lean-sandbox@sha256:" + "a" * 64,
        }
        dispatcher = ProofDeskDispatcher(
            self.root,
            profile_dir=self.root / PROFILE_DIR_REL,
            campaign_budget_status=lambda: {},
        )
        dispatcher._profile = lambda profile_id: (template, user_problem_cases._canonical(template), self.root / "template.json")
        dispatcher._campaign_budget = lambda: {
            "ready": True,
            "provider_available_headroom_micros": {"nebius": 2_000_000},
        }
        with patch.dict(os.environ, {"NEBIUS_API_KEY": "test-only-no-network"}):
            route = dispatcher.prepare_user_case_profile(record, payload["profile_id"])
        self.assertEqual(route["max_output_tokens"], 512)
        self.assertEqual(route["per_call_ceiling_micros"], 5_000)
        self.assertEqual(route["run_ceiling_micros"], 10_000)
        self.assertEqual(route["max_provider_calls"], 1)
        provider_context = json.loads((self.root / route["provider_context_path"]).read_text(encoding="utf-8"))
        self.assertEqual(provider_context["bounded_workflow"]["max_provider_calls"], 1)
        self.assertEqual(provider_context["bounded_workflow"]["max_output_tokens"], 512)
        self.assertEqual(provider_context["bounded_workflow"]["run_cost_ceiling_micros"], 10_000)
        self.assertEqual(provider_context["problem"]["lean_statement"], record["lean_statement"])
        self.assertEqual(route["owner_signature_status"], "NONE; local operator self-attestation is not independently authenticated")

        tampered = {**authorization, "max_provider_runs": 2}
        authorization_path.write_bytes(user_problem_cases._canonical(tampered) + b"\n")
        with self.assertRaisesRegex(ValueError, "snapshot changed"):
            user_problem_cases.verify_agent_test_authorization(self.root, record, payload["profile_id"])

    def test_interrupted_file_write_can_resume_without_replacing_review_time(self) -> None:
        write_new = user_problem_cases._write_new

        def fail_revision_once(path: Path, data: bytes) -> None:
            if path.name.startswith("revision-"):
                raise OSError("simulated local interruption before immutable revision write")
            write_new(path, data)

        with patch.object(user_problem_cases, "_write_new", side_effect=fail_revision_once):
            with self.assertRaisesRegex(OSError, "simulated local interruption"):
                self.cases.prepare(self.payload, self.drafts)

        source_path = self.root / "data/local/staging/user-problem-cases" / (
            "user-" + hashlib.sha256((self.draft["draft_id"] + "\0" + self.draft["statement_sha256"]).encode()).hexdigest()[:24]
        ) / "source-review.json"
        original_source_bytes = source_path.read_bytes()
        resumed = self.cases.prepare(self.payload, self.drafts)
        self.assertFalse(resumed["duplicate"])
        self.assertEqual(source_path.read_bytes(), original_source_bytes)
        self.assertEqual(self.cases.read()["record_count"], 1)



if __name__ == "__main__":
    unittest.main()

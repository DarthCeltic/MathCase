from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import concurrent.futures
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, Mock

from jsonschema import Draft202012Validator
from problem_drafts import ProblemDraftStore, REQUEST_SCHEMA as PROBLEM_DRAFT_REQUEST_SCHEMA
from user_problem_cases import PREPARE_SCHEMA as USER_CASE_PREPARE_SCHEMA, UserProblemCaseStore

from proofdesk_dispatch import (
    CAMPAIGN_BUDGET_STATUS_SCHEMA,
    DISPATCH_CASE_BINDING_SCHEMA,
    DISPATCH_CASE_BOUND_REQUEST_SCHEMA,
    DISPATCH_REQUEST_SCHEMA,
    DISPATCH_RUN_CEILING_MICROS,
    DISPATCH_REQUEST_TIMEOUT_SECONDS,
    DISPATCH_LEAN_TIMEOUT_SECONDS,
    DISPATCH_TIMEOUT_SECONDS,
    ITEM_CONTEXT_SCOPE,
    OWNER_CONTEXT_SCOPE,
    PROFILE_SCHEMA,
    ProofDeskDispatcher,
    _build_user_case_provider_context,
    _build_pinned_case_context,
    _ensure_pinned_signature_context,
    _problem_statement_receipt_digest,
    _provider_context_rights_cleared,
    _valid_case_parent_run_id,
)


class ProofDeskDispatchTests(unittest.TestCase):
    def test_import_packet_reaches_actual_runner_without_lsp_lease_or_health(self) -> None:
        service = self.dispatcher()
        service._lean_warm_enabled = True
        packet_path = str(self.root / "data/local/state/lean-runtime-warm/import-preparations/synthetic/preparation.json")
        packet = {"state": "READY", "schema_version": "mathcase-lean-import-preparation-v1",
                  "image": self.image, "manifest_sha256": hashlib.sha256(self.manifest.read_bytes()).hexdigest(),
                  "imports": ["Mathlib.Data.Nat.Basic"], "receipt_path": packet_path, "receipt_sha256": "d" * 64}
        service.lean_warm_worker.peek_status = Mock(return_value={"state": "PAUSED", "import_preparation": packet})
        service.lean_warm_worker.acquire_ready = Mock(side_effect=AssertionError("dispatch must not acquire"))
        service.lean_warm_worker.status = Mock(side_effect=AssertionError("dispatch must not inspect Docker health"))
        service.lean_warm_worker.release = Mock(side_effect=AssertionError("no lease exists"))
        with patch.dict(os.environ, {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            started = service.start(self.request(), server_sha256="a" * 64, source_head="synthetic")
            service._threads[started["run_id"]].join(timeout=3)
        command = next(item for item in self.commands if "solve-provider" in item)
        self.assertEqual(command[command.index("--lean-import-preparation") + 1], packet_path)
        run = service.get_run(started["run_id"])
        completion = json.loads((self.root / run["completion_receipt"]).read_bytes())
        self.assertTrue(completion["lean_warm_runtime"]["import_preparation_requested"])
        self.assertIsNone(completion["lean_warm_runtime"]["cold_fallback_used"])
        self.assertEqual(completion["lean_warm_runtime"]["consumption_evidence"], "PER_STAGE_LEAN_RECEIPTS")
        service.lean_warm_worker.peek_status.assert_called_once()

    def test_mismatched_import_packet_selects_runner_cold_path(self) -> None:
        service = self.dispatcher()
        service._lean_warm_enabled = True
        service.lean_warm_worker.peek_status = Mock(return_value={"state": "READY", "import_preparation": {
            "state": "READY", "schema_version": "mathcase-lean-import-preparation-v1", "image": self.image,
            "manifest_sha256": hashlib.sha256(self.manifest.read_bytes()).hexdigest(),
            "imports": ["Different.Import"], "receipt_path": "must-not-be-passed"}})
        with patch.dict(os.environ, {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            started = service.start(self.request(), server_sha256="a" * 64, source_head="synthetic")
            service._threads[started["run_id"]].join(timeout=3)
        command = next(item for item in self.commands if "solve-provider" in item)
        self.assertNotIn("--lean-import-preparation", command)

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.verification = self.root / "data/local/verification"
        self.verification.mkdir(parents=True)
        self.profile_dir = self.root / "data/local/config/proofdesk-providers"
        self.profile_dir.mkdir(parents=True)
        self.ui_dir = self.root / "ui/prototype"
        self.ui_dir.mkdir(parents=True)
        (self.ui_dir / "index.html").write_text("<main>test proof desk</main>\n", encoding="utf-8")
        (self.ui_dir / "proofdesk-dispatch.js").write_text("// test dispatcher\n", encoding="utf-8")
        self.run_root = self.verification / "proofdesk-ui-dispatch-r1"
        self.owner_path = self.verification / "owner-clearance.txt"
        self.owner_path.write_text(
            "Nebius-hosted NVIDIA model via Token Factory owner grant.\n"
            "Authorized input: theorem statements and proof attempts only.\n"
            "Items: the explicitly disclosed theorem (Test.Theorem)\n"
            "no mined Zulip/Erdős content; no corpus material; no locked cases; no training data\n",
            encoding="utf-8",
        )
        self.statement = "∀ n : Nat, n = n"
        self.clearance_path = self.verification / "clearance.json"
        self.clearance_path.write_text(json.dumps({
            "schema": "mathcase-provider-input-clearance-v1",
            "authorization_path": str(self.owner_path),
            "authorization_sha256": hashlib.sha256(self.owner_path.read_bytes()).hexdigest(),
            "authorized_content": "theorem statement and proof attempts only",
            "clearance_id": "test-clearance",
            "expires_at_utc": "2099-01-01T00:00:00Z",
            "prohibited_content": ["mined Zulip or Erdős content", "corpus material", "locked cases", "training data"],
            "statement": self.statement,
            "statement_sha256": hashlib.sha256(self.statement.encode()).hexdigest(),
            "theorem_id": "test-theorem",
            "theorem_name": "Test.Theorem",
            "training_authorized": False,
        }), encoding="utf-8")
        self.image = "sha256:" + "a" * 64
        self.manifest = self.root / "snapshot.json"
        self.manifest.write_text(json.dumps({
            "schema_version": "mathcase-lean-snapshot-manifest-v1",
            "image_digest": self.image,
            "toolchain": "leanprover/lean4:v4.33.1",
            "allowed_imports": ["Mathlib.Data.Nat.Basic"],
        }), encoding="utf-8")
        self.cli = self.root / "runner" / "mathcase.exe"
        self.cli.parent.mkdir(parents=True)
        self.cli.write_bytes(b"qualified test executable")
        profile = {
            "schema_version": PROFILE_SCHEMA,
            "profile_id": "test-profile",
            "display_name": "Synthetic test provider",
            "provider_id": "nebius-token-factory",
            "protocol_id": "openai-chat-completions-v1",
            "model_id": "nvidia/test-model-v1",
            "base_url": "https://api.tokenfactory.nebius.com/v1",
            "api_key_env": "MATHCASE_TEST_KEY",
            "input_price_micros_per_million_tokens": 10,
            "output_price_micros_per_million_tokens": 20,
            "per_call_ceiling_micros": 10000,
            "run_ceiling_micros": 20000,
            "max_output_tokens": 128,
            "additional_fields": {},
            "owner_authorization_path": "data/local/verification/owner-clearance.txt",
            "lean_snapshot_manifest": str(self.manifest),
            "lean_snapshot_manifest_sha256": hashlib.sha256(self.manifest.read_bytes()).hexdigest(),
            "lean_sandbox_image": self.image,
            "toolchain": "leanprover/lean4:v4.33.1",
            "imports": ["Mathlib.Data.Nat.Basic"],
            "items": [{
                "problem_id": "test-theorem",
                "case_problem_id": "test-catalog-problem",
                "title": "Every number equals itself",
                "description": "Each natural number is equal to itself.",
                "clearance_path": "data/local/verification/clearance.json",
            }],
            "pricing_source_url": "https://provider.example/pricing",
            "pricing_checked_at_utc": "2026-10-24T00:00:00Z",
        }
        (self.profile_dir / "test-profile.json").write_text(json.dumps(profile), encoding="utf-8")
        self.commands: list[list[str]] = []
        self.result_solved = True
        self.result_attempts = [{
            "stage": "S0", "outcome": "PASS", "cost_micros": 7, "cost_known": True,
            "prompt_tokens": 10, "completion_tokens": 4,
            "verified_proof_sha256": hashlib.sha256(b"by intro n; rfl").hexdigest(),
            "evidence_ids": ["lean-" + "c" * 32],
        }]

        def fake_runner(command: list[str], *, cwd: Path, env: dict[str, str] | None = None, capture_output: bool, timeout: int) -> subprocess.CompletedProcess[bytes]:
            self.commands.append(command)
            if "image" in command and "inspect" in command:
                return subprocess.CompletedProcess(command, 0, self.image.encode(), b"")
            if any("MathCaseContextSignatures.lean" in value for value in command):
                return subprocess.CompletedProcess(
                    command,
                    0,
                    "Nat.Prime.dvd_of_dvd_pow {p m n : ℕ} (pp : Nat.Prime p) (h : p ∣ m ^ n) : p ∣ m\n".encode("utf-8"),
                    b"",
                )
            option = lambda name: command[command.index(name) + 1]
            run_id = command[command.index("--run-id") + 1]
            problem = json.loads(Path(option("--problem")).read_bytes())
            provider_id = option("--provider")
            protocol_id = option("--protocol")
            model_id = option("--model")
            output_path = Path(command[command.index("--output") + 1])
            ledger_path = Path(command[command.index("--cost-journal") + 1])
            calls_dir = Path(command[command.index("--provider-evidence-dir") + 1])
            lean_dir = Path(command[command.index("--lean-receipt-root") + 1])
            (calls_dir / ("provider-call-" + "b" * 32 + ".receipt.json")).write_text("{}", encoding="utf-8")
            (calls_dir / ("provider-call-" + "b" * 32 + ".request.json")).write_text("{}", encoding="utf-8")
            (calls_dir / ("provider-call-" + "b" * 32 + ".response.json")).write_text("{}", encoding="utf-8")
            proof = "by intro n; rfl" if self.result_solved else ""
            (lean_dir / ("lean-" + "c" * 32 + ".json")).write_text(json.dumps({
                "schema_version": "mathcase-lean-verification-v3",
                "problem_id": problem["id"],
                "status": "PASSED" if self.result_solved else "FAILED",
                "kernel_passed": self.result_solved,
                "axioms_passed": self.result_solved,
                "proof_sha256": hashlib.sha256(proof.encode()).hexdigest() if proof else "",
            }), encoding="utf-8")
            attempts = []
            for original_attempt in self.result_attempts:
                attempt = dict(original_attempt)
                attempt.setdefault("run_id", run_id)
                attempt.setdefault("problem_id", problem["id"])
                attempts.append(attempt)
            output_path.write_text(json.dumps({
                "schema_version": "mathcase-provider-solve-v1",
                "run_id": run_id,
                "problem_id": problem["id"],
                "provider_id": provider_id,
                "protocol_id": protocol_id,
                "model_id": model_id,
                "solved": self.result_solved,
                "proof": proof,
                "attempts": attempts,
            }), encoding="utf-8")
            ledger_path.write_text(json.dumps({
                "schema_version": 4,
                "record": {"run_id": run_id, "call_state": "finished", "provider_id": provider_id, "estimated_cost_micros": 7},
            }) + "\n", encoding="utf-8")
            return subprocess.CompletedProcess(command, 0, str(output_path).encode(), b"")

        self.runner = fake_runner

    def tearDown(self) -> None:
        self.temp.cleanup()

    def dispatcher(
        self,
        *,
        budget_ready: bool = True,
        provider_headroom: dict[str, int] | None = None,
    ) -> ProofDeskDispatcher:
        budget_status = None
        if budget_ready:
            budget_status = lambda: {
                "schema_version": CAMPAIGN_BUDGET_STATUS_SCHEMA,
                "state": "READY",
                "ready": True,
                "aggregate_ceiling_micros": 10_000_000,
                "available_headroom_micros": DISPATCH_RUN_CEILING_MICROS,
                "provider_available_headroom_micros": provider_headroom or {"nebius": DISPATCH_RUN_CEILING_MICROS},
                "account_reconciliation": "OWNER_ATTESTED_EVIDENCE_CURRENT",
                "reconciliation_path": "data/local/config/campaign-budget-reconciliation.json",
                "reconciliation_sha256": "a" * 64,
                "evidence_receipt_sha256s": ["b" * 64, "c" * 64],
                "reason": "Synthetic test-only campaign budget status.",
            }
        return ProofDeskDispatcher(
            self.root,
            profile_dir=self.profile_dir,
            run_root=self.run_root,
            cli_path=self.cli,
            command_runner=self.runner,
            campaign_budget_status=budget_status,
        )

    def test_preview_can_select_a_private_cutover_runner_from_environment(self) -> None:
        alternate = self.root / "runner" / "mathcase-post30.exe"
        alternate.parent.mkdir(parents=True, exist_ok=True)
        alternate.write_bytes(b"qualified cutover executable")
        with patch.dict(os.environ, {"MATHCASE_PROOFDESK_RUNNER": str(alternate)}):
            service = ProofDeskDispatcher(self.root, profile_dir=self.profile_dir, run_root=self.run_root)
        self.assertEqual(service.cli_path, alternate)
        service._assert_safe_cli_path()

    def test_nebius_dispatch_cannot_spend_openai_prepaid_headroom(self) -> None:
        service = self.dispatcher()
        service.campaign_budget_status = lambda: {
            "schema_version": CAMPAIGN_BUDGET_STATUS_SCHEMA,
            "state": "READY",
            "ready": True,
            "aggregate_ceiling_micros": 10_000_000,
            "available_headroom_micros": DISPATCH_RUN_CEILING_MICROS,
            "provider_available_headroom_micros": {"openai": DISPATCH_RUN_CEILING_MICROS},
            "account_reconciliation": "OWNER_ATTESTED_EVIDENCE_CURRENT",
            "reconciliation_path": "data/local/config/campaign-budget-reconciliation.json",
            "reconciliation_sha256": "a" * 64,
            "evidence_receipt_sha256s": ["b" * 64],
            "reason": "Synthetic test-only campaign budget status.",
        }
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            with self.assertRaisesRegex(RuntimeError, "that provider lacks reconciled"):
                service.start(self.request(), server_sha256="a" * 64, source_head="head")
        self.assertFalse(any("solve-provider" in command for command in self.commands))

    def test_user_case_context_is_frozen_and_reaches_idempotent_normal_dispatch(self) -> None:
        profile_path = self.profile_dir / "test-profile.json"
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
        profile["pricing_checked_at_utc"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        profile_path.write_text(json.dumps(profile), encoding="utf-8")
        drafts = ProblemDraftStore(self.root)
        draft = drafts.create({
            "schema_version": PROBLEM_DRAFT_REQUEST_SCHEMA,
            "action": "create",
            "title": "A prepared user theorem",
            "informal_statement": "Every natural number is equal to itself.",
            "lean_statement": "theorem user_context_case (n : Nat) : n = n := by rfl",
            "idempotency_key": "d" * 32,
        })["record"]
        cases = UserProblemCaseStore(self.root)
        prepared = cases.prepare({
            "schema_version": USER_CASE_PREPARE_SCHEMA,
            "action": "prepare",
            "draft_id": draft["draft_id"],
            "statement_sha256": draft["statement_sha256"],
            "profile_id": "test-profile",
            "source_review": {
                "source_kind": "OWNER_AUTHORED",
                "exact_text_authored_or_rights_cleared": True,
                "local_verification_authorized": True,
                "provider_input_authorized": True,
                "locked_evaluation_material_absent": True,
                "training_authorized": False,
                "public_export_authorized": False,
            },
            "idempotency_key": "e" * 32,
        }, drafts)
        service = self.dispatcher()
        with patch.dict(os.environ, {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            reviewed = service.prepared_user_case_provider_context(prepared["record"]["case_id"])
            route = service.prepare_user_case_profile(prepared["record"], "test-profile")
            route_again = service.prepare_user_case_profile(prepared["record"], "test-profile")
            self.assertEqual(route_again["profile_id"], route["profile_id"], "refreshing a prepared route must reuse its immutable artifacts")
            routed_profile = service._profile(route["profile_id"])[0]
            generated_clearance_path = self.root / routed_profile["items"][0]["clearance_path"]
            generated_clearance = json.loads(generated_clearance_path.read_text(encoding="utf-8"))
            self.assertTrue(Path(generated_clearance["authorization_path"]).is_absolute())
            self.assertEqual(Path(generated_clearance["authorization_path"]), (self.root / routed_profile["owner_authorization_path"]).resolve())
            preflight = service._preflight(routed_profile, prepared["record"]["case_id"])
            case_id = prepared["record"]["case_id"]
            case_binding = {
                "schema_version": DISPATCH_CASE_BINDING_SCHEMA,
                "case_id": case_id,
                "case_problem_id": case_id,
                "case_run_id": None,
                "case_revision_sha256": prepared["record"]["case_revision_sha256"],
                "provider_context_sha256": route["provider_context_sha256"],
                "lean_statement_sha256": hashlib.sha256(draft["lean_statement"].encode("utf-8")).hexdigest(),
            }
            request = {
                **self.request(request_id="f" * 32),
                "schema_version": DISPATCH_CASE_BOUND_REQUEST_SCHEMA,
                "profile_id": route["profile_id"],
                "problem_id": case_id,
                "case_binding": case_binding,
            }
            started = service.start(request, server_sha256="a" * 64, source_head="head")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                run = service.get_run(started["run_id"])
                if run["status"] != "RUNNING":
                    break
                time.sleep(0.01)
            reopened = service.start(request, server_sha256="b" * 64, source_head="different-head")

        self.assertEqual(reviewed["state"], "PREPARED_NOT_SENT")
        self.assertEqual(reviewed["context_sha256"], route["provider_context_sha256"])
        context = json.loads(reviewed["content"])
        self.assertEqual(context["problem"]["informal_statement"], draft["informal_statement"])
        self.assertEqual(context["problem"]["lean_statement"], draft["lean_statement"])
        self.assertEqual(context["lean_environment"]["imports"], ["Mathlib.Data.Nat.Basic"])
        self.assertEqual(context["bounded_workflow"]["run_cost_ceiling_micros"], 10_000)
        self.assertNotIn("run_ceiling_micros", context["bounded_workflow"])
        self.assertEqual(preflight[6]["provider_context"]["sha256"], route["provider_context_sha256"])
        self.assertEqual(preflight[6]["provider_context"]["content"], reviewed["content"])
        self.assertEqual(preflight[8]["user_case_context"]["context_sha256"], route["provider_context_sha256"])
        self.assertEqual(run["status"], "COMPLETED")
        self.assertEqual(run["provider_call_count"], 1, "the deterministic fake runner represents one bounded dispatch without network access")
        self.assertEqual(started["run_id"], reopened["run_id"], "the exact confirmed request reopens its saved run")
        self.assertEqual(sum("solve-provider" in command for command in self.commands), 1, "reopening does not start a second dispatch")
        launch = json.loads((self.root / started["launch_receipt"]).read_bytes())
        problem = json.loads((self.root / launch["problem_json_path"]).read_bytes())
        self.assertEqual(launch["case_binding"], case_binding)
        self.assertEqual(problem["provider_context"]["sha256"], route["provider_context_sha256"])
        self.assertEqual(problem["provider_context"]["content"], reviewed["content"], "the exact automatically assembled and reviewed packet reaches the normal runner input")

    def test_agent_authored_user_case_context_does_not_claim_owner_self_attestation(self) -> None:
        canonical = lambda value: json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        case_id = "user-agent-context-test"
        draft_id = "draft-agent-context-test"
        informal = "For every natural number n, n + 0 = n."
        statement = "theorem agent_add_zero (n : Nat) : n + 0 = n"
        statement_sha = hashlib.sha256(canonical({"informal_statement": informal, "lean_statement": statement})).hexdigest()
        authorization = {
            "authorization_status": "OWNER_TASK_SCOPE_NOT_HUMAN_SIGNATURE",
            "case_statement_sha256": statement_sha,
            "profile_id": "test-profile",
            "max_provider_runs": 1,
            "max_provider_calls": 1,
            "training_authorized": False,
            "public_export_authorized": False,
            "locked_evaluation_material": False,
        }
        authorization_path = "data/local/config/agent-context-test.json"
        authorization_sha = hashlib.sha256(canonical(authorization) + b"\n").hexdigest()
        source_path = self.root / "data/local/staging/user-problem-cases" / case_id / "source-review.json"
        source_path.parent.mkdir(parents=True)
        source = {
            "schema_version": "mathcase-user-problem-source-review-v1",
            "case_id": case_id,
            "draft_id": draft_id,
            "draft_statement_sha256": statement_sha,
            "informal_statement_sha256": hashlib.sha256(informal.encode("utf-8")).hexdigest(),
            "lean_statement_sha256": hashlib.sha256(statement.encode("utf-8")).hexdigest(),
            "source_kind": "AGENT_AUTHORED_INTEGRATION_CONTROL",
            "review_status": "AGENT_AUTHORED_TEST_CONTROL_NOT_HUMAN_REVIEWED",
            "identity_status": "TASK_SCOPE_AGENT_UNAUTHENTICATED",
            "signature_status": "NONE",
            "use_scope": {
                "local_verification": "AUTHORIZED_FOR_LOCAL_INTEGRATION_CANARY",
                "provider_input": "AUTHORIZED_FOR_ONE_BOUNDED_TEST_CALL_AFTER_EXACT_REVIEW_AND_SEND",
                "training": "NOT_AUTHORIZED",
                "locked_evaluation": "NOT_INCLUDED_BY_TASK_SCOPE",
                "public_export": "NOT_AUTHORIZED",
            },
            "authorization_path": authorization_path,
            "authorization_sha256": authorization_sha,
            "task_scope_authorization": authorization,
            "recorded_at_utc": "2026-10-29T00:00:00Z",
        }
        source_raw = canonical(source) + b"\n"
        source_path.write_bytes(source_raw)
        record = {
            "case_id": case_id,
            "problem_id": case_id,
            "draft_id": draft_id,
            "statement_sha256": statement_sha,
            "case_revision_sha256": "a" * 64,
            "title": "Agent-authored context test",
            "informal_statement": informal,
            "lean_statement": statement,
            "formalization_scope": "USER_ENTERED_LEAN_STATEMENT_SEMANTIC_REVIEW_PENDING",
            "source_kind": "AGENT_AUTHORED_INTEGRATION_CONTROL",
            "profile_id": "test-profile",
            "review_status": source["review_status"],
            "identity_status": source["identity_status"],
            "signature_status": "NONE",
            "authorization_path": authorization_path,
            "authorization_sha256": authorization_sha,
            "source_review_path": source_path.relative_to(self.root).as_posix(),
            "source_review_sha256": hashlib.sha256(source_raw).hexdigest(),
        }
        context = json.loads(_build_user_case_provider_context(self.root, record, {
            "imports": ["Mathlib.Data.Nat.Basic"],
            "toolchain": "leanprover/lean4:v4.33.1",
            "lean_snapshot_manifest_sha256": "b" * 64,
            "max_output_tokens": 512,
            "max_provider_calls": 1,
            "run_ceiling_micros": 10_000,
        }))
        self.assertEqual(context["source_review"]["source_kind"], "AGENT_AUTHORED_INTEGRATION_CONTROL")
        self.assertIn("agent-authored local integration control", context["boundary"])
        self.assertIn("author identity and mathematical meaning are not independently verified", context["boundary"])
        self.assertNotIn("self-attested", context["boundary"])
        self.assertNotIn("user-authored case", context["retrieval"]["reason"])

    def _write_synthetic_case_context(self) -> Path:
        case_dir = self.root / "data/local/staging/problem-queue/experimental-campaign/test-case"
        (case_dir / "retrieval").mkdir(parents=True)
        (case_dir / "pantograph-search/experimental-search-r1").mkdir(parents=True)
        (case_dir / "problem.json").write_text(json.dumps({
            "id": "test-theorem", "campaign_slot_id": "L5-5", "title": "Synthetic lattice boundary problem",
            "informal_statement": "A finite set has a boundary lower bound.", "lean_statement": self.statement,
            "formalization_note": "The statement models a four-neighbor edge boundary.",
        }), encoding="utf-8")
        (case_dir / "source-binding.json").write_text(json.dumps({
            "problem_id": "test-theorem", "campaign_slot_id": "L5-5", "title": "Attributed source note",
            "source_statement": "A connected-case bound is cited.", "source_support_scope": "CONNECTED_CASE_ONLY",
            "source_limitations": "The target includes arbitrary finite sets.", "license": "CC BY 4.0",
            "rights_status": "PROVIDER_INPUT_ONLY_UNDER_SEPARATE_EXACT_CLEARANCE",
            "theorem_body_supplied_to_solver": False, "proof_body_supplied_to_solver": False,
        }), encoding="utf-8")
        (case_dir / "source-exposure.json").write_text(json.dumps({
            "problem_id": "test-theorem", "campaign_slot_id": "L5-5", "exposure_class": "CONNECTED_CASE_CONTEXT",
            "known_deduction": "The arbitrary-set extension is separate.", "review_status": "PENDING_INDEPENDENT_REVIEW",
        }), encoding="utf-8")
        (case_dir / "source-license-check.json").write_text(json.dumps({
            "problem_id": "test-theorem", "campaign_slot_id": "L5-5", "license": "CC BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "use_scope": "PROVIDER_INPUT_ONLY_UNDER_SEPARATE_EXACT_CLEARANCE",
        }), encoding="utf-8")
        (case_dir / "retrieval/retrieval.output-r1.json").write_text(json.dumps({
            "problem_id": "test-theorem", "campaign_slot_id": "L5-5", "exact_target_statement": self.statement,
            "hints": [{"name": "GridBoundary.helper", "statement": "A relevant local definition."}],
            "source_body_included": False, "proof_body_included": False,
        }), encoding="utf-8")
        (case_dir / "explanation-drafts-r1.json").write_text(json.dumps({
            "problem_id": "test-theorem", "campaign_slot_id": "L5-5", "status": "DRAFTS_NOT_INDEPENDENTLY_REVIEWED",
            "relationship_to_search": "Written after the prior search.",
            "drafts": [{"tier": "ASSOCIATE", "explanation": "A draft proof route.", "boundary": "Not checked."}],
        }), encoding="utf-8")
        run_dir = case_dir / "pantograph-search/experimental-search-r1"
        (run_dir / "search-request.json").write_text(json.dumps({
            "statement": self.statement, "imports": ["Mathlib.Data.Finset.Basic"], "retrieval_hints": [],
        }), encoding="utf-8")
        (run_dir / "run-record.json").write_text(json.dumps({
            "problem_id": "test-theorem", "campaign_slot_id": "L5-5", "attempt_id": "test-attempt-r1",
            "actual_search": True, "search_result": {"status": "no_progress", "metrics": {
                "nodes_expanded": 2, "tactic_attempts": 4, "max_depth": 2, "stop_reason": "frontier_exhausted",
            }}, "provider_calls": 0, "provider_cost_micro_usd": 0,
        }), encoding="utf-8")
        return case_dir

    def _write_prior_provider_run(self) -> tuple[Path, str]:
        run_id = "proofdesk-ui-test-theorem-20261028T120000Z-prior1"
        run_dir = self.run_root / run_id
        (run_dir / "lean-receipts").mkdir(parents=True)
        statement_sha = hashlib.sha256(self.statement.encode("utf-8")).hexdigest()
        proof = "by intro n; assumption"
        proof_sha = hashlib.sha256(proof.encode("utf-8")).hexdigest()
        old_context_sha = hashlib.sha256(b"older exact context").hexdigest()

        def write_json(name: str, record: dict) -> tuple[Path, bytes]:
            path = run_dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = json.dumps(record, sort_keys=True).encode("utf-8")
            path.write_bytes(raw)
            return path, raw

        problem_path, problem_raw = write_json("problem.json", {
            "id": "test-theorem", "statement": "Every natural number equals itself.",
            "lean_statement": self.statement,
            "provider_context": {"sha256": old_context_sha},
        })
        launch_path, launch_raw = write_json("launch-receipt.json", {
            "schema_version": "mathcase-proofdesk-dispatch-launch-v1",
            "run_id": run_id, "problem_id": "test-theorem", "provider_context_sha256": old_context_sha,
        })
        result_path, result_raw = write_json("provider-solve.json", {
            "schema_version": "mathcase-provider-solve-v1", "run_id": run_id,
            "problem_id": "test-theorem", "provider_id": "nebius-token-factory",
            "model_id": "nvidia/test-model-v1", "solved": False,
            "attempts": [{
                "id": "attempt-test-prior1", "run_id": run_id, "problem_id": "test-theorem",
                "candidate_id": "proof-" + proof_sha[:24], "candidate_sha256": proof_sha,
                "stage": "S0", "outcome": "ERROR", "failure_class": "verification",
                "failure_summary": "raw details must not be forwarded", "provider_id": "nebius-token-factory",
                "model_id": "nvidia/test-model-v1",
            }],
        })
        problem_record = {
            "id": "test-theorem", "statement": "Every natural number equals itself.",
            "lean_statement": self.statement,
        }
        lean_path, lean_raw = write_json("lean-receipts/lean-test-prior1.json", {
            "schema_version": "mathcase-lean-verification-v3", "evidence_id": "lean-test-prior1",
            "problem_id": "test-theorem", "input_proof": proof,
            "problem_statement_sha256": _problem_statement_receipt_digest(problem_record),
            "proof_sha256": proof_sha,
            "status": "TIMED_OUT", "elapsed_milliseconds": 174413,
            "toolchain": "leanprover/lean4:v4.33.1", "lean_version": "4.33.1",
            "kernel_passed": False, "axioms_passed": False,
        })
        artifacts = []
        for path, raw in ((problem_path, problem_raw), (launch_path, launch_raw), (result_path, result_raw), (lean_path, lean_raw)):
            artifacts.append({
                "path": path.relative_to(self.root).as_posix(),
                "sha256": hashlib.sha256(raw).hexdigest(),
            })
        write_json("completion-receipt.json", {
            "schema_version": "mathcase-proofdesk-dispatch-completion-v1",
            "status": "COMPLETED", "run_id": run_id,
            "result_path": result_path.relative_to(self.root).as_posix(),
            "result_sha256": hashlib.sha256(result_raw).hexdigest(), "artifacts": artifacts,
        })
        return run_dir, old_context_sha

    def _authorize_context_digest(self, context_sha: str) -> None:
        owner = {
            "schema": "mathcase-external-solver-authorization-v1",
            "authorization_id": "test-owner-context-grant",
            "provider_id": "nebius-token-factory",
            "protocol_id": "openai-chat-completions-v1",
            "model_ids": ["nvidia/test-model-v1"],
            "endpoint_url": "https://api.tokenfactory.nebius.com/v1/chat/completions",
            "expires_at_utc": "2099-01-01T00:00:00Z",
            "per_call_cost_ceiling_micros": 10000,
            "authorized_content": OWNER_CONTEXT_SCOPE,
            "authorized_contexts": [{"problem_id": "test-theorem", "context_sha256": context_sha}],
            "items": ["Test.Theorem"],
            "prohibited_content": ["mined Zulip or Erdős content", "corpus material", "locked cases", "training data"],
            "training_authorized": False,
        }
        self.owner_path.write_text(json.dumps(owner), encoding="utf-8")
        clearance = json.loads(self.clearance_path.read_text(encoding="utf-8"))
        clearance.update({
            "authorization_sha256": hashlib.sha256(self.owner_path.read_bytes()).hexdigest(),
            "authorized_content": ITEM_CONTEXT_SCOPE,
            "context_sha256": context_sha,
        })
        self.clearance_path.write_text(json.dumps(clearance), encoding="utf-8")

    def test_profile_automatically_assembles_pinned_context_only_when_both_grants_pin_digest(self) -> None:
        self._write_synthetic_case_context()
        _prior_run_dir, prior_context_sha = self._write_prior_provider_run()
        research_path = self.root / "data/local/staging/case-feedback/tavily-research.jsonl"
        research_path.parent.mkdir(parents=True, exist_ok=True)
        research_base = {
            "schema_version": "mathcase-tavily-research-event-v1",
            "request_id": "4" * 32,
            "case_id": "test-theorem",
            "problem_id": "test-theorem",
            "statement_sha256": hashlib.sha256(self.statement.encode("utf-8")).hexdigest(),
            "query": "finite set boundary lower bound related work prerequisites",
            "authorization_id": "test-free-grant",
            "expected_credit_cost": 1,
        }
        research_path.write_text("\n".join(json.dumps(row) for row in (
            {**research_base, "event": "RESERVED", "status": "IN_FLIGHT"},
            {**research_base, "event": "COMPLETED", "status": "COMPLETE",
             "provider_credits_used": 1, "completed_at_utc": "2026-10-28T18:30:00Z",
             "results": [{"title": "Test related theorem", "url": "https://example.org/theorem",
                          "score": 0.93, "snippet": "A short related statement."}]},
        )) + "\n", encoding="utf-8")
        profile_path = self.profile_dir / "test-profile.json"
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
        profile["items"][0]["case_problem_id"] = "test-theorem"
        preview = _build_pinned_case_context(self.root, "test-theorem", "test-theorem", self.statement, profile)
        context_sha = hashlib.sha256(preview.encode("utf-8")).hexdigest()
        self._authorize_context_digest(context_sha)
        profile_path.write_text(json.dumps(profile), encoding="utf-8")

        service = self.dispatcher()
        profile_loaded = service._profiles()[0][0]
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            preflight = service._preflight(profile_loaded, "test-theorem")
            problem = preflight[6]
            options = service.options()
        self.assertEqual(problem["provider_context"]["sha256"], context_sha)
        self.assertEqual(options["providers"][0]["items"][0]["context_sha256"], context_sha)
        exposed_context = options["providers"][0]["items"][0]["provider_context_snapshot"]
        self.assertEqual(exposed_context, problem["provider_context"])
        self.assertEqual(hashlib.sha256(exposed_context["content"].encode("utf-8")).hexdigest(), context_sha)
        assembled = json.loads(problem["provider_context"]["content"])
        self.assertEqual(assembled["tavily_research"]["status"], "SOURCES_AVAILABLE")
        self.assertEqual(assembled["tavily_research"]["sources"][0]["title"], "Test related theorem")
        self.assertEqual(assembled["tavily_research"]["metering_status"], "ONE_CREDIT_CONFIRMED")
        self.assertEqual(assembled["problem"]["title"], "Synthetic lattice boundary problem")
        self.assertEqual(assembled["source_binding"]["source_support_scope"], "CONNECTED_CASE_ONLY")
        self.assertEqual(assembled["retrieval"][0]["hints"][0]["name"], "GridBoundary.helper")
        self.assertEqual(assembled["prior_search_attempts"][0]["attempt_id"], "test-attempt-r1")
        prior_provider = assembled["prior_provider_attempts"][0]
        self.assertEqual(prior_provider["failure_class"], "INFRASTRUCTURE_TIMEOUT")
        self.assertEqual(prior_provider["mathematical_conclusion"], "NONE")
        self.assertIn("not mathematically rejected", prior_provider["diagnostic"])
        self.assertEqual(prior_provider["prior_context_sha256"], prior_context_sha)
        self.assertEqual(prior_provider["lean_recheck"]["status"], "TIMED_OUT")
        self.assertFalse(prior_provider["candidate_proof_body_included"])
        self.assertFalse(prior_provider["raw_provider_payload_included"])
        self.assertNotIn("by intro n; assumption", problem["provider_context"]["content"])
        self.assertNotIn("raw details must not be forwarded", problem["provider_context"]["content"])
        self.assertNotIn("ledger_head_sha256", problem["provider_context"]["content"])
        context_audit = preflight[8]
        self.assertEqual(context_audit["tavily_research_ledger"]["ledger_head_sha256"], hashlib.sha256(research_path.read_bytes()).hexdigest())
        self.assertEqual(context_audit["tavily_research_ledger"]["selected_request_id"], research_base["request_id"])
        self.assertEqual(context_audit["tavily_research_ledger"]["selected_event_sha256"], assembled["tavily_research"]["selected_event_sha256"])
        self.assertEqual(assembled["post_search_explanations"][0]["status"], "DRAFTS_NOT_INDEPENDENTLY_REVIEWED")

    def test_pinned_context_automatically_collects_only_exact_metered_tavily_research(self) -> None:
        self._write_synthetic_case_context()
        statement_sha = hashlib.sha256(self.statement.encode("utf-8")).hexdigest()
        query = "finite set boundary lower bound related work prerequisites"
        request_id = "1" * 32
        ledger = self.root / "data/local/staging/case-feedback/tavily-research.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        base = {
            "schema_version": "mathcase-tavily-research-event-v1",
            "request_id": request_id,
            "case_id": "test-theorem",
            "problem_id": "test-theorem",
            "statement_sha256": statement_sha,
            "query": query,
            "authorization_id": "test-free-grant",
            "expected_credit_cost": 1,
        }
        reserved = {**base, "event": "RESERVED", "status": "IN_FLIGHT"}
        completed = {
            **base,
            "event": "COMPLETED",
            "status": "COMPLETE",
            "provider_credits_used": 1,
            "completed_at_utc": "2026-10-28T18:30:00Z",
            "results": [
                {
                    "title": "Boundary lower bounds",
                    "url": "https://example.org/boundary",
                    "score": 0.91,
                    "snippet": "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty twentyone twentytwo twentythree twentyfour twentyfive twentysix",
                },
                {
                    "title": "Another page from the same source",
                    "url": "https://example.org/second",
                    "score": 0.8,
                    "snippet": "this excerpt must not exceed the host word budget",
                },
                {
                    "title": "Different source",
                    "url": "https://math.example.net/overview",
                    "score": 0.7,
                    "snippet": "a separate source can contribute its own short excerpt",
                },
            ],
        }
        wrong_target_base = {
            **base,
            "request_id": "3" * 32,
            "statement_sha256": "b" * 64,
            "query": "unrelated statement must not enter the model context",
        }
        wrong_target_reserved = {**wrong_target_base, "event": "RESERVED", "status": "IN_FLIGHT"}
        wrong_target_completed = {
            **wrong_target_base,
            "event": "COMPLETED",
            "status": "COMPLETE",
            "provider_credits_used": 1,
            "completed_at_utc": "2026-10-28T18:31:00Z",
            "results": [{"title": "Wrong statement source", "url": "https://wrong.example.org/", "score": 1.0}],
        }
        ledger.write_text("\n".join(json.dumps(row) for row in (
            reserved, completed, wrong_target_reserved, wrong_target_completed,
        )) + "\n", encoding="utf-8")

        audit_before: dict[str, object] = {}
        context_bytes = _build_pinned_case_context(
            self.root,
            "test-theorem",
            "test-theorem",
            self.statement,
            json.loads((self.profile_dir / "test-profile.json").read_text(encoding="utf-8")),
            audit_metadata=audit_before,
        )
        context = json.loads(context_bytes)

        research = context["tavily_research"]
        self.assertEqual(context["schema_version"], "mathcase-provider-prompt-context-v3")
        self.assertEqual(research["status"], "SOURCES_AVAILABLE")
        self.assertEqual(research["statement_sha256"], statement_sha)
        self.assertEqual(research["metering_status"], "ONE_CREDIT_CONFIRMED")
        self.assertEqual(research["funding_status"], "NOT_CAPTURED_IN_SEARCH_EVENT")
        self.assertEqual(research["provider_credits_used"], 1)
        self.assertEqual(len(research["sources"]), 3)
        self.assertNotIn("Wrong statement source", [source["title"] for source in research["sources"]])
        same_host_words = sum(
            len(source["untrusted_excerpt_max_25_words_per_host"].split())
            for source in research["sources"] if "example.org" in source["url"]
        )
        self.assertLessEqual(same_host_words, 25)
        self.assertTrue(all(source["review_status"] == "UNTRUSTED_REFERENCE_NOT_VERIFIED" for source in research["sources"]))
        self.assertTrue(all(source["proof_body_included"] is False for source in research["sources"]))
        selected_events = next(item for item in context["source_artifacts"] if item["role"] == "tavily_research_selected_events")
        self.assertEqual(selected_events["selected_request_id"], request_id)
        self.assertEqual(selected_events["selected_event_sha256"], research["selected_event_sha256"])
        self.assertEqual(research["selected_payload_sha256"], hashlib.sha256(
            json.dumps(completed["results"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest())
        self.assertNotIn("ledger_head_sha256", context_bytes)
        ledger_head_before = audit_before["tavily_research_ledger"]["ledger_head_sha256"]
        unrelated_event = {
            **base,
            "request_id": "5" * 32,
            "case_id": "unrelated-case",
            "problem_id": "unrelated-problem",
            "statement_sha256": "c" * 64,
            "query": "unrelated research must not alter this frozen prompt",
            "event": "RESERVED",
            "status": "IN_FLIGHT",
        }
        ledger.write_text(ledger.read_text(encoding="utf-8") + json.dumps(unrelated_event) + "\n", encoding="utf-8")
        audit_after: dict[str, object] = {}
        context_after = _build_pinned_case_context(
            self.root,
            "test-theorem",
            "test-theorem",
            self.statement,
            json.loads((self.profile_dir / "test-profile.json").read_text(encoding="utf-8")),
            audit_metadata=audit_after,
        )
        self.assertEqual(context_after, context_bytes, "unrelated Tavily ledger appends must not alter the selected frozen provider prompt")
        self.assertNotEqual(ledger_head_before, audit_after["tavily_research_ledger"]["ledger_head_sha256"])
        self.assertEqual(
            audit_before["tavily_research_ledger"]["selected_event_sha256"],
            audit_after["tavily_research_ledger"]["selected_event_sha256"],
        )

    def test_unrelated_tavily_append_keeps_frozen_context_and_saves_global_head_only_in_launch(self) -> None:
        self._write_synthetic_case_context()
        statement_sha = hashlib.sha256(self.statement.encode("utf-8")).hexdigest()
        request_id = "8" * 32
        ledger = self.root / "data/local/staging/case-feedback/tavily-research.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        base = {
            "schema_version": "mathcase-tavily-research-event-v1",
            "request_id": request_id,
            "case_id": "test-theorem",
            "problem_id": "test-theorem",
            "statement_sha256": statement_sha,
            "query": "finite set boundary lower bound related work prerequisites",
            "authorization_id": "test-free-grant",
            "expected_credit_cost": 1,
        }
        reserved = {**base, "event": "RESERVED", "status": "IN_FLIGHT"}
        completed = {
            **base,
            "event": "COMPLETED",
            "status": "COMPLETE",
            "provider_credits_used": 1,
            "completed_at_utc": "2026-10-28T18:30:00Z",
            "results": [{
                "title": "Boundary lower bounds",
                "url": "https://example.org/boundary",
                "score": 0.91,
                "snippet": "A short untrusted related statement.",
            }],
        }
        ledger.write_text(json.dumps(reserved) + "\n" + json.dumps(completed) + "\n", encoding="utf-8")

        profile_path = self.profile_dir / "test-profile.json"
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
        profile["items"][0]["case_problem_id"] = "test-theorem"
        profile_path.write_text(json.dumps(profile), encoding="utf-8")
        audit_before: dict[str, object] = {}
        frozen_context = _build_pinned_case_context(
            self.root,
            "test-theorem",
            "test-theorem",
            self.statement,
            profile,
            audit_metadata=audit_before,
        )
        frozen_context_sha = hashlib.sha256(frozen_context.encode("utf-8")).hexdigest()
        self._authorize_context_digest(frozen_context_sha)

        unrelated_event = {
            **base,
            "request_id": "9" * 32,
            "case_id": "another-case",
            "problem_id": "another-problem",
            "statement_sha256": "e" * 64,
            "query": "unrelated search",
            "event": "RESERVED",
            "status": "IN_FLIGHT",
        }
        ledger.write_text(ledger.read_text(encoding="utf-8") + json.dumps(unrelated_event) + "\n", encoding="utf-8")
        ledger_head_after_append = hashlib.sha256(ledger.read_bytes()).hexdigest()

        request = {
            "schema_version": DISPATCH_CASE_BOUND_REQUEST_SCHEMA,
            "profile_id": "test-profile",
            "problem_id": "test-theorem",
            "request_id": "a" * 32,
            "case_binding": {
                "schema_version": DISPATCH_CASE_BINDING_SCHEMA,
                "case_id": "test-case",
                "case_problem_id": "test-theorem",
                "case_run_id": None,
                "case_revision_sha256": "d" * 64,
                "provider_context_sha256": frozen_context_sha,
                "lean_statement_sha256": statement_sha,
            },
        }
        service = self.dispatcher()
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            started = service.start(request, server_sha256="a" * 64, source_head="head")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                run = service.get_run(started["run_id"])
                if run["status"] != "RUNNING":
                    break
                time.sleep(0.01)

        launch = json.loads((self.root / started["launch_receipt"]).read_bytes())
        problem = json.loads((self.root / launch["problem_json_path"]).read_bytes())
        launch_audit = launch["provider_context_audit"]["tavily_research_ledger"]
        frozen_record = json.loads(frozen_context)
        self.assertEqual(run["status"], "COMPLETED")
        self.assertEqual(problem["provider_context"]["sha256"], frozen_context_sha)
        self.assertEqual(problem["provider_context"]["content"], frozen_context)
        self.assertNotIn("ledger_head_sha256", problem["provider_context"]["content"])
        self.assertEqual(launch_audit["ledger_head_sha256"], ledger_head_after_append)
        self.assertEqual(launch_audit["selected_request_id"], request_id)
        self.assertEqual(
            launch_audit["selected_event_sha256"],
            audit_before["tavily_research_ledger"]["selected_event_sha256"],
        )
        self.assertEqual(launch_audit["selected_payload_sha256"], frozen_record["tavily_research"]["selected_payload_sha256"])
        self.assertNotIn("provider_context_audit", problem)

    def test_pinned_context_hash_binds_reconciled_tavily_result_and_keeps_metering_unverified(self) -> None:
        self._write_synthetic_case_context()
        statement_sha = hashlib.sha256(self.statement.encode("utf-8")).hexdigest()
        query = "finite set boundary lower bound"
        provider_request_id = "910fb575-cbf3-4877-8129-52d78f23e293"
        source = self.verification / "tavily-cli-result.json"
        source_record = {
            "request_id": provider_request_id,
            "query": query,
            "results": [{
                "title": "Boundary reference",
                "url": "https://example.org/boundary",
                "score": 0.92,
                "content": "This is a short saved reference excerpt with enough detail to identify the related result.",
            }],
        }
        source_raw = json.dumps(source_record, sort_keys=True).encode("utf-8")
        source.write_bytes(source_raw)
        ledger = self.root / "data/local/staging/case-feedback/tavily-research.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        reconciled = {
            "schema_version": "mathcase-tavily-research-event-v1",
            "request_id": "2" * 32,
            "event": "RECONCILED",
            "status": "UNMETERED_COUNTED",
            "metering_status": "UNVERIFIED",
            "cap_units": 1,
            "provider_request_id": provider_request_id,
            "case_id": "test-theorem",
            "problem_id": "test-theorem",
            "statement_sha256": statement_sha,
            "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
            "source_artifact_path": source.relative_to(self.root).as_posix(),
            "source_artifact_sha256": hashlib.sha256(source_raw).hexdigest(),
        }
        ledger.write_text(json.dumps(reconciled) + "\n", encoding="utf-8")

        context = json.loads(_build_pinned_case_context(
            self.root,
            "test-theorem",
            "test-theorem",
            self.statement,
            json.loads((self.profile_dir / "test-profile.json").read_text(encoding="utf-8")),
        ))

        research = context["tavily_research"]
        self.assertEqual(research["status"], "SOURCES_AVAILABLE")
        self.assertEqual(research["metering_status"], "UNVERIFIED_METERING")
        self.assertIsNone(research["provider_credits_used"])
        self.assertEqual(research["sources"][0]["title"], "Boundary reference")
        self.assertIn("tavily_reconciled_search_payload", [item["role"] for item in context["source_artifacts"]])

        source.write_text(json.dumps({**source_record, "query": "changed"}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "no longer matches its recorded digest"):
            _build_pinned_case_context(
                self.root,
                "test-theorem",
                "test-theorem",
                self.statement,
                json.loads((self.profile_dir / "test-profile.json").read_text(encoding="utf-8")),
            )

    def test_pinned_import_signature_is_checked_and_added_to_context_automatically(self) -> None:
        self.statement = "∀ (p n : Nat), p.Prime → p ∣ n ^ 2 → p ∣ n"
        self._write_synthetic_case_context()
        manifest = json.loads(self.manifest.read_text(encoding="utf-8"))
        manifest["allowed_imports"] = ["Mathlib.Data.Nat.Prime.Basic"]
        manifest["module_search_path"] = ["/mathcase/project/.lake/build/lib/lean"]
        self.manifest.write_text(json.dumps(manifest), encoding="utf-8")
        profile = json.loads((self.profile_dir / "test-profile.json").read_text(encoding="utf-8"))
        profile["imports"] = ["Mathlib.Data.Nat.Prime.Basic"]
        profile["lean_snapshot_manifest_sha256"] = hashlib.sha256(self.manifest.read_bytes()).hexdigest()

        _ensure_pinned_signature_context(
            self.root, "test-theorem", self.statement, profile, manifest, "docker", self.runner,
        )
        context = json.loads(_build_pinned_case_context(
            self.root, "test-theorem", "test-theorem", self.statement, profile,
        ))
        self.assertEqual(len(context["library_signatures"]), 1)
        signature = context["library_signatures"][0]
        self.assertEqual(signature["name"], "Nat.Prime.dvd_of_dvd_pow")
        self.assertTrue(signature["signature"].startswith("Nat.Prime.dvd_of_dvd_pow "))
        self.assertEqual(signature["verification_status"], "PINNED_IMAGE_CHECK_PASSED")
        self.assertFalse(signature["proof_body_included"])
        self.assertIn("pinned_import_signature_query", [item["role"] for item in context["source_artifacts"]])
        self.assertTrue(any("MathCaseContextSignatures.lean" in value for cmd in self.commands for value in cmd))
        hints = context["proof_decomposition_hints"]
        self.assertEqual(len(hints), 1)
        self.assertEqual(hints[0]["verified_signature"], "Nat.Prime.dvd_of_dvd_pow")
        self.assertEqual(hints[0]["candidate_proof_term"], "by intro p n hp h; exact hp.dvd_of_dvd_pow h")
        self.assertEqual(hints[0]["status"], "TYPE_DIRECTED_HINT_NOT_VERIFIED_AS_A_PROOF")
        self.assertTrue(hints[0]["verification_required"])

    def test_pinned_import_signature_cache_reuses_matching_snapshot_across_profiles(self) -> None:
        self.statement = "∀ (p n : Nat), p.Prime → p ∣ n ^ 2 → p ∣ n"
        self._write_synthetic_case_context()
        manifest = json.loads(self.manifest.read_text(encoding="utf-8"))
        manifest["allowed_imports"] = ["Mathlib.Data.Nat.Prime.Basic"]
        manifest["module_search_path"] = ["/mathcase/project/.lake/build/lib/lean"]
        self.manifest.write_text(json.dumps(manifest), encoding="utf-8")
        profile = json.loads((self.profile_dir / "test-profile.json").read_text(encoding="utf-8"))
        profile["imports"] = ["Mathlib.Data.Nat.Prime.Basic"]
        profile["lean_snapshot_manifest_sha256"] = hashlib.sha256(self.manifest.read_bytes()).hexdigest()

        _ensure_pinned_signature_context(
            self.root, "test-theorem", self.statement, profile, manifest, "docker", self.runner,
        )
        first_profile_command_count = len(self.commands)
        self.assertEqual(first_profile_command_count, 1)

        successor_profile = {**profile, "profile_id": "test-profile-successor"}
        self.commands.clear()
        _ensure_pinned_signature_context(
            self.root, "test-theorem", self.statement, successor_profile, manifest, "docker", self.runner,
        )
        self.assertEqual(self.commands, [])
        context = json.loads(_build_pinned_case_context(
            self.root, "test-theorem", "test-theorem", self.statement, successor_profile,
        ))
        self.assertEqual(context["library_signatures"][0]["name"], "Nat.Prime.dvd_of_dvd_pow")
        self.assertEqual(context["library_signatures"][0]["verification_status"], "PINNED_IMAGE_CHECK_PASSED")
        self.assertIn("pinned_import_signature_query", [item["role"] for item in context["source_artifacts"]])

    def test_statement_only_clearance_omits_automatically_assembled_context(self) -> None:
        self._write_synthetic_case_context()
        service = self.dispatcher()
        profile_loaded = service._profiles()[0][0]
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            problem = service._preflight(profile_loaded, "test-theorem")[6]
        self.assertNotIn("provider_context", problem)

    def test_context_assembly_does_not_override_local_only_source_scope(self) -> None:
        context = {
            "source_binding": {"rights_status": "PROVIDER_INPUT_ONLY_UNDER_SEPARATE_EXACT_CLEARANCE"},
            "source_license": [{"use_scope": "LOCAL_RESEARCH_AND_BOUNDED_LOCAL_EXPERIMENT; ATTRIBUTED_PARAPHRASE_ONLY"}],
        }
        self.assertFalse(_provider_context_rights_cleared(context))

    def test_options_expose_explicit_case_crosswalk_and_clearance_digest(self) -> None:
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = self.dispatcher().options()
        self.assertEqual(options["state"], "READY")
        item = options["providers"][0]["items"][0]
        self.assertEqual(item["problem_id"], "test-theorem")
        self.assertEqual(item["case_problem_id"], "test-catalog-problem")
        self.assertEqual(item["statement_sha256"], hashlib.sha256(self.statement.encode()).hexdigest())
        self.assertEqual(item["readiness_reason"], "")

    def test_options_keep_item_specific_reason_when_clearance_expires(self) -> None:
        clearance = json.loads(self.clearance_path.read_text(encoding="utf-8"))
        clearance["expires_at_utc"] = "2000-01-01T00:00:00Z"
        self.clearance_path.write_text(json.dumps(clearance), encoding="utf-8")
        service = self.dispatcher()
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = service.options()
        item = options["providers"][0]["items"][0]
        self.assertEqual(options["state"], "BLOCKED")
        self.assertFalse(item["ready"])
        self.assertIn("expired", item["readiness_reason"])
        self.assertEqual(item["statement_sha256"], "")
        self.assertFalse(any("solve-provider" in command for command in self.commands))

    def test_dispatch_defaults_to_unknown_campaign_headroom_and_never_starts_a_run(self) -> None:
        service = self.dispatcher(budget_ready=False)
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = service.options()
            self.assertEqual(options["state"], "BLOCKED")
            self.assertFalse(options["campaign_budget"]["ready"])
            self.assertIsNone(options["campaign_budget"]["available_headroom_micros"])
            with self.assertRaisesRegex(RuntimeError, "aggregate OpenAI/Nebius campaign headroom has not been verified"):
                service.start(self.request(), server_sha256="a" * 64, source_head="head")
        self.assertFalse(any("solve-provider" in command for command in self.commands))
        self.assertFalse(any(self.run_root.glob("proofdesk-ui-*/launch-receipt.json")))

    def test_campaign_budget_requires_full_run_headroom_even_when_marked_ready(self) -> None:
        service = self.dispatcher(budget_ready=False)
        service.campaign_budget_status = lambda: {
            "schema_version": CAMPAIGN_BUDGET_STATUS_SCHEMA,
            "state": "READY",
            "ready": True,
            "aggregate_ceiling_micros": 10_000_000,
            "available_headroom_micros": DISPATCH_RUN_CEILING_MICROS - 1,
            "reason": "Insufficient aggregate headroom.",
        }
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = service.options()
            self.assertEqual(options["state"], "BLOCKED")
            with self.assertRaisesRegex(RuntimeError, "Insufficient aggregate headroom"):
                service.start(self.request(), server_sha256="a" * 64, source_head="head")
        self.assertFalse(any("solve-provider" in command for command in self.commands))

    def test_campaign_budget_requires_hash_bound_owner_evidence(self) -> None:
        service = self.dispatcher(budget_ready=False)
        service.campaign_budget_status = lambda: {
            "schema_version": CAMPAIGN_BUDGET_STATUS_SCHEMA,
            "state": "READY",
            "ready": True,
            "aggregate_ceiling_micros": 10_000_000,
            "available_headroom_micros": DISPATCH_RUN_CEILING_MICROS,
            "reason": "Test status omitted the required owner evidence digest.",
        }
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = service.options()
            self.assertEqual(options["state"], "BLOCKED")
            self.assertEqual(options["campaign_budget"]["state"], "BLOCKED_STATUS_INVALID")
            with self.assertRaisesRegex(RuntimeError, "owner evidence digest"):
                service.start(self.request(), server_sha256="a" * 64, source_head="head")
        self.assertFalse(any("solve-provider" in command for command in self.commands))


    def test_profile_schema_accepts_optional_case_crosswalk(self) -> None:
        schema_path = Path(__file__).resolve().parents[1] / "schemas/local-proofdesk-provider-profile-v1.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        profile_path = self.profile_dir / "test-profile.json"
        profile = json.loads(profile_path.read_text(encoding="utf-8"))

        self.assertEqual(list(validator.iter_errors(profile)), [])
        self.assertNotIn("case_problem_id", schema["properties"]["items"]["items"]["required"])

        profile["items"][0].pop("case_problem_id")
        self.assertEqual(list(validator.iter_errors(profile)), [])
        profile["provider_context_snapshot_path"] = "data/local/verification/context.json"
        profile["provider_context_snapshot_sha256"] = "a" * 64
        self.assertEqual(list(validator.iter_errors(profile)), [])
        profile.pop("provider_context_snapshot_sha256")
        self.assertTrue(list(validator.iter_errors(profile)))

    def test_chat_completions_profile_rejects_reserved_extension_fields_before_dispatch(self) -> None:
        profile_path = self.profile_dir / "test-profile.json"
        service = self.dispatcher()
        for name in ("model", "messages", "max_tokens", "temperature"):
            with self.subTest(name=name):
                profile = json.loads(profile_path.read_bytes())
                profile["additional_fields"] = {name: 0}
                profile_path.write_text(json.dumps(profile), encoding="utf-8")
                with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
                    options = service.options()
                self.assertEqual(options["state"], "BLOCKED")
                self.assertEqual(options["providers"][0]["readiness"], "BLOCKED")
                self.assertIn(f"cannot replace chat-completions fields: {name}", options["providers"][0]["readiness_reason"])
                self.assertFalse(any("solve-provider" in command for command in self.commands))

    def test_frozen_provider_context_snapshot_is_exact_and_independent_of_later_appends(self) -> None:
        self._write_synthetic_case_context()
        profile_path = self.profile_dir / "test-profile.json"
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
        profile["max_provider_calls"] = 1
        context = json.loads(_build_pinned_case_context(
            self.root, "test-theorem", "test-catalog-problem", self.statement, profile,
        ))
        context["execution_limits"]["max_provider_calls"] = 1
        context["execution_limits"]["per_call_cost_ceiling_micros"] = profile["per_call_ceiling_micros"]
        snapshot_raw = json.dumps(context, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        snapshot_path = self.verification / "frozen-provider-context.json"
        snapshot_path.write_bytes(snapshot_raw)
        snapshot_sha = hashlib.sha256(snapshot_raw).hexdigest()

        owner = {
            "schema": "mathcase-external-solver-authorization-v1",
            "authorization_id": "test-context-snapshot-pilot",
            "provider_id": profile["provider_id"],
            "protocol_id": profile["protocol_id"],
            "model_ids": [profile["model_id"]],
            "endpoint_url": "https://api.tokenfactory.nebius.com/v1/chat/completions",
            "expires_at_utc": "2099-01-01T00:00:00Z",
            "per_call_cost_ceiling_micros": profile["per_call_ceiling_micros"],
            "authorized_content": OWNER_CONTEXT_SCOPE,
            "authorized_contexts": [{"problem_id": "test-theorem", "context_sha256": snapshot_sha}],
            "items": ["Test.Theorem"],
            "prohibited_content": ["mined Zulip or Erdős content", "corpus material", "locked cases", "training data"],
            "training_authorized": False,
        }
        owner_raw = json.dumps(owner, sort_keys=True, separators=(",", ":")).encode("utf-8")
        self.owner_path.write_bytes(owner_raw)
        clearance = json.loads(self.clearance_path.read_text(encoding="utf-8"))
        clearance.update({
            "authorization_sha256": hashlib.sha256(owner_raw).hexdigest(),
            "authorized_content": ITEM_CONTEXT_SCOPE,
            "context_sha256": snapshot_sha,
        })
        self.clearance_path.write_text(json.dumps(clearance, sort_keys=True), encoding="utf-8")
        profile.update({
            "owner_authorization_path": "data/local/verification/owner-clearance.txt",
            "provider_context_snapshot_path": "data/local/verification/frozen-provider-context.json",
            "provider_context_snapshot_sha256": snapshot_sha,
        })
        profile_path.write_text(json.dumps(profile, sort_keys=True), encoding="utf-8")

        ledger = self.root / "data/local/staging/case-feedback/tavily-research.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text(json.dumps({
            "schema_version": "mathcase-tavily-research-event-v1",
            "request_id": "f" * 32,
            "event": "RESERVED",
            "status": "IN_FLIGHT",
            "case_id": "unrelated-case",
            "problem_id": "unrelated-problem",
            "statement_sha256": "e" * 64,
            "query": "unrelated event after context freeze",
        }) + "\n", encoding="utf-8")

        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            service = self.dispatcher()
            loaded = service._profiles()[0][0]
            preflight = service._preflight(loaded, "test-theorem")
        problem = preflight[6]
        self.assertEqual(problem["provider_context"]["sha256"], snapshot_sha)
        self.assertEqual(problem["provider_context"]["content"].encode("utf-8"), snapshot_raw)
        self.assertEqual(preflight[8]["frozen_context_snapshot"]["context_sha256"], snapshot_sha)
        self.assertFalse(preflight[8]["frozen_context_snapshot"]["sent_to_provider"])

        snapshot_path.write_bytes(snapshot_raw + b" ")
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            with self.assertRaisesRegex(ValueError, "snapshot changed after review"):
                self.dispatcher()._preflight(self.dispatcher()._profiles()[0][0], "test-theorem")

    def test_profile_rejects_duplicate_case_crosswalk_targets(self) -> None:
        profile_path = self.profile_dir / "test-profile.json"
        profile = json.loads(profile_path.read_bytes())
        profile["items"].append({
            "problem_id": "test-theorem-alternate",
            "case_problem_id": "test-catalog-problem",
            "title": "Duplicate mapped statement",
            "description": "A duplicate crosswalk target must fail closed.",
            "clearance_path": "data/local/verification/clearance.json",
        })
        profile_path.write_text(json.dumps(profile), encoding="utf-8")
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = self.dispatcher().options()
        self.assertEqual(options["state"], "NO_SOURCE")
        self.assertEqual(options["providers"], [])
        self.assertIn("case-problem binding is invalid or duplicated", options["reason"])

    def request(self, *, profile_id: str = "test-profile", problem_id: str = "test-theorem", request_id: str = "1" * 32) -> dict[str, Any]:
        return {
            "schema_version": DISPATCH_REQUEST_SCHEMA,
            "profile_id": profile_id,
            "problem_id": problem_id,
            "request_id": request_id,
        }

    def test_dispatch_requires_exact_profile_item_and_never_accepts_client_statement(self) -> None:
        service = self.dispatcher()
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            with self.assertRaisesRegex(ValueError, "idempotency request ID"):
                service.start({**self.request(), "statement": "caller data"}, server_sha256="a" * 64, source_head="head")
            with self.assertRaisesRegex(ValueError, "outside this provider profile"):
                service.start(self.request(problem_id="other-theorem"), server_sha256="a" * 64, source_head="head")
        self.assertEqual(self.commands, [])

    def test_case_parent_run_id_accepts_ui_generated_utc_timestamp_identity(self) -> None:
        run_id = "proofdesk-ui-test-case-20261028T233643Z-0123456789ab"
        self.assertTrue(_valid_case_parent_run_id(run_id))
        self.assertTrue(_valid_case_parent_run_id(None))
        self.assertFalse(_valid_case_parent_run_id("not a run id"))

    def test_case_bound_dispatch_persists_only_verified_local_identity(self) -> None:
        service = self.dispatcher()
        binding = {
            "schema_version": DISPATCH_CASE_BINDING_SCHEMA,
            "case_id": "test-case",
            "case_problem_id": "test-catalog-problem",
            "case_run_id": "proofdesk-ui-test-parent-20261028T233643Z-0123456789ab",
            "case_revision_sha256": "a" * 64,
            "provider_context_sha256": None,
            "lean_statement_sha256": hashlib.sha256(self.statement.encode("utf-8")).hexdigest(),
        }
        request = {
            **self.request(request_id="7" * 32),
            "schema_version": DISPATCH_CASE_BOUND_REQUEST_SCHEMA,
            "case_binding": binding,
        }
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            started = service.start(request, server_sha256="a" * 64, source_head="head")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                run = service.get_run(started["run_id"])
                if run["status"] != "RUNNING":
                    break
                time.sleep(0.01)
        launch = json.loads((self.root / started["launch_receipt"]).read_bytes())
        problem = json.loads((self.root / launch["problem_json_path"]).read_bytes())
        self.assertEqual(run["status"], "COMPLETED")
        self.assertEqual(launch["request_schema_version"], DISPATCH_CASE_BOUND_REQUEST_SCHEMA)
        self.assertEqual(launch["case_binding"], binding)
        self.assertNotIn("case_binding", problem, "private Case Desk identity stays in local receipts and does not expand provider input")

    def test_case_bound_dispatch_rejects_changed_provider_context_digest(self) -> None:
        service = self.dispatcher()
        binding = {
            "schema_version": DISPATCH_CASE_BINDING_SCHEMA,
            "case_id": "test-case",
            "case_problem_id": "test-catalog-problem",
            "case_run_id": None,
            "case_revision_sha256": "a" * 64,
            "provider_context_sha256": "b" * 64,
            "lean_statement_sha256": hashlib.sha256(self.statement.encode("utf-8")).hexdigest(),
        }
        request = {
            **self.request(request_id="9" * 32),
            "schema_version": DISPATCH_CASE_BOUND_REQUEST_SCHEMA,
            "case_binding": binding,
        }
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            with self.assertRaisesRegex(ValueError, "exact assembled provider context"):
                service.start(request, server_sha256="a" * 64, source_head="head")
        self.assertFalse(any("solve-provider" in command for command in self.commands))

    def test_case_bound_dispatch_rejects_wrong_profile_crosswalk_before_provider_call(self) -> None:
        service = self.dispatcher()
        binding = {
            "schema_version": DISPATCH_CASE_BINDING_SCHEMA,
            "case_id": "test-case",
            "case_problem_id": "different-case-problem",
            "case_run_id": None,
            "case_revision_sha256": "a" * 64,
            "provider_context_sha256": None,
            "lean_statement_sha256": hashlib.sha256(self.statement.encode("utf-8")).hexdigest(),
        }
        request = {
            **self.request(request_id="8" * 32),
            "schema_version": DISPATCH_CASE_BOUND_REQUEST_SCHEMA,
            "case_binding": binding,
        }
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            with self.assertRaisesRegex(ValueError, "profile crosswalk"):
                service.start(request, server_sha256="a" * 64, source_head="head")
        self.assertFalse(any("solve-provider" in command for command in self.commands))

    def test_agent_authored_one_run_scope_releases_zero_call_failure_but_counts_actual_usage(self) -> None:
        service = self.dispatcher()
        event = {"run_id": "proofdesk-ui-test-theorem-20261028T233643Z-000000000001"}
        zero_call_failure = {
            "run_id": event["run_id"], "status": "FAILED",
            "provider_call_count": 0, "run_cost_entry_count": 0,
        }
        with patch("proofdesk_dispatch.UserProblemCaseStore.runs_for", return_value=[event]), patch.object(
            service, "get_run", return_value=zero_call_failure,
        ):
            service._assert_agent_test_provider_run_available("user-case-zero-call-failure")

        for usage in (
            {**zero_call_failure, "provider_call_count": 1},
            {**zero_call_failure, "run_cost_entry_count": 1},
            {**zero_call_failure, "status": "RUNNING"},
            {key: value for key, value in zero_call_failure.items() if key != "run_cost_entry_count"},
        ):
            with self.subTest(usage=usage), patch("proofdesk_dispatch.UserProblemCaseStore.runs_for", return_value=[event]), patch.object(
                service, "get_run", return_value=usage,
            ), self.assertRaisesRegex(ValueError, "already used|active or has no verified"):
                service._assert_agent_test_provider_run_available("user-case-zero-call-failure")

    def test_options_expose_only_the_validated_destination_host(self) -> None:
        service = self.dispatcher()
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = service.options()
        self.assertEqual(options["state"], "READY")
        profile = options["providers"][0]
        self.assertEqual(profile["destination_host"], "api.tokenfactory.nebius.com")
        self.assertNotIn("base_url", profile)
        self.assertNotIn("api_key", profile)
        self.assertNotIn("api_key_env", profile)
        self.assertIs(profile["api_key_ready"], True)
        self.assertNotIn("test-only-secret", json.dumps(options))

    def test_preflight_refuses_when_process_secret_is_missing_before_any_provider_command(self) -> None:
        service = self.dispatcher()
        with patch.dict("os.environ", {}, clear=True), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            with self.assertRaisesRegex(ValueError, "cannot read the configured API key"):
                service.start(self.request(), server_sha256="a" * 64, source_head="head")
        self.assertEqual(len(self.commands), 1)  # local Docker image inspection only
        self.assertIn("inspect", self.commands[0])

    def test_runs_existing_provider_cli_and_reopens_hashed_result_and_receipts(self) -> None:
        service = self.dispatcher()
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            started = service.start(self.request(), server_sha256="a" * 64, source_head="head")
            self.assertEqual(started["status"], "RUNNING")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                run = service.get_run(started["run_id"])
                if run["status"] != "RUNNING":
                    break
                time.sleep(0.01)
        self.assertEqual(run["status"], "COMPLETED")
        self.assertTrue(run["solved"])
        self.assertEqual(run["provider_call_count"], 1)
        self.assertEqual(run["run_cost_entry_count"], 1)
        self.assertEqual(run["attempts"][0]["outcome"], "PASS")
        self.assertEqual(run["attempts"][0]["evidence_ids"], ["lean-" + "c" * 32])
        self.assertTrue(run["attempts"][0]["cost_known"])
        provider_command = next(command for command in self.commands if "solve-provider" in command)
        option = lambda name: provider_command[provider_command.index(name) + 1]
        self.assertEqual(option("--request-timeout"), f"{DISPATCH_REQUEST_TIMEOUT_SECONDS}s")
        self.assertEqual(option("--lean-timeout"), f"{DISPATCH_LEAN_TIMEOUT_SECONDS}s")
        self.assertEqual(DISPATCH_LEAN_TIMEOUT_SECONDS, 5 * 60)
        self.assertEqual(DISPATCH_TIMEOUT_SECONDS, 20 * 60)
        self.assertIn("--imports", provider_command)
        self.assertNotIn("--lean-imports", provider_command)
        self.assertEqual(provider_command[provider_command.index("--imports") + 1], "Mathlib.Data.Nat.Basic")
        self.assertNotIn("test-only-secret", json.dumps(run))
        launch = json.loads((self.root / started["launch_receipt"]).read_bytes())
        completion = json.loads((self.root / run["completion_receipt"]).read_bytes())
        self.assertEqual(run["started_at_utc"], launch["recorded_at_utc"])
        self.assertEqual(run["completed_at_utc"], completion["recorded_at_utc"])
        self.assertEqual(run["completion_receipt_sha256"], hashlib.sha256((self.root / run["completion_receipt"]).read_bytes()).hexdigest())
        self.assertEqual(launch["dispatch_controller_path"], "scripts/proofdesk_dispatch.py")
        self.assertEqual(launch["dispatch_controller_sha256"], hashlib.sha256(Path(__file__).with_name("proofdesk_dispatch.py").read_bytes()).hexdigest())
        self.assertEqual(launch["ui_entry_sha256"], hashlib.sha256((self.ui_dir / "index.html").read_bytes()).hexdigest())
        self.assertEqual(launch["ui_dispatcher_sha256"], hashlib.sha256((self.ui_dir / "proofdesk-dispatch.js").read_bytes()).hexdigest())
        self.assertTrue(service.allows_artifact_route(run["completion_receipt"]))
        self.assertFalse(service.allows_artifact_route(run["completion_receipt"] + "/../../owner-clearance.txt"))

    def test_repeated_confirmed_request_id_reopens_the_same_run_without_a_second_provider_call(self) -> None:
        service = self.dispatcher()
        request = self.request(request_id="2" * 32)
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            started = service.start(request, server_sha256="a" * 64, source_head="head")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                finished = service.get_run(started["run_id"])
                if finished["status"] != "RUNNING":
                    break
                time.sleep(0.01)
            reopened = service.start(request, server_sha256="b" * 64, source_head="different-head")

        self.assertEqual(started["run_id"], reopened["run_id"])
        self.assertEqual(reopened["status"], "COMPLETED")
        self.assertEqual(sum("solve-provider" in command for command in self.commands), 1)
        launch = json.loads((self.run_root / started["run_id"] / "launch-receipt.json").read_bytes())
        self.assertEqual(launch["request_id"], request["request_id"])
        self.assertEqual(launch["request_schema_version"], DISPATCH_REQUEST_SCHEMA)

    def test_concurrent_servers_share_one_dispatch_for_the_same_request_id(self) -> None:
        services = (self.dispatcher(), self.dispatcher())
        request = self.request(request_id="5" * 32)
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda service: service.start(request, server_sha256="a" * 64, source_head="head"), services))

            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                status = services[0].get_run(results[0]["run_id"])
                if status["status"] != "RUNNING":
                    break
                time.sleep(0.01)
            for service in services:
                worker = service._threads.get(results[0]["run_id"])
                if worker is not None:
                    worker.join(timeout=2)

        self.assertEqual(results[0]["run_id"], results[1]["run_id"])
        self.assertEqual(sum("solve-provider" in command for command in self.commands), 1)

    def test_idempotency_key_cannot_be_reused_for_a_different_problem(self) -> None:
        service = self.dispatcher()
        request = self.request(request_id="3" * 32)
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            started = service.start(request, server_sha256="a" * 64, source_head="head")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and service.get_run(started["run_id"])["status"] == "RUNNING":
                time.sleep(0.01)
            with self.assertRaisesRegex(ValueError, "idempotency ID was reused"):
                service.start(self.request(problem_id="different-theorem", request_id=request["request_id"]), server_sha256="a" * 64, source_head="head")

    def test_new_request_fails_closed_while_an_existing_launch_has_no_completion_receipt(self) -> None:
        run_id = "proofdesk-ui-test-theorem-20261024T120000Z-abcdef123456"
        run_dir = self.run_root / run_id
        run_dir.mkdir(parents=True)
        (run_dir / "launch-receipt.json").write_text("{}\n", encoding="utf-8")
        service = self.dispatcher()

        with self.assertRaisesRegex(RuntimeError, "no completion receipt"):
            service.start(self.request(request_id="4" * 32), server_sha256="a" * 64, source_head="head")

        self.assertEqual(self.commands, [])

    def test_request_reader_refuses_a_symlinked_request_index(self) -> None:
        outside = self.root / "outside-request-index"
        outside.mkdir()
        self.run_root.mkdir(parents=True)
        try:
            (self.run_root / "request-index").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"directory symlink creation is unavailable: {exc}")

        with self.assertRaisesRegex(ValueError, "run store is unsafe"):
            self.dispatcher().get_request("a" * 32)

    def test_run_store_refuses_a_path_outside_checkout(self) -> None:
        service = self.dispatcher()
        service.run_root = self.root.parent / "outside-proofdesk-run-store"
        with self.assertRaisesRegex(ValueError, "must stay inside the checkout"):
            service._assert_safe_run_store()

    def test_run_store_refuses_a_symlinked_root_inside_checkout(self) -> None:
        alternate = self.verification / "alternate-proofdesk-store"
        alternate.mkdir()
        try:
            self.run_root.symlink_to(alternate, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"directory symlink creation is unavailable: {exc}")
        with self.assertRaisesRegex(ValueError, "run store is unsafe"):
            self.dispatcher()._assert_safe_run_store()

    def test_run_store_accepts_equivalent_windows_short_path_when_available(self) -> None:
        if os.name != "nt":
            self.skipTest("Windows 8.3 path aliases are unavailable on this platform")
        import ctypes

        buffer = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetShortPathNameW(str(self.root), buffer, len(buffer))
        if length == 0 or length >= len(buffer) or buffer.value.casefold() == str(self.root.resolve()).casefold():
            self.skipTest("the temporary checkout has no distinct 8.3 short path")
        short_root = Path(buffer.value)
        relative_run_root = self.run_root.relative_to(self.root)
        service = self.dispatcher()
        service.run_root = short_root / relative_run_root
        service._assert_safe_run_store()
        self.assertEqual(service.run_root, self.run_root.resolve(strict=False))

    def test_short_path_alias_survives_dispatch_launch_and_reopened_result(self) -> None:
        if os.name != "nt":
            self.skipTest("Windows 8.3 path aliases are unavailable on this platform")
        import ctypes

        buffer = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetShortPathNameW(str(self.root), buffer, len(buffer))
        if length == 0 or length >= len(buffer) or buffer.value.casefold() == str(self.root.resolve()).casefold():
            self.skipTest("the temporary checkout has no distinct 8.3 short path")

        short_root = Path(buffer.value)
        service = self.dispatcher()
        service.profile_dir = short_root / self.profile_dir.relative_to(self.root)
        service.run_root = short_root / self.run_root.relative_to(self.root)
        service.cli_path = short_root / self.cli.relative_to(self.root)
        request = self.request(request_id="6" * 32)
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            started = service.start(request, server_sha256="a" * 64, source_head="head")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                current = service.get_run(started["run_id"])
                if current["status"] != "RUNNING":
                    break
                time.sleep(0.01)
            reopened = service.start(request, server_sha256="b" * 64, source_head="different-head")
            request_reopened = service.get_request(request["request_id"])

        self.assertEqual(reopened["run_id"], started["run_id"])
        self.assertEqual(reopened["status"], "COMPLETED")
        self.assertEqual(request_reopened["run_id"], started["run_id"])
        self.assertTrue(request_reopened["solved"])
        launch_path = self.root / started["launch_receipt"]
        launch = json.loads(launch_path.read_bytes())
        self.assertEqual(launch["provider_profile_path"], "data/local/config/proofdesk-providers/test-profile.json")
        self.assertEqual(launch["owner_authorization_path"], "data/local/verification/owner-clearance.txt")
        self.assertEqual(launch["item_clearance_path"], "data/local/verification/clearance.json")
        self.assertEqual(launch["problem_json_path"], f"{self.run_root.relative_to(self.root).as_posix()}/{started['run_id']}/problem.json")
        self.assertEqual(request_reopened["launch_receipt"], started["launch_receipt"])
        self.assertTrue(any(item["path"] == started["launch_receipt"] for item in request_reopened["artifacts"]))


    def test_run_reader_preserves_verifier_failure_class_and_summary(self) -> None:
        self.result_solved = False
        self.result_attempts = [{
            "stage": "S0", "outcome": "ERROR", "cost_micros": 11,
            "failure_class": "verification",
            "failure_summary": "independent verifier returned an error: context deadline exceeded",
        }]
        service = self.dispatcher()
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            started = service.start(self.request(), server_sha256="a" * 64, source_head="head")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                run = service.get_run(started["run_id"])
                if run["status"] != "RUNNING":
                    break
                time.sleep(0.01)
        self.assertFalse(run["solved"])
        self.assertEqual(run["attempts"][0]["failure_class"], "verification")
        self.assertEqual(run["attempts"][0]["failure_summary"], "independent verifier returned an error: context deadline exceeded")

    def test_native_protocol_profile_stays_blocked_without_its_reconciled_provider_account(self) -> None:
        grant = {
            "schema": "mathcase-external-solver-authorization-v1",
            "authorization_id": "synthetic-anthropic-grant",
            "provider_id": "test-provider",
            "protocol_id": "anthropic-messages-v1",
            "model_ids": ["test/model-v1"],
            "endpoint_url": "https://provider.example/v1/messages",
            "expires_at_utc": "2099-01-01T00:00:00Z",
            "per_call_cost_ceiling_micros": 12000,
            "authorized_content": "theorem statements and proof attempts only",
            "items": ["Test.Theorem"],
            "prohibited_content": ["mined Zulip or Erdős content", "corpus material", "locked cases", "training data"],
            "training_authorized": False,
        }
        owner_bytes = json.dumps(grant, ensure_ascii=False).encode("utf-8")
        self.owner_path.write_bytes(owner_bytes)
        clearance = json.loads(self.clearance_path.read_bytes())
        clearance["authorization_sha256"] = hashlib.sha256(owner_bytes).hexdigest()
        self.clearance_path.write_text(json.dumps(clearance, ensure_ascii=False), encoding="utf-8")
        profile_path = self.profile_dir / "test-profile.json"
        profile = json.loads(profile_path.read_bytes())
        profile["protocol_id"] = "anthropic-messages-v1"
        profile["provider_id"] = "test-provider"
        profile["model_id"] = "test/model-v1"
        profile["additional_fields"] = {}
        profile["base_url"] = "https://provider.example/v1"
        profile["display_name"] = "Synthetic native protocol provider"
        profile_path.write_text(json.dumps(profile), encoding="utf-8")

        service = self.dispatcher()
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = service.options()
            self.assertEqual(options["state"], "BLOCKED")
            self.assertEqual(
                [(route["protocol_id"], route["readiness"]) for route in options["providers"]],
                [("anthropic-messages-v1", "BLOCKED")],
            )
            self.assertIn("own provider account", options["providers"][0]["readiness_reason"])
            with self.assertRaisesRegex(RuntimeError, "Paid test-provider dispatch is paused because that provider lacks reconciled owner-owned prepaid headroom"):
                service.start(self.request(), server_sha256="a" * 64, source_head="head")
        self.assertFalse(any("--provider" in command for command in self.commands))
        self.assertNotIn("test-only-secret", json.dumps(options))

    def test_gemini_profile_stays_blocked_without_its_reconciled_provider_account(self) -> None:
        endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-test-model:generateContent"
        grant = {
            "schema": "mathcase-external-solver-authorization-v1",
            "authorization_id": "synthetic-gemini-grant",
            "provider_id": "google-gemini-test",
            "protocol_id": "google-gemini-generate-content-v1",
            "model_ids": ["gemini-test-model"],
            "endpoint_url": endpoint,
            "expires_at_utc": "2099-01-01T00:00:00Z",
            "per_call_cost_ceiling_micros": 12000,
            "authorized_content": "theorem statements and proof attempts only",
            "items": ["Test.Theorem"],
            "prohibited_content": ["mined Zulip or Erdős content", "corpus material", "locked cases", "training data"],
            "training_authorized": False,
        }
        owner_bytes = json.dumps(grant, ensure_ascii=False).encode("utf-8")
        self.owner_path.write_bytes(owner_bytes)
        clearance = json.loads(self.clearance_path.read_bytes())
        clearance["authorization_sha256"] = hashlib.sha256(owner_bytes).hexdigest()
        self.clearance_path.write_text(json.dumps(clearance, ensure_ascii=False), encoding="utf-8")
        profile_path = self.profile_dir / "test-profile.json"
        profile = json.loads(profile_path.read_bytes())
        profile.update({
            "display_name": "Synthetic Google Gemini route",
            "provider_id": "google-gemini-test",
            "protocol_id": "google-gemini-generate-content-v1",
            "model_id": "gemini-test-model",
            "base_url": "https://generativelanguage.googleapis.com/v1beta",
            "additional_fields": {},
        })
        profile_path.write_text(json.dumps(profile), encoding="utf-8")

        service = self.dispatcher()
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = service.options()
            self.assertEqual(options["state"], "BLOCKED")
            self.assertEqual([(route["protocol_id"], route["readiness"]) for route in options["providers"]], [
                ("google-gemini-generate-content-v1", "BLOCKED"),
            ])
            self.assertIn("own provider account", options["providers"][0]["readiness_reason"])
            with self.assertRaisesRegex(RuntimeError, "Paid google-gemini-test dispatch is paused because that provider lacks reconciled owner-owned prepaid headroom"):
                service.start(self.request(), server_sha256="a" * 64, source_head="head")
        self.assertFalse(any("--provider" in command for command in self.commands))
        self.assertNotIn("test-only-secret", json.dumps(options))

    def test_options_keep_unverified_protocol_blocked_while_nebius_remains_ready(self) -> None:
        endpoint = "https://provider.example/v1/messages"
        owner_path = self.verification / "native-owner.json"
        clearance_path = self.verification / "native-clearance.json"
        grant = {
            "schema": "mathcase-external-solver-authorization-v1",
            "authorization_id": "synthetic-native-multi-route",
            "provider_id": "native-test-provider",
            "protocol_id": "anthropic-messages-v1",
            "model_ids": ["native-test/model-v1"],
            "endpoint_url": endpoint,
            "expires_at_utc": "2099-01-01T00:00:00Z",
            "per_call_cost_ceiling_micros": 10000,
            "authorized_content": "theorem statements and proof attempts only",
            "items": ["Test.Theorem"],
            "prohibited_content": ["mined Zulip or Erdős content", "corpus material", "locked cases", "training data"],
            "training_authorized": False,
        }
        owner_bytes = json.dumps(grant, ensure_ascii=False).encode("utf-8")
        owner_path.write_bytes(owner_bytes)
        clearance = json.loads(self.clearance_path.read_bytes())
        clearance.update({
            "authorization_path": str(owner_path),
            "authorization_sha256": hashlib.sha256(owner_bytes).hexdigest(),
            "clearance_id": "native-test-clearance",
        })
        clearance_path.write_text(json.dumps(clearance, ensure_ascii=False), encoding="utf-8")

        profile = json.loads((self.profile_dir / "test-profile.json").read_bytes())
        profile.update({
            "profile_id": "native-profile",
            "display_name": "Synthetic native Messages provider",
            "provider_id": "native-test-provider",
            "protocol_id": "anthropic-messages-v1",
            "model_id": "native-test/model-v1",
            "base_url": "https://provider.example/v1",
            "additional_fields": {},
            "owner_authorization_path": "data/local/verification/native-owner.json",
            "items": [{
                "problem_id": "test-theorem",
                "title": "Every number equals itself",
                "description": "Each natural number is equal to itself.",
                "clearance_path": "data/local/verification/native-clearance.json",
            }],
        })
        (self.profile_dir / "native-profile.json").write_text(json.dumps(profile), encoding="utf-8")

        service = self.dispatcher(provider_headroom={"nebius": DISPATCH_RUN_CEILING_MICROS})
        with patch.dict("os.environ", {"MATHCASE_TEST_KEY": "test-only-secret"}), patch("proofdesk_dispatch.shutil.which", return_value="docker"):
            options = service.options()
            with self.assertRaisesRegex(RuntimeError, "Paid native-test-provider dispatch is paused because that provider lacks reconciled owner-owned prepaid headroom"):
                service.start(self.request(profile_id="native-profile"), server_sha256="a" * 64, source_head="head")

        self.assertEqual(options["state"], "BLOCKED")
        self.assertEqual(
            [(item["profile_id"], item["protocol_id"], item["readiness"]) for item in options["providers"]],
            [
                ("native-profile", "anthropic-messages-v1", "BLOCKED"),
                ("test-profile", "openai-chat-completions-v1", "READY"),
            ],
        )
        self.assertIn("own provider account", options["providers"][0]["readiness_reason"])


if __name__ == "__main__":
    unittest.main()

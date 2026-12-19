from __future__ import annotations

import http.client
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
import serve_ui_preview
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from pathlib import Path

from serve_ui_preview import (
    BOARD_ROUTE,
    BOOTSTRAP_FILE_PINS,
    BOOTSTRAP_M6_METRICS_PATH,
    BOOTSTRAP_M6_REQUEST_PATH,
    BOOTSTRAP_M6_RUN_PATH,
    BOOTSTRAP_M6_SNAPSHOT_PATH,
    CASE_SOURCE_ACQUISITION_PATH,
    CASE_SOURCE_BINDINGS,
    EXTRA_ROUTES,
    PREVIEW_API_CONTRACT_ID,
    PREVIEW_CAPABILITIES,
    PREVIEW_CAPABILITIES_SCHEMA,
    PREVIEW_SERVER_BUILD_SHA256,
    PROOFDESK_EVIDENCE_DIR,
    ROOT as PREVIEW_ROOT,
    SYSTEM_ASSURANCE_REVIEW_SCOPE,
    SYSTEM_ASSURANCE_REVIEW_SCOPE_ID,
    NAT_CASE_CANDIDATE_PATH,
    NAT_CASE_DOSSIER_PATH,
    NAT_CASE_HANDOFF_PATH,
    NAT_CASE_SOURCE_SNAPSHOT_PATH,
    REVIEW_AUDIT_PATH,
    QUALIFICATION_ROOT,
    UI_ROUTE,
    build_allowlist,
    _is_missing_optional_local_route,
    _compare_source_maps,
    _current_review_bindings,
    _bootstrap_review_packet,
    _bootstrap_m0_catalog,
    _current_case_context,
    _case_context_revision_sha256,
    _validate_case_context_binding,
    _read_nat_case_handoff,
    _read_case_source_view,
    _read_review_packet_drafts,
    _append_statement_review_response_disposition,
    _validated_statement_review_response_record,
    _statement_review_response_current_binding,
    _safe_local_artifact,
    _proofdesk_status,
    _campaign_local_ledger_rollup,
    _campaign_dispatch_budget_status,
    _qualification_status,
    _python_suite_summary,
    _bootstrap_m6_metrics,
    _load_bootstrap_case,
    _problem_statement_digest,
    _research_statement_sha,
    _tavily_account_usage,
    _tavily_accounted_attempts,
    _tavily_allowed_attempts,
    _read_pinned_json,
    _tavily_result_has_verified_usage,
    _tavily_search,
    _tavily_authorization,
    _tavily_usage_matches_owner_grant,
    _tavily_events,
    _validate_saved_proof_replay_linkage,
    _validate_qualification_manifest,
    make_handler,
    make_server as _make_server,
)
from problem_queue import MAX_PLAN_WALL_SECONDS, INTAKE_CATALOG, QUEUE_PATH, ProblemQueue
from problem_drafts import ProblemDraftStore
from user_problem_cases import UserProblemCaseStore


def make_server(
    port: int = 0, *, test_store_root: Path | None = None,
    test_allowlist: set[str] | None = None, **kwargs,
):
    """Create preview test servers with every mutable path fenced to a temp root."""
    temporary = tempfile.TemporaryDirectory(prefix="mathcase-preview-test-") if test_store_root is None else None
    root = Path(temporary.name if temporary is not None else test_store_root).resolve()
    temp_base = Path(tempfile.gettempdir()).resolve()
    try:
        root.relative_to(temp_base)
    except ValueError as exc:
        if temporary is not None:
            temporary.cleanup()
        raise AssertionError("preview test store root must be inside the system temporary directory") from exc
    root.mkdir(parents=True, exist_ok=True)

    defaults = {
        "review_store_path": "owner-notes.jsonl",
        "review_packet_draft_store_path": "review-packet-drafts.jsonl",
        "system_assurance_review_store_path": "system-assurance-reviews.jsonl",
        "statement_review_response_store_path": "statement-review-responses.jsonl",
        "statement_review_response_disposition_store_path": "statement-review-response-dispositions.jsonl",
        "local_computation_review_store_path": "local-computation-reviews.jsonl",
        "proof_companion_review_store_path": "proof-companion-reviews.jsonl",
        "local_computation_write_root": "local-computations",
        "m6_attachment_lock_directory": "m6-attachment-locks",
    }
    for name, filename in defaults.items():
        kwargs.setdefault(name, root / filename)
        path = Path(kwargs[name]).resolve()
        try:
            path.relative_to(root)
        except ValueError as exc:
            if temporary is not None:
                temporary.cleanup()
            raise AssertionError(f"{name} must remain beneath its preview test temp root") from exc
        kwargs[name] = path

    queue = kwargs.get("problem_queue")
    if queue is None:
        def blocked_case_init(command, **_kwargs):
            return subprocess.CompletedProcess(command, 1, stdout="", stderr="preview test case initialization is disabled")

        queue = ProblemQueue(root / "queue-root", event_path=root / "problem-queue.jsonl", runner=blocked_case_init)
        kwargs["problem_queue"] = queue
    for label, path in (("problem queue root", queue.root), ("problem queue journal", queue.event_path)):
        try:
            Path(path).resolve().relative_to(root)
        except ValueError as exc:
            if temporary is not None:
                temporary.cleanup()
            raise AssertionError(f"{label} must remain beneath its preview test temp root") from exc

    if kwargs.get("proofdesk_dispatcher") is None:
        kwargs["proofdesk_dispatcher"] = serve_ui_preview.ProofDeskDispatcher(root)
    if kwargs.get("problem_draft_store") is None:
        kwargs["problem_draft_store"] = ProblemDraftStore(root, root / "user-problem-drafts.jsonl")
    if kwargs.get("user_problem_case_store") is None:
        kwargs["user_problem_case_store"] = UserProblemCaseStore(root, root / "user-problem-cases.jsonl")
    try:
        kwargs["problem_draft_store"].path.resolve().relative_to(root)
    except (AttributeError, ValueError) as exc:
        if temporary is not None:
            temporary.cleanup()
        raise AssertionError("user problem draft store must remain beneath the preview test temp root") from exc

    patchers = [
        patch("serve_ui_preview.TAVILY_RESEARCH_STORE_PATH", root / "tavily-research.jsonl"),
        patch("serve_ui_preview.TAVILY_DRAFT_RESEARCH_STORE_PATH", root / "tavily-draft-research.jsonl"),
        patch("serve_ui_preview.TAVILY_AUTHORIZATION_PATH", root / "tavily-owner-authorization.json"),
        patch.dict(os.environ, {"TAVILY_API_KEY": ""}),
        patch("serve_ui_preview._tavily_search", side_effect=AssertionError("unmocked external search is disabled in preview tests")),
        patch("serve_ui_preview._run_mathcase_m6", side_effect=AssertionError("unmocked M6 process execution is disabled in preview tests")),
    ]
    for patcher in patchers:
        patcher.start()
    try:
        if test_allowlist is None:
            server = _make_server(port, **kwargs)
        else:
            with patch("serve_ui_preview.build_allowlist", return_value=test_allowlist):
                server = _make_server(port, **kwargs)
    except Exception:
        for patcher in reversed(patchers):
            patcher.stop()
        if temporary is not None:
            temporary.cleanup()
        raise
    original_close = server.server_close
    closed = False

    def isolated_server_close():
        nonlocal closed
        try:
            original_close()
        finally:
            if not closed:
                closed = True
                for patcher in reversed(patchers):
                    patcher.stop()
                if temporary is not None:
                    temporary.cleanup()

    server.server_close = isolated_server_close
    server.test_store_root = root
    return server


def _synthetic_test_allowance(limit: int) -> dict[str, object]:
    now = datetime.now(timezone.utc)
    return {
        "schema_version": "mathcase-tavily-owner-authorization-v1",
        "owner_confirmed": True,
        "funding_type": "OWNER_OWNED_FREE_GRANT",
        "paid_usage_disabled": True,
        "pay_as_you_go_enabled": False,
        "plan_name": "Researcher Free",
        "plan_monthly_credits": 1000,
        "observed_plan_credits_used": 0,
        "authorization_id": "synthetic-test-only-grant",
        "allowance_limit": limit,
        "verified_at_utc": (now - timedelta(seconds=1)).isoformat().replace("+00:00", "Z"),
        "expires_at_utc": (now + timedelta(minutes=10)).isoformat().replace("+00:00", "Z"),
    }


def _synthetic_tavily_usage(*, plan_usage: int = 6, paygo_usage: int = 0) -> dict[str, object]:
    return {
        "current_plan": "Researcher",
        "plan_usage": plan_usage,
        "plan_limit": 1000,
        "paygo_usage": paygo_usage,
        "remaining_plan_credits": max(0, 1000 - plan_usage),
        "observed_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "response_sha256": "a" * 64,
    }


def _production_mutable_store_snapshot() -> dict[str, str | None]:
    paths = (
        serve_ui_preview.REVIEW_STORE_PATH,
        serve_ui_preview.REVIEW_PACKET_DRAFT_STORE_PATH,
        serve_ui_preview.SYSTEM_ASSURANCE_REVIEW_STORE_PATH,
        serve_ui_preview.STATEMENT_REVIEW_RESPONSE_STORE_PATH,
        serve_ui_preview.STATEMENT_REVIEW_RESPONSE_DISPOSITION_STORE_PATH,
        serve_ui_preview.TAVILY_RESEARCH_STORE_PATH,
        serve_ui_preview.TAVILY_AUTHORIZATION_PATH,
        PREVIEW_ROOT / QUEUE_PATH,
        PREVIEW_ROOT / "data/local/staging/case-feedback/local-computation-reviews.jsonl",
        PREVIEW_ROOT / "data/local/staging/case-feedback/two-congruence-proof-reviews.jsonl",
        PREVIEW_ROOT / "data/local/verification/proofdesk-ui-dispatch-r1",
        PREVIEW_ROOT / "data/local/staging/nat-m6-dossier-attachment.lock",
    )
    snapshot: dict[str, str | None] = {}
    for path in paths:
        path = Path(path)
        if not path.exists():
            snapshot[str(path)] = None
        elif path.is_file():
            snapshot[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        elif path.is_dir():
            files = []
            for child in sorted(path.rglob("*")):
                if child.is_file() and not child.is_symlink():
                    files.append((child.relative_to(path).as_posix(), hashlib.sha256(child.read_bytes()).hexdigest()))
                elif child.is_symlink():
                    files.append((child.relative_to(path).as_posix(), "SYMLINK:" + str(child.readlink())))
            snapshot[str(path)] = hashlib.sha256(json.dumps(files, separators=(",", ":")).encode("utf-8")).hexdigest()
        else:
            snapshot[str(path)] = "NON_REGULAR"
    return snapshot


OWNER_LOCAL_PREVIEW_INTEGRATION_ROUTES = frozenset(
    {BOARD_ROUTE, *(route for route in EXTRA_ROUTES if route.startswith("data/local/"))}
)


def _write_campaign_budget_reconciliation(
    root: Path,
    *,
    reconciled_at: datetime | None = None,
    openai_prepaid_micros: int = 30_000,
    nebius_prepaid_micros: int = 30_000,
    openai_usage_micros: int = 500,
    nebius_usage_micros: int = 750,
    openai_pay_as_you_go: bool = False,
    include_openai: bool = True,
    include_nebius: bool = True,
    enabled_providers: list[str] | None = None,
) -> Path:
    now = reconciled_at or datetime.now(timezone.utc)
    period_start = now - timedelta(days=30)
    evidence_root = root / "data/local/verification/campaign-budget-evidence"
    evidence_root.mkdir(parents=True, exist_ok=True)
    providers = []
    if include_openai:
        providers.append(("openai", "account-openai-primary", openai_usage_micros, openai_prepaid_micros, openai_pay_as_you_go))
    if include_nebius:
        providers.append(("nebius", "account-nebius-primary", nebius_usage_micros, nebius_prepaid_micros, False))
    accounts = []
    for provider_id, account_ref, usage, prepaid, pay_as_you_go in providers:
        evidence_path = evidence_root / f"{provider_id}-redacted.txt"
        evidence_bytes = f"redacted {provider_id} dashboard evidence".encode("utf-8")
        evidence_path.write_bytes(evidence_bytes)
        accounts.append({
            "provider_id": provider_id,
            "account_ref": account_ref,
            "owner_owned": True,
            "pay_as_you_go_enabled": pay_as_you_go,
            "all_prior_usage_included": True,
            "cumulative_usage_micros": usage,
            "cumulative_usage_basis": "EXACT_OBSERVED",
            "available_prepaid_micros": prepaid,
            "checked_at_utc": now.isoformat().replace("+00:00", "Z"),
            "evidence_path": evidence_path.relative_to(root).as_posix(),
            "evidence_sha256": hashlib.sha256(evidence_bytes).hexdigest(),
        })
    record = {
        "schema_version": "mathcase-owner-campaign-budget-reconciliation-v1",
        "owner_identity": "DarthCeltic",
        "owner_attestation": (
            "I confirm every listed account is mine, uses owner-owned prepaid funds only, "
            "has no pay-as-you-go or top-ups, and includes all prior OpenAI/Nebius usage under this $10 limit."
        ),
        "reconciled_at_utc": now.isoformat().replace("+00:00", "Z"),
        "usage_period_start_utc": period_start.isoformat().replace("+00:00", "Z"),
        "aggregate_ceiling_micros": 10_000_000,
        "all_accounts_reviewed": True,
        "all_prior_openai_nebius_usage_included": True,
        "topups_enabled": False,
        "enabled_providers": enabled_providers or [provider_id for provider_id, *_ in providers],
        "accounts": accounts,
    }
    reconciliation_path = root / "data/local/config/campaign-budget-reconciliation.json"
    reconciliation_path.parent.mkdir(parents=True, exist_ok=True)
    reconciliation_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return reconciliation_path


class OwnerLocalServeUiPreviewIntegrationTests(unittest.TestCase):
    def test_campaign_replay_copy_uses_the_actual_search_disposition(self):
        page = (PREVIEW_ROOT / "ui/prototype/index.html").read_text(encoding="utf-8")
        self.assertEqual(page.count("function directKnownResultSummary("), 1)
        self.assertIn("function pantographSearchDisposition(result)", page)
        self.assertIn("result?.solver?.metrics||result?.metrics||result?.search_metrics", page)
        self.assertIn('status==="PRE_SEARCH_FAILURE"', page)
        self.assertNotIn("Pantograph stopped before tactic search and returned no proof", page)

    def test_campaign_evidence_api_pins_duplicate_run_ids_to_the_requested_digest(self):
        projection_path = PREVIEW_ROOT / "ui/prototype/data/campaign-experimental-results.json"
        projection = json.loads(projection_path.read_text(encoding="utf-8"))
        run_id = "campaign-l2-3-sqrt2-irrational-20261027-r2"
        result = next(item for item in projection["results"] if item.get("run_id") == run_id)

        for kind in (
            "chunked_local_proof_source",
            "chunked_local_proof_check",
            "solver_output",
            "explanation_drafts",
        ):
            with self.subTest(kind=kind):
                reference = result["evidence_files"][kind]
                query = urlencode({"run_id": run_id, "kind": kind, "sha256": reference["sha256"]})
                request = Request(self.base + "/api/experimental-campaign-evidence?" + query,
                                  headers={"Origin": self.base})
                with urlopen(request, timeout=5) as response:
                    payload = json.loads(response.read())
                self.assertEqual(payload["source_path"], reference["path"])
                self.assertEqual(payload["source_sha256"], reference["sha256"])

        wrong_digest = "0" * 64
        query = urlencode({"run_id": run_id, "kind": "solver_output", "sha256": wrong_digest})
        request = Request(self.base + "/api/experimental-campaign-evidence?" + query,
                          headers={"Origin": self.base})
        with self.assertRaises(HTTPError) as refused:
            urlopen(request, timeout=5)
        self.assertEqual(refused.exception.code, 409)
        refused.exception.read()
        refused.exception.close()

    def test_owner_statement_review_flow_separates_intent_expertise_and_proof(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "ui/prototype/index.html").read_text(encoding="utf-8")
        handoff = (root / "ui/prototype/statement-review-handoff.js").read_text(encoding="utf-8")
        self.assertIn("Your goal and understanding", html)
        self.assertIn("Explain with another example", html)
        self.assertIn("I understand this example", html)
        self.assertIn("I cannot assess the technical statement / request qualified review", html)
        self.assertIn("Technical statement review · qualified reviewer", html)
        self.assertIn("Lean proof checking · separate step", html)
        self.assertIn("Expert details · exact statements, source assumptions, and evidence", html)
        self.assertIn('status: "OWNER_FEEDBACK_ONLY"', handoff)
        self.assertIn('statement_gate_effect: "NONE"', handoff)
        self.assertIn('proof_execution_effect: "NONE"', handoff)

    def test_campaign_dispatch_gate_fails_closed_when_owner_reconciliation_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            status = _campaign_dispatch_budget_status(Path(directory))
        self.assertEqual(status["state"], "BLOCKED_HEADROOM_UNKNOWN")
        self.assertFalse(status["ready"])
        self.assertIsNone(status["available_headroom_micros"])
        self.assertEqual(status["account_reconciliation"], "MISSING")
        self.assertIn("fresh prepaid-balance and prior-usage evidence is not configured", status["reason"])

    def test_campaign_dispatch_gate_accepts_fresh_hash_bound_owner_prepaid_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_campaign_budget_reconciliation(root)
            status = _campaign_dispatch_budget_status(root)
        self.assertEqual(status["state"], "READY")
        self.assertTrue(status["ready"])
        self.assertEqual(status["account_reconciliation"], "OWNER_ATTESTED_EVIDENCE_CURRENT")
        self.assertEqual(status["available_headroom_micros"], 60_000)
        self.assertRegex(status["reconciliation_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(len(status["evidence_receipt_sha256s"]), 2)

    def test_campaign_dispatch_gate_accepts_only_enabled_nebius_account(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_campaign_budget_reconciliation(
                root, enabled_providers=["nebius"], include_openai=False, include_nebius=True,
            )
            status = _campaign_dispatch_budget_status(root)
        self.assertEqual(status["state"], "READY")
        self.assertEqual(status["enabled_providers"], ["nebius"])
        self.assertEqual(status["provider_available_headroom_micros"], {"nebius": 30_000})

    def test_campaign_dispatch_gate_rejects_newly_enabled_unreconciled_provider(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_campaign_budget_reconciliation(
                root, enabled_providers=["openai", "nebius"], include_nebius=False,
            )
            status = _campaign_dispatch_budget_status(root)
        self.assertEqual(status["state"], "BLOCKED_RECONCILIATION_INVALID")
        self.assertFalse(status["ready"])
        self.assertIn("provider-account budget reconciliation", status["reason"])

    def test_campaign_dispatch_debits_local_nebius_charges_after_prepaid_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            observed_at = datetime.now(timezone.utc) - timedelta(hours=2)
            _write_campaign_budget_reconciliation(
                root,
                reconciled_at=observed_at,
                include_openai=False,
                nebius_usage_micros=0,
                nebius_prepaid_micros=50_000,
            )
            ledger = root / "data/local/verification/proofdesk-ui-dispatch-r1/cost-ledger.jsonl"
            ledger.parent.mkdir(parents=True, exist_ok=True)
            ledger.write_text(json.dumps({"record": {
                "id": "post-snapshot-nebius-call",
                "provider_id": "nebius-token-factory",
                "call_state": "finished",
                "estimated_cost_micros": 49_000,
                "finished_at": (observed_at + timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
            }}) + "\n", encoding="utf-8")
            status = _campaign_dispatch_budget_status(root)
        self.assertEqual(status["state"], "BLOCKED_HEADROOM_INSUFFICIENT")
        self.assertEqual(status["post_snapshot_local_cost_micros_by_provider"], {"nebius": 49_000})
        self.assertEqual(status["adjusted_prepaid_by_provider_micros"], {"nebius": 1_000})
        self.assertEqual(status["provider_available_headroom_micros"], {"nebius": 1_000})
        self.assertEqual(status["available_headroom_micros"], 1_000)

    def test_campaign_budget_reconciles_disjoint_provider_reports_and_local_ledgers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            observed_at = datetime.now(timezone.utc) - timedelta(hours=2)
            _write_campaign_budget_reconciliation(
                root,
                reconciled_at=observed_at,
                openai_usage_micros=10_000,
                nebius_usage_micros=15_000,
                openai_prepaid_micros=200_000,
                nebius_prepaid_micros=200_000,
            )
            ledger = root / "data/local/verification/proofdesk-ui-dispatch-r1/cost-ledger.jsonl"
            ledger.parent.mkdir(parents=True, exist_ok=True)
            rows = [
                {"record": {
                    "id": "nebius-before-snapshot",
                    "provider_id": "nebius-token-factory",
                    "call_state": "finished",
                    "estimated_cost_micros": 10_000,
                    "finished_at": (observed_at - timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
                }},
                {"record": {
                    "id": "nebius-after-snapshot",
                    "provider_id": "nebius-token-factory",
                    "call_state": "finished",
                    "estimated_cost_micros": 10_000,
                    "finished_at": (observed_at + timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
                }},
            ]
            ledger.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            status = _campaign_dispatch_budget_status(root)
        self.assertEqual(status["state"], "READY")
        self.assertEqual(status["recorded_local_cost_micros_by_provider"], {"nebius": 20_000})
        self.assertEqual(status["reconciled_usage_micros_by_provider"], {"nebius": 25_000, "openai": 10_000})
        self.assertEqual(status["reconciled_cumulative_usage_micros"], 35_000)
        self.assertEqual(status["post_snapshot_local_cost_micros_by_provider"], {"nebius": 10_000})
        self.assertEqual(status["adjusted_prepaid_by_provider_micros"], {"openai": 200_000, "nebius": 190_000})
        self.assertEqual(status["available_headroom_micros"], 390_000)

    def test_campaign_budget_adds_post_snapshot_calls_to_reported_cumulative_usage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            observed_at = datetime.now(timezone.utc) - timedelta(hours=2)
            _write_campaign_budget_reconciliation(
                root,
                reconciled_at=observed_at,
                include_openai=False,
                enabled_providers=["nebius"],
                nebius_usage_micros=10_000,
                nebius_prepaid_micros=25_000_000,
            )
            ledger = root / "data/local/verification/proofdesk-ui-dispatch-r1/cost-ledger.jsonl"
            ledger.parent.mkdir(parents=True, exist_ok=True)
            ledger.write_text(json.dumps({"record": {
                "id": "nebius-after-snapshot",
                "provider_id": "nebius-token-factory",
                "call_state": "finished",
                "estimated_cost_micros": 27,
                "finished_at": (observed_at + timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
            }}) + "\n", encoding="utf-8")
            status = _campaign_dispatch_budget_status(root)
        self.assertEqual(status["state"], "READY")
        self.assertEqual(status["recorded_local_cost_micros_by_provider"], {"nebius": 27})
        self.assertEqual(status["post_snapshot_local_cost_micros_by_provider"], {"nebius": 27})
        self.assertEqual(status["reconciled_usage_micros_by_provider"], {"nebius": 10_027})
        self.assertEqual(status["reconciled_cumulative_usage_micros"], 10_027)
        self.assertEqual(status["available_headroom_micros"], 9_989_973)
        self.assertEqual(status["provider_available_headroom_micros"], {"nebius": 9_989_973})

    def test_campaign_dispatch_gate_blocks_tampered_or_stale_account_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_campaign_budget_reconciliation(root)
            evidence = root / "data/local/verification/campaign-budget-evidence/openai-redacted.txt"
            evidence.write_text("changed after hash", encoding="utf-8")
            tampered = _campaign_dispatch_budget_status(root)
            self.assertEqual(tampered["state"], "BLOCKED_RECONCILIATION_INVALID")
            self.assertFalse(tampered["ready"])

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = datetime.now(timezone.utc) - timedelta(days=2)
            _write_campaign_budget_reconciliation(root, reconciled_at=old)
            stale = _campaign_dispatch_budget_status(root)
            self.assertEqual(stale["state"], "BLOCKED_RECONCILIATION_STALE")
            self.assertFalse(stale["ready"])

    def test_campaign_dispatch_gate_blocks_payg_or_incomplete_accounts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_campaign_budget_reconciliation(root, openai_pay_as_you_go=True)
            payg = _campaign_dispatch_budget_status(root)
            self.assertEqual(payg["state"], "BLOCKED_RECONCILIATION_INVALID")
            self.assertFalse(payg["ready"])

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_campaign_budget_reconciliation(
                root,
                include_openai=False,
                include_nebius=False,
                enabled_providers=["nebius"],
            )
            missing_provider = _campaign_dispatch_budget_status(root)
            self.assertEqual(missing_provider["state"], "BLOCKED_RECONCILIATION_INVALID")
            self.assertFalse(missing_provider["ready"])

    def test_campaign_dispatch_gate_requires_full_run_headroom_and_no_open_reservation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_campaign_budget_reconciliation(root, openai_prepaid_micros=9_000, nebius_prepaid_micros=9_000)
            insufficient = _campaign_dispatch_budget_status(root)
            self.assertEqual(insufficient["state"], "BLOCKED_HEADROOM_INSUFFICIENT")
            self.assertEqual(insufficient["available_headroom_micros"], 18_000)

            ledger = root / "data/local/verification/proofdesk-ui-dispatch-r1/cost-ledger.jsonl"
            ledger.parent.mkdir(parents=True, exist_ok=True)
            ledger.write_text(json.dumps({"record": {
                "id": "pending-call", "call_state": "started", "estimated_cost_micros": 10_000,
            }}) + "\n", encoding="utf-8")
            pending = _campaign_dispatch_budget_status(root)
            self.assertEqual(pending["state"], "BLOCKED_UNFINISHED_RESERVATION")
            self.assertFalse(pending["ready"])

    def test_campaign_dispatch_gate_fails_closed_on_malformed_local_cost_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger = root / "data/local/verification/proofdesk-ui-dispatch-r1/cost-ledger.jsonl"
            ledger.parent.mkdir(parents=True, exist_ok=True)
            ledger.write_text("not-json\n", encoding="utf-8")
            status = _campaign_dispatch_budget_status(root)
        self.assertEqual(status["state"], "BLOCKED_STATUS_INVALID")
        self.assertFalse(status["ready"])
        self.assertIn("malformed", status["reason"])

    def test_campaign_rollup_joins_existing_ledgers_and_does_not_claim_headroom(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "data/local/verification/proofdesk-nebius-20261024-r1/cost-ledger.jsonl"
            path.parent.mkdir(parents=True)
            rows = [
                {"record": {"id": "call-1", "call_state": "started", "estimated_cost_micros": 100}},
                {"record": {"id": "call-1", "call_state": "finished", "estimated_cost_micros": 25, "provider_id": "nebius-token-factory", "finished_at": datetime.now(timezone.utc).isoformat(), "transport_outcome": "error"}},
                {"record": {"id": "call-2", "call_state": "started", "estimated_cost_micros": 100}},
            ]
            path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            status = _campaign_local_ledger_rollup(root)
        self.assertEqual(status["unique_finished_call_count"], 1)
        self.assertEqual(status["unique_unfinished_reservation_count"], 1)
        self.assertEqual(status["recorded_estimated_cost_micros"], 25)
        self.assertEqual(status["recorded_estimated_cost_micros_by_provider"], {"nebius": 25})
        self.assertIsNone(status["available_headroom_usd"])
        self.assertIn("INCOMPLETE", status["account_reconciliation"])

    def test_tavily_response_is_bounded_and_extracts_untrusted_sources(self):
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def read(self, _limit):
                return json.dumps({"request_id": "req-1", "usage": {"credits": 1}, "results": [
                    {"title": "Prior work", "url": "https://example.org/paper", "score": 0.81,
                     "content": "Reference text"},
                    {"title": "bad", "url": "javascript:alert(1)", "score": 1},
                ]}).encode()
        captured = {}
        def opener(request, timeout):
            captured["request"] = request
            captured["timeout"] = timeout
            return Response()
        result = _tavily_search("public statement prerequisites", "secret-value", opener)
        self.assertEqual(result["results"], [{"title": "Prior work", "url": "https://example.org/paper",
            "score": 0.81, "snippet": "Reference text"}])
        self.assertEqual(captured["timeout"], 8)
        self.assertEqual(captured["request"].get_method(), "POST")
        self.assertEqual(captured["request"].get_header("Authorization"), "Bearer secret-value")
        self.assertEqual(json.loads(captured["request"].data)["include_usage"], True)
        self.assertEqual(json.loads(captured["request"].data)["search_depth"], "basic")
        self.assertEqual(result["credits_used"], 1)
        self.assertNotIn("secret-value", json.dumps(result))

    def test_tavily_quota_and_malformed_response_are_honest(self):
        class Response:
            status = 429
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def read(self, _limit): return b"provider detail may contain sensitive text"
        with self.assertRaisesRegex(ValueError, "rate limit"):
            _tavily_search("q", "key", lambda *_args, **_kwargs: Response())
        class Empty(Response):
            status = 200
            def read(self, _limit): return b'{"results": [], "usage": {"credits": 1}}'
        self.assertEqual(_tavily_search("q", "key", lambda *_args, **_kwargs: Empty())["results"], [])
        class Unmetered(Response):
            status = 200
            def read(self, _limit): return b'{"results": []}'
        with self.assertRaisesRegex(ValueError, "did not confirm credit usage"):
            _tavily_search("q", "key", lambda *_args, **_kwargs: Unmetered())
        class OverBudget(Empty):
            def read(self, _limit): return b'{"results": [], "usage": {"credits": 2}}'
        with self.assertRaisesRegex(ValueError, "unexpected number of credits"):
            _tavily_search("q", "key", lambda *_args, **_kwargs: OverBudget())

    def test_tavily_account_usage_is_read_only_bounded_and_redacted(self):
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def read(self, limit):
                self.limit = limit
                return json.dumps({"key": {"usage": 6}, "account": {
                    "current_plan": "Researcher", "plan_usage": 6,
                    "plan_limit": 1000, "paygo_usage": 0,
                }}).encode()
        captured = {}
        response = Response()
        def opener(request, timeout):
            captured["request"] = request
            captured["timeout"] = timeout
            return response
        usage = _tavily_account_usage("secret-value", opener)
        self.assertEqual(captured["request"].full_url, "https://api.tavily.com/usage")
        self.assertEqual(captured["request"].get_method(), "GET")
        self.assertEqual(captured["request"].get_header("Authorization"), "Bearer secret-value")
        self.assertEqual(captured["timeout"], serve_ui_preview.TAVILY_USAGE_PREFLIGHT_TIMEOUT_SECONDS)
        self.assertEqual(response.limit, 64_000)
        self.assertEqual((usage["current_plan"], usage["plan_usage"], usage["plan_limit"], usage["paygo_usage"]),
                         ("Researcher", 6, 1000, 0))
        self.assertEqual(usage["remaining_plan_credits"], 994)
        self.assertEqual(len(usage["response_sha256"]), 64)
        self.assertNotIn("secret-value", json.dumps(usage))

    def test_tavily_account_usage_and_grant_match_fail_closed_on_paid_or_malformed_state(self):
        allowance = _synthetic_test_allowance(5)
        self.assertTrue(_tavily_usage_matches_owner_grant(allowance, _synthetic_tavily_usage()))
        self.assertFalse(_tavily_usage_matches_owner_grant(allowance, _synthetic_tavily_usage(paygo_usage=1)))
        self.assertFalse(_tavily_usage_matches_owner_grant(allowance, {**_synthetic_tavily_usage(), "plan_limit": 2000}))
        self.assertFalse(_tavily_usage_matches_owner_grant(allowance, {**_synthetic_tavily_usage(), "plan_usage": 1000}))

    def test_tavily_owner_allowance_rejects_paid_stale_or_underfunded_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "authorization.json"
            now = datetime.now(timezone.utc)
            invalid_records = []
            paid = _synthetic_test_allowance(2)
            paid["pay_as_you_go_enabled"] = True
            invalid_records.append(paid)
            insufficient = _synthetic_test_allowance(2)
            insufficient["plan_monthly_credits"] = 3
            insufficient["observed_plan_credits_used"] = 2
            future = _synthetic_test_allowance(2)
            future["verified_at_utc"] = (now + timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
            invalid_records.append(future)
            too_many = _synthetic_test_allowance(6)
            invalid_records.append(too_many)
            for record in invalid_records:
                path.write_text(json.dumps(record), encoding="utf-8")
                self.assertIsNone(_tavily_authorization(path))
            path.write_text(json.dumps(_synthetic_test_allowance(2)), encoding="utf-8")
            self.assertIsNotNone(_tavily_authorization(path))
            stale_observation = _synthetic_test_allowance(2)
            stale_observation["verified_at_utc"] = (now - timedelta(days=2)).isoformat().replace("+00:00", "Z")
            path.write_text(json.dumps(stale_observation), encoding="utf-8")
            self.assertIsNotNone(_tavily_authorization(path), "live account usage replaces the stale saved usage observation")
            self.assertEqual(_tavily_allowed_attempts(insufficient, {
                "current_plan": "Researcher", "plan_usage": 2, "plan_limit": 3,
                "paygo_usage": 0, "remaining_plan_credits": 1,
            }), 1, "fresh remaining account credits, not the old snapshot, bound the owner cap")

    def test_tavily_attempt_ledger_corruption_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "research.jsonl"
            path.write_text('{"event":"RESERVED"\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "ledger is malformed.*live calls are disabled"):
                _tavily_events(path)

    def test_tavily_unmetered_cli_reconciliation_counts_without_reusing_result(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "research.jsonl"
            reconciled = {
                "schema_version": "mathcase-tavily-research-event-v1",
                "request_id": "910fb575cbf34877812952d78f23e293",
                "event": "RECONCILED",
                "status": "UNMETERED_COUNTED",
                "metering_status": "UNVERIFIED",
                "cap_units": 1,
                "provider_request_id": "910fb575-cbf3-4877-8129-52d78f23e293",
            }
            path.write_text(json.dumps(reconciled) + "\n", encoding="utf-8")
            events = _tavily_events(path)
            self.assertEqual(len(events), 1)
            self.assertFalse(_tavily_result_has_verified_usage(events[0]))
            self.assertEqual(_tavily_accounted_attempts([
                {"event": "RESERVED"}, {"event": "RESERVED"}, {"event": "RESERVED"}, *events,
            ]), 4)

    def test_research_api_binds_case_statement_persists_and_reuses_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "research.jsonl"
            authorization = Path(directory) / "tavily-owner-authorization.json"
            stale_allowance = _synthetic_test_allowance(2)
            stale_allowance["verified_at_utc"] = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat().replace("+00:00", "Z")
            authorization.write_text(json.dumps(stale_allowance), encoding="utf-8")
            context = _current_case_context(PREVIEW_ROOT, "nat-add-assoc")
            headers = {"Origin": self.base, "Content-Type": "application/json"}
            with patch("serve_ui_preview.TAVILY_RESEARCH_STORE_PATH", store), \
                 patch("serve_ui_preview.TAVILY_AUTHORIZATION_PATH", authorization), \
                 patch.dict(os.environ, {"TAVILY_API_KEY": "test-only-secret"}), \
                 patch("serve_ui_preview._tavily_account_usage", return_value=_synthetic_tavily_usage()) as usage, \
                 patch("serve_ui_preview._tavily_search", return_value={"results": [{"title": "Paper", "url": "https://example.org/paper", "score": 0.7, "snippet": "ref"}], "request_id": "mock-1", "credits_used": 1}) as search:
                with urlopen(self.base + "/api/research?case_id=nat-add-assoc", timeout=5) as response:
                    ready = json.loads(response.read())
                self.assertTrue(ready["ready"], ready["setup_message"])
                self.assertEqual(ready["observed_credits_used"], 6)
                self.assertEqual(ready["observed_remaining_credits"], 994)
                self.assertEqual(ready["observed_paygo_usage"], 0)
                self.assertEqual(ready["plan_name"], "Researcher")
                bad = Request(self.base + "/api/research", data=json.dumps({"case_id": "nat-add-assoc", "statement_sha256": "0" * 64, "request_id": "0" * 32}).encode(), headers=headers, method="POST")
                with self.assertRaises(HTTPError) as rejected:
                    urlopen(bad, timeout=5)
                self.assertEqual(rejected.exception.code, 409)
                rejected.exception.read()
                rejected.exception.close()
                usage.return_value = _synthetic_tavily_usage(paygo_usage=1)
                paid = Request(self.base + "/api/research", data=json.dumps({"case_id": "nat-add-assoc", "statement_sha256": _research_statement_sha(context), "request_id": "b" * 32}).encode(), headers=headers, method="POST")
                with self.assertRaises(HTTPError) as rejected:
                    urlopen(paid, timeout=5)
                self.assertEqual(rejected.exception.code, 503)
                refused = json.loads(rejected.exception.read())
                rejected.exception.close()
                self.assertEqual(refused["status"], "USAGE_NOT_FREE")
                self.assertNotIn("test-only-secret", json.dumps(refused))
                self.assertEqual(search.call_count, 0, "paid or unknown usage must refuse before any search dispatch")
                usage.return_value = _synthetic_tavily_usage()
                body = {"case_id": "nat-add-assoc", "statement_sha256": _research_statement_sha(context), "request_id": "a" * 32}
                req = Request(self.base + "/api/research", data=json.dumps(body).encode(), headers=headers, method="POST")
                try:
                    with urlopen(req, timeout=5) as response:
                        live = json.loads(response.read())
                except HTTPError as exc:
                    self.fail(f"research API rejected exact case binding: {exc.read().decode()}")
                req = Request(self.base + "/api/research", data=json.dumps(body).encode(), headers=headers, method="POST")
                with urlopen(req, timeout=5) as response:
                    cached = json.loads(response.read())
                self.assertEqual(live["provenance"], "TAVILY_LIVE")
                self.assertFalse(live["cached"])
                self.assertTrue(cached["cached"])
                self.assertEqual(search.call_count, 1)
                self.assertEqual(usage.call_count, 3)
                persisted = store.read_text(encoding="utf-8")
                self.assertNotIn("test-only-secret", persisted)
                self.assertIn("https://example.org/paper", persisted)
                events = [json.loads(line) for line in persisted.splitlines()]
                self.assertEqual([row["event"] for row in events], ["RESERVED", "COMPLETED"])
                self.assertEqual(events[0]["status"], "IN_FLIGHT")
                self.assertEqual(events[0]["expected_credit_cost"], 1)
                self.assertEqual(events[0]["account_plan_usage"], 6)
                self.assertEqual(events[0]["account_plan_limit"], 1000)
                self.assertEqual(events[0]["account_paygo_usage"], 0)
                self.assertEqual(events[0]["account_usage_response_sha256"], "a" * 64)
                self.assertEqual(events[1]["provider_credits_used"], 1)

    def test_research_legacy_result_without_usage_is_not_reused_or_exposed(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "research.jsonl"
            authorization = Path(directory) / "tavily-owner-authorization.json"
            authorization.write_text(json.dumps(_synthetic_test_allowance(2)), encoding="utf-8")
            context = _current_case_context(PREVIEW_ROOT, "nat-add-assoc")
            statement_sha = _research_statement_sha(context)
            query = str(context["informal_statement"]).strip() + " related work prerequisites"
            legacy_reserved = {
                "schema_version": "mathcase-tavily-research-event-v1",
                "request_id": "e" * 32,
                "case_id": "nat-add-assoc",
                "statement_sha256": statement_sha,
                "query": query,
                "event": "RESERVED",
                "status": "IN_FLIGHT",
            }
            legacy_complete = {
                **legacy_reserved,
                "event": "COMPLETED",
                "status": "COMPLETE",
                "provenance": "TAVILY_LIVE",
                "results": [{"title": "Old result", "url": "https://example.org/old", "score": 0.5, "snippet": "legacy"}],
                "source_urls": ["https://example.org/old"],
            }
            store.write_text("\n".join(json.dumps(row) for row in (legacy_reserved, legacy_complete)) + "\n", encoding="utf-8")
            headers = {"Origin": self.base, "Content-Type": "application/json"}
            with patch("serve_ui_preview.TAVILY_RESEARCH_STORE_PATH", store), \
                 patch("serve_ui_preview.TAVILY_AUTHORIZATION_PATH", authorization), \
                 patch.dict(os.environ, {"TAVILY_API_KEY": "test-only-secret"}), \
                 patch("serve_ui_preview._tavily_account_usage", return_value=_synthetic_tavily_usage()) as usage, \
                 patch("serve_ui_preview._tavily_search", return_value={"results": [{"title": "Verified result", "url": "https://example.org/verified", "score": 0.8, "snippet": "current"}], "request_id": "mock-verified", "credits_used": 1}) as search:
                read = Request(self.base + "/api/research?case_id=nat-add-assoc", headers={"Origin": self.base})
                with urlopen(read, timeout=5) as response:
                    readiness = json.loads(response.read())
                self.assertEqual(readiness["records"], [])
                self.assertEqual(readiness["attempts_reserved"], 1)
                self.assertEqual(readiness["available_attempts"], 1)

                duplicate = Request(self.base + "/api/research", data=json.dumps({
                    "case_id": "nat-add-assoc", "statement_sha256": statement_sha, "request_id": "e" * 32,
                }).encode(), headers=headers, method="POST")
                with self.assertRaises(HTTPError) as refused:
                    urlopen(duplicate, timeout=5)
                self.assertEqual(refused.exception.code, 409)
                refused.exception.read()
                refused.exception.close()
                search.assert_not_called()

                fresh = Request(self.base + "/api/research", data=json.dumps({
                    "case_id": "nat-add-assoc", "statement_sha256": statement_sha, "request_id": "f" * 32,
                }).encode(), headers=headers, method="POST")
                with urlopen(fresh, timeout=5) as response:
                    live = json.loads(response.read())
                self.assertFalse(live["cached"])
                self.assertEqual(live["provider_credits_used"], 1)
                self.assertEqual(live["source_urls"], ["https://example.org/verified"])
                self.assertEqual(search.call_count, 1)

                read = Request(self.base + "/api/research?case_id=nat-add-assoc", headers={"Origin": self.base})
                with urlopen(read, timeout=5) as response:
                    refreshed = json.loads(response.read())
                self.assertEqual(len(refreshed["records"]), 1)
                self.assertEqual(refreshed["records"][0]["provider_credits_used"], 1)

    def test_research_failure_is_reserved_and_counts_toward_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "research.jsonl"
            authorization = Path(directory) / "tavily-owner-authorization.json"
            authorization.write_text(json.dumps(_synthetic_test_allowance(1)), encoding="utf-8")
            context = _current_case_context(PREVIEW_ROOT, "nat-add-assoc")
            body = {"case_id": "nat-add-assoc", "statement_sha256": _research_statement_sha(context), "request_id": "b" * 32}
            request = Request(self.base + "/api/research", data=json.dumps(body).encode(),
                              headers={"Origin": self.base, "Content-Type": "application/json"}, method="POST")
            with patch("serve_ui_preview.TAVILY_RESEARCH_STORE_PATH", store), \
                 patch("serve_ui_preview.TAVILY_AUTHORIZATION_PATH", authorization), \
                 patch.dict(os.environ, {"TAVILY_API_KEY": "test-only-secret"}), \
                 patch("serve_ui_preview._tavily_account_usage", return_value=_synthetic_tavily_usage()) as usage, \
                 patch("serve_ui_preview._tavily_search", side_effect=ValueError("Tavily search timed out; no result was saved")) as search:
                with self.assertRaises(HTTPError) as failure:
                    urlopen(request, timeout=5)
                self.assertEqual(failure.exception.code, 502)
                self.assertIn(b"attempt_counted", failure.exception.read())
                failure.exception.close()
                usage.assert_called_once()
                rows = [json.loads(line) for line in store.read_text(encoding="utf-8").splitlines()]
                self.assertEqual([row["event"] for row in rows], ["RESERVED", "COMPLETED"])
                self.assertEqual(rows[-1]["status"], "FAILED_OR_UNKNOWN")
                self.assertNotIn("test-only-secret", store.read_text(encoding="utf-8"))
                retry_body = {**body, "request_id": "c" * 32}
                retry = Request(self.base + "/api/research", data=json.dumps(retry_body).encode(),
                                 headers={"Origin": self.base, "Content-Type": "application/json"}, method="POST")
                with self.assertRaises(HTTPError) as limited:
                    urlopen(retry, timeout=5)
                self.assertEqual(limited.exception.code, 429)
                limited.exception.read()
                limited.exception.close()
                self.assertEqual(search.call_count, 1)

    def test_research_duplicate_query_does_not_dispatch_while_reserved(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "research.jsonl"
            context = _current_case_context(PREVIEW_ROOT, "nat-add-assoc")
            statement_sha = _research_statement_sha(context)
            query = str(context["informal_statement"]).strip() + " related work prerequisites"
            store.write_text(json.dumps({"schema_version": "mathcase-tavily-research-event-v1", "event": "RESERVED", "request_id": "e" * 32, "status": "IN_FLIGHT",
                                         "case_id": "nat-add-assoc", "statement_sha256": statement_sha,
                                         "query": query}) + "\n", encoding="utf-8")
            body = {"case_id": "nat-add-assoc", "statement_sha256": statement_sha, "request_id": "f" * 32}
            request = Request(self.base + "/api/research", data=json.dumps(body).encode(),
                              headers={"Origin": self.base, "Content-Type": "application/json"}, method="POST")
            with patch("serve_ui_preview.TAVILY_RESEARCH_STORE_PATH", store), \
                 patch("serve_ui_preview._tavily_search") as search:
                with self.assertRaises(HTTPError) as pending:
                    urlopen(request, timeout=5)
                self.assertEqual(pending.exception.code, 409)
                self.assertIn(b"already in progress", pending.exception.read())
                pending.exception.close()
                search.assert_not_called()

    def test_research_api_missing_credential_saves_nothing(self):
        context = _current_case_context(PREVIEW_ROOT, "nat-add-assoc")
        body = {"case_id": "nat-add-assoc", "statement_sha256": _research_statement_sha(context), "request_id": "d" * 32}
        request = Request(self.base + "/api/research", data=json.dumps(body).encode(),
                          headers={"Origin": self.base, "Content-Type": "application/json"}, method="POST")
        with patch.dict(os.environ, {"TAVILY_API_KEY": ""}):
            with self.assertRaises(HTTPError) as error:
                urlopen(request, timeout=5)
        self.assertEqual(error.exception.code, 503)
        message = error.exception.read().decode()
        error.exception.close()
        self.assertIn("current user's environment", message)

    def test_research_readiness_requires_owner_free_allowance_even_with_key(self):
        with tempfile.TemporaryDirectory() as directory:
            authorization = Path(directory) / "missing-authorization.json"
            with patch("serve_ui_preview.TAVILY_AUTHORIZATION_PATH", authorization), \
                 patch.dict(os.environ, {"TAVILY_API_KEY": "test-only-secret"}):
                request = Request(self.base + "/api/research?case_id=nat-add-assoc",
                                  headers={"Origin": self.base})
                with urlopen(request, timeout=5) as response:
                    state = json.loads(response.read())
                self.assertFalse(state["ready"])
                self.assertFalse(state["authorization_ready"])
                self.assertIn("owner-confirmed free-only search grant", state["setup_message"])

    def test_research_post_fails_closed_for_paid_toggle_or_corrupt_budget_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = root / "research.jsonl"
            authorization = root / "tavily-owner-authorization.json"
            allowance = _synthetic_test_allowance(1)
            allowance["pay_as_you_go_enabled"] = True
            authorization.write_text(json.dumps(allowance), encoding="utf-8")
            context = _current_case_context(PREVIEW_ROOT, "nat-add-assoc")
            body = {"case_id": "nat-add-assoc", "statement_sha256": _research_statement_sha(context), "request_id": "9" * 32}
            headers = {"Origin": self.base, "Content-Type": "application/json"}
            request = Request(self.base + "/api/research", data=json.dumps(body).encode(), headers=headers, method="POST")
            with patch("serve_ui_preview.TAVILY_RESEARCH_STORE_PATH", store), \
                 patch("serve_ui_preview.TAVILY_AUTHORIZATION_PATH", authorization), \
                 patch.dict(os.environ, {"TAVILY_API_KEY": "test-only-secret"}), \
                 patch("serve_ui_preview._tavily_search") as search:
                with self.assertRaises(HTTPError) as paid:
                    urlopen(request, timeout=5)
                self.assertEqual(paid.exception.code, 503)
                paid.exception.read()
                paid.exception.close()
                search.assert_not_called()
                self.assertFalse(store.exists())

                authorization.write_text(json.dumps(_synthetic_test_allowance(1)), encoding="utf-8")
                store.write_text('{"event":"RESERVED"\n', encoding="utf-8")
                before = store.read_bytes()
                request = Request(self.base + "/api/research", data=json.dumps(body).encode(), headers=headers, method="POST")
                with self.assertRaises(HTTPError) as corrupt:
                    urlopen(request, timeout=5)
                self.assertEqual(corrupt.exception.code, 409)
                self.assertIn(b"ledger is malformed", corrupt.exception.read())
                corrupt.exception.close()
                search.assert_not_called()
                self.assertEqual(store.read_bytes(), before)

    def test_research_post_refuses_unlisted_local_case_without_dispatch(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "research.jsonl"
            authorization = Path(directory) / "tavily-owner-authorization.json"
            authorization.write_text(json.dumps(_synthetic_test_allowance(1)), encoding="utf-8")
            body = {"case_id": "two-congruence-example", "statement_sha256": "a" * 64, "request_id": "8" * 32}
            request = Request(self.base + "/api/research", data=json.dumps(body).encode(),
                              headers={"Origin": self.base, "Content-Type": "application/json"}, method="POST")
            with patch("serve_ui_preview.TAVILY_RESEARCH_STORE_PATH", store), \
                 patch("serve_ui_preview.TAVILY_AUTHORIZATION_PATH", authorization), \
                 patch.dict(os.environ, {"TAVILY_API_KEY": "test-only-secret"}), \
                 patch("serve_ui_preview._tavily_search") as search:
                with self.assertRaises(HTTPError) as refused:
                    urlopen(request, timeout=5)
                self.assertEqual(refused.exception.code, 409)
                refused.exception.read()
                refused.exception.close()
                search.assert_not_called()
                self.assertFalse(store.exists())

    def test_research_read_disables_bootstrap_outside_its_m7_clearance(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "research.jsonl"
            authorization = Path(directory) / "tavily-owner-authorization.json"
            authorization.write_text(json.dumps(_synthetic_test_allowance(1)), encoding="utf-8")
            context = _current_case_context(PREVIEW_ROOT, "bootstrap-dossier-0000")
            with patch("serve_ui_preview.TAVILY_RESEARCH_STORE_PATH", store), \
                 patch("serve_ui_preview.TAVILY_AUTHORIZATION_PATH", authorization), \
                 patch.dict(os.environ, {"TAVILY_API_KEY": "test-only-secret"}):
                request = Request(self.base + "/api/research?case_id=bootstrap-dossier-0000",
                                  headers={"Origin": self.base})
                with urlopen(request, timeout=5) as response:
                    state = json.loads(response.read())
                self.assertFalse(state["case_allowed"])
                self.assertFalse(state["ready"])
                self.assertEqual(state["records"], [])
                self.assertIn("not cleared for this case", state["setup_message"])
                body = {"case_id": "bootstrap-dossier-0000",
                        "statement_sha256": _research_statement_sha(context), "request_id": "7" * 32}
                post = Request(self.base + "/api/research", data=json.dumps(body).encode(),
                               headers={"Origin": self.base, "Content-Type": "application/json"}, method="POST")
                with patch("serve_ui_preview._tavily_search") as search:
                    with self.assertRaises(HTTPError) as refused:
                        urlopen(post, timeout=5)
                    self.assertEqual(refused.exception.code, 409)
                    refused.exception.read()
                    refused.exception.close()
                    search.assert_not_called()
                self.assertFalse(store.exists())

    def test_prime_saved_case_reopens_for_bounded_related_work_status(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "research.jsonl"
            authorization = Path(directory) / "missing-owner-authorization.json"
            reopen_saved_case = serve_ui_preview._prime_model_case_context
            with patch("serve_ui_preview.TAVILY_RESEARCH_STORE_PATH", store), \
                 patch("serve_ui_preview.TAVILY_AUTHORIZATION_PATH", authorization), \
                 patch.dict(os.environ, {"TAVILY_API_KEY": ""}), \
                 patch("serve_ui_preview._prime_model_case_context", side_effect=lambda root, _dispatcher:
                       reopen_saved_case(root, serve_ui_preview.ProofDeskDispatcher(PREVIEW_ROOT))) as reopen_prime:
                request = Request(self.base + "/api/research?case_id=hero-prime-divisibility-r1",
                                  headers={"Origin": self.base})
                try:
                    with urlopen(request, timeout=10) as response:
                        state = json.loads(response.read())
                except HTTPError as exc:
                    self.fail(f"prime research status failed: {exc.code} {exc.read().decode('utf-8', errors='replace')}")
            self.assertTrue(state["case_allowed"])
            self.assertEqual(state["statement_sha256"], "c9894f6cece30755ee2b67d5735be41c0b0a7e6a987fe9d454492cf146e71f50")
            self.assertFalse(state["ready"])
            self.assertEqual(state["records"], [])
            self.assertFalse(store.exists())
            reopen_prime.assert_called_once()

    @classmethod
    def setUpClass(cls) -> None:
        missing_owner_local_routes = sorted(
            route for route in OWNER_LOCAL_PREVIEW_INTEGRATION_ROUTES
            if _is_missing_optional_local_route(route, PREVIEW_ROOT)
        )
        if missing_owner_local_routes:
            raise unittest.SkipTest(
                "owner-local preview integration requires the private receipt set; "
                "portable clean-checkout allowlist and HTTP startup coverage runs separately. "
                f"Missing {len(missing_owner_local_routes)} owner-local route(s), beginning with "
                + ", ".join(missing_owner_local_routes[:3])
            )
        cls.allowlist = build_allowlist()
        cls.fixture_directory = tempfile.TemporaryDirectory(prefix="mathcase-preview-fixture-")
        cls.fixture_queue_root = Path(cls.fixture_directory.name) / "queue-root"
        problem_id = "mathlib_mul_one_div"
        source_id = "synthetic-preview-queue-source"
        source_url = "https://example.invalid/mathlib/Basic.lean"
        source_revision = "0000000000000000000000000000000000000002"
        source_bytes = (
            "variable {α β G M : Type*}\n"
            "section DivInvMonoid\n\n"
            "variable [DivInvMonoid G]\n\n"
            "theorem mul_one_div (x y : G) : x * (1 / y) = x / y := by\n"
            "  rw [div_eq_mul_inv, one_mul, div_eq_mul_inv]\n"
            "end DivInvMonoid\n"
        ).encode("utf-8")
        item_sha256 = hashlib.sha256(source_bytes).hexdigest()
        rights_evidence_id = "synthetic-preview-owner-use-evidence"
        source_uses = ["LOCAL_PROOF_ATTEMPT", "LOCAL_STORAGE"]
        snapshot_relative = "data/local/staging/problem-queue-test/mathlib-mul-one-div/catalog.snapshot.json"
        owner_use_relative = "data/local/staging/problem-queue-test/mathlib-mul-one-div/owner-use.json"
        cls.owner_use_relative = owner_use_relative
        owner_use = {
            "schema_version": "mathcase-source-rights-evidence-v1",
            "evidence_id": rights_evidence_id,
            "source_id": source_id,
            "source_url": source_url,
            "source_revision": source_revision,
            "item_locator": "Mathlib/Algebra/Group/Basic.lean",
            "item_sha256": item_sha256,
            "license": "Apache-2.0",
            "allowed_uses": ["LOCAL_STORAGE", "LOCAL_PROOF_ATTEMPT"],
            "owner_approval": "Synthetic test-only local proof attempt authorization.",
        }
        owner_use_raw = json.dumps(owner_use, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        owner_use_path = cls.fixture_queue_root.joinpath(*owner_use_relative.split("/"))
        owner_use_path.parent.mkdir(parents=True, exist_ok=True)
        owner_use_path.write_bytes(owner_use_raw)
        local_source = cls.fixture_queue_root / "data/local/raw/mathlib4/Mathlib/Algebra/Group/Basic.lean"
        local_source.parent.mkdir(parents=True, exist_ok=True)
        local_source.write_bytes(source_bytes)
        snapshot = {
            "schema_version": "mathcase-catalog-v1",
            "captured_at": "2026-10-25T12:00:00Z",
            "sources": [{
                "id": source_id,
                "source_lane": "MATHLIB_PROOF_PAIRS",
                "url": source_url,
                "item_locator": "Mathlib/Algebra/Group/Basic.lean",
                "revision": source_revision,
                "content_sha256": item_sha256,
                "license": "Apache-2.0",
                "rights_evidence_id": rights_evidence_id,
                "rights_status": "CLEARED",
                "allowed_uses": source_uses,
            }],
            "problems": [{
                "id": problem_id,
                "title": "Synthetic theorem for preview queue",
                "informal_statement": "For elements x and y of a DivInvMonoid, x multiplied by (1 divided by y) equals x divided by y.",
                "lean_statement": "theorem mul_one_div (x y : G) : x * (1 / y) = x / y",
                "source_ids": [source_id],
                "statement_audit": {"passed": False},
            }],
            "content_sha256": "2" * 64,
        }
        snapshot_raw = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        snapshot_path = cls.fixture_queue_root.joinpath(*snapshot_relative.split("/"))
        snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        snapshot_path.write_bytes(snapshot_raw)
        cls.intake_catalog_patch = patch.dict(INTAKE_CATALOG, {
            problem_id: {
                "snapshot_path": snapshot_relative,
                "snapshot_file_sha256": hashlib.sha256(snapshot_raw).hexdigest(),
                "source_uses": source_uses,
                "owner_use_reference": {
                    "evidence_path": owner_use_relative,
                    "evidence_sha256": hashlib.sha256(owner_use_raw).hexdigest(),
                },
            },
        }, clear=True)
        cls.intake_catalog_patch.start()

        def queue_case_init(command, *, cwd, env, capture_output, text, timeout, check):
            output = Path(command[command.index("--output") + 1])
            snapshot = json.loads(Path(command[command.index("--snapshot") + 1]).read_text(encoding="utf-8"))
            problem_id = command[command.index("--problem-id") + 1]
            m0_problem = next(problem for problem in snapshot["problems"] if problem["id"] == problem_id)
            value = {
                "schema_version": "mathcase-dossier-v1",
                "catalog_snapshot_sha256": snapshot["content_sha256"],
                "case": {"id": command[command.index("--case-id") + 1], "phase": "DRAFT"},
                "problem": {
                    "id": problem_id,
                    "title": m0_problem.get("title", problem_id),
                    "statement": m0_problem["informal_statement"],
                    "lean_statement": m0_problem.get("lean_statement", ""),
                    "source_ids": m0_problem["source_ids"],
                },
                "verifications": [{"gate": f"V{i}", "status": "PENDING"} for i in range(1, 8)],
                "verdict": {"status": "UNRESOLVED"},
            }
            output.write_text(json.dumps(value), encoding="utf-8")
            return subprocess.CompletedProcess(command, 0, stdout='{"status":"CREATED_UNASSESSED"}\n', stderr="")

        cls.queue_case_init = queue_case_init

    def setUp(self) -> None:
        self.store_directory = tempfile.TemporaryDirectory(prefix="mathcase-preview-case-")
        self.test_store_root = Path(self.store_directory.name).resolve()
        self.store_path = self.test_store_root / "owner-notes.jsonl"
        self.packet_store_path = self.test_store_root / "review-packet-drafts.jsonl"
        self.system_assurance_store_path = self.test_store_root / "system-assurance-reviews.jsonl"
        self.statement_review_response_store_path = self.test_store_root / "statement-review-responses.jsonl"
        self.statement_review_response_disposition_store_path = self.test_store_root / "statement-review-response-dispositions.jsonl"
        self.local_computation_review_store_path = self.test_store_root / "local-computation-reviews.jsonl"
        self.proof_companion_review_store_path = self.test_store_root / "proof-companion-reviews.jsonl"
        self.queue_path = self.test_store_root / "problem-queue.jsonl"
        self.queue_root = self.test_store_root / "queue-root"
        shutil.copytree(type(self).fixture_queue_root, self.queue_root)
        self.queue_service = ProblemQueue(self.queue_root, event_path=self.queue_path, runner=type(self).queue_case_init)
        self.server = make_server(
            0,
            test_store_root=self.test_store_root,
            test_allowlist=type(self).allowlist,
            review_store_path=self.store_path,
            review_packet_draft_store_path=self.packet_store_path,
            system_assurance_review_store_path=self.system_assurance_store_path,
            problem_queue=self.queue_service,
            statement_review_response_store_path=self.statement_review_response_store_path,
            statement_review_response_disposition_store_path=self.statement_review_response_disposition_store_path,
            local_computation_review_store_path=self.local_computation_review_store_path,
            proof_companion_review_store_path=self.proof_companion_review_store_path,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.store_directory.cleanup()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.intake_catalog_patch.stop()
        cls.fixture_directory.cleanup()

    def test_home_and_linked_local_pages_are_served(self) -> None:
        for route, expected in (("/", b"Open case"), (f"/{UI_ROUTE}", b"M6 \xc2\xb7 checked proof structure"), (f"/{BOARD_ROUTE}", b"MathCase"), ("/ui/prototype/integer-equation.html", b"Solve a\xc2\xb7x + b\xc2\xb7y = c"), ("/ui/prototype/local-computation-subcheck.js", b"verifyArtifactContext"), ("/ui/prototype/statement-review-handoff.js", b"mathcase-statement-review-response-v1"), ("/ui/prototype/user-problem-intake.js", b"user_authored_problem_drafts_v1"), ("/ui/prototype/portable-hero-tour.html", b"From a model mistake to a checked proof"), ("/docs/portable-hero/manifest.json", b"mathcase-portable-hero-evidence-v1"), ("/docs/portable-hero/evidence/tavily-search.json", b"prime divides a square Euclid lemma"), ("/docs/portable-hero/evidence/statement-revision-note.json", b"ILLUSTRATIVE_BRIDGE_NOT_A_RECORDED_USER_OR_MODEL_TURN"), ("/docs/portable-hero/evidence/proofdesk-ui-hero-prime-divisibility-r1-20261028T152753Z-8d06f9d0e04b/problem.json", b"mathcase-provider-prompt-context-v2"), ("/ui/prototype/three-congruence-proof-companion.html", b"Three shared factors, one exact solution family"), ("/proofs/first-rung/MathCaseThreeCongruence.lean", b"threeCongruenceExample_merge_6_9"), ("/proofs/first-rung/evidence/three-congruence-r2/run-record.json", b"LOCAL_LEAN_TYPECHECK_KNOWN_RESULT_CHUNKED"), ("/schemas/statement-review-response-v1.schema.json", b"UNVERIFIED_RESPONSE_DRAFT"), ("/schemas/statement-review-request-v1.schema.json", b"source-bound statement review request")):
            with self.subTest(route=route), urlopen(self.base + route, timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(expected, response.read())
                self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
                self.assertIn("default-src 'self'", response.headers.get("Content-Security-Policy", ""))

    def test_case_bound_subcheck_route_reopens_the_requested_identity(self) -> None:
        case_id, artifact_sha256 = "two-congruence-example", "a" * 64
        response_body = {"schema_version": "mathcase-local-computation-artifact-context-v1", "case_id": case_id, "selected_artifact_sha256": artifact_sha256}
        with patch("serve_ui_preview.read_local_computation_artifact", return_value=response_body) as read_exact:
            with urlopen(self.base + "/api/local-computation-artifact?case_id=" + case_id + "&artifact_sha256=" + artifact_sha256, timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read()), response_body)
            # Local-computation reads follow the server's configured write root, not the preview root.
            read_exact.assert_called_once()
            root_argument, *identity_arguments = read_exact.call_args.args
            self.assertEqual(identity_arguments, [case_id, artifact_sha256])
            self.assertEqual(Path(root_argument), self.test_store_root / "local-computations")
            self.assertNotEqual(Path(root_argument), PREVIEW_ROOT)

    def test_capabilities_report_the_loaded_preview_build_and_review_routes(self) -> None:
        with urlopen(self.base + "/api/capabilities", timeout=3) as response:
            payload = json.loads(response.read())
        self.assertEqual(payload["schema_version"], PREVIEW_CAPABILITIES_SCHEMA)
        self.assertEqual(payload["contract_id"], PREVIEW_API_CONTRACT_ID)
        self.assertEqual(payload["server_build_sha256"], PREVIEW_SERVER_BUILD_SHA256)
        self.assertRegex(payload["server_build_sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(payload["runtime_instance_id"], r"^[0-9a-f]{32}$")
        self.assertEqual(payload["process_id"], os.getpid())
        self.assertIs(payload["tavily_configured"], bool(os.environ.get("TAVILY_API_KEY")))
        self.assertFalse(payload["dispatch_busy"])
        self.assertTrue(payload["started_at_utc"].endswith("Z"))
        self.assertEqual(payload["canonical_url"], self.base + "/ui/prototype/index.html")
        self.assertEqual(payload["capabilities"], list(PREVIEW_CAPABILITIES))
        self.assertIn("tavily_research_control_v2", payload["capabilities"])
        self.assertIn("integer_equation_solver_v1", payload["capabilities"])
        self.assertIn("multi_congruence_solver_v1", payload["capabilities"])
        self.assertIn("three_congruence_proof_companion_read_v1", payload["capabilities"])
        self.assertIn("user_authored_problem_drafts_v1", payload["capabilities"])
        self.assertIn("user_authored_case_provider_context_v1", payload["capabilities"])
        self.assertIn("preview_local_shutdown_v1", payload["capabilities"])
        self.assertIn("proofdesk_chat_completion_reserved_fields_gate_v1", payload["capabilities"])
        self.assertIn("proofdesk_pinned_provider_context_disclosure_v1", payload["capabilities"])
        with urlopen(self.base + "/ui/prototype/user-problem-intake.js", timeout=3) as response:
            intake_script = response.read().decode("utf-8")
        self.assertIn(f'const CONTRACT = "{payload["contract_id"]}"', intake_script)
        self.assertIn("user_authored_problem_drafts_v1", intake_script)
        self.assertIn("user_authored_case_provider_context_v1", intake_script)
        self.assertIn("queue_successful_result_dossier_attachment_v1", payload["capabilities"])
        self.assertIn("case_bound_local_computation_v1", payload["capabilities"])
        self.assertIn("case_bound_local_computation_review_v1", payload["capabilities"])
        self.assertIn("case_bound_local_computation_subcheck_v1", payload["capabilities"])
        self.assertIn("dossier_m6_attach_read", payload["capabilities"])
        self.assertIn("two_congruence_proof_companion_read", payload["capabilities"])
        self.assertIn("two_congruence_proof_review_read_write", payload["capabilities"])
        self.assertIn("governed_statement_review_handoff_v1", payload["capabilities"])
        self.assertIn("durable_statement_review_responses_v1", payload["capabilities"])
        self.assertIn("source_bound_statement_review_context_v1", payload["capabilities"])
        self.assertIn("plain_language_statement_review_form_v1", payload["capabilities"])
        self.assertIn("queue_item_bound_statement_review_v1", payload["capabilities"])
        self.assertIn("queue_item_scoped_statement_review_history_v1", payload["capabilities"])
        self.assertNotIn("filesystem_path", payload)
        with urlopen(self.base + "/ui/prototype/multi-congruence.js", timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"MathCaseMultiCongruence", response.read())
        with urlopen(self.base + "/ui/prototype/two-congruence-solver.html", timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"Solve a system of congruences", response.read())

    def test_user_problem_draft_route_persists_same_origin_text_without_enabling_execution(self) -> None:
        payload = {
            "schema_version": "mathcase-user-problem-draft-create-v1",
            "action": "create",
            "title": "A fresh-user theorem",
            "informal_statement": "Every natural number equals itself.",
            "lean_statement": "∀ n : Nat, n = n",
            "idempotency_key": "c" * 32,
        }
        request = Request(
            self.base + "/api/user-problem-drafts",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.base},
            method="POST",
        )
        with urlopen(request, timeout=3) as response:
            self.assertEqual(response.status, 201)
            saved = json.loads(response.read())
        self.assertEqual(saved["record"]["title"], payload["title"])
        self.assertEqual(saved["record"]["status"], "UNSIGNED_WAITING_FOR_REVIEW")
        self.assertEqual(saved["execution_scope"]["provider_calls"], 0)
        self.assertEqual(saved["execution_scope"]["proof_attempts"], 0)
        self.assertEqual(saved["record"]["use_scope"]["provider_input"], "NOT_AUTHORIZED")

        retry = Request(
            self.base + "/api/user-problem-drafts",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.base},
            method="POST",
        )
        with urlopen(retry, timeout=3) as response:
            self.assertEqual(response.status, 200)
            duplicate = json.loads(response.read())
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(duplicate["record"]["draft_id"], saved["record"]["draft_id"])

        with urlopen(self.base + "/api/user-problem-drafts", timeout=3) as response:
            store = json.loads(response.read())
        self.assertEqual(store["record_count"], 1)
        self.assertEqual(store["records"][0], saved["record"])
        self.assertEqual(store["execution_scope"]["queue_reservations"], 0)

        cross_origin = Request(
            self.base + "/api/user-problem-drafts",
            data=json.dumps({**payload, "idempotency_key": "d" * 32}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": "https://example.invalid"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as rejected:
            urlopen(cross_origin, timeout=3)
        self.assertEqual(rejected.exception.code, 403)
        rejected.exception.close()
        with urlopen(self.base + "/api/user-problem-drafts", timeout=3) as response:
            self.assertEqual(json.loads(response.read())["record_count"], 1)

    def test_statement_review_responses_persist_exact_bytes_and_keep_identity_unverified(self) -> None:
        with urlopen(self.base + "/api/problem-queue-review-request?problem_id=mathlib_mul_one_div", timeout=3) as response:
            request_bytes = response.read().decode("utf-8")
        review_request = json.loads(request_bytes)
        timestamp = "2026-10-25T20:42:00Z"
        response_value = {
            "schema_version": "mathcase-statement-review-response-v1",
            "status": "UNVERIFIED_RESPONSE_DRAFT",
            "problem_id": review_request["problem_id"],
            "problem_statement_sha256": review_request["problem_statement_sha256"],
            "request_sha256": review_request["request_sha256"],
            "reviewer": {"reviewer_id": "synthetic-preview-reviewer", "issuer": "Synthetic fixture", "subject": "not-a-person"},
            "recorded_at": timestamp,
            "disposition": "PASS",
            "back_translation": "Synthetic test fixture; no human review was performed.",
            "rationale": "Fixture only.",
            "differences": [],
            "unresolved_assumptions": [],
            "reviewer_attestation": {
                "schema_version": "mathcase-reviewer-attestation-v1",
                "evidence_id": "synthetic_attestation_1",
                "reviewer_id": "synthetic-preview-reviewer",
                "issuer": "Synthetic fixture",
                "subject": "not-a-person",
                "problem_statement_sha256": review_request["problem_statement_sha256"],
                "recorded_at": timestamp,
            },
            "response_schema": "schemas/statement-review-response-v1.schema.json",
            "trust_registry_schema": "schemas/reviewer-trust-registry-v1.schema.json",
            "boundary": {"identity_status": "NOT_VERIFIED", "gate_effect": "NONE", "queue_effect": "NONE", "training_use": "NOT_AUTHORIZED"},
        }

        def save_response(value: dict[str, object]):
            response_text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            attestation = value["reviewer_attestation"]
            attestation_text = json.dumps(attestation, ensure_ascii=False, indent=2) + "\n"
            submission = {
                "schema_version": "mathcase-statement-review-response-save-v1",
                "problem_id": review_request["problem_id"],
                "request_json_utf8": request_bytes,
                "response_json_utf8": response_text,
                "attestation_json_utf8": attestation_text,
            }
            request = Request(
                self.base + "/api/problem-queue-review-responses",
                data=json.dumps(submission, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                headers={"Content-Type": "application/json", "Origin": self.base},
                method="POST",
            )
            with urlopen(request, timeout=3) as response:
                return json.loads(response.read()), response_text, attestation_text

        first, response_text, attestation_text = save_response(response_value)
        self.assertFalse(first["duplicate"])
        self.assertEqual(first["binding_status"], "VALID_FOR_PINNED_REQUEST")
        self.assertEqual(first["reviewer_identity_status"], "NOT_VERIFIED")
        self.assertEqual(first["mathematical_disposition_status"], "UNVERIFIED_REVIEWER_ASSERTION")
        self.assertEqual(first["gate_effect"], "NONE")
        self.assertEqual(first["queue_effect"], "NONE")
        duplicate, _, _ = save_response(response_value)
        self.assertTrue(duplicate["duplicate"])

        cross_origin = Request(
            self.base + "/api/problem-queue-review-responses",
            data=b"{}",
            headers={"Content-Type": "application/json", "Origin": self.base + "-foreign"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as refused_origin:
            urlopen(cross_origin, timeout=3)
        self.assertEqual(refused_origin.exception.code, 403)

        forged = json.loads(json.dumps(response_value))
        forged["boundary"]["training_use"] = "AUTHORIZED"
        forged_response_text = json.dumps(forged, ensure_ascii=False, separators=(",", ":"))
        forged_payload = {
            "schema_version": "mathcase-statement-review-response-save-v1",
            "problem_id": review_request["problem_id"],
            "request_json_utf8": request_bytes,
            "response_json_utf8": forged_response_text,
            "attestation_json_utf8": json.dumps(forged["reviewer_attestation"], ensure_ascii=False, indent=2) + "\n",
        }
        forged_request = Request(
            self.base + "/api/problem-queue-review-responses",
            data=json.dumps(forged_payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.base},
            method="POST",
        )
        with self.assertRaises(HTTPError) as refused_boundary:
            urlopen(forged_request, timeout=3)
        self.assertEqual(refused_boundary.exception.code, 400)

        second_value = json.loads(json.dumps(response_value))
        second_value["rationale"] = "A distinct synthetic fixture response; not a human finding."
        second_value["reviewer_attestation"]["evidence_id"] = "synthetic_attestation_2"
        second, second_text, second_attestation = save_response(second_value)
        self.assertFalse(second["duplicate"])
        self.assertNotEqual(first["record"]["id"], second["record"]["id"])

        with urlopen(self.base + "/api/problem-queue-review-responses?problem_id=mathlib_mul_one_div", timeout=3) as response:
            history = json.loads(response.read())
        self.assertEqual(history["problem_record_count"], 2)
        self.assertEqual([record["current_binding_status"] for record in history["records"]], ["CURRENT", "CURRENT"])
        self.assertEqual(history["records"][0]["request_json_utf8"], request_bytes)
        self.assertEqual(history["records"][0]["response_json_utf8"], response_text)
        self.assertEqual(history["records"][0]["attestation_json_utf8"], attestation_text)
        self.assertEqual(history["records"][1]["response_json_utf8"], second_text)
        self.assertEqual(history["records"][1]["attestation_json_utf8"], second_attestation)
        self.assertEqual(history["records"][0]["reviewer_identity_status"], "NOT_VERIFIED")
        self.assertEqual(history["records"][0]["mathematical_disposition_status"], "UNVERIFIED_REVIEWER_ASSERTION")
        source_hash_before_disposition = hashlib.sha256(self.statement_review_response_store_path.read_bytes()).hexdigest()
        for record in history["records"]:
            _append_statement_review_response_disposition(
                self.statement_review_response_store_path,
                self.statement_review_response_disposition_store_path,
                record["id"],
            )
        self.assertEqual(hashlib.sha256(self.statement_review_response_store_path.read_bytes()).hexdigest(), source_hash_before_disposition)
        with urlopen(self.base + "/api/problem-queue-review-responses?problem_id=mathlib_mul_one_div", timeout=3) as response:
            classified_history = json.loads(response.read())
        self.assertEqual(classified_history["record_count"], 2)
        self.assertEqual(classified_history["problem_raw_record_count"], 2)
        self.assertEqual(classified_history["problem_record_count"], 0)
        self.assertEqual(classified_history["test_origin_record_count"], 2)
        self.assertEqual(classified_history["problem_test_origin_record_count"], 2)
        self.assertEqual(classified_history["human_review_count"], 0)
        self.assertEqual(classified_history["science_review_count"], 0)
        self.assertTrue(all(record["test_origin_disposition"]["excluded_from_human_review_counts"] for record in classified_history["records"]))
        self.assertTrue(all(record["test_origin_disposition"]["gate_effect"] == "NONE" for record in classified_history["records"]))

        stale_request = dict(review_request)
        stale_request["m0_binding"] = {**review_request["m0_binding"], "snapshot_file_sha256": "a" * 64}
        self.assertEqual(_statement_review_response_current_binding(history["records"][0], stale_request), "STALE")
        stored_record = {
            key: value for key, value in history["records"][0].items()
            if key not in {"bound_queue_item_id", "current_binding_status", "source_entry_sha256", "test_origin_disposition"}
        }
        self.assertEqual(_validated_statement_review_response_record(stored_record)["id"], stored_record["id"])

        reopened_server = make_server(
            0,
            test_store_root=self.test_store_root,
            test_allowlist=type(self).allowlist,
            review_store_path=self.store_path,
            review_packet_draft_store_path=self.packet_store_path,
            system_assurance_review_store_path=self.system_assurance_store_path,
            problem_queue=self.queue_service,
            statement_review_response_store_path=self.statement_review_response_store_path,
            statement_review_response_disposition_store_path=self.statement_review_response_disposition_store_path,
            local_computation_review_store_path=self.local_computation_review_store_path,
            proof_companion_review_store_path=self.proof_companion_review_store_path,
        )
        reopened_thread = threading.Thread(target=reopened_server.serve_forever, daemon=True)
        reopened_thread.start()
        try:
            reopened_base = f"http://127.0.0.1:{reopened_server.server_port}"
            with urlopen(reopened_base + "/api/problem-queue-review-responses?problem_id=mathlib_mul_one_div", timeout=3) as response:
                reopened_history = json.loads(response.read())
            self.assertEqual(reopened_history["problem_record_count"], 0)
            self.assertEqual(reopened_history["test_origin_record_count"], 2)
            self.assertEqual(reopened_history["store_head_sha256"], history["store_head_sha256"])
            self.assertEqual(reopened_history["disposition_store_head_sha256"], classified_history["disposition_store_head_sha256"])
        finally:
            reopened_server.shutdown()
            reopened_server.server_close()
            reopened_thread.join(timeout=2)

    def test_problem_queue_api_requires_same_origin_writes_and_reports_review_hold(self) -> None:
        with urlopen(self.base + "/api/problem-queue", timeout=3) as response:
            payload = json.loads(response.read())
        self.assertEqual(payload["schema_version"], "mathcase-problem-queue-v1")
        self.assertEqual(payload["completed_foundation"]["case_id"], "bootstrap-dossier-0000")
        self.assertEqual(payload["attempted_local_runs"], 0)
        self.assertEqual(payload["provider_dispatches"], 0)
        self.assertEqual(payload["intake_options"][0]["source_uses"], ["LOCAL_PROOF_ATTEMPT", "LOCAL_STORAGE"])
        self.assertEqual(payload["intake_options"][0]["status"], "WAITING_STATEMENT_REVIEW")
        self.assertEqual(payload["intake_options"][0]["owner_use_reference"]["evidence_path"], self.owner_use_relative)
        self.assertIn("statement audit did not pass", payload["intake_options"][0]["hold_reason"])
        self.assertEqual(payload["plan_limits"]["max_wall_clock_seconds_per_item"], MAX_PLAN_WALL_SECONDS)
        self.assertEqual(payload["plan_limits"]["max_provider_calls"], 0)

        with urlopen(self.base + "/api/problem-queue-review-request?problem_id=mathlib_mul_one_div", timeout=3) as response:
            handoff = json.loads(response.read())
        self.assertEqual(handoff["schema_version"], "mathcase-statement-review-request-v1")
        self.assertEqual(handoff["status"], "PREPARATION_ONLY")
        self.assertEqual(handoff["problem_id"], "mathlib_mul_one_div")
        self.assertRegex(handoff["problem_statement_sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(handoff["request_sha256"], r"^[0-9a-f]{64}$")
        self.assertIn("theorem mul_one_div", handoff["lean_statement"])
        self.assertEqual(handoff["boundary"]["queue_effect"], "NONE")
        request_body = dict(handoff)
        request_digest = request_body.pop("request_sha256")
        self.assertEqual(request_digest, hashlib.sha256(json.dumps(request_body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest())

        command = {"schema_version": "mathcase-problem-queue-command-v1", "action": "pause"}
        request = Request(
            self.base + "/api/problem-queue",
            data=json.dumps(command).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as missing_origin:
            urlopen(request, timeout=3)
        self.assertEqual(missing_origin.exception.code, 403)

        intake = {"schema_version": "mathcase-problem-queue-command-v1", "action": "intake", "problem_id": "mathlib_mul_one_div", "idempotency_key": "a" * 32}
        request = Request(
            self.base + "/api/problem-queue",
            data=json.dumps(intake).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.base},
            method="POST",
        )
        with urlopen(request, timeout=10) as response:
            queued = json.loads(response.read())
        item_id = queued["items"][0]["item_id"]
        plan_command = {"schema_version": "mathcase-problem-queue-command-v1", "action": "plan", "item_ids": [item_id], "idempotency_key": "b" * 32}
        request = Request(
            self.base + "/api/problem-queue",
            data=json.dumps(plan_command).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.base},
            method="POST",
        )
        with urlopen(request, timeout=3) as response:
            planned = json.loads(response.read())
        plan = planned["plans"][0]
        self.assertEqual(plan["plan_state"], "BLOCKED")
        self.assertEqual(plan["outcomes"][0]["outcome"], "BLOCKED")
        self.assertEqual(planned["attempted_local_runs"], 0)
        self.assertEqual(planned["provider_dispatches"], 0)
        blocked_event_count = planned["event_count"]
        dispatch_command = {"schema_version": "mathcase-problem-queue-command-v1", "action": "dispatch_plan", "plan_id": plan["plan_id"], "idempotency_key": "c" * 32}
        request = Request(
            self.base + "/api/problem-queue",
            data=json.dumps(dispatch_command).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.base},
            method="POST",
        )
        with self.assertRaises(HTTPError) as blocked_dispatch:
            urlopen(request, timeout=3)
        self.assertEqual(blocked_dispatch.exception.code, 409)
        self.assertEqual(self.queue_service.read()["event_count"], blocked_event_count, "blocked plans must not reserve or dispatch work")
        blocked_attachment = {
            "schema_version": "mathcase-problem-queue-command-v1", "action": "attach_proof",
            "plan_id": plan["plan_id"], "item_id": plan["members"][0]["item_id"],
        }
        request = Request(
            self.base + "/api/problem-queue",
            data=json.dumps(blocked_attachment).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.base},
            method="POST",
        )
        with self.assertRaises(HTTPError) as refused_attachment:
            urlopen(request, timeout=3)
        self.assertEqual(refused_attachment.exception.code, 409)
        self.assertEqual(self.queue_service.read()["event_count"], blocked_event_count, "blocked dossier attachment must not mutate the queue")
        with urlopen(self.base + "/api/problem-queue-plan?plan_id=" + plan["plan_id"], timeout=3) as response:
            reopened_plan = json.loads(response.read())
        self.assertEqual(reopened_plan["schema_version"], "mathcase-problem-queue-plan-v1")
        self.assertEqual(reopened_plan["plan"]["membership_sha256"], plan["membership_sha256"])

        request = Request(
            self.base + "/api/problem-queue",
            data=json.dumps(command).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.base},
            method="POST",
        )
        with urlopen(request, timeout=3) as response:
            paused = json.loads(response.read())
        self.assertTrue(paused["paused"])
        request = Request(
            self.base + "/api/problem-queue",
            data=json.dumps({"schema_version": "mathcase-problem-queue-command-v1", "action": "resume"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": self.base},
            method="POST",
        )
        with urlopen(request, timeout=3) as response:
            resumed = json.loads(response.read())
        self.assertFalse(resumed["paused"])



    def test_nat_m6_dossier_attachment_is_exact_same_origin_and_reopened(self) -> None:
        candidate = {
            "schema_version": "mathcase-m6-dossier-attachment-v1",
            "status": "VALIDATED_NO_WRITE",
            "case_id": "nat-add-assoc",
            "problem_id": "nat-add-assoc",
            "parent_dossier_sha256": "205a37023bcff8adbed43c7a1cee1776c5cebc8b1a1b36e8412e5c8c658010f1",
            "m4_receipt_sha256": "e4abfaac779a1508eda8534c3f20128c109c4e76575dd04ae63164170dbb4092",
            "m6_metrics_receipt_sha256": "b8d9ff4222c1a4f024ea18b40412f3cfafbd829a1f860a862c7d57c88164d350",
            "generated_source_sha256": "21f8f83408d7a35ac16ac750da68fa806247197b6b225758ef02a53e266d5d86",
            "instrumented_source_sha256": "82bb8a410dd86904f26f2a99a9a9adc9f3509eb825bf166d81b5acfb5ddbe353",
            "declaration": "mathcase_candidate",
            "lean_toolchain": "leanprover/lean4:v4.33.1",
            "lean_version": "Lean (version 4.33.1, test)",
            "core_expr_nodes": 233,
            "core_expr_depth": 17,
            "binder_nodes": 4,
            "constant_reference_nodes": 95,
            "scope": "Structure only.",
        }
        reopened = {
            **candidate,
            "status": "REOPENED_EXACT_DOSSIER_AND_EXECUTION_CHAIN",
            "dossier_sha256": "9" * 64,
            "case_version": 2,
        }
        attached = {**reopened, "status": "ATTACHED_IMMUTABLY"}

        def run_m6(command, _arguments):
            if command == "dossier-attach-m6":
                return candidate if _arguments[-1] == "--dry-run" else attached
            if command == "dossier-read-m6":
                return reopened
            raise AssertionError(f"unexpected M6 command: {command}")

        with patch("serve_ui_preview._run_mathcase_m6", side_effect=run_m6), \
             patch("serve_ui_preview._nat_m6_attached_revision", return_value=None), \
             patch("serve_ui_preview.exclusive_file_lock", side_effect=lambda *_args, **_kwargs: contextlib.nullcontext()):
            with urlopen(self.base + "/api/dossier-m6-attachment?case_id=nat-add-assoc", timeout=5) as response:
                available = json.loads(response.read())
            self.assertEqual(available["status"], "AVAILABLE_TO_ATTACH")
            self.assertEqual(available["candidate"]["core_expr_nodes"], 233)
            self.assertFalse(available["delivery_ready"])

            request_body = {
                "schema_version": "mathcase-m6-dossier-attachment-request-v1",
                "case_id": "nat-add-assoc",
                "parent_dossier_sha256": candidate["parent_dossier_sha256"],
            }
            request = Request(
                self.base + "/api/dossier-m6-attachment",
                data=json.dumps(request_body).encode("utf-8"),
                headers={"Content-Type": "application/json", "Origin": self.base},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                result = json.loads(response.read())
        self.assertEqual(result["status"], "ATTACHED_AND_REOPENED")
        self.assertEqual(result["dossier"]["status"], "REOPENED_EXACT_DOSSIER_AND_EXECUTION_CHAIN")
        self.assertEqual(result["dossier"]["dossier_sha256"], reopened["dossier_sha256"])
        self.assertEqual(result["gate_effect"], "NONE")
        self.assertFalse(result["delivery_ready"])

        cross_origin = Request(
            self.base + "/api/dossier-m6-attachment",
            data=json.dumps(request_body).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": "https://example.invalid"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as refused:
            urlopen(cross_origin, timeout=5)
        self.assertEqual(refused.exception.code, 403)
        refused.exception.close()

    def test_nat_m6_attachment_store_scan_bounds_snapshot_reads(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / "data/local/dossier-store/cases/nat-add-assoc"
            directory.mkdir(parents=True)
            parent = {"case": {"id": "nat-add-assoc", "version": 1}}
            parent_bytes = json.dumps(parent, separators=(",", ":")).encode("utf-8")
            parent_sha = hashlib.sha256(parent_bytes).hexdigest()
            (directory / f"{parent_sha}.json").write_bytes(parent_bytes)
            (directory / ("a" * 64 + ".json")).write_bytes(b"x" * 65)
            candidate = {"parent_dossier_sha256": parent_sha}
            with patch("serve_ui_preview.ROOT", root), patch("serve_ui_preview.NAT_M6_DOSSIER_MAX_BYTES", 64):
                with self.assertRaisesRegex(ValueError, "larger than the bounded M6 reader limit"):
                    serve_ui_preview._nat_m6_attached_revision(candidate)

    def test_nat_m6_reader_selects_exact_attachment_successor_not_later_dossier(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / "data/local/dossier-store/cases/nat-add-assoc"
            directory.mkdir(parents=True)
            parent = {"case": {"id": "nat-add-assoc", "version": 1, "updated_at": "2026-10-23T17:11:38Z"}}
            parent_bytes = json.dumps(parent, separators=(",", ":")).encode("utf-8")
            parent_sha = hashlib.sha256(parent_bytes).hexdigest()
            (directory / f"{parent_sha}.json").write_bytes(parent_bytes)
            candidate = {
                "parent_dossier_sha256": parent_sha,
                "m4_receipt_sha256": "1" * 64,
                "m6_metrics_receipt_sha256": "2" * 64,
                "generated_source_sha256": "3" * 64,
            }
            reference = {
                "schema_version": "mathcase-m6-structural-metrics-ref-v1",
                "parent_dossier_sha256": parent_sha,
                "m4_receipt_sha256": candidate["m4_receipt_sha256"],
                "metrics_receipt_sha256": candidate["m6_metrics_receipt_sha256"],
                "generated_source_sha256": candidate["generated_source_sha256"],
            }
            older = {"case": {"id": "nat-add-assoc", "version": 2, "updated_at": "2026-10-25T10:00:00Z"}, "m6_structural_metrics": reference}
            newer = {"case": {"id": "nat-add-assoc", "version": 2, "updated_at": "2026-10-26T11:46:47Z"}, "m6_structural_metrics": reference}
            descendant = {"case": {"id": "nat-add-assoc", "version": 3, "updated_at": "2026-10-26T11:50:29Z"}, "m6_structural_metrics": reference, "candidate_exposition": {"status": "CANDIDATE_ONLY_NOT_ACCEPTED_M7"}}
            snapshots = {}
            for record in (older, newer, descendant):
                raw = json.dumps(record, separators=(",", ":")).encode("utf-8")
                digest = hashlib.sha256(raw).hexdigest()
                (directory / f"{digest}.json").write_bytes(raw)
                snapshots[digest] = record
            expected_digest = next(digest for digest, record in snapshots.items() if record is newer)
            reopened = {"status": "REOPENED_EXACT_DOSSIER_AND_EXECUTION_CHAIN", "dossier_sha256": expected_digest}
            with patch("serve_ui_preview.ROOT", root), patch("serve_ui_preview._reopen_nat_m6_revision", return_value=reopened) as read_m6:
                result = serve_ui_preview._nat_m6_attached_revision(candidate)
            self.assertEqual(result, {"case_version": 2, **reopened})
            read_m6.assert_called_once_with(candidate, expected_digest)

    def test_queue_item_review_route_and_saved_response_stay_on_reserved_m0(self) -> None:
        problem_id = "mathlib_mul_one_div"
        result = self.queue_service.intake(problem_id, "c" * 32)
        item = result["items"][0]
        second_intake = self.queue_service.intake(problem_id, "d" * 32)
        second_item = next(value for value in second_intake["items"] if value["item_id"] != item["item_id"])
        original_option = dict(INTAKE_CATALOG[problem_id])
        r3_relative = "data/local/staging/problem-queue-test/mathlib-mul-one-div/catalog.snapshot-r3.json"
        r3_path = self.queue_root.joinpath(*r3_relative.split("/"))
        r3_snapshot = json.loads((self.queue_root / original_option["snapshot_path"]).read_text(encoding="utf-8"))
        r3_snapshot["captured_at"] = "2026-10-26T15:00:00Z"
        r3_raw = json.dumps(r3_snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        r3_path.write_bytes(r3_raw)
        INTAKE_CATALOG[problem_id] = {
            **original_option,
            "snapshot_path": r3_relative,
            "snapshot_file_sha256": hashlib.sha256(r3_raw).hexdigest(),
        }
        try:
            with urlopen(self.base + "/api/problem-queue-review-request?problem_id=" + problem_id, timeout=3) as response:
                current_request = json.loads(response.read())
            with urlopen(self.base + "/api/problem-queue-review-request?item_id=" + item["item_id"], timeout=3) as response:
                held_request = json.loads(response.read())
            self.assertEqual(current_request["m0_binding"]["snapshot_file_sha256"], INTAKE_CATALOG[problem_id]["snapshot_file_sha256"])
            self.assertEqual(held_request["m0_binding"]["snapshot_file_sha256"], item["snapshot_file_sha256"])
            self.assertEqual(held_request["m0_binding"]["queue_item_binding"]["item_id"], item["item_id"])
            self.assertEqual(held_request["m0_binding"]["queue_item_binding"]["intake_dossier_sha256"], item["dossier_sha256"])

            timestamp = "2026-10-26T16:00:00Z"
            response_value = {
                "schema_version": "mathcase-statement-review-response-v1",
                "status": "UNVERIFIED_RESPONSE_DRAFT",
                "problem_id": problem_id,
                "problem_statement_sha256": held_request["problem_statement_sha256"],
                "request_sha256": held_request["request_sha256"],
                "reviewer": {"reviewer_id": "synthetic-item-reviewer", "issuer": "Synthetic fixture", "subject": "not-a-person"},
                "recorded_at": timestamp,
                "disposition": "NEEDS_REVIEW",
                "back_translation": "Synthetic fixture only; no human review was performed.",
                "rationale": "Queue-item binding regression fixture.",
                "differences": [],
                "unresolved_assumptions": [],
                "reviewer_attestation": {
                    "schema_version": "mathcase-reviewer-attestation-v1",
                    "evidence_id": "synthetic_item_attestation",
                    "reviewer_id": "synthetic-item-reviewer",
                    "issuer": "Synthetic fixture",
                    "subject": "not-a-person",
                    "problem_statement_sha256": held_request["problem_statement_sha256"],
                    "recorded_at": timestamp,
                },
                "response_schema": "schemas/statement-review-response-v1.schema.json",
                "trust_registry_schema": "schemas/reviewer-trust-registry-v1.schema.json",
                "boundary": {"identity_status": "NOT_VERIFIED", "gate_effect": "NONE", "queue_effect": "NONE", "training_use": "NOT_AUTHORIZED"},
            }
            response_text = json.dumps(response_value, ensure_ascii=False, separators=(",", ":"))
            attestation_text = json.dumps(response_value["reviewer_attestation"], ensure_ascii=False, indent=2) + "\n"
            save_body = {
                "schema_version": "mathcase-statement-review-response-save-v1",
                "problem_id": problem_id,
                "queue_item_id": item["item_id"],
                "request_json_utf8": json.dumps(held_request, ensure_ascii=False, separators=(",", ":")),
                "response_json_utf8": response_text,
                "attestation_json_utf8": attestation_text,
            }
            save = Request(
                self.base + "/api/problem-queue-review-responses",
                data=json.dumps(save_body, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                headers={"Content-Type": "application/json", "Origin": self.base},
                method="POST",
            )
            with urlopen(save, timeout=3) as response:
                saved = json.loads(response.read())
            self.assertEqual(saved["binding_status"], "VALID_FOR_PINNED_REQUEST")
            self.assertEqual(saved["gate_effect"], "NONE")
            with urlopen(self.base + "/api/problem-queue-review-responses?item_id=" + item["item_id"], timeout=3) as response:
                history = json.loads(response.read())
            self.assertEqual(history["queue_item_id"], item["item_id"])
            self.assertEqual(history["scope"], "QUEUE_ITEM")
            self.assertEqual(history["current_request_sha256"], held_request["request_sha256"])
            self.assertEqual(history["records"][0]["current_binding_status"], "CURRENT")
            self.assertEqual(history["records"][0]["bound_queue_item_id"], item["item_id"])

            with urlopen(self.base + "/api/problem-queue-review-responses?item_id=" + second_item["item_id"], timeout=3) as response:
                second_item_history = json.loads(response.read())
            self.assertEqual(second_item_history["queue_item_id"], second_item["item_id"])
            self.assertEqual(second_item_history["scope"], "QUEUE_ITEM")
            self.assertEqual(second_item_history["records"], [])
            self.assertEqual(second_item_history["problem_record_count"], 0)
            self.assertEqual(second_item_history["problem_wide_audit"], {
                "schema_version": "mathcase-statement-review-problem-wide-audit-v1",
                "scope": "PROBLEM_WIDE_AUDIT_NOT_QUEUE_ITEM_HISTORY",
                "record_count": 1,
                "exact_item_record_count": 0,
                "other_queue_item_record_count": 1,
                "unbound_legacy_record_count": 0,
                "test_origin_record_count": 0,
                "gate_effect": "NONE",
                "queue_effect": "NONE",
            })
            with urlopen(self.base + "/api/problem-queue-review-responses?problem_id=" + problem_id, timeout=3) as response:
                problem_history = json.loads(response.read())
            self.assertEqual(problem_history["scope"], "PROBLEM")
            self.assertIsNone(problem_history["queue_item_id"])
            self.assertEqual(len(problem_history["records"]), 1)
            self.assertEqual(problem_history["records"][0]["bound_queue_item_id"], item["item_id"])
            reopened_queue = self.queue_service.read()
            self.assertEqual(reopened_queue["journal_head_sha256"], second_intake["journal_head_sha256"])
            self.assertEqual(reopened_queue["items"][0]["status"], "WAITING_STATEMENT_REVIEW")
            self.assertIsNone(reopened_queue["items"][0]["forecast_reference"])
        finally:
            INTAKE_CATALOG[problem_id] = original_option

    def test_problem_queue_ui_requires_explicit_selection_and_supports_hash_checked_plan_reopen(self) -> None:
        page = (Path(__file__).resolve().parents[1] / "ui/prototype/index.html").read_text(encoding="utf-8")
        self.assertTrue('id="problem-queue-freeze"' in page, "the plan freeze control must be present")
        self.assertTrue('planCheck.dataset.queuePlanItem="true"' in page, "the UI must expose an explicit plan selection per item")
        self.assertTrue('action:"plan",item_ids:itemIDs' in page, "the UI must submit exactly its selected membership")
        self.assertTrue("async function reopenQueuePlan(planID,target)" in page, "the UI must reopen frozen plans")
        self.assertTrue("stableReviewJson(plan.members)" in page, "plan readback must verify the frozen membership digest")
        self.assertIn('item.status==="SKIPPED"', page)
        self.assertIn("item.skip_reason", page)
        self.assertTrue("max_provider_calls" in page, "the UI must display provider-call limits")
        self.assertIn('action:"dispatch_plan"', page)
        self.assertIn('run.textContent=execution.status==="NOT_STARTED"?"Run bounded local solver":"Resume bounded local solver"', page)
        self.assertIn("value.reopened_attempts", page)
        self.assertIn("--retrieval-proof-root", (Path(__file__).resolve().parents[1] / "scripts/problem_queue.py").read_text(encoding="utf-8"))
        self.assertTrue('Only a separate "Run bounded local solver" action starts proof checking.' in page, "the UI must separate planning from dispatch")
        self.assertIn('id="problem-queue-review-request"', page)
        self.assertIn('review.textContent="Open explanation and review choices"', page)
        self.assertIn('review.addEventListener("click",()=>openQueueItemReview(item))', page)
        self.assertIn('await prepareStatementReviewRequest(item.problem_id,item.item_id)', page)
        self.assertIn("Problem-wide audit · ", page)
        self.assertIn("async function loadProblemWideStatementReviewAudit", page)
        self.assertIn("queue-item-isolated review history", page)
        self.assertIn('/api/problem-queue-review-request?"+requestQuery', page)
        self.assertIn('queue_item_id:currentStatementReviewQueueItemID', page)
        self.assertIn("identity remains NOT VERIFIED", page)

    def test_intake_review_route_help_and_owner_facing_ordering(self) -> None:
        page = (Path(__file__).resolve().parents[1] / "ui/prototype/index.html").read_text(encoding="utf-8")
        handoff = (Path(__file__).resolve().parents[1] / "ui/prototype/statement-review-handoff.js").read_text(encoding="utf-8")
        self.assertIn('id="problem-campaign-panel" hidden', page)
        self.assertIn('aria-controls="problem-campaign-panel"', page)
        self.assertIn("buildQueueReviewRoute(item.item_id)", page)
        self.assertIn("parseQueueReviewRoute(window.location.hash)!==itemID", page)
        self.assertIn("No other item or newer catalog pin was substituted.", page)
        help_action = page.index('if(choice==="EXPLAIN_ANOTHER_EXAMPLE")')
        intent_guard = page.index("if(!intent)", help_action)
        feedback_write = page.index("localStorage.setItem(key,JSON.stringify(record))", intent_guard)
        self.assertLess(help_action, intent_guard)
        self.assertLess(intent_guard, feedback_write)
        help_branch = page[help_action:intent_guard]
        self.assertNotIn("localStorage", help_branch)
        self.assertIn("No reviewer was contacted", page)
        self.assertIn("send it through your trusted channel to a qualified reviewer", page)
        self.assertIn('"nat-add-assoc"', handoff)
        self.assertIn('mathlib_list_mem_pair_v4331', handoff)
        self.assertIn("matchesPreparedExample(request, prepared)", handoff)

    def test_campaign_cards_resolve_current_saved_cases_from_the_case_library(self) -> None:
        page = (Path(__file__).resolve().parents[1] / "ui/prototype/index.html").read_text(encoding="utf-8")
        self.assertIn('function campaignSavedCase(slot){if(!slot||typeof slot.existing_case_id!=="string"||!slot.existing_case_id)return null;return libraryRecords.find(record=>record.record_type==="executable_case"&&record.case_id===slot.existing_case_id)||null;}', page)
        self.assertIn("Current Case Library:", page)
        self.assertIn("Its pinned Lean companion is a separate M6 record", page)
        self.assertIn("it does not issue a typed M4 proof receipt, and M7 review is not accepted", page)
        self.assertIn('if(!currentCase)appendText(card,"p","Proposed source pointer (not a verified M0 citation): "+String(slot.source_locator||"none")', page)
        self.assertIn("Historical proposal source note (superseded by the current Case Library read above)", page)
        self.assertIn("Historical proposal next-step note:", page)
        self.assertIn("if(problemQueueCurrent?.campaign)renderProblemQueueCampaign(problemQueueCurrent.campaign,problemQueueCurrent.experimental_campaign_results)", page)
        self.assertNotIn('"Existing historical locator: "+String(slot.existing_run)', page)
        self.assertIn("Historical M0 permission snapshot", page)

    def test_preview_build_fingerprint_includes_the_server_and_served_ui(self) -> None:
        sources = serve_ui_preview._preview_server_build_sources()
        manifest = "mathcase-local-preview-build-v1\n" + "".join(
            f"{relative_path}\t{serve_ui_preview._preview_source_digest(relative_path, path)}\n"
            for relative_path, path in sources
        )
        self.assertEqual(PREVIEW_SERVER_BUILD_SHA256, hashlib.sha256(manifest.encode("ascii")).hexdigest())
        self.assertIn("mathcase-local-preview-contract-r38", launcher)
        self.assertIn('"schemas/statement-review-request-v1.schema.json', launcher)
        self.assertIn('"schemas/local-proofdesk-provider-profile-v1.schema.json', launcher)
        self.assertIn("preview_local_shutdown_v1", launcher)
        self.assertIn("/api/local-preview-shutdown", launcher)
        self.assertIn("mathcase-local-preview-build-v1", launcher)

    def test_preview_build_fingerprint_marks_only_missing_owner_local_sources_optional(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            local_path = root / "data" / "local" / "staging" / "missing.json"
            tracked_path = root / "ui" / "prototype" / "index.html"
            self.assertEqual(
                serve_ui_preview._preview_source_digest("data/local/staging/missing.json", local_path),
                "ABSENT_OWNER_LOCAL",
            )
            with self.assertRaisesRegex(FileNotFoundError, "Required preview source file is missing"):
                serve_ui_preview._preview_source_digest("ui/prototype/index.html", tracked_path)

    def test_proofdesk_status_api_exposes_only_receipt_reopened_summary(self) -> None:
        with urlopen(self.base + "/api/proofdesk-status", timeout=3) as response:
            payload = json.loads(response.read())
        self.assertEqual(payload["schema_version"], "mathcase-local-proofdesk-status-v1")
        self.assertEqual(payload["state"], "VERIFIED")
        self.assertEqual(payload["finished_call_count"], 19)
        self.assertEqual(payload["total_cost_micros"], 7091)
        self.assertEqual(payload["provider_run_verified_attempt_count"], 2)
        self.assertEqual(payload["saved_proof_replay_count"], 1)
        self.assertEqual(payload["verified_attempt_count"], 3)
        self.assertEqual(payload["latest_verified_replay"]["original_attempt_outcome"], "ERROR")
        self.assertEqual(payload["provider_id"], "Nebius Token Factory")
        self.assertGreaterEqual(payload["campaign_local_ledger_rollup"]["unique_finished_call_count"], 35)
        self.assertGreaterEqual(payload["campaign_local_ledger_rollup"]["recorded_estimated_cost_micros"], 7631)
        self.assertIsNone(payload["campaign_local_ledger_rollup"]["available_headroom_usd"])
        self.assertEqual(payload["campaign_local_ledger_rollup"]["account_reconciliation"].split(";")[0], "INCOMPLETE")
        self.assertEqual(payload["protocol"], "Per-call protocol from each provider receipt")
        self.assertTrue(all(item.get("protocol_id") for item in payload["attempts"]))
        self.assertTrue(all(item.get("protocol_id") == "openai-chat-completions" for item in payload["attempts"]))
        self.assertNotIn("api_key", json.dumps(payload).lower())
        self.assertTrue(any(item["kind"] == "lean_receipt" for item in payload["evidence"]))
        self.assertTrue(any(item["kind"] == "verification_replay" for item in payload["evidence"]))
        self.assertTrue(any(item["kind"] == "verification_replay_lean" for item in payload["evidence"]))

        request = Request(self.base + "/api/proofdesk-status", headers={"Origin": "https://example.invalid"})
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 409)

    def test_case_desk_explains_model_neutral_proof_path_and_formalization_boundary(self) -> None:
        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        provider_status = page.index(b'id="provider-status"')
        live_view = page.index(b'id="view-live"')
        evidence_view = page.index(b'id="view-evidence"')
        self.assertLess(live_view, provider_status)
        self.assertLess(provider_status, evidence_view)
        for required in (
            b'id="provider-status"',
            b"Model proposals",
            b"pinned Lean and the axiom audit decide whether it counts",
            b"/api/proofdesk-status",
            b"proof attempts for three named theorems",
            b"does not approve converting a source statement to Lean",
            b"three provider formats",
            b"No live statement-conversion call has happened.",
            b"clearance to send this exact problem statement",
            b"This screen cannot start a conversion yet",
            b"Only profiles with a matching owner grant and item clearance can run.",
            b'id="proofdesk-dispatch"',
            b'id="proofdesk-run-button"',
            b'id="proofdesk-confirmation"',
            b'id="proofdesk-confirm-run-button"',
            b'id="proofdesk-cancel-run-button"',
            b"Ask a cleared model for a proof",
            b"proofdesk-dispatch.js",
            b"review-handoff.js",
            b"nat-law-explorer.js",
            b'id="nat-add-assoc-explorer"',
            b"Try regrouping three natural numbers",
            b"Try very large values",
            b"Reopen saved example record",
            b"No solver call, Lean run, queue reservation, rating, review, gate change, or training authorization",
            b"semantic statement review is NOT_PERFORMED",
            b'id="download-review-handoff"',
            b"Unscored reading guide",
            b"No corpus or locked evaluation material is sent; MathCase has no authorization to use the request or result for training.",
        ):
            with self.subTest(required=required):
                self.assertIn(required, page)
        self.assertRegex(page, rb'"openai-chat-completions-v1":"Chat Completions-compatible API"')
        self.assertRegex(page, rb'"anthropic-messages-v1":"Anthropic Messages API"')
        self.assertIn(b"Google Gemini adapters", page)
        with urlopen(self.base + "/ui/prototype/proofdesk-dispatch.js", timeout=3) as response:
            dispatch_js = response.read()
        self.assertIn(b"/api/proofdesk-runs", dispatch_js)
        self.assertIn(b"No corpus or locked evaluation material is sent", dispatch_js)
        self.assertIn(b"MathCase has no authorization to use this request or result for training", dispatch_js)
        self.assertIn(b"No provider call has been sent yet.", dispatch_js)
        self.assertNotIn(b"window.confirm", dispatch_js)
        with urlopen(self.base + "/ui/prototype/review-handoff.js", timeout=3) as response:
            handoff_js = response.read()
        self.assertIn(b"mathcase-review-handoff-v1", handoff_js)
        self.assertIn(b"REFERENCED_NOT_EMBEDDED", handoff_js)
        with urlopen(self.base + "/ui/prototype/nat-law-explorer.js", timeout=3) as response:
            nat_explorer_js = response.read()
        self.assertIn(b"mathcase-nat-add-assoc-example-v1", nat_explorer_js)
        self.assertIn(b"NOT_AUTHORIZED", nat_explorer_js)
        self.assertIn(b"BigInt(", nat_explorer_js)
        self.assertIn(b"validateEnvelope", nat_explorer_js)
        self.assertIn(b"observed_axioms", nat_explorer_js)
        self.assertNotIn(b"Number(", nat_explorer_js)
        self.assertIn(b"buildZip", handoff_js)

    def test_proofdesk_dispatch_http_routes_are_loopback_scoped_and_origin_checked(self) -> None:
        class Dispatcher:
            def __init__(self) -> None:
                self.payload = None

            def options(self) -> dict[str, object]:
                return {
                    "schema_version": "mathcase-proofdesk-dispatch-options-v1",
                    "state": "READY",
                    "providers": [],
                    "training": "NOT_AUTHORIZED",
                }

            def start(self, payload: object, *, server_sha256: str, source_head: str) -> dict[str, object]:
                self.payload = payload
                return {
                    "schema_version": "mathcase-proofdesk-dispatch-run-v1",
                    "run_id": "proofdesk-ui-test-theorem-20261024T120000Z-abcdef123456",
                    "status": "RUNNING",
                }

            def get_run(self, run_id: str) -> dict[str, object]:
                return {
                    "schema_version": "mathcase-proofdesk-dispatch-run-v1",
                    "run_id": run_id,
                    "status": "COMPLETED",
                    "solved": False,
                    "proof": "",
                }

            def get_request(self, request_id: str) -> dict[str, object]:
                return {
                    "schema_version": "mathcase-proofdesk-dispatch-run-v1",
                    "status": "NOT_FOUND",
                    "request_id": request_id,
                }

            def allows_artifact_route(self, route: str) -> bool:
                return False

        dispatcher = Dispatcher()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            server = make_server(
                0,
                test_store_root=root,
                review_store_path=root / "notes.jsonl",
                review_packet_draft_store_path=root / "drafts.jsonl",
                proofdesk_dispatcher=dispatcher,  # type: ignore[arg-type]
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            origin = base
            try:
                with urlopen(Request(base + "/api/proofdesk-dispatch-options", headers={"Origin": origin}), timeout=3) as response:
                    self.assertEqual(json.loads(response.read())["state"], "READY")

                payload = {
                    "schema_version": "mathcase-proofdesk-dispatch-request-v2",
                    "profile_id": "profile-from-local-menu",
                    "problem_id": "one-cleared-theorem",
                    "request_id": "a" * 32,
                }

                def post(headers: dict[str, str]):
                    request = Request(
                        base + "/api/proofdesk-runs",
                        data=json.dumps(payload).encode("utf-8"),
                        headers={"Content-Type": "application/json", **headers},
                        method="POST",
                    )
                    return urlopen(request, timeout=5)

                with self.assertRaises(HTTPError) as missing_origin:
                    post({})
                self.assertEqual(missing_origin.exception.code, 403)
                self.assertEqual(missing_origin.exception.read(), b'{"error":"Proof Desk dispatch requires a same-origin browser action"}')
                with self.assertRaises(HTTPError) as foreign_origin:
                    post({"Origin": "https://example.invalid"})
                self.assertEqual(foreign_origin.exception.code, 403)
                self.assertEqual(foreign_origin.exception.read(), b'{"error":"Proof Desk dispatch requires a same-origin browser action"}')
                with post({"Origin": origin}) as response:
                    started = json.loads(response.read())
                self.assertEqual(response.status, 202)
                self.assertEqual(dispatcher.payload, payload)
                run_url = base + "/api/proofdesk-run?run_id=" + started["run_id"]
                with urlopen(Request(run_url, headers={"Origin": origin}), timeout=3) as response:
                    self.assertEqual(json.loads(response.read())["status"], "COMPLETED")
                request_url = base + "/api/proofdesk-request?request_id=" + payload["request_id"]
                with urlopen(Request(request_url, headers={"Origin": origin}), timeout=3) as response:
                    request_status = json.loads(response.read())
                self.assertEqual(request_status["status"], "NOT_FOUND")
                self.assertEqual(request_status["request_id"], payload["request_id"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_saved_proof_replay_linkage_binds_both_statement_identities_and_keeps_original_failure(self) -> None:
        proof_sha = "a" * 64
        lean_statement_sha = hashlib.sha256("∀ n : Nat, n = n".encode("utf-8")).hexdigest()
        problem = {"id": "known-theorem", "statement": "Every n equals itself.", "lean_statement": "∀ n : Nat, n = n"}
        problem_digest = _problem_statement_digest(problem["id"], problem["statement"], problem["lean_statement"])
        problem_bytes = json.dumps(problem, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        evidence_prefix = f"{PROOFDESK_EVIDENCE_DIR}/fixture"
        attempt = {
            "run_id": "profile-run", "attempt_id": "attempt-1", "problem_id": "known-theorem",
            "provider_id": "authorized-provider", "model_id": "authorized/model", "provider_call_id": "call-1",
            "provider_call_receipt_path": "call-receipt.json", "provider_call_receipt_sha256": "c" * 64,
            "provider_request_sha256": "d" * 64, "provider_response_sha256": "e" * 64,
            "input_clearance_path": "clearance.json", "input_clearance_sha256": "f" * 64,
            "candidate_sha256": proof_sha,
            "outcome": "ERROR", "failure_class": "verification",
        }
        clearance = {"theorem_id": "known-theorem", "statement_sha256": lean_statement_sha}
        prior_retry = {
            "schema_version": "mathcase-saved-proof-verification-retry-r1", "status": "PASSED",
            "provider_call_id": "call-1", "provider_call_receipt_sha256": "c" * 64,
            "proof_sha256": proof_sha, "statement_sha256": lean_statement_sha,
            "manifest_path": "manifest.json", "manifest_sha256": "1" * 64,
            "image_digest": "sha256:" + "2" * 64, "lean_receipt_path": f"{evidence_prefix}/lean.json", "lean_receipt_sha256": "3" * 64,
        }
        lean = {
            "schema_version": "mathcase-lean-verification-v3", "status": "PASSED", "kernel_passed": True,
            "axioms_passed": True, "problem_id": "known-theorem", "input_proof": "by rfl",
            "proof_sha256": proof_sha, "problem_statement_sha256": problem_digest,
            "snapshot_manifest_sha256": "1" * 64, "execution_image": "sha256:" + "2" * 64,
            "sandbox_execution": {"command_argv": ["docker", "run", "--network=none"]},
        }
        linkage = {
            "schema_version": "mathcase-saved-proof-replay-linkage-v1", "status": "VERIFIED",
            "outcome": "SAVED_PROOF_REPLAY_PASSED", "run_id": "profile-run", "attempt_id": "attempt-1",
            "problem_id": "known-theorem", "provider_id": "authorized-provider", "model_id": "authorized/model",
            "provider_call_id": "call-1", "provider_call_receipt_path": "call-receipt.json",
            "provider_call_receipt_sha256": "c" * 64, "provider_request_sha256": "d" * 64,
            "provider_response_sha256": "e" * 64, "input_clearance_path": "clearance.json",
            "input_clearance_sha256": "f" * 64, "problem_source_path": f"{evidence_prefix}/problem.json",
            "problem_source_sha256": hashlib.sha256(problem_bytes).hexdigest(),
            "lean_statement_sha256": lean_statement_sha, "problem_statement_digest": problem_digest,
            "proof_sha256": proof_sha, "manifest_path": "manifest.json", "manifest_sha256": "1" * 64,
            "image_digest": "sha256:" + "2" * 64, "prior_retry_receipt_path": f"{evidence_prefix}/retry.json",
            "prior_retry_receipt_sha256": "4" * 64, "lean_receipt_path": f"{evidence_prefix}/lean.json",
            "lean_receipt_sha256": "3" * 64, "builder_path": f"{evidence_prefix}/builder.go", "builder_sha256": "5" * 64,
            "verification_replay_cost_micros": 0, "provider_call_count": 0,
        }
        record = {
            **linkage, "linkage_receipt_path": f"{evidence_prefix}/linkage.json", "linkage_receipt_sha256": "6" * 64,
            "prior_retry_receipt_path": f"{evidence_prefix}/retry.json", "prior_retry_receipt_sha256": "4" * 64,
        }
        root = Path.cwd()
        for key in ("problem_source_path", "lean_receipt_path", "prior_retry_receipt_path", "builder_path"):
            record[key] = str(root / str(record[key]))
        _validate_saved_proof_replay_linkage(linkage, lean, prior_retry, problem, problem_bytes, attempt, clearance, record, root)

        with tempfile.TemporaryDirectory() as outside_directory:
            record["lean_receipt_path"] = str(Path(outside_directory) / "lean.json")
            with self.assertRaisesRegex(ValueError, "outside the local project"):
                _validate_saved_proof_replay_linkage(linkage, lean, prior_retry, problem, problem_bytes, attempt, clearance, record, root)
        record["lean_receipt_path"] = str(root / f"{evidence_prefix}/lean.json")

        linkage["lean_statement_sha256"] = "7" * 64
        with self.assertRaisesRegex(ValueError, "binding does not match"):
            _validate_saved_proof_replay_linkage(linkage, lean, prior_retry, problem, problem_bytes, attempt, clearance, record, root)

    def test_proofdesk_status_reopens_provider_ledgers_and_every_linked_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence_dir = root.joinpath(*PROOFDESK_EVIDENCE_DIR.split("/"))
            evidence_dir.mkdir(parents=True)

            def write(relative: str, contents: bytes) -> tuple[str, str]:
                path = root.joinpath(*relative.split("/"))
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(contents)
                return relative, hashlib.sha256(contents).hexdigest()

            def json_bytes(value: object) -> bytes:
                return json.dumps(value, separators=(",", ":")).encode("utf-8")

            parent_path, parent_hash = write(f"{PROOFDESK_EVIDENCE_DIR}/outcome-reconciliation-r1.json", json_bytes({"schema": "mathcase-proofdesk-outcome-reconciliation-v3", "revision": "r1"}))
            provider_call_id = "fixture-provider-call-1"
            call_id = "fixture-call-1"
            ledger_bytes = b"\n".join((
                json_bytes({"record": {"id": call_id, "call_state": "started", "estimated_cost_micros": 0, "cost_ceiling_micros": 10, "provider_call_id": provider_call_id, "provider_id": "fixture-provider", "run_id": "fixture-run-1"}}),
                json_bytes({"record": {"id": call_id, "call_state": "finished", "estimated_cost_micros": 5, "cost_ceiling_micros": 10, "provider_call_id": provider_call_id, "provider_id": "fixture-provider", "run_id": "fixture-run-1"}}),
            )) + b"\n"
            ledger_path, ledger_hash = write(f"{PROOFDESK_EVIDENCE_DIR}/calls/ledger.jsonl", ledger_bytes)
            source_attempt = {
                "id": "fixture-attempt-1", "run_id": "fixture-run-1", "problem_id": "fixture-theorem",
                "provider_id": "fixture-provider", "model_id": "fixture/model", "provider_call_id": provider_call_id,
                "outcome": "PASS", "failure_class": None, "cost_micros": 5, "stage": "proof",
                "started_at": "2026-10-24T00:00:00Z", "finished_at": "2026-10-24T00:00:01Z",
            }
            run_value = {"run_id": "fixture-run-1", "problem_id": "fixture-theorem", "provider_id": "fixture-provider", "model_id": "fixture/model", "solved": True, "proof": "by trivial", "attempts": [source_attempt]}
            run_path, run_hash = write(f"{PROOFDESK_EVIDENCE_DIR}/run.json", json_bytes(run_value))
            artifact_pins = {}
            for name in ("provider_receipt", "provider_request", "provider_response", "item_clearance", "lean_receipt", "owner_clearance"):
                artifact_pins[name] = write(f"{PROOFDESK_EVIDENCE_DIR}/evidence/{name}.json", (name + " fixture").encode("utf-8"))
            call_receipt_path, call_receipt_hash = write(
                f"{PROOFDESK_EVIDENCE_DIR}/evidence/provider_call_receipt.json",
                json_bytes({"schema_version": "mathcase-chat-completions-call-receipt-v1", "provider_id": "fixture-provider", "model_requested": "fixture/model", "provider_call_id": provider_call_id}),
            )
            reconciliation = {
                "schema": "mathcase-proofdesk-outcome-reconciliation-v3",
                "revision": "r2",
                "recorded_at_utc": "2026-10-24T00:00:00Z",
                "parent_reconciliation": {"path": parent_path, "sha256": parent_hash},
                "ledgers": [{"path": ledger_path, "sha256": ledger_hash, "finished_call_count": 1, "cost_micros": 5}],
                "cumulative": {"finished_call_count": 1, "total_cost_micros": 5, "total_cost_usd": "0.000005", "per_call_ceiling_micros": 10, "all_calls_within_per_call_ceiling": True, "models": [{"model": "fixture/model", "calls": 1}], "outcomes": [{"classification": "KERNEL_AND_AXIOM_AUDIT_PASSED", "count": 1}]},
                "appended_runs": [{"run_id": "fixture-run-1", "path": run_path, "sha256": run_hash, "solved": True}],
                "appended_attempts": [{
                    "run_id": "fixture-run-1", "attempt_id": "fixture-attempt-1", "problem_id": "fixture-theorem",
                    "provider_id": "fixture-provider", "model_id": "fixture/model", "provider_call_id": provider_call_id,
                    "outcome": "PASS", "failure_class": None, "cost_micros": 5, "stage": "proof",
                    "run_result_path": run_path, "run_result_sha256": run_hash,
                    "provider_call_receipt_path": call_receipt_path, "provider_call_receipt_sha256": call_receipt_hash,
                    "provider_request_path": artifact_pins["provider_request"][0], "provider_request_sha256": artifact_pins["provider_request"][1],
                    "provider_response_path": artifact_pins["provider_response"][0], "provider_response_sha256": artifact_pins["provider_response"][1],
                    "input_clearance_path": artifact_pins["item_clearance"][0], "input_clearance_sha256": artifact_pins["item_clearance"][1],
                    "lean_receipt_path": artifact_pins["lean_receipt"][0], "lean_receipt_sha256": artifact_pins["lean_receipt"][1],
                }],
                "authorization_scope": {"owner_clearance_path": artifact_pins["owner_clearance"][0], "owner_clearance_sha256": artifact_pins["owner_clearance"][1], "provider": "Fixture provider"},
                "claim_boundary": {"not_established": ["cross-provider performance"]},
            }
            write(f"{PROOFDESK_EVIDENCE_DIR}/outcome-reconciliation-r2.json", json_bytes(reconciliation))

            status = _proofdesk_status(root)
            self.assertEqual(status["state"], "VERIFIED")
            self.assertEqual(status["finished_call_count"], 1)
            self.assertEqual(status["total_cost_micros"], 5)
            self.assertEqual(status["verified_attempt_count"], 1)
            self.assertEqual(status["runs"][0]["run_id"], "fixture-run-1")

            (root.joinpath(*artifact_pins["lean_receipt"][0].split("/"))).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                _proofdesk_status(root)

    def test_preview_capability_probe_handles_old_and_delayed_server_responses(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is unavailable for the browser capability-probe behavior test")
        test_path = Path(__file__).resolve().with_name("test_preview_capability_probe.cjs")
        result = subprocess.run([node, str(test_path)], capture_output=True, text=True, encoding="utf-8", timeout=15, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("6 scenarios + retry/cache policy passed", result.stdout)

    def test_statement_review_handoff_contract_and_prototype_inline_syntax(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is unavailable for browser handoff checks")
        for name, expected in (
            ("test_statement_review_handoff.cjs", "untrusted boundary"),
            ("test_prototype_inline_syntax.cjs", "PASS parsed 4 inline JavaScript block(s)"),
        ):
            with self.subTest(test=name):
                test_path = Path(__file__).resolve().with_name(name)
                result = subprocess.run([node, str(test_path)], capture_output=True, text=True, encoding="utf-8", timeout=15, check=False)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(expected, result.stdout)

    def test_proofdesk_case_binding_fails_closed_without_aliasing(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is unavailable for the Proof Desk case-binding behavior test")
        test_path = Path(__file__).resolve().with_name("test_proofdesk_case_binding.cjs")
        result = subprocess.run([node, str(test_path)], capture_output=True, text=True, encoding="utf-8", timeout=15, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("verified run forwarding, exact-match, fail-closed, hero provenance, and confirmation-rebind scenarios passed", result.stdout)

    def test_case_identity_and_accepted_proof_input_are_distinct(self) -> None:
        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        self.assertIn(b"nat-add-assoc", page)
        self.assertIn(b"mathlib_list_mem_pair_v4331", page)
        self.assertIn(b"For any values a, b, and c, a belongs to the two-item list [b, c] exactly when a equals b or c.", page)
        self.assertIn(b"technical_identity:", page)
        self.assertIn(b"Show the Mathlib name and exact Lean statement", page)
        self.assertIn(b"room-technical-identity", page)
        self.assertIn(b'Show exact case, model, and run identifiers', page)
        self.assertIn(b'Open source files and verification records', page)
        self.assertIn(b'KNOWN-RESULT SETUP CHECK', page)
        self.assertIn("AI DRAFT \u00b7 not independently reviewed".encode("utf-8"), page)
        self.assertIn(b'm7-author-text', page)
        self.assertIn(b'/(?:^|_)id$/i.test(key)', page)
        self.assertIn(b'const technical=document.createElement("details");technical.className="m7-tech"', page)
        self.assertIn(b'Five explanation levels are saved; none has passed independent review.', page)
        self.assertIn('M7:"DRAFT \u00b7 REVIEW NEEDED"'.encode("utf-8"), page)
        self.assertNotIn('M7:"DRAFT \u00b7 BLOCKED"'.encode("utf-8"), page)
        self.assertNotIn(b'core insight id', page)
        self.assertNotIn(b'M7 is BLOCKED:', page)
        self.assertNotIn(b'M7 remains BLOCKED.', page)
        self.assertIn(b'No evaluation has been recorded for this level.', page)
        self.assertNotIn("Evaluation present: no \u00b7 accepted evaluation: no \u00b7 proof reference:".encode("utf-8"), page)
        self.assertIn(b"CASE COMPARTMENT", page)
        self.assertIn(b"How to read these labels", page)
        self.assertNotIn(b"M0\xe2\x80\x93M8", page)
        self.assertNotIn(b"V1\xe2\x80\x93V7", page)
        self.assertNotIn(b'<span class="id">Module ', page)
        self.assertNotIn(b"<span class=\"pocket-id\">'+esc(r.id)", page)
        self.assertNotIn(b"M7 \xc2\xb7 CANDIDATE AUTHOR OUTPUT", page)
        self.assertIn(b"Project overview", page)
        self.assertIn(b"System map", page)
        self.assertIn(b"Known-result proof rehearsal", page)
        self.assertIn(b"<summary>Technical tool name</summary>", page)
        self.assertIn("Exact proof text and receipt source".encode("utf-8"), page)
        self.assertIn(b"#room/", page)
        self.assertIn(b"/api/source-match", page)
        self.assertIn(b"/api/qualification-status", page)
        self.assertIn(b"latest_passing", page)
        self.assertIn(b"undated legacy receipts excluded from ordering", page)
        self.assertIn(b"head_matches", page)
        self.assertNotIn(b"named R14 snapshot", page)
        self.assertIn(b'href="index.html">Open bounded local preview', page)
        self.assertNotIn(b"127.0.0.1:8765", page)
        self.assertIn(b"Held-out measurement", page)
        self.assertIn(b"owner approval is required before the held-out test can run", page)
        self.assertIn(b'id="latest-proof-title"', page)
        self.assertIn(b"m4-m6-evidence-link-audit-r1.json", page)
        self.assertIn("Exact run details · proof, measurements, and receipts".encode("utf-8"), page)
        self.assertIn(b"quality consumer: <a href=", page)
        self.assertIn(b"The second route is linked to the measured proof source", page)
        self.assertIn(b"m6-score-consumer-r3/score.json", page)
        self.assertIn(b"run-receipt-r5.json", page)
        self.assertIn(b"The three older failures were timeouts under a 30-second test cap", page)
        self.assertIn(b"synthetic current-source integration tests passed", page)
        self.assertIn(b"statusEl.dataset.state=searchControl&&searchControl.status===\"PASS\"?\"ready\":\"attention\"", page)
        self.assertIn(b"signer checks excluded under the owner hold.", page)
        self.assertNotIn(b"generic M6 score consumer still needs to join", page)
        self.assertIn(b"grid-template-columns:minmax(0,1fr) minmax(190px,250px)", page)

    def test_case_catalog_keeps_nat_and_bootstrap_records_separate(self) -> None:
        with urlopen(self.base + "/api/cases", timeout=15) as response:
            catalog = json.loads(response.read())
        self.assertEqual(catalog["schema_version"], "mathcase-local-case-catalog-v1")
        by_id = {item["case_id"]: item for item in catalog["cases"]}
        base_cases = {
            "nat-add-assoc", "bootstrap-dossier-0000", "forall-n-n-eq-n",
            "two-congruence-example", "hero-composite-counterexample-r1",
        }
        projection = json.loads((PREVIEW_ROOT / serve_ui_preview.CAMPAIGN_EXPERIMENTAL_RESULTS_PATH).read_text(encoding="utf-8"))
        expected_campaign_cases = {"campaign-" + item["slot_id"].lower() for item in projection["results"] if isinstance(item, dict) and isinstance(item.get("slot_id"), str)}
        self.assertEqual(set(by_id), base_cases | expected_campaign_cases)
        self.assertEqual(catalog["unavailable_cases"], [
            {
                "case_id": case_id,
                "state": "UNAVAILABLE",
                "reason": "Proof Desk run is not present in this local preview",
            }
            for case_id in ("hero-prime-divisibility-r1", "hero-sqrt2-parent-reuse-r2")
        ])
        self.assertEqual(by_id["nat-add-assoc"]["problem_id"], "nat-add-assoc")
        self.assertEqual(by_id["bootstrap-dossier-0000"]["problem_id"], "mathlib_list_mem_pair_v4331")
        self.assertEqual(by_id["forall-n-n-eq-n"]["problem_id"], "forall-n-n-eq-n")
        self.assertEqual(by_id["two-congruence-example"]["problem_id"], "two-congruence-example")


        with urlopen(self.base + "/api/case-context?case_id=nat-add-assoc", timeout=15) as response:
            nat = json.loads(response.read())
        with urlopen(self.base + "/api/case-context?case_id=bootstrap-dossier-0000", timeout=15) as response:
            bootstrap = json.loads(response.read())
        with urlopen(self.base + "/api/case-context?case_id=forall-n-n-eq-n", timeout=15) as response:
            reflexive = json.loads(response.read())
        with urlopen(self.base + "/api/case-context?case_id=two-congruence-example", timeout=15) as response:
            congruence = json.loads(response.read())
        campaign_contexts = {}
        for campaign_id in ("campaign-l1-2", "campaign-l5-1", "campaign-l5-4"):
            with urlopen(self.base + "/api/case-context?case_id=" + campaign_id, timeout=15) as response:
                campaign_contexts[campaign_id] = json.loads(response.read())
        for context in (nat, bootstrap, reflexive, congruence, *campaign_contexts.values()):
            self.assertEqual(context["case_revision_sha256"], _case_context_revision_sha256(context))
        self.assertEqual(campaign_contexts["campaign-l1-2"]["selected_run"]["run_id"], "campaign-l1-2-list-mem-pair-20261027-r1")
        self.assertEqual(campaign_contexts["campaign-l1-2"]["selected_run"]["attempt_status"], "PROOF_FOUND")
        self.assertEqual(campaign_contexts["campaign-l5-4"]["selected_run"]["run_id"], "campaign-l5-4-finite-abelian-fourier-20261027-r1")
        self.assertEqual(campaign_contexts["campaign-l5-4"]["selected_run"]["attempt_status"], "SEARCH_ERROR")
        self.assertTrue(campaign_contexts["campaign-l5-4"]["selected_run"]["actual_search"])
        self.assertFalse(campaign_contexts["campaign-l5-4"]["delivery_ready"])
        self.assertFalse(campaign_contexts["campaign-l5-1"]["source_allows_provider_input"])
        self.assertEqual(campaign_contexts["campaign-l5-1"]["source_provider_input_status"], "PROHIBITED_BY_PINNED_SOURCE")
        self.assertIsNone(campaign_contexts["campaign-l1-2"]["source_allows_provider_input"])
        self.assertEqual(campaign_contexts["campaign-l1-2"]["source_provider_input_status"], "REQUIRES_SEPARATE_EXACT_CLEARANCE")
        congruence_dossier = next(source for source in congruence["sources"] if source["label"] == "Current unsigned M8 dossier")
        self.assertIn(congruence_dossier["path"], self.allowlist)
        with urlopen(self.base + "/" + congruence_dossier["path"], timeout=5) as response:
            dossier_bytes = response.read()
        self.assertEqual(hashlib.sha256(dossier_bytes).hexdigest(), congruence_dossier["sha256"])

        self.assertEqual(nat["selected_run"]["run_id"], "r0b-solve-local-control-20261023-r3")
        self.assertEqual(nat["metrics"]["state"], "EXECUTED_PASS")
        self.assertEqual(bootstrap["selected_run"]["run_id"], by_id["bootstrap-dossier-0000"]["selected_run_id"])
        self.assertEqual(bootstrap["metrics"]["state"], "EXECUTED_PASS")
        self.assertEqual(bootstrap["metrics"]["metrics"]["core_expr_nodes"], 1175)
        self.assertEqual(bootstrap["metrics"]["metrics"]["core_expr_depth"], 37)
        self.assertTrue(bootstrap["metrics"]["source_matches_selected_m4_generated_source"])
        self.assertEqual(bootstrap["metrics"]["source_sha256"], bootstrap["selected_run"]["generated_source_sha256"])
        self.assertIn("not a proof-improvement judgment", bootstrap["metrics"]["scope_note"])
        self.assertEqual(bootstrap["review_packet"]["proof"]["structure_metrics"]["receipt_sha256"], bootstrap["metrics"]["receipt_sha256"])
        self.assertEqual(bootstrap["review_packet"]["content_bindings"]["m6_metrics_receipt_sha256"], bootstrap["metrics"]["receipt_sha256"])
        self.assertEqual(bootstrap["gates"], {"V1": "PASSED", "V2": "PASSED", "V3": "PENDING", "V4": "PENDING", "V5": "PENDING", "V6": "PENDING", "V7": "PENDING"})
        self.assertEqual(bootstrap["statement_audit"]["status"], "NOT_PASSED")
        self.assertEqual(bootstrap["original_source"]["declaration_name"], "List.mem_pair")
        self.assertEqual(bootstrap["original_source"]["revision"], "0df444a360eaa60ab8c11dca51a86af692955474")
        self.assertEqual(bootstrap["original_source"]["declaration_type_text"], "a ∈ [b, c] ↔ a = b ∨ a = c")
        self.assertNotIn(":= by", bootstrap["original_source"]["declaration_type_text"])
        with urlopen(self.base + "/" + bootstrap["original_source"]["local_artifact_path"], timeout=5) as response:
            source_bytes = response.read()
        self.assertEqual(hashlib.sha256(source_bytes).hexdigest(), bootstrap["original_source"]["source_sha256"])
        self.assertEqual(nat["original_source"]["declaration_name"], "Nat.add_assoc")
        self.assertEqual(nat["original_source"]["declaration_type_text"], "∀ (n m k : Nat), (n + m) + k = n + (m + k)")
        self.assertEqual(nat["source_statement_comparison"]["status"], "TEXT_MATCH")
        self.assertEqual(nat["source_statement_comparison"]["semantic_review"], "NOT_PERFORMED")
        self.assertEqual(nat["expositor"]["state"], "CANDIDATE_ONLY_NOT_ACCEPTED_M7")
        self.assertEqual(nat["expositor"]["author_run_status"], "NOT_LINKED")
        self.assertEqual(nat["expositor"]["author_identity_status"], "UNVERIFIED")
        self.assertEqual(nat["expositor"]["origin"], "LOCAL_AUTHORED_DRAFT")
        self.assertEqual(nat["expositor"]["review_status"], "NOT_REVIEWED")
        self.assertEqual(nat["expositor"]["identity_status"], "UNVERIFIED")
        self.assertEqual(nat["expositor"]["gate_effect"], "NONE")
        self.assertIn("Five locally authored explanation drafts", nat["expositor"]["text"])
        self.assertEqual([item["tier"] for item in nat["expositor"]["tiers"]], ["HIGH_SCHOOL", "ASSOCIATE", "BACHELOR", "MASTER", "DOCTORATE"])
        self.assertTrue(all(all(item.get(field) for field in ("title", "purpose", "explanation", "example", "boundary")) for item in nat["expositor"]["tiers"]))
        self.assertFalse(nat["delivery_ready"])
        self.assertEqual(nat["dossier"]["readiness"], "NOT_READY")
        self.assertFalse(nat["dossier"]["signed"])
        nat_source_paths = {item["path"] for item in nat["sources"]}
        self.assertTrue({NAT_CASE_HANDOFF_PATH, NAT_CASE_CANDIDATE_PATH, NAT_CASE_DOSSIER_PATH, NAT_CASE_SOURCE_SNAPSHOT_PATH}.issubset(nat_source_paths))
        self.assertEqual(bootstrap["expositor"]["state"], "CANDIDATE_ONLY_NOT_ACCEPTED_M7")
        self.assertEqual([item["tier"] for item in bootstrap["expositor"]["tiers"]], ["HIGH_SCHOOL", "ASSOCIATE", "BACHELOR", "MASTER", "DOCTORATE"])
        self.assertTrue(all(item["evaluation_accepted"] is False for item in bootstrap["expositor"]["tiers"]))
        self.assertNotEqual(nat["problem_id"], bootstrap["problem_id"])
        self.assertEqual(reflexive["selected_run"]["run_id"], "proofdesk-neutral-forall-eq-20261024-r2")
        self.assertEqual(reflexive["selected_run"]["status"], "PASSED")
        self.assertTrue(reflexive["selected_run"]["kernel_passed"])
        self.assertTrue(reflexive["selected_run"]["axioms_passed"])
        self.assertEqual(reflexive["case_provider_call_count"], 6)
        self.assertEqual(reflexive["case_cost_micros"], 306)
        self.assertEqual(reflexive["provider_accounting"]["global_cost_micros"], 7091)
        self.assertEqual(reflexive["explanation"]["state"], "LOCAL_EXPLANATORY_NOTE_NOT_REVIEWED_M7")
        self.assertEqual(len([item for item in reflexive["attempt_events"] if item["event_type"] == "PROVIDER_ATTEMPT"]), 6)
        replay_events = [item for item in reflexive["attempt_events"] if item["event_type"] == "SAVED_PROOF_REPLAY"]
        self.assertEqual(len(replay_events), 1)
        self.assertEqual(replay_events[0]["cost_micros"], 0)
        self.assertEqual(replay_events[0]["original_failure_class"], "verification")

        for query in (
            "/api/case-context?case_id=unknown-case",
            "/api/case-context?case_id=bootstrap-dossier-0000&run_id=nat-add-assoc",
            "/api/case-context?case_id=forall-n-n-eq-n&run_id=missing-run",
        ):
            with self.subTest(query=query), self.assertRaises(HTTPError) as caught:
                urlopen(self.base + query, timeout=5)
            self.assertEqual(caught.exception.code, 409)

    def test_prime_model_case_is_in_case_library_with_separate_prepared_context(self) -> None:
        selected = {"run_id": "saved-prime-run", "status": "COMPLETED"}
        context = {
            "claim_class": "EXPERIMENTAL_KNOWN_RESULT_REPLAY",
            "case_id": "hero-prime-divisibility-r1",
            "problem_id": "hero-prime-divisibility-r1",
            "title": "Prime divisibility in a square",
            "selected_run": selected,
            "runs": [selected],
            "dossier_status": "EXPERIMENTAL_REVIEW_PENDING",
            "delivery_ready": False,
            "saved_run_linkage": {"status": "VERIFIED_AFTER_DISPATCH"},
            "provider_context": {"sha256": "1" * 64, "retrieval_count": 0},
            "prepared_provider_context": {
                "state": "PREPARED_NOT_SENT", "context_sha256": "2" * 64,
                "research_reference_count": 3, "provider_calls_sent": 0,
            },
            "sources": [{"path": "data/local/verification/saved-run.json", "sha256": "3" * 64}],
        }
        with patch("serve_ui_preview._prime_model_case_context", return_value=context):
            entry = serve_ui_preview._prime_model_library_entry(PREVIEW_ROOT, object())
            library = serve_ui_preview._append_prime_model_library_entry(
                {"records": [{"case_id": "hero-prime-divisibility-r1", "state": "STALE_PORTABLE_SUMMARY"}]},
                PREVIEW_ROOT,
                object(),
            )
            detail = serve_ui_preview._local_library_item(PREVIEW_ROOT, "hero-prime-divisibility-r1", object())
        self.assertEqual(entry["selected_run_id"], "saved-prime-run")
        self.assertFalse(entry["delivery_ready"])
        self.assertEqual(entry["historical_provider_context"]["retrieval_count"], 0)
        self.assertEqual(entry["prepared_provider_context"]["state"], "PREPARED_NOT_SENT")
        self.assertEqual(library["records"][0]["selected_run_id"], "saved-prime-run", "a live exact reopen replaces a stale portable summary")
        self.assertEqual(detail["saved_run_linkage"]["status"], "VERIFIED_AFTER_DISPATCH")
        self.assertEqual(detail["provider_context"]["retrieval_count"], 0)
        self.assertEqual(detail["prepared_provider_context"]["research_reference_count"], 3)
        self.assertEqual(detail["prepared_provider_context"]["provider_calls_sent"], 0)

    def test_case_library_reopens_saved_counterexample(self) -> None:
        with urlopen(self.base + "/api/library-item?item_id=hero-composite-counterexample-r1", timeout=10) as response:
            context = json.loads(response.read())
        self.assertEqual(context["case_id"], "hero-composite-counterexample-r1")
        self.assertEqual(context["record_type"], "executable_case")
        self.assertEqual(context["selected_run"]["status"], "COUNTEREXAMPLE_CHECKED")
        self.assertEqual(context["counterexample"]["witness"], 2)
        self.assertEqual(context["case_provider_call_count"], 0)
        self.assertFalse(context["delivery_ready"])
        self.assertEqual(context["domain_assessment"], "UNASSESSED")

    def test_case_context_m6_evidence_routes_are_exact_hash_bound_files(self) -> None:
        with urlopen(self.base + "/api/case-context?case_id=bootstrap-dossier-0000", timeout=15) as response:
            context = json.loads(response.read())
        source_keys = [
            (source["path"], source.get("sha256", "<unhashed>").lower())
            for source in context["sources"]
        ]
        self.assertEqual(len(source_keys), len(set(source_keys)), "the Bootstrap case source bundle is unique by path and digest")
        sources = {source["path"]: source for source in context["sources"]}
        for route in (BOOTSTRAP_M6_METRICS_PATH, BOOTSTRAP_M6_RUN_PATH, BOOTSTRAP_M6_REQUEST_PATH, BOOTSTRAP_M6_SNAPSHOT_PATH):
            with self.subTest(route=route):
                expected_sha = BOOTSTRAP_FILE_PINS[route]
                self.assertEqual(sources[route]["sha256"], expected_sha)
                self.assertIn(route, self.allowlist)
                with urlopen(self.base + "/" + route, timeout=5) as response:
                    evidence_bytes = response.read()
                self.assertEqual(hashlib.sha256(evidence_bytes).hexdigest(), expected_sha)

    def test_case_source_reader_rejects_wrong_case_problem_and_source(self) -> None:
        root = Path(__file__).resolve().parent.parent
        bootstrap_problem, bootstrap_source, _ = CASE_SOURCE_BINDINGS["bootstrap-dossier-0000"]
        with self.assertRaisesRegex(ValueError, "does not belong"):
            _read_case_source_view(root, "bootstrap-dossier-0000", "nat-add-assoc", bootstrap_source)
        with self.assertRaisesRegex(ValueError, "does not belong"):
            _read_case_source_view(root, "bootstrap-dossier-0000", bootstrap_problem, "lean4_nat_basic_v4331")

    def test_case_source_reader_rejects_changed_source_and_license_bytes(self) -> None:
        project_root = Path(__file__).resolve().parent.parent
        acquisition_path = project_root / CASE_SOURCE_ACQUISITION_PATH
        acquisition = json.loads(acquisition_path.read_text(encoding="utf-8"))
        record = next(item for item in acquisition["records"] if item["source_id"] == "mathlib_list_basic_v4331")
        for relative_path in (record["local_artifact_path"], record["local_license_path"]):
            with self.subTest(path=relative_path), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for source_path in (CASE_SOURCE_ACQUISITION_PATH, record["local_artifact_path"], record["local_license_path"]):
                    source = project_root / source_path
                    target = root / source_path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
                changed = root / relative_path
                changed.write_bytes(changed.read_bytes() + b"\nchanged-after-acquisition\n")
                expected = "source-file bytes" if relative_path == record["local_artifact_path"] else "license bytes"
                with self.assertRaisesRegex(ValueError, expected):
                    _read_case_source_view(root, "bootstrap-dossier-0000", "mathlib_list_mem_pair_v4331", "mathlib_list_basic_v4331")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for source_path in (CASE_SOURCE_ACQUISITION_PATH, record["local_license_path"]):
                source = project_root / source_path
                target = root / source_path
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            with self.assertRaisesRegex(ValueError, "unavailable or outside"):
                _read_case_source_view(root, "bootstrap-dossier-0000", "mathlib_list_mem_pair_v4331", "mathlib_list_basic_v4331")

    def test_bootstrap_historical_m4_run_reopens_without_misattributed_m6(self) -> None:
        older_run_id = "bootstrap0000-m4-lean-9427d358eaec5f0818668d9d8b314145"
        try:
            with urlopen(self.base + "/api/case-context?case_id=bootstrap-dossier-0000&run_id=" + older_run_id, timeout=15) as response:
                historical = json.loads(response.read())
        except HTTPError as error:
            self.fail("historical Bootstrap run failed to reopen: " + error.read().decode("utf-8", errors="replace"))
        self.assertEqual(historical["selected_run"]["run_id"], older_run_id)
        self.assertEqual(historical["selected_run"]["status"], "PASSED")
        self.assertEqual(historical["metrics"]["state"], "NOT_LINKED")
        self.assertFalse(historical["metrics"]["source_matches_selected_m4_generated_source"])
        self.assertIsNone(historical["metrics"]["metrics"])
        self.assertIn("different generated source", historical["metrics"]["reason"])
        self.assertEqual(historical["review_packet"]["proof"]["structure_metrics"]["state"], "NOT_LINKED")
        self.assertIsNone(historical["review_packet"]["content_bindings"]["m6_metrics_receipt_sha256"])
        self.assertEqual(len(historical["review_packet"]["expositions"]), 5)

        with urlopen(self.base + "/api/case-context?case_id=bootstrap-dossier-0000", timeout=15) as response:
            latest = json.loads(response.read())
        self.assertEqual(latest["metrics"]["state"], "EXECUTED_PASS")
        self.assertEqual(latest["review_packet"]["content_bindings"]["m6_metrics_receipt_sha256"], latest["metrics"]["receipt_sha256"])

        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        self.assertIn(b'M6 is not linked to this selected proof:', page)
        self.assertNotIn(b"No proof-structure measurements are linked to this list-membership dossier", page)

    def test_bootstrap_m6_still_rejects_a_receipt_claiming_a_mismatched_axiom_link(self) -> None:
        context = _load_bootstrap_case(PREVIEW_ROOT)
        selected = dict(context["selected_run"])
        selected["observed_axioms"] = ["Nat.sorry"]
        records = {
            path: _read_pinned_json(PREVIEW_ROOT, path, BOOTSTRAP_FILE_PINS[path])[0]
            for path in (
                BOOTSTRAP_M6_METRICS_PATH,
                BOOTSTRAP_M6_RUN_PATH,
                BOOTSTRAP_M6_REQUEST_PATH,
                BOOTSTRAP_M6_SNAPSHOT_PATH,
            )
        }
        with self.assertRaisesRegex(ValueError, "axiom observation differs"):
            _bootstrap_m6_metrics(PREVIEW_ROOT, records, selected)

    def test_bootstrap_m0_source_link_rejects_catalog_dossier_disagreement(self) -> None:
        root = Path(__file__).resolve().parent.parent
        dossier = json.loads((root / "data/local/staging/bootstrap-dossier-0000/dossier-revision-v5.json").read_text(encoding="utf-8"))
        dossier["sources"][0]["metadata"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "M0 source identity"):
            _bootstrap_m0_catalog(root, dossier, dossier["problem"])

    def test_case_workspace_summary_is_bound_to_exact_case_identity(self) -> None:
        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        for required in (
            b'context.case_id==="nat-add-assoc"',
            b"Natural-number addition is associative. The saved proof passed the formal proof checker and axiom audit for this exact statement.",
            "Dossier not ready · unsigned".encode("utf-8"),
            b'context.case_id==="bootstrap-dossier-0000"',
            b"This dossier checks the evidence workflow against a known list-membership result.",
            b"This is a known-result calibration case, not evidence of broad research-solving ability.",
            b"No independent proof-quality rating or accepted explanation is linked to this case.",
            b'if(panel){panel.replaceChildren();',
            b"No mathematical result is presented because the exact case context did not reopen.",
        ):
            with self.subTest(required=required):
                self.assertIn(required, page)

    def test_case_library_is_derived_from_reconciled_pair_registry(self) -> None:
        with urlopen(self.base + "/api/library", timeout=8) as response:
            library = json.loads(response.read())
        self.assertEqual(library["schema_version"], "mathcase-case-library-v1")
        self.assertEqual(library["pair_bank"]["status"], "RECONCILED_60_OF_60")
        self.assertEqual(library["pair_bank"]["baseline_pairs"], 36)
        self.assertEqual(library["pair_bank"]["accepted_delta_events"], 24)
        self.assertEqual(library["pair_bank"]["individually_indexed_baseline_items"], 0)
        self.assertEqual(library["pair_bank"]["pair_detail_records_reopened"], 6)
        self.assertEqual(library["pair_bank"]["pair_detail_records_event_only"], 18)
        self.assertEqual(library["pair_bank"]["pair_detail_records_incomplete"], 0)
        self.assertEqual(
            library["pair_bank"]["pair_detail_records_reopened"]
            + library["pair_bank"]["pair_detail_records_event_only"]
            + library["pair_bank"]["pair_detail_records_incomplete"],
            library["pair_bank"]["accepted_delta_events"],
        )
        records = {item["item_id"]: item for item in library["records"]}
        self.assertIn("nat-add-assoc", records)
        self.assertIn("bootstrap-dossier-0000", records)
        pair_id = "mathlib_mathlib_algebra_algebra_unitization_unitization_alghom_ext_human_refactor_v4331_20261022_0226"
        self.assertIn(pair_id, records)
        self.assertEqual(records[pair_id]["record_type"], "proof_pair")
        self.assertEqual(records[pair_id]["detail_state"], "REOPENED_TYPED_EVIDENCE")
        self.assertEqual(records[pair_id]["domain_assessment"], "UNASSESSED")

        with urlopen(self.base + "/api/library-item?item_id=" + pair_id, timeout=8) as response:
            item = json.loads(response.read())
        self.assertEqual(item["detail_state"], "REOPENED_TYPED_EVIDENCE")
        self.assertEqual(item["title"], "Unitization.algHom_ext'")
        self.assertEqual(item["detail"]["statement_state"], "BOUND_IN_TASTE_LABEL")
        self.assertEqual(item["detail"]["human_rating_status"], "NOT_RATED")
        self.assertEqual(item["detail"]["claim_boundary"], "LEVEL_0_TAGGING_ONLY_NOT_HUMAN_TASTE_OR_MODEL_CAPABILITY")
        self.assertEqual(len(item["detail"]["sources"]), 7)
        self.assertEqual(set(item["detail"]["proofs"]), {"before", "after"})
        self.assertEqual(item["detail"]["rights"]["license"], "Apache-2.0")

    def test_unavailable_nat_case_does_not_hide_bootstrap_or_pair_library(self) -> None:
        real_context = _current_case_context

        def context_with_nat_failure(root: Path, case_id: str, run_id: str | None = None) -> dict[str, object]:
            if case_id == "nat-add-assoc":
                raise ValueError("fixture: Nat M4 proof linkage did not reopen")
            return real_context(root, case_id, run_id)

        with patch("serve_ui_preview._current_case_context", side_effect=context_with_nat_failure):
            with urlopen(self.base + "/api/cases", timeout=5) as response:
                catalog = json.loads(response.read())
            case_ids = [item["case_id"] for item in catalog["cases"]]
            self.assertIn("bootstrap-dossier-0000", case_ids)
            self.assertIn("forall-n-n-eq-n", case_ids)
            self.assertIn("two-congruence-example", case_ids)
            self.assertIn("campaign-l1-1", case_ids)
            self.assertIn("campaign-l1-2", case_ids)
            self.assertNotIn("nat-add-assoc", case_ids)
            unavailable_by_id = {item["case_id"]: item for item in catalog["unavailable_cases"]}
            self.assertEqual(unavailable_by_id["nat-add-assoc"], {
                "case_id": "nat-add-assoc",
                "state": "UNAVAILABLE",
                "reason": "fixture: Nat M4 proof linkage did not reopen",
            })

            with urlopen(self.base + "/api/library", timeout=8) as response:
                library = json.loads(response.read())

        records = {item["item_id"]: item for item in library["records"]}
        self.assertEqual(records["nat-add-assoc"]["state"], "UNAVAILABLE")
        self.assertEqual(records["nat-add-assoc"]["availability_error"], "fixture: Nat M4 proof linkage did not reopen")
        self.assertFalse(records["nat-add-assoc"]["delivery_ready"])
        self.assertNotIn("selected_run_id", records["nat-add-assoc"], "unavailable case must not carry a stale selected-run claim")
        self.assertEqual(records["bootstrap-dossier-0000"]["title"], "Mathlib lemma List.mem_pair")
        self.assertEqual(records["forall-n-n-eq-n"]["title"], "Reflexive natural-number equality")
        pair_id = "mathlib_mathlib_algebra_algebra_unitization_unitization_alghom_ext_human_refactor_v4331_20261022_0226"
        self.assertIn(pair_id, records, "the failed Nat case must not suppress independently read pair records")
        self.assertEqual(library["pair_bank"]["reconciled_pairs"], 60)

    def test_case_library_item_lookup_fails_closed_for_unindexed_ids(self) -> None:
        for query in (
            "/api/library-item?item_id=missing-item",
            "/api/library-item?item_id=..%2Fowner-notes.jsonl",
        ):
            with self.subTest(query=query), self.assertRaises(HTTPError) as caught:
                urlopen(self.base + query, timeout=5)
            self.assertEqual(caught.exception.code, 409)

    def test_run_bound_bootstrap_review_rejects_cross_case_and_wrong_run(self) -> None:
        with urlopen(self.base + "/api/case-context?case_id=bootstrap-dossier-0000", timeout=5) as response:
            context = json.loads(response.read())
        with urlopen(self.base + "/api/case-context?case_id=nat-add-assoc", timeout=15) as response:
            nat_context = json.loads(response.read())
        with urlopen(self.base + "/api/review-notes", timeout=5) as response:
            initial_store = json.loads(response.read())
        run_id = context["selected_run"]["run_id"]
        binding = context["review_bindings"]["statement"]

        def post(note_id: str, target: dict[str, object]):
            record = {
                "schema_version": "mathcase-owner-review-note-v3",
                "id": note_id,
                "created_at": "2026-10-23T12:00:00.000Z",
                "reviewer_label": "local test",
                "identity_status": "UNVERIFIED_SELF_DESCRIPTION",
                "feedback_type": "OBSERVATION",
                "body": "Synthetic test note only.",
                "target": target,
                "gate_effect": "NONE",
                "training_use": "NOT_AUTHORIZED",
            }
            request = Request(
                self.base + "/api/review-notes",
                data=json.dumps({"schema_version": "mathcase-local-review-submission-v1", "record": record}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            return urlopen(request, timeout=5)

        valid_target = {**binding, "run_id": run_id}
        with post("review-1700000000001-ba01", valid_target) as response:
            saved = json.loads(response.read())
        self.assertEqual(saved["record"]["target"]["run_id"], run_id)
        for note_id, kind in (
            ("review-1700000000005-ba05", "proof"),
            ("review-1700000000006-ba06", "draft_explanation"),
        ):
            target = {**context["review_bindings"][kind], "run_id": run_id}
            with post(note_id, target) as response:
                accepted = json.loads(response.read())
            self.assertEqual(accepted["record"]["target"]["kind"], kind)
            self.assertEqual(accepted["record"]["target"]["run_id"], run_id)
        wrong_run = {**valid_target, "run_id": nat_context["selected_run"]["run_id"]}
        with self.assertRaises(HTTPError) as caught:
            post("review-1700000000002-ba02", wrong_run)
        self.assertEqual(caught.exception.code, 409)
        cross_case = {**valid_target, "case_id": "nat-add-assoc"}
        with self.assertRaises(HTTPError) as caught:
            post("review-1700000000003-ba03", cross_case)
        self.assertEqual(caught.exception.code, 409)
        stale = {**valid_target, "evidence_revision_sha256": "0" * 64}
        with self.assertRaises(HTTPError) as caught:
            post("review-1700000000004-ba04", stale)
        self.assertEqual(caught.exception.code, 409)
        with urlopen(self.base + "/api/review-notes", timeout=5) as response:
            stored = json.loads(response.read())
        self.assertEqual(stored["record_count"], initial_store["record_count"] + 3)
        saved = next(record for record in stored["records"] if record["id"] == "review-1700000000001-ba01")
        self.assertEqual(saved["target"]["case_id"], "bootstrap-dossier-0000")

    def test_system_assurance_review_is_scoped_append_only_and_reopenable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store_path = Path(directory) / "system-assurance-reviews.jsonl"
            server = make_server(0, test_store_root=Path(directory), system_assurance_review_store_path=store_path)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            route = f"http://127.0.0.1:{server.server_port}/api/system-assurance-reviews"
            try:
                with urlopen(route, timeout=5) as response:
                    initial = json.loads(response.read())
                self.assertEqual(initial["schema_version"], "mathcase-system-assurance-review-store-v1")
                self.assertEqual(initial["record_count"], 0)

                def post(reviewed_components: dict[str, str]):
                    body = {
                        "schema_version": "mathcase-local-system-assurance-review-submission-v1",
                        "reviewed_components": reviewed_components,
                    }
                    request = Request(route, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
                    return urlopen(request, timeout=5)

                first_components = {"software": "a" * 64}
                with post(first_components) as response:
                    first = json.loads(response.read())
                self.assertEqual(first["record"]["scope_id"], SYSTEM_ASSURANCE_REVIEW_SCOPE_ID)
                self.assertEqual(first["record"]["scope_statement"], SYSTEM_ASSURANCE_REVIEW_SCOPE)
                self.assertEqual(first["record"]["identity_status"], "LOCAL_SELF_ATTESTATION_UNAUTHENTICATED")
                self.assertEqual(first["record"]["gate_effect"], "NONE")
                self.assertEqual(first["record"]["training_use"], "NOT_AUTHORIZED")

                second_components = {**first_components, "pair-bank": "b" * 64}
                with post(second_components) as response:
                    second = json.loads(response.read())
                self.assertNotEqual(first["store_head_sha256"], second["store_head_sha256"])
                with urlopen(route, timeout=5) as response:
                    reopened = json.loads(response.read())
                self.assertEqual(reopened["record_count"], 2)
                self.assertEqual(reopened["records"][0], first["record"], "the prior human review event remains preserved")
                self.assertEqual(reopened["records"][1], second["record"])
                self.assertEqual(reopened["store_head_sha256"], second["store_head_sha256"])

                for components in ({"unknown": "c" * 64}, {"software": "not-a-digest"}):
                    with self.subTest(components=components), self.assertRaises(HTTPError) as caught:
                        post(components)
                    self.assertEqual(caught.exception.code, 400)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_bootstrap_review_packet_is_exact_bound_draft_with_append_only_reopen(self) -> None:
        with urlopen(self.base + "/api/review-packet?case_id=bootstrap-dossier-0000", timeout=5) as response:
            view = json.loads(response.read())
        packet = view["packet"]
        self.assertEqual(view["schema_version"], "mathcase-review-packet-view-v1")
        self.assertEqual(packet["schema_version"], "mathcase-review-packet-v1")
        self.assertEqual(packet["status"], "DRAFT")
        self.assertEqual(packet["claim_class"], "BOOTSTRAP/CALIBRATION")
        self.assertEqual(packet["source_statement"]["locator"]["revision"], "0df444a360eaa60ab8c11dca51a86af692955474")
        self.assertFalse(packet["source_statement"]["locator"]["source_bytes_in_packet"])
        self.assertIn("reopened locally", packet["source_statement"]["locator"]["source_bytes_note"])
        self.assertEqual(packet["source_statement"]["statement_audit"]["status"], "NOT_PASSED")
        source_view = packet["source_statement"]["original_source"]
        self.assertEqual(source_view["source_id"], "mathlib_list_basic_v4331")
        self.assertEqual(source_view["local_artifact_path"], "data/local/source-cache/leanprover-community/mathlib4/0df444a360eaa60ab8c11dca51a86af692955474/Mathlib/Data/List/Basic.lean")
        self.assertEqual(source_view["declaration_line_start"], 73)
        self.assertEqual(source_view["declaration_header_text"], "lemma mem_pair {a b c : α} : a ∈ [b, c] ↔ a = b ∨ a = c := by")
        self.assertEqual(packet["content_bindings"]["original_source_sha256"], source_view["source_sha256"])
        self.assertEqual(packet["content_bindings"]["source_acquisition_receipt_sha256"], source_view["acquisition_receipt_sha256"])
        self.assertIn("no separate assumptions field", packet["source_statement"]["assumptions_note"])
        self.assertEqual(len(packet["expositions"]), 5)
        lineage = packet["proof_lineage"]
        self.assertTrue(lineage["same_statement_and_proof_bytes"])
        self.assertTrue(lineage["m6_metrics"]["source_matches_selected_m4_generated_source"])
        self.assertEqual(lineage["m6_metrics"]["receipt_sha256"], packet["content_bindings"]["m6_metrics_receipt_sha256"])
        self.assertEqual(packet["proof"]["structure_metrics"]["metrics"]["core_expr_nodes"], 1175)
        self.assertIn("not a proof-improvement judgment", packet["proof"]["structure_metrics"]["scope_note"])
        self.assertEqual(lineage["author_receipt"]["imports"], ["Init"])
        self.assertEqual(lineage["selected_m4_receipt"]["imports"], ["Mathlib.Data.Nat.Basic"])
        self.assertEqual(lineage["author_receipt"]["sha256"], "29f52fff66508e609a2256e157a243a69d845f6804a75a845364f9e315f2158e")
        self.assertEqual(packet["review_state"]["m7"], "BLOCKED · M7 explanation review needs fresh item-specific clearance and authenticated observations")
        self.assertIn("V3 statement-review scope", packet["review_state"]["review_scope"])
        self.assertIn("M7 is separate", packet["review_state"]["next_action"])

        def make_draft() -> dict[str, object]:
            return {
                "schema_version": "mathcase-review-packet-draft-v1",
                "id": "packet-draft-1700000000000-a1b2c3d4",
                "created_at": "2026-10-23T12:00:00.000Z",
                "status": "DRAFT",
                "case_id": packet["case_id"],
                "selected_run_id": packet["selected_run_id"],
                "packet_sha256": packet["packet_sha256"],
                "content_bindings": packet["content_bindings"],
                "reviewer_label": "synthetic local fixture",
                "identity_status": "UNVERIFIED_SELF_DESCRIPTION",
                "findings": [
                    {"question_id": question["id"], "answer": "UNSURE", "source_location": "fixture location", "note": "Synthetic draft only."}
                    for question in packet["review_questions"]
                ],
                "supersedes_draft_id": None,
                "gate_effect": "NONE",
                "training_use": "NOT_AUTHORIZED",
            }

        def post(record: dict[str, object], *, origin: str | None = None):
            headers = {"Content-Type": "application/json"}
            if origin is not None:
                headers["Origin"] = origin
            request = Request(
                self.base + "/api/review-packet-drafts",
                data=json.dumps({"schema_version": "mathcase-review-packet-draft-submission-v1", "record": record}).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            return urlopen(request, timeout=5)

        draft = make_draft()
        with post(draft) as response:
            saved = json.loads(response.read())
        self.assertFalse(saved["duplicate"])
        self.assertEqual(saved["gate_effect"], "NONE")
        self.assertEqual(saved["training_use"], "NOT_AUTHORIZED")
        with post(draft) as response:
            duplicate = json.loads(response.read())
        self.assertTrue(duplicate["duplicate"])

        with urlopen(self.base + "/api/review-packet?case_id=bootstrap-dossier-0000&run_id=" + packet["selected_run_id"], timeout=5) as response:
            reopened = json.loads(response.read())
        self.assertEqual(reopened["saved_draft"], draft)

        conflicting = {**draft, "findings": [*draft["findings"]]}
        conflicting["findings"][0] = {**conflicting["findings"][0], "note": "Conflicting reuse of same ID."}
        with self.assertRaises(HTTPError) as caught:
            post(conflicting)
        self.assertEqual(caught.exception.code, 409)

        stale = {**draft, "id": "packet-draft-1700000000001-a1b2c3d4", "packet_sha256": "0" * 64}
        with self.assertRaises(HTTPError) as caught:
            post(stale)
        self.assertEqual(caught.exception.code, 409)

        changed_content = {**draft, "id": "packet-draft-1700000000004-a1b2c3d4", "content_bindings": {**packet["content_bindings"], "proof_sha256": "0" * 64}}
        with self.assertRaises(HTTPError) as caught:
            post(changed_content)
        self.assertEqual(caught.exception.code, 409)

        wrong_run = {**draft, "id": "packet-draft-1700000000002-a1b2c3d4", "selected_run_id": "not-a-pinned-run"}
        with self.assertRaises(HTTPError) as caught:
            post(wrong_run)
        self.assertEqual(caught.exception.code, 409)

        cross_origin_body = json.dumps({"schema_version": "mathcase-review-packet-draft-submission-v1", "record": draft}).encode("utf-8")
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.putrequest("POST", "/api/review-packet-drafts")
            connection.putheader("Content-Type", "application/json")
            connection.putheader("Origin", "https://example.invalid")
            connection.putheader("Content-Length", str(len(cross_origin_body)))
            connection.endheaders()
            connection.send(cross_origin_body[:1])
            threading.Event().wait(0.025)
            connection.send(cross_origin_body[1:])
            response = connection.getresponse()
            self.assertEqual(response.status, 409)
            self.assertIn("cross-origin", response.read().decode("utf-8"))
        finally:
            connection.close()

        spoofed = {**draft, "id": "packet-draft-1700000000003-a1b2c3d4", "accepted": True}
        with self.assertRaises(HTTPError) as caught:
            post(spoofed)
        self.assertEqual(caught.exception.code, 400)

        context = _current_case_context(Path(__file__).resolve().parent.parent, "bootstrap-dossier-0000")
        dossier = json.loads((Path(__file__).resolve().parent.parent / "data/local/staging/bootstrap-dossier-0000/dossier-revision-v5.json").read_text(encoding="utf-8"))
        dossier["sources"] = []
        with self.assertRaisesRegex(ValueError, "M0 source locator"):
            _bootstrap_review_packet(Path(__file__).resolve().parent.parent, context, dossier)

        stale_source_binding = dict(context)
        stale_source_binding["original_source"] = {**context["original_source"], "source_sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "same M0 source bytes"):
            _bootstrap_review_packet(Path(__file__).resolve().parent.parent, stale_source_binding, json.loads((Path(__file__).resolve().parent.parent / "data/local/staging/bootstrap-dossier-0000/dossier-revision-v5.json").read_text(encoding="utf-8")))

    def test_review_packet_store_corruption_is_refused_without_rewrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review-packet-drafts.jsonl"
            corrupt = b"{malformed packet store row}\n"
            path.write_bytes(corrupt)
            with self.assertRaisesRegex(ValueError, "malformed line"):
                _read_review_packet_drafts(path)
            self.assertEqual(path.read_bytes(), corrupt)

    def test_bootstrap_review_packet_ui_keeps_draft_separate_from_gate_actions(self) -> None:
        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        for required in (
            b'id="bootstrap-review-packet"',
            b"Plain-language statement",
            b"Original source declaration",
            b"Formal statement",
            b"Statement fidelity check:",
            b"The statement fidelity check has not passed.",
            b"function appendOriginalSource(parent,source,includeLinks=true)",
            b"Five explanation levels",
            "Exact source and proof details · IDs and hashes".encode("utf-8"),
            b"Original source declaration and rights evidence",
            b"Full selected run ID",
            b"Separate pinned M6 run on the exact M4-generated source",
            b"bootstrap-review-mode",
            b"function reviewNoteCounts(notes,caseID)",
            b"reviewNoteScopeSummary(notes,selectedCaseID)",
            b"Save DRAFT packet",
            b"Statement and assumptions",
            b"Checked proof",
            b"Explanation tiers",
            b"Other concerns",
            b'legacyReviewForm.hidden=context.case_id==="bootstrap-dossier-0000"&&Boolean(context.review_packet)',
            b"reviewPacketContextIsCurrent",
            b"returnedRecordJSON!==stableReviewJson(record)",
            b"finally{if(isCurrent())setReviewPacketDraftControlsEnabled(true);}",
            b"reviewer identity",
            b"independent review",
            b"/api/review-packet-drafts",
            b"/api/capabilities",
            b"The preview server reports machine-local review routes available.",
            b"Local review tools available",
            b"preview-capability-probe:start",
            b"This page has saved-review features that the running preview does not provide",
            b'id="preview-compatibility-banner"',
            b"Machine saves are disabled",
            b'function reviewApiAvailable(){return isLoopbackPreview()&&previewCapabilityState.status==="ready";}',
            b'saveNote.disabled=isLoopbackPreview()&&state.status!=="ready"',
            b'const compatibilityAllowsWrite=!isLoopbackPreview()||previewCapabilityState.status==="ready"',
            "Machine review unavailable · preview needs restart".encode("utf-8"),
            b"supersedes_draft_id",
            b"UNVERIFIED_SELF_DESCRIPTION",
            b"NOT_AUTHORIZED",
        ):
            with self.subTest(required=required):
                self.assertIn(required, page)
        self.assertNotIn(b"Approve review packet", page)
        self.assertNotIn(b"Accept M7", page)

    def test_local_review_notes_bind_to_verified_inputs_without_authority(self) -> None:
        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        for required in (
            b"Review this record",
            b"mathcase-owner-review-note-v1",
            b"mathcase-owner-review-note-v3",
            b"case-select",
            b"run-select",
            b'id="review-boundary-note"',
            "Checked proof · list-membership case".encode("utf-8"),
            "Statement of list membership".encode("utf-8"),
            b"problem_statement_sha256",
            b"proof_sha256",
            b"evidence_revision_sha256",
            b"UNVERIFIED_SELF_DESCRIPTION",
            b'gate_effect:"NONE"',
            b'training_use:"NOT_AUTHORIZED"',
            b"Machine-local case record",
            b"Export notes",
            b"No independent explanation review is attached to this known-result case.",
        ):
            with self.subTest(required=required):
                self.assertIn(required, page)
        self.assertIn(b"localStorage.setItem(reviewStorageKey", page)
        self.assertIn(b"STALE \xc2\xb7 this target's evidence revision changed", page)

    def test_draft_explanation_feedback_is_exact_text_bound_and_not_m7(self) -> None:
        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        for required in (
            b'value="draft_explanation"',
            b'id="draft-explanation"',
            b"mathcase-owner-review-note-v2",
            b"exposition_sha256:kind===\"draft_explanation\"?expositionSHA:null",
            b"Existing explanation draft \xc2\xb7 author run unlinked",
            b"EXISTING DRAFT \xc2\xb7 AUTHOR RUN UNLINKED",
            b"author identity unverified",
            b"The explanation target is draft text, not an independent review.",
            b"Which Lean step, rewrite, or assumption should be checked?",
        ):
            with self.subTest(required=required):
                self.assertIn(required, page)
        self.assertIn(b"evidence_revision_sha256", page)
        self.assertIn(b"training_use:\"NOT_AUTHORIZED\"", page)
        self.assertIn(b"prompts={statement:", page)
        self.assertNotIn(b"The exact solver input is by intro; omega.", page)
        self.assertNotIn(b"data-parent-proof-sha256", page)
        self.assertNotIn(b"data-parent-run-id", page)

    def test_tiered_explanation_bundle_is_bound_to_the_exact_omega_proof(self) -> None:
        bindings = _current_review_bindings()
        context = _current_case_context(Path(__file__).resolve().parent.parent, "nat-add-assoc")
        self.assertEqual(bindings["draft_explanation"]["proof_sha256"], "25a4376e9cf1f423de2ae27137035614b2019cc7f3b0066e8cf0a1ecaf9155b1")
        self.assertEqual(context["expositor"]["parent_proof_sha256"], bindings["draft_explanation"]["proof_sha256"])
        self.assertEqual(context["expositor"]["parent_run_id"], context["selected_run"]["run_id"])
        self.assertEqual(context["expositor"]["exposition_sha256"], bindings["draft_explanation"]["exposition_sha256"])
        self.assertEqual(context["expositor"]["origin"], "LOCAL_AUTHORED_DRAFT")
        self.assertEqual(context["expositor"]["review_status"], "NOT_REVIEWED")
        self.assertEqual(context["expositor"]["gate_effect"], "NONE")
        self.assertEqual(context["expositor"]["candidate_artifact_path"], NAT_CASE_CANDIDATE_PATH)
        self.assertEqual(context["expositor"]["candidate_artifact_sha256"], bindings["draft_explanation"]["exposition_sha256"])
        self.assertEqual([item["tier"] for item in context["expositor"]["tiers"]], ["HIGH_SCHOOL", "ASSOCIATE", "BACHELOR", "MASTER", "DOCTORATE"])
        self.assertIn("not this induction script", context["expositor"]["tiers"][3]["boundary"])
        self.assertIn("Bare `intro` introduces only the first quantified variable", context["expositor"]["tiers"][4]["explanation"])
        self.assertNotIn("exposes n, m, and k", context["expositor"]["tiers"][4]["explanation"])
        self.assertIn("internal derivation steps chosen by omega are not shown", context["expositor"]["tiers"][4]["boundary"])
        self.assertEqual(context["dossier"]["sha256"], Path(context["dossier"]["path"]).stem)
        self.assertFalse(context["dossier"]["signed"])
        self.assertFalse(context["delivery_ready"])

    def test_nat_candidate_handoff_refuses_tampered_candidate_artifact(self) -> None:
        project_root = Path(__file__).resolve().parent.parent
        audit = json.loads((project_root / REVIEW_AUDIT_PATH).read_text(encoding="utf-8"))
        refs = {item["path"]: item["sha256"] for item in audit["artifact_refs"]}
        required_paths = {
            NAT_CASE_HANDOFF_PATH,
            NAT_CASE_CANDIDATE_PATH,
            NAT_CASE_DOSSIER_PATH,
            NAT_CASE_SOURCE_SNAPSHOT_PATH,
            audit["m4"]["lean_receipt_path"],
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative_path in required_paths:
                source = project_root / relative_path
                target = root / relative_path
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            candidate_path = root / NAT_CASE_CANDIDATE_PATH
            candidate_path.write_bytes(candidate_path.read_bytes() + b"\nchanged after pin\n")
            with patch("serve_ui_preview.ROOT", root):
                with self.assertRaisesRegex(ValueError, "tiered explanation draft digest does not match its bytes"):
                    _read_nat_case_handoff(root, audit["problem"], audit["m4"], audit["m6"], refs)

    def test_case_review_store_validates_append_and_survives_preview_restart(self) -> None:
        production_stores_before = _production_mutable_store_snapshot()
        binding = _current_review_bindings()["proof"]
        record = {
            "schema_version": "mathcase-owner-review-note-v1",
            "id": "review-1700000000000-deadbeef",
            "created_at": "2026-10-23T12:00:00.000Z",
            "reviewer_label": "local test",
            "identity_status": "UNVERIFIED_SELF_DESCRIPTION",
            "feedback_type": "OBSERVATION",
            "body": "Test note; not review evidence.",
            "target": binding,
            "gate_effect": "NONE",
            "training_use": "NOT_AUTHORIZED",
        }

        def post(value: dict[str, object], *, origin: str | None = None):
            headers = {"Content-Type": "application/json"}
            if origin is not None:
                headers["Origin"] = origin
            request = Request(
                self.base + "/api/review-notes",
                data=json.dumps({"schema_version": "mathcase-local-review-submission-v1", "record": value}).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            return urlopen(request, timeout=5)

        with urlopen(self.base + "/api/review-notes", timeout=5) as response:
            empty = json.loads(response.read())
        self.assertEqual(empty["records"], [])
        with post(record, origin=self.base) as response:
            saved = json.loads(response.read())
        self.assertFalse(saved["duplicate"])
        self.assertEqual(saved["record"], record)
        self.assertEqual(len(saved["records"]), 1)

        with post(record) as response:
            duplicate = json.loads(response.read())
        self.assertTrue(duplicate["duplicate"])
        conflicting = {**record, "body": "Different bytes with the same ID."}
        with self.assertRaises(HTTPError) as caught:
            post(conflicting)
        self.assertEqual(caught.exception.code, 409)

        stale = {**record, "target": {**binding, "evidence_revision_sha256": "0" * 64}}
        with self.assertRaises(HTTPError) as caught:
            post(stale)
        self.assertEqual(caught.exception.code, 409)
        invalid_case = {**record, "target": {**binding, "case_id": "../../outside"}}
        with self.assertRaises(HTTPError) as caught:
            post(invalid_case)
        self.assertEqual(caught.exception.code, 400)
        with self.assertRaises(HTTPError) as caught:
            post(record, origin="https://example.invalid")
        self.assertEqual(caught.exception.code, 409)

        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.server = make_server(
            0,
            test_store_root=self.test_store_root,
            test_allowlist=type(self).allowlist,
            review_store_path=self.store_path,
            review_packet_draft_store_path=self.packet_store_path,
            system_assurance_review_store_path=self.system_assurance_store_path,
            problem_queue=self.queue_service,
            statement_review_response_store_path=self.statement_review_response_store_path,
            statement_review_response_disposition_store_path=self.statement_review_response_disposition_store_path,
            local_computation_review_store_path=self.local_computation_review_store_path,
            proof_companion_review_store_path=self.proof_companion_review_store_path,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        with urlopen(self.base + "/api/review-notes", timeout=5) as response:
            restored = json.loads(response.read())
        self.assertEqual(restored["records"], [record])
        self.assertEqual(restored["record_count"], 1)
        self.assertEqual(_production_mutable_store_snapshot(), production_stores_before,
                         "a preview test server restart must not write any production mutable store")

    def test_note_import_is_local_validated_append_only_and_idempotent(self) -> None:
        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        for required in (
            b'id="import-review-notes"',
            b'id="review-note-file"',
            b"file.size>8*1024*1024",
            b'mathcase-owner-review-export-v1',
            b"areReviewNotesSupported(payload.records)",
            b"Import refused: a note ID conflicts with a different saved record.",
            b"exact duplicate(s)",
            b"window.localStorage.setItem(reviewStorageKey,JSON.stringify(current.concat(additions)))",
            b"file.text()",
        ):
            with self.subTest(required=required):
                self.assertIn(required, page)
        self.assertNotIn(b"fetch(", page[page.find(b"async function importReviewNotes"):page.find(b"document.getElementById(\"review-form\").addEventListener")])

    def test_live_status_accepts_current_qualification_receipt_shape(self) -> None:
        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        self.assertIn(b"qualification-run-receipt(?:-r\\d+)?", page)
        self.assertIn(b"signer_preflight_matched_all_exclusions===true", page)
        self.assertIn(b"q.signer_preflight?.matched_exactly===true", page)

    def test_exact_status_inputs_are_allowlisted(self) -> None:
        self.assertTrue(EXTRA_ROUTES.issubset(self.allowlist))
        self.assertTrue({
            "data/local/verification/hero-prime-auto-context-20261028-r1/provider-context-preview-v3.json",
            "data/local/verification/hero-prime-auto-context-20261028-r1/automatic-context-preview-receipt.json",
        }.issubset(self.allowlist))
        self.assertTrue({
            "proofs/first-rung/evidence/two-congruence-parent-r1/parent-dossier.json",
            "proofs/first-rung/evidence/two-congruence-parent-r1/parent-arithmetic-artifact.json",
            "proofs/first-rung/MathCaseCongruenceFamily.lean",
            "proofs/first-rung/MathCaseGeneralizedCRT.lean",
            "proofs/first-rung/evidence/generalized-crt-r1/lean-output.txt",
            "proofs/first-rung/evidence/generalized-crt-r3/attempt.json",
            "proofs/first-rung/evidence/generalized-crt-r3/lean-output.txt",
            "proofs/first-rung/evidence/generalized-crt-r4/attempt.json",
            "proofs/first-rung/evidence/generalized-crt-r4/source.lean",
            "proofs/first-rung/evidence/generalized-crt-r4/lean-output.txt",
            "proofs/first-rung/evidence/generalized-crt-r5/attempt.json",
            "proofs/first-rung/evidence/generalized-crt-r5/source.lean",
            "proofs/first-rung/evidence/generalized-crt-r5/lean-output.txt",
            "proofs/first-rung/evidence/generalized-crt-r6/attempt.json",
            "proofs/first-rung/evidence/generalized-crt-r6/source.lean",
            "proofs/first-rung/evidence/generalized-crt-r6/lean-output.txt",
            "proofs/first-rung/evidence/generalized-crt-r7/attempt.json",
            "proofs/first-rung/evidence/generalized-crt-r7/source.lean",
            "proofs/first-rung/evidence/generalized-crt-r7/lean-output.txt",
            "proofs/first-rung/evidence/generalized-crt-r8/attempt.json",
            "proofs/first-rung/evidence/generalized-crt-r8/source.lean",
            "proofs/first-rung/evidence/generalized-crt-r8/lean-output.txt",
        }.issubset(self.allowlist))

        for relative_path, expected_sha256 in {
            # The only committed bytes of this record since it was added in 76ca14c.
            "proofs/first-rung/evidence/two-congruence-parent-r1/parent-dossier.json": "02b0ac54c69a84dd35206d5265362863e85d76b47e507d6083770abbcdc2528c",
            "proofs/first-rung/evidence/two-congruence-parent-r1/parent-arithmetic-artifact.json": "2dc3dfd9bd0fbfc4a6b9ea92464674f7fa4cf1e03a16aaf2779aabe64fa8f157",
        }.items():
            with self.subTest(relative_path=relative_path):
                self.assertEqual(
                    hashlib.sha256((PREVIEW_ROOT / relative_path).read_bytes()).hexdigest(),
                    expected_sha256,
                )
        self.assertTrue({
            "data/local/verification/goal-continuation-2026-10-24/m3-seed-assurance-r9-r2/seed-assurance-audit.json",
            "data/local/verification/goal-continuation-2026-10-24/m3-seed-assurance-r9-r2/report.md",
            "data/local/verification/goal-continuation-2026-10-24/m3-seed-assurance-r9-r2/run-receipt.json",
            "data/local/staging/full-envelope-taxonomy-r11-r12-20261024/coverage-report.json",
            "data/local/verification/goal-continuation-2026-10-22/m3-heldout-freeze-package-r15/freeze-package.json",
            "data/local/verification/goal-continuation-2026-10-22/m3-heldout-freeze-package-r16-r2/freeze-package.json",
            "data/local/verification/goal-continuation-2026-10-22/m3-heldout-freeze-package-r16-r2/OWNER_REVIEW.md",
            "data/local/verification/goal-continuation-2026-10-22/m3-heldout-freeze-package-r16-r2/package-run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-22/m3-heldout-freeze-package-r16-r2/seed-assurance/seed-assurance-audit.json",
            "data/local/verification/goal-continuation-2026-10-24/m3-heldout-freeze-package-r17-r2/freeze-package.json",
            "data/local/verification/goal-continuation-2026-10-24/m3-heldout-freeze-package-r17-r2/OWNER_REVIEW.md",
            "data/local/verification/goal-continuation-2026-10-24/m3-heldout-freeze-package-r17-r2/package-run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-24/m3-heldout-freeze-package-r17-r2/seed-assurance/seed-assurance-audit.json",
            "data/local/verification/goal-continuation-2026-10-23/current-tree-qualification-r12-20261023/qualification-run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/current-tree-qualification-r12-20261023/source-snapshot-after.tsv",
            "data/local/verification/goal-continuation-2026-10-23/current-tree-qualification-r34-20261023/qualification-run-receipt-r2.json",
            "data/local/verification/goal-continuation-2026-10-23/m4-r0b-e2e-snapshot-r1/e2e-run-r5/receipts/lean-e145e8f033aa8d30bf01aeca99188429.json",
            "data/local/verification/goal-continuation-2026-10-23/solve-local-r0b-control-r3/m4-m6-evidence-link-audit-r1.json",
            "data/local/verification/goal-continuation-2026-10-23/solve-local-r0b-control-r3/stdout.json",
            "data/local/verification/goal-continuation-2026-10-23/solve-local-r0b-control-r3/problem.json",
            "data/local/verification/goal-continuation-2026-10-23/solve-local-r0b-control-r3/launch-summary.json",
            "data/local/verification/goal-continuation-2026-10-23/solve-local-r0b-control-r3/receipts/lean-3debdf3b11dcf0b051559b2f6a9ed3ad.json",
            "data/local/verification/goal-continuation-2026-10-23/m6-solve-local-r0b-proof-r1/metrics-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/m6-solve-local-r0b-proof-r1/run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/solve-local-r0b-control-r3/m6-score-consumer-r3/score.json",
            "data/local/verification/goal-continuation-2026-10-23/solve-local-r0b-control-r3/m6-score-consumer-r3/run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/run-receipt-r4.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/run-receipt-r5.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/run-receipt-r3.json",
            "data/local/verification/search-integration-r1/current-source-runtime-control/run-receipt.json",
            "data/local/verification/search-integration-r1/current-source-runtime-control/go-test.stdout.jsonl",
            "data/local/verification/search-integration-r1/current-source-cli-controls/run-receipt.json",
            "data/local/verification/search-integration-r1/current-source-cli-controls-r2/run-receipt.json",
            "data/local/verification/search-integration-r1/current-source-cli-controls-r2/go-test.stdout.jsonl",
            "data/local/verification/search-integration-r1/current-source-cli-controls-r2/docker-process-trace.jsonl",
            "cmd/mathcase/main_test.go",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/attempt-r5/run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/attempt-r6/run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/attempt-r7/run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/attempt-r8/run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/attempt-r9/run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/attempt-r10/run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/attempt-r11/run-receipt.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/attempt-r12/run-receipt.json",
            "internal/application/local_search_test.go",
        }.issubset(self.allowlist))
        route = "/data/local/staging/mathlib-proof-pairs/m3-count-reconciliation-r3-20261022/count-reconciliation-r14.json"
        with urlopen(self.base + route, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"RECONCILED_60_OF_60", response.read())

    def test_mul_one_div_direct_proof_is_visible_and_allowlisted(self) -> None:
        proof_routes = {
            "proofs/first-rung/MulOneDivDefinitions.lean",
            "proofs/first-rung/evidence/mul-one-div-direct-r1/source.lean",
            "proofs/first-rung/evidence/mul-one-div-direct-r1/lean-stdout.txt",
            "proofs/first-rung/evidence/mul-one-div-direct-r1/run-record.json",
            "proofs/first-rung/evidence/mul-one-div-direct-r1/README.md",
            "proofs/first-rung/evidence/mul-one-div-direct-r1/SHA256SUMS.txt",
        }
        self.assertTrue(proof_routes.issubset(EXTRA_ROUTES))
        self.assertTrue(proof_routes.issubset(self.allowlist))
        page = (PREVIEW_ROOT / UI_ROUTE).read_text(encoding="utf-8")
        self.assertIn("Direct Lean proof · kernel check passed", page)
        self.assertIn("rw [one_div, div_eq_mul_inv]", page)
        self.assertIn("href=\"/proofs/first-rung/evidence/mul-one-div-direct-r1/source.lean\"", page)

    def test_latest_qualification_receipt_is_served(self) -> None:
        route = "/data/local/verification/goal-continuation-2026-10-23/current-tree-qualification-r12-20261023/qualification-run-receipt.json"
        with urlopen(self.base + route, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b'"result": "PASS"', response.read())

    def test_latest_m3_seed_audit_and_freeze_sources_are_served(self) -> None:
        audit = "/data/local/verification/goal-continuation-2026-10-24/m3-seed-assurance-r9-r2/seed-assurance-audit.json"
        freeze = "/data/local/verification/goal-continuation-2026-10-24/m3-heldout-freeze-package-r17-r2/freeze-package.json"
        run_receipt = "/data/local/verification/goal-continuation-2026-10-24/m3-heldout-freeze-package-r17-r2/package-run-receipt.json"
        review = "/data/local/verification/goal-continuation-2026-10-24/m3-heldout-freeze-package-r17-r2/OWNER_REVIEW.md"
        with urlopen(self.base + audit, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b'"count_reconciliation_status": "RECONCILED_60_OF_60"', response.read())
        with urlopen(self.base + freeze, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b'"status": "PROPOSED_NOT_RATIFIED"', response.read())
        with urlopen(self.base + run_receipt, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b'"status": "PASS_PROPOSED_PACKAGE_BUILT_NO_MEASUREMENT"', response.read())
        with urlopen(self.base + review, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"no held-out result exists", response.read().lower())
        with urlopen(self.base + f"/{UI_ROUTE}", timeout=3) as response:
            page = response.read()
        self.assertIn(b"R17 is the current proposed split", page)
        self.assertNotIn(b"The 24 Oct seed audit is newer", page)
        self.assertIn(b'id="m3-review-summary"', page)
        self.assertIn(b"R17 is the current proposed split", page)
        self.assertNotIn(b"The displayed R16 freeze packet was built before that audit", page)
        self.assertNotIn(b"R16 owner review \xc2\xb7 seed reconciliation required", page)
        self.assertIn(b'["Hold-out package R17 owner review"', page)
        self.assertNotIn(b'["Hold-out package R16 owner review"', page)

    def test_source_match_api_separates_tested_head_from_current_source(self) -> None:
        receipt = "data/local/verification/goal-continuation-2026-10-23/current-tree-qualification-r29-20261023/qualification-run-receipt.json"
        manifest = "data/local/verification/goal-continuation-2026-10-23/current-tree-qualification-r29-20261023/source-snapshot-after.tsv"
        request = f"{self.base}/api/source-match?receipt={receipt}&manifest={manifest}"
        with urlopen(request, timeout=10) as response:
            self.assertEqual(response.status, 200)
            report = json.loads(response.read())
        self.assertEqual(report["schema_version"], "mathcase-source-snapshot-comparison-v1")
        self.assertEqual(report["tested_snapshot"], "PASS")
        self.assertFalse(report["head_matches"])
        self.assertEqual(report["tested_head"], "9a4d4307e8e6bf241324eabd88f049424f611ddf")
        self.assertRegex(report["current_head"], r"^[0-9a-f]{40}$")
        self.assertIn("ui/prototype/index.html", report["changed_paths"])
        self.assertIn("scripts/serve_ui_preview.py", report["changed_paths"])

    def test_source_match_api_accepts_newer_dated_qualification_receipt(self) -> None:
        receipt = "data/local/verification/goal-continuation-2026-10-24/current-tree-qualification-r40-20261024/qualification-run-receipt.json"
        manifest = "data/local/verification/goal-continuation-2026-10-24/current-tree-qualification-r40-20261024/source-snapshot-after.tsv"
        request = f"{self.base}/api/source-match?receipt={receipt}&manifest={manifest}"
        with urlopen(request, timeout=10) as response:
            self.assertEqual(response.status, 200)
            report = json.loads(response.read())
        self.assertEqual(report["tested_snapshot"], "PASS")
        self.assertEqual(report["tested_head"], "5e7a56ff7c01d37dbd3a57afec2aeaa1d3fcc4c1")
        self.assertRegex(report["current_head"], r"^[0-9a-f]{40}$")
        self.assertEqual(report["head_matches"], report["current_head"] == report["tested_head"])
        self.assertFalse(report["matches"])
        self.assertIn("scripts/serve_ui_preview.py", report["changed_paths"])
        self.assertIn("scripts/test_serve_ui_preview.py", report["changed_paths"])

    def test_source_match_api_rejects_cross_origin_comparison(self) -> None:
        receipt = "data/local/verification/goal-continuation-2026-10-23/current-tree-qualification-r29-20261023/qualification-run-receipt.json"
        manifest = "data/local/verification/goal-continuation-2026-10-23/current-tree-qualification-r29-20261023/source-snapshot-after.tsv"
        request = Request(
            f"{self.base}/api/source-match?receipt={receipt}&manifest={manifest}",
            headers={"Origin": "https://example.invalid"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=10)
        self.assertEqual(caught.exception.code, 409)

    def test_content_identical_commit_does_not_break_snapshot_match(self) -> None:
        tested = {"ui/prototype/index.html": "a" * 64, "scripts/serve_ui_preview.py": "b" * 64}
        current = dict(tested)
        self.assertEqual(_compare_source_maps(tested, current)["matches"], True)

    def test_source_diff_reports_changed_added_and_removed_paths(self) -> None:
        tested = {"kept.py": "a" * 64, "removed.bin": "b" * 64}
        current = {"kept.py": "c" * 64, "added.json": "d" * 64}
        comparison = _compare_source_maps(tested, current)
        self.assertFalse(comparison["matches"])
        self.assertEqual(comparison["changed_paths"], ["kept.py"])
        self.assertEqual(comparison["added_paths"], ["added.json"])
        self.assertEqual(comparison["removed_paths"], ["removed.bin"])
        self.assertEqual(comparison["change_class_counts"], {"implementation": 1, "tests": 0, "documentation": 0, "other": 2})
        self.assertFalse(comparison["documentation_only"])

    def test_documentation_only_snapshot_delta_is_classified_without_qualifying_it(self) -> None:
        tested = {"docs/VERIFICATION.md": "a" * 64}
        current = {"docs/VERIFICATION.md": "b" * 64}
        comparison = _compare_source_maps(tested, current)
        self.assertFalse(comparison["matches"])
        self.assertTrue(comparison["documentation_only"])
        self.assertEqual(comparison["change_class_counts"]["documentation"], 1)

    def test_mixed_documentation_and_code_delta_is_not_documentation_only(self) -> None:
        tested = {"docs/VERIFICATION.md": "a" * 64, "scripts/serve_ui_preview.py": "b" * 64}
        current = {"docs/VERIFICATION.md": "c" * 64, "scripts/serve_ui_preview.py": "d" * 64}
        comparison = _compare_source_maps(tested, current)
        self.assertFalse(comparison["documentation_only"])
        self.assertEqual(comparison["change_class_counts"]["implementation"], 1)
        self.assertEqual(comparison["change_class_counts"]["documentation"], 1)

    def test_current_qualification_manifest_without_legacy_change_list_is_accepted(self) -> None:
        raw = b"a" * 64 + b"\tfile.py\n"
        digest = hashlib.sha256(raw).hexdigest()
        receipt = {
            "result": "PASS",
            "source_snapshot": {
                "byte_identical_after_tests": True,
                "before": {"sha256": digest, "file_count": 1},
                "after": {"path": "run/source-snapshot-after.tsv", "sha256": digest, "file_count": 1},
            },
            "go": {"exit_code": 0},
            "python": {"project_tests": {"exit_code": 0}, "scripts_tests": {"exit_code": 0}},
        }
        entries, manifest_hash = _validate_qualification_manifest(receipt, "run/source-snapshot-after.tsv", raw)
        self.assertEqual(entries, {"file.py": "a" * 64})
        self.assertEqual(manifest_hash, digest)

    def test_tampered_source_manifest_refuses_qualification_binding(self) -> None:
        raw = b"a" * 64 + b"\tfile.py\n"
        receipt = {
            "result": "PASS",
            "source_snapshot": {
                "byte_identical_after_tests": True,
                "changed_source_paths": [],
                "before": {"sha256": hashlib.sha256(raw).hexdigest()},
                "after": {"path": "run/source-snapshot-after.tsv", "sha256": hashlib.sha256(raw).hexdigest()},
            },
            "go": {"exit_code": 0},
            "python": {"project_tests": {"exit_code": 0}, "scripts_tests": {"exit_code": 0}},
        }
        with self.assertRaisesRegex(ValueError, "does not bind"):
            _validate_qualification_manifest(receipt, "run/source-snapshot-after.tsv", raw + b"tampered")

    def test_pantograph_control_summary_and_preserved_attempts_are_served(self) -> None:
        routes = [
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/run-receipt-r4.json",
            "data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/run-receipt-r5.json",
            "data/local/verification/search-integration-r1/current-source-runtime-control/run-receipt.json",
            "data/local/verification/search-integration-r1/current-source-cli-controls-r2/run-receipt.json",
            "data/local/verification/search-integration-r1/current-source-cli-controls-r2/docker-process-trace.jsonl",
            *[
                f"data/local/verification/goal-continuation-2026-10-23/pantograph-search-docker-control-r1/attempt-r{rank}/run-receipt.json"
                for rank in range(5, 13)
            ],
        ]
        for route in routes:
            with self.subTest(route=route), urlopen(self.base + "/" + route, timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertTrue(response.read())

    def test_search_ui_binds_process_trace_to_cli_receipt(self) -> None:
        project_root = Path(__file__).resolve().parent.parent
        page = (project_root / "ui/prototype/index.html").read_bytes()
        self.assertIn(b"traceHash!==cliRun?.docker_trace_sha256", page)
        self.assertIn(b"cliRun?.docker_trace_path!==tracePath", page)
        self.assertIn(b"CLI process trace check failed:", page)

    def test_search_status_uses_the_latest_passing_qualification(self) -> None:
        project_root = Path(__file__).resolve().parent.parent
        expected = _qualification_status(project_root)
        with urlopen(self.base + "/api/qualification-status", timeout=10) as response:
            actual = json.loads(response.read())
        self.assertEqual(actual, expected)
        self.assertEqual(actual["schema_version"], "mathcase-qualification-status-v1")
        self.assertEqual(actual["latest_passing"]["result"], "PASS")
        self.assertEqual(actual["latest_passing"]["snapshot_binding"], "PASS")
        self.assertRegex(actual["latest_passing"]["receipt_sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(actual["latest_passing"]["manifest_sha256"], r"^[0-9a-f]{64}$")
        project_python = actual["latest_passing"]["python_counts"]["project_tests"]
        scripts_python = actual["latest_passing"]["python_counts"]["scripts_tests"]
        for counts in (project_python, scripts_python):
            with self.subTest(suite=counts):
                self.assertGreater(counts["tests_run"], 0)
                self.assertEqual(
                    counts["tests_passed"] + counts["tests_skipped"],
                    counts["tests_run"],
                )
        self.assertGreaterEqual(len(actual["passing_receipts"]), 1)
        self.assertTrue(all(item["python_counts"]["project_tests"]["summary_found"] and item["python_counts"]["scripts_tests"]["summary_found"] for item in actual["passing_receipts"]))
        self.assertGreaterEqual(actual["undated_receipt_count"], 0)
        self.assertGreaterEqual(actual["invalid_receipt_count"], 0)

    def test_global_provider_history_is_outside_case_workspace(self) -> None:
        project_root = Path(__file__).resolve().parent.parent
        page = (project_root / "ui/prototype/index.html").read_text(encoding="utf-8")
        desk_start = page.index('<section class="view" id="view-desk"')
        live_start = page.index('<section class="view" id="view-live"')
        evidence_start = page.index('<section class="view" id="view-evidence"')
        provider_panel = page.index('id="provider-status"')
        self.assertNotIn('id="provider-status"', page[desk_start:live_start])
        self.assertLess(live_start, provider_panel)
        self.assertLess(provider_panel, evidence_start)

        renderer_start = page.index("function renderWorkspaceCase(")
        renderer_end = page.index("async function selectCaseAndRun", renderer_start)
        renderer = page[renderer_start:renderer_end]
        self.assertNotIn("List-membership dossier not ready", renderer)
        self.assertNotIn("separate list-membership dossier", renderer)
        self.assertIn('else if(context.case_id==="nat-add-assoc")', renderer)
        self.assertIn('if(context.case_id==="bootstrap-dossier-0000"&&context.expositor?.state==="CANDIDATE_ONLY_NOT_ACCEPTED_M7"', renderer)
        self.assertIn('else if(context.case_id==="nat-add-assoc"&&Array.isArray(context.expositor?.tiers)){renderNatAssocTieredExplanations(context);}', renderer)
        self.assertIn('if(reviewTarget&&currentReviewBindings.draft_explanation){requestedReviewTarget="draft_explanation";reviewTarget.value="draft_explanation";reviewTarget.dispatchEvent(new Event("change",{bubbles:true}));}', page)
        self.assertIn('if(value?.schema_version==="mathcase-dossier-v2"&&value.case?.id==="nat-add-assoc"&&value.problem?.id==="nat-add-assoc")', page)
        self.assertIn('Pinned SHA-256 matched · evidence status unchanged.', page)
        self.assertIn('The opened bytes do not match the SHA-256 pinned by this case. No summary is shown.', page)

    def test_python_suite_summary_binds_count_to_exact_saved_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run_prefix = "data/local/verification/goal-continuation-2026-10-24/current-tree-qualification-r1-20261024"
            run_dir = root.joinpath(*run_prefix.split("/"))
            run_dir.mkdir(parents=True)
            stdout_path = run_dir / "project-tests-stdout.txt"
            stderr_path = run_dir / "project-tests-stderr.txt"
            stdout_path.write_text("", encoding="utf-8")
            stderr_path.write_text("Ran 2 tests in 0.01s\n\nOK (skipped=1)\n", encoding="utf-8")
            row = {
                "exit_code": 0,
                "tests_run": 2,
                "stdout_path": f"{run_prefix}/project-tests-stdout.txt",
                "stdout_sha256": hashlib.sha256(stdout_path.read_bytes()).hexdigest(),
                "stderr_path": f"{run_prefix}/project-tests-stderr.txt",
                "stderr_sha256": hashlib.sha256(stderr_path.read_bytes()).hexdigest(),
            }
            receipt_route = f"{run_prefix}/qualification-run-receipt.json"
            summary = _python_suite_summary(root, receipt_route, "project_tests", row)
            self.assertEqual(summary["tests_run"], 2)
            self.assertEqual(summary["tests_passed"], 1)
            self.assertEqual(summary["tests_skipped"], 1)
            self.assertTrue(summary["summary_found"])
            self.assertEqual(summary["outputs"]["stderr"]["sha256"], row["stderr_sha256"])

            bad_count = dict(row, tests_run=3)
            with self.assertRaisesRegex(ValueError, "count does not match"):
                _python_suite_summary(root, receipt_route, "project_tests", bad_count)
            bad_hash = dict(row, stderr_sha256="0" * 64)
            with self.assertRaisesRegex(ValueError, "digest does not match"):
                _python_suite_summary(root, receipt_route, "project_tests", bad_hash)
            bad_path = dict(row, stderr_path=f"{run_prefix}/../outside.txt")
            with self.assertRaisesRegex(ValueError, "outside its run"):
                _python_suite_summary(root, receipt_route, "project_tests", bad_path)

    def test_python_suite_summary_accepts_current_qualification_output_names(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run_prefix = "data/local/verification/goal-continuation-2026-10-24/current-tree-qualification-r95-20261024"
            run_dir = root.joinpath(*run_prefix.split("/"))
            run_dir.mkdir(parents=True)
            cases = (
                ("project_tests", "python-project-stdout.txt", "python-project-stderr.txt", 132),
                ("scripts_tests", "python-scripts-stdout.txt", "python-scripts-stderr.txt", 290),
            )
            for suite, stdout_name, stderr_name, count in cases:
                with self.subTest(suite=suite):
                    stdout_path = run_dir / stdout_name
                    stderr_path = run_dir / stderr_name
                    stdout_path.write_text("", encoding="utf-8")
                    stderr_path.write_text(f"Ran {count} tests in 0.01s\n\nOK\n", encoding="utf-8")
                    row = {
                        "exit_code": 0,
                        "tests_run": count,
                        "stdout_path": f"{run_prefix}/{stdout_name}",
                        "stdout_sha256": hashlib.sha256(stdout_path.read_bytes()).hexdigest(),
                        "stderr_path": f"{run_prefix}/{stderr_name}",
                        "stderr_sha256": hashlib.sha256(stderr_path.read_bytes()).hexdigest(),
                    }
                    summary = _python_suite_summary(
                        root,
                        f"{run_prefix}/qualification-run-receipt.json",
                        suite,
                        row,
                    )
                    self.assertEqual(summary["tests_run"], count)
                    self.assertEqual(summary["tests_passed"], count)
                    self.assertEqual(summary["tests_skipped"], 0)

    def test_qualification_status_refuses_cross_origin_and_writes(self) -> None:
        cross_origin = Request(self.base + "/api/qualification-status", headers={"Origin": "https://example.invalid"})
        with self.assertRaises(HTTPError) as cross_origin_error:
            urlopen(cross_origin, timeout=10)
        self.assertEqual(cross_origin_error.exception.code, 409)
        write = Request(self.base + "/api/qualification-status", data=b"", method="POST")
        with self.assertRaises(HTTPError) as write_error:
            urlopen(write, timeout=10)
        self.assertEqual(write_error.exception.code, 405)

    def test_new_qualification_receipt_is_served_after_preview_start(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mathcase-qualification-fixture-") as directory:
            root = Path(directory).resolve()
            (root / UI_ROUTE).parent.mkdir(parents=True)
            (root / UI_ROUTE).write_text("<!doctype html><a href='/'>fixture</a>", encoding="utf-8")
            date_root = root / "data/local/verification/goal-continuation-2026-10-24"
            run_id = os.getpid()
            run_dir = date_root / f"current-tree-qualification-r{run_id}-20261024"
            route = f"data/local/verification/goal-continuation-2026-10-24/{run_dir.name}/qualification-run-receipt.json"
            mismatched_date_dir = date_root / f"current-tree-qualification-r{run_id}-20261023"
            mismatched_date_route = f"data/local/verification/goal-continuation-2026-10-24/{mismatched_date_dir.name}/qualification-run-receipt.json"
            with (
                patch("serve_ui_preview.ROOT", root),
                patch("serve_ui_preview.QUALIFICATION_ROOT", root / "data/local/verification"),
                patch("serve_ui_preview.EXTRA_ROUTES", set()),
            ):
                allowlist = build_allowlist()
                self.assertNotIn(route, allowlist)
                with patch("serve_ui_preview.build_allowlist", return_value=allowlist):
                    server = make_server(0, test_store_root=root / "server-stores")
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                base = f"http://127.0.0.1:{server.server_port}"
                try:
                    run_dir.mkdir(parents=True)
                    (run_dir / "qualification-run-receipt.json").write_text('{"result": "PASS"}', encoding="utf-8")
                    (run_dir / "pre-run-state.json").write_text("private fixture", encoding="utf-8")
                    with urlopen(base + "/" + route, timeout=3) as response:
                        self.assertEqual(response.status, 200)
                        self.assertIn(b'"result": "PASS"', response.read())
                    revision_route = route.rsplit("/", 1)[0] + "/qualification-run-receipt-r2.json"
                    (run_dir / "qualification-run-receipt-r2.json").write_text('{"result": "PASS", "receipt_revision": 2}', encoding="utf-8")
                    with urlopen(base + "/" + revision_route, timeout=3) as response:
                        self.assertEqual(response.status, 200)
                        self.assertIn(b'"receipt_revision": 2', response.read())
                    mismatched_date_dir.mkdir(parents=True)
                    (mismatched_date_dir / "qualification-run-receipt.json").write_text('{"result": "PASS"}', encoding="utf-8")
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(base + "/" + mismatched_date_route, timeout=3)
                    self.assertEqual(caught.exception.code, 404)
                    unapproved = "/" + route.rsplit("/", 1)[0] + "/pre-run-state.json"
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(base + unapproved, timeout=3)
                    self.assertEqual(caught.exception.code, 404)
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=2)

    def test_unlinked_files_and_directories_are_not_served(self) -> None:
        for route in ("/AGENTS.md", "/data/local/staging/", "/.git/config"):
            with self.subTest(route=route), self.assertRaises(HTTPError) as caught:
                urlopen(self.base + route, timeout=3)
            self.assertEqual(caught.exception.code, 404)

    def test_encoded_traversal_is_refused(self) -> None:
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            connection.request("GET", "/%2e%2e/AGENTS.md")
            response = connection.getresponse()
            self.assertEqual(response.status, 404)
            self.assertIn(b"not available", response.read())
        finally:
            connection.close()

    def test_local_artifact_path_normalization_is_bounded_and_rooted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            root.mkdir()
            record = root / "record.json"
            record.write_text("{}", encoding="utf-8")

            # This path normalizes back into the root. It must terminate and
            # return the same file instead of walking an unnormalized parent
            # chain indefinitely.
            reopened = _safe_local_artifact(root, "../project/record.json")
            self.assertEqual(reopened, record.resolve())

            outside = Path(temporary) / "outside.json"
            outside.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                _safe_local_artifact(root, "../outside.json")

    def test_write_methods_are_refused(self) -> None:
        request = Request(self.base + f"/{UI_ROUTE}", data=b"ignored", method="POST")
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 405)
        self.assertEqual(caught.exception.read(), b"read-only preview: method not allowed\n")

    def test_head_serves_headers_without_body(self) -> None:
        request = Request(self.base + f"/{UI_ROUTE}", method="HEAD")
        with urlopen(request, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertGreater(int(response.headers["Content-Length"]), 0)
            self.assertEqual(response.read(), b"")


class LeanReceiptVersionReadingTests(unittest.TestCase):
    """A v3 receipt is read as before; a v4 pass counts as proof only with its isolated-audit block."""

    AUDIT = {"audit_execution": {"status": "ACCEPT"}, "candidate_sha256": "a" * 64}

    def _replay_arguments(self, lean_overrides: dict) -> tuple:
        proof_sha = hashlib.sha256("by rfl".encode("utf-8")).hexdigest()
        lean_statement_sha = hashlib.sha256("∀ n : Nat, n = n".encode("utf-8")).hexdigest()
        problem = {"id": "known-theorem", "statement": "Every n equals itself.", "lean_statement": "∀ n : Nat, n = n"}
        problem_digest = _problem_statement_digest(problem["id"], problem["statement"], problem["lean_statement"])
        problem_bytes = json.dumps(problem, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        prefix = f"{PROOFDESK_EVIDENCE_DIR}/fixture"
        attempt = {
            "run_id": "profile-run", "attempt_id": "attempt-1", "problem_id": "known-theorem",
            "provider_id": "authorized-provider", "model_id": "authorized/model", "provider_call_id": "call-1",
            "provider_call_receipt_path": "call-receipt.json", "provider_call_receipt_sha256": "c" * 64,
            "provider_request_sha256": "d" * 64, "provider_response_sha256": "e" * 64,
            "input_clearance_path": "clearance.json", "input_clearance_sha256": "f" * 64,
            "candidate_sha256": proof_sha, "outcome": "ERROR", "failure_class": "verification",
        }
        clearance = {"theorem_id": "known-theorem", "statement_sha256": lean_statement_sha}
        prior_retry = {
            "schema_version": "mathcase-saved-proof-verification-retry-r1", "status": "PASSED",
            "provider_call_id": "call-1", "provider_call_receipt_sha256": "c" * 64,
            "proof_sha256": proof_sha, "statement_sha256": lean_statement_sha,
            "manifest_path": "manifest.json", "manifest_sha256": "1" * 64,
            "image_digest": "sha256:" + "2" * 64, "lean_receipt_path": f"{prefix}/lean.json", "lean_receipt_sha256": "3" * 64,
        }
        lean = {
            "status": "PASSED", "kernel_passed": True, "axioms_passed": True, "problem_id": "known-theorem",
            "input_proof": "by rfl", "proof_sha256": proof_sha, "problem_statement_sha256": problem_digest,
            "snapshot_manifest_sha256": "1" * 64, "execution_image": "sha256:" + "2" * 64,
            "sandbox_execution": {"command_argv": ["docker", "run", "--network=none"]},
            **lean_overrides,
        }
        linkage = {
            "schema_version": "mathcase-saved-proof-replay-linkage-v1", "status": "VERIFIED",
            "outcome": "SAVED_PROOF_REPLAY_PASSED", "run_id": "profile-run", "attempt_id": "attempt-1",
            "problem_id": "known-theorem", "provider_id": "authorized-provider", "model_id": "authorized/model",
            "provider_call_id": "call-1", "provider_call_receipt_path": "call-receipt.json",
            "provider_call_receipt_sha256": "c" * 64, "provider_request_sha256": "d" * 64,
            "provider_response_sha256": "e" * 64, "input_clearance_path": "clearance.json",
            "input_clearance_sha256": "f" * 64, "problem_source_path": f"{prefix}/problem.json",
            "problem_source_sha256": hashlib.sha256(problem_bytes).hexdigest(),
            "lean_statement_sha256": lean_statement_sha, "problem_statement_digest": problem_digest,
            "proof_sha256": proof_sha, "manifest_path": "manifest.json", "manifest_sha256": "1" * 64,
            "image_digest": "sha256:" + "2" * 64, "prior_retry_receipt_path": f"{prefix}/retry.json",
            "prior_retry_receipt_sha256": "4" * 64, "lean_receipt_path": f"{prefix}/lean.json",
            "lean_receipt_sha256": "3" * 64, "builder_path": f"{prefix}/builder.go", "builder_sha256": "5" * 64,
            "verification_replay_cost_micros": 0, "provider_call_count": 0,
        }
        record = {**linkage, "linkage_receipt_path": f"{prefix}/linkage.json", "linkage_receipt_sha256": "6" * 64}
        root = Path.cwd()
        for key in ("problem_source_path", "lean_receipt_path", "prior_retry_receipt_path", "builder_path"):
            record[key] = str(root / str(record[key]))
        return linkage, lean, prior_retry, problem, problem_bytes, attempt, clearance, record, root

    def test_the_saved_proof_replay_reads_v3_and_audited_v4_but_not_an_unaudited_v4_pass(self) -> None:
        refusal = "does not carry a passed kernel and axiom receipt"
        for name, overrides, reads in (
            ("v3", {"schema_version": "mathcase-lean-verification-v3"}, True),
            ("v4 with the audit", {"schema_version": "mathcase-lean-verification-v4", "bound_audit": self.AUDIT}, True),
            ("v4 without the audit", {"schema_version": "mathcase-lean-verification-v4"}, False),
            ("v4 with an empty audit", {"schema_version": "mathcase-lean-verification-v4", "bound_audit": {}}, False),
            ("unknown version", {"schema_version": "mathcase-lean-verification-v5", "bound_audit": self.AUDIT}, False),
        ):
            with self.subTest(name):
                arguments = self._replay_arguments(overrides)
                if reads:
                    _validate_saved_proof_replay_linkage(*arguments)
                else:
                    with self.assertRaisesRegex(ValueError, refusal):
                        _validate_saved_proof_replay_linkage(*arguments)

    def test_every_reader_of_a_passing_lean_receipt_in_the_preview_uses_the_shared_rule(self) -> None:
        source = Path(serve_ui_preview.__file__).read_text(encoding="utf-8")
        self.assertNotIn('!= "mathcase-lean-verification-v3"', source)
        self.assertEqual(source.count("lean_receipt_counts_as_proof("), 3)
        from local_run_archive import lean_receipt_counts_as_proof
        self.assertIs(serve_ui_preview.lean_receipt_counts_as_proof, lean_receipt_counts_as_proof)


class PreviewCleanCheckoutPolicyTests(unittest.TestCase):
    def test_respond_tolerates_only_expected_browser_disconnects(self):
        handler_type = serve_ui_preview.make_handler(set(), proofdesk_dispatcher=object(),
            problem_queue=object(), problem_draft_store=object(), user_problem_case_store=object())
        for error_type in (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            for stage in ("headers", "body"):
                with self.subTest(error=error_type.__name__, stage=stage):
                    handler = object.__new__(handler_type)
                    statuses = []
                    handler.command = "GET"
                    handler.close_connection = False
                    handler.send_response = statuses.append
                    handler.send_header = lambda *_args: None
                    def disconnected(*_args): raise error_type("synthetic browser closed")
                    handler.end_headers = disconnected if stage == "headers" else lambda: None
                    handler.wfile = type("ClosedBrowser", (), {"write": disconnected})()
                    handler._respond(200, b"committed result remains stored")
                    self.assertTrue(handler.close_connection)
                    self.assertEqual(statuses, [200], "never send a replacement 409 to a closed connection")

    def test_respond_does_not_hide_an_unexpected_programming_error(self):
        handler_type = serve_ui_preview.make_handler(set(), proofdesk_dispatcher=object(),
            problem_queue=object(), problem_draft_store=object(), user_problem_case_store=object())
        handler = object.__new__(handler_type)
        handler.command = "GET"
        handler.send_response = lambda _status: None
        handler.send_header = lambda *_args: None
        handler.end_headers = lambda: None
        def broken(*_args): raise RuntimeError("synthetic programming error")
        handler.wfile = type("BrokenImplementation", (), {"write": broken})()
        with self.assertRaisesRegex(RuntimeError, "programming error"):
            handler._respond(200, b"result")




    def test_case_provider_input_requires_consistent_pinned_source_permission(self) -> None:
        serve_ui_preview._enforce_case_provider_input_source({})
        serve_ui_preview._enforce_case_provider_input_source({
            "source_allows_provider_input": True,
            "source_provider_input_status": "PERMITTED_BY_PINNED_SOURCE",
        })
        serve_ui_preview._enforce_case_provider_input_source({
            "source_allows_provider_input": None,
            "source_provider_input_status": "REQUIRES_SEPARATE_EXACT_CLEARANCE",
        })
        for context in (
            {"source_allows_provider_input": False, "source_provider_input_status": "PROHIBITED_BY_PINNED_SOURCE"},
            {"source_allows_provider_input": None, "source_provider_input_status": "NOT_ESTABLISHED"},
            {"source_allows_provider_input": None, "source_provider_input_status": "PINNED_SOURCE_REOPEN_FAILED"},
            {"source_allows_provider_input": None, "source_provider_input_status": "PINNED_SOURCE_IDENTITY_MISMATCH"},
            {"source_allows_provider_input": None, "source_provider_input_status": "CONFLICTING_PINNED_SOURCE_PERMISSIONS"},
            {"source_allows_provider_input": True, "source_provider_input_status": "PROHIBITED_BY_PINNED_SOURCE"},
        ):
            with self.subTest(context=context), self.assertRaisesRegex(ValueError, "provider input"):
                serve_ui_preview._enforce_case_provider_input_source(context)

    def test_dispatch_binding_matches_immutable_case_revision_with_optional_run_lineage(self) -> None:
        statement = "∀ n : Nat, n = n"
        context = {
            "case_id": "test-case",
            "problem_id": "test-problem",
            "informal_statement": "Every natural number equals itself.",
            "lean_statement": statement,
            "sources": [{"path": "data/source.lean", "sha256": hashlib.sha256(b"pinned source").hexdigest()}],
            "selected_run": {"run_id": "saved-run-17"},
        }
        binding = {
            "schema_version": "mathcase-proofdesk-case-binding-v2",
            "case_id": "test-case",
            "case_problem_id": "test-problem",
            "case_run_id": "saved-run-17",
            "case_revision_sha256": _case_context_revision_sha256(context),
            "provider_context_sha256": None,
            "lean_statement_sha256": hashlib.sha256(statement.encode("utf-8")).hexdigest(),
        }
        profile_item = {"problem_id": "provider-theorem", "case_problem_id": "test-problem"}
        _validate_case_context_binding(binding, profile_item, context)

        first_dispatch_context = {**context, "selected_run": None}
        first_dispatch_binding = {
            **binding,
            "case_run_id": None,
            "case_revision_sha256": _case_context_revision_sha256(first_dispatch_context),
        }
        _validate_case_context_binding(first_dispatch_binding, profile_item, first_dispatch_context)

        for changed in (
            {**context, "selected_run": {"run_id": "different-run"}},
            {**context, "lean_statement": "∀ n : Nat, n = n + 1"},
            {**context, "problem_id": "neighboring-problem"},
            {**context, "sources": [{"path": "data/source.lean", "sha256": hashlib.sha256(b"changed source").hexdigest()}]},
            {**context, "informal_statement": "A changed statement."},
        ):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "no longer matches"):
                _validate_case_context_binding(binding, profile_item, changed)
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            _validate_case_context_binding(binding, {**profile_item, "case_problem_id": "wrong-problem"}, context)
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            _validate_case_context_binding(first_dispatch_binding, profile_item, {**first_dispatch_context, "selected_run": {"run_id": "new-run"}})







if __name__ == "__main__":
    unittest.main()

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const htmlPath = path.join(__dirname, "..", "ui", "prototype", "index.html");
const html = fs.readFileSync(htmlPath, "utf8");
const startMarker = "/* preview-capability-probe:start */";
const endMarker = "/* preview-capability-probe:end */";
const start = html.indexOf(startMarker);
const end = html.indexOf(endMarker, start + startMarker.length);
assert.notEqual(start, -1, "the capability probe must stay in the page served by old previews");
assert.notEqual(end, -1, "the capability probe must have a bounded extraction marker");

const probeSource = html.slice(start, end + endMarker.length);
const context = vm.createContext({ URL });
vm.runInContext(`${probeSource}\nthis.probePreviewCapabilities = probePreviewCapabilities;\nthis.canonicalRecoveryHref = canonicalRecoveryHref;\nthis.capabilityResultIsReusable = capabilityResultIsReusable;\nthis.capabilityRetryAt = capabilityRetryAt;\nthis.capabilityProbeMayRetry = capabilityProbeMayRetry;`, context);
const probe = context.probePreviewCapabilities;
const canonicalRecoveryHref = context.canonicalRecoveryHref;
const capabilityResultIsReusable = context.capabilityResultIsReusable;
const capabilityRetryAt = context.capabilityRetryAt;
const capabilityProbeMayRetry = context.capabilityProbeMayRetry;
const buildSha = "a".repeat(64);
const payload = {
  schema_version: "mathcase-local-preview-capabilities-v1",
  contract_id: "mathcase-local-preview-contract-r38",
  server_build_sha256: buildSha,
  runtime_instance_id: "b".repeat(32),
  started_at_utc: "2026-10-24T00:00:00Z",
  canonical_url: "http://127.0.0.1:55135/ui/prototype/index.html",
  capabilities: [
    "case_catalog_read",
    "case_context_read",
    "qualification_status_read",
    "review_packet_read",
    "review_packet_draft_read_write",
    "review_notes_read_write",
    "system_assurance_review_read_write",
    "proofdesk_dispatch_idempotency_v2",
    "proofdesk_case_bound_dispatch_v1",
    "proofdesk_case_revision_dispatch_v2",
    "proofdesk_request_status_read",
    "proofdesk_aggregate_campaign_budget_gate",
    "proofdesk_chat_completion_reserved_fields_gate_v1",
    "proofdesk_pinned_provider_context_disclosure_v1",
    "preview_single_instance_per_checkout",
    "proofdesk_provider_run_evidence_read",
    "proofdesk_known_theorem_run_dispatch",
    "tavily_research_control_v2",
    "safe_runtime_replacement_status",
    "governed_case_intake_v1",
    "resumable_problem_queue_v1",
    "bounded_problem_batch_plans_v1",
    "bounded_local_solver_dispatch_v1",
    "case_bound_taste_style_view_v1",
    "proof_structure_inspector_v1",
    "problem_queue_owner_use_evidence_pin_v1",
    "queue_successful_result_dossier_attachment_v1",
    "user_authored_problem_drafts_v1",
    "user_authored_case_prepare_v1",
    "user_authored_case_provider_context_v1",
    "lean_warm_runtime_status_v1",
    "proofdesk_frozen_provider_context_snapshot_v1",
    "preview_local_shutdown_v1",
    "gcd_bezout_certificate_v1",
    "integer_equation_solver_v1",
    "two_congruence_solver_v1",
    "multi_congruence_solver_v1",
    "three_congruence_proof_companion_read_v1",
    "governed_statement_review_handoff_v1",
    "durable_statement_review_responses_v1",
    "source_bound_statement_review_context_v1",
    "plain_language_statement_review_form_v1",
    "queue_item_bound_statement_review_v1",
    "queue_item_scoped_statement_review_history_v1",
    "case_bound_local_computation_v1",
    "case_bound_local_computation_review_v1",
    "case_bound_local_computation_subcheck_v1",
    "dossier_m6_attach_read",
    "two_congruence_proof_companion_read",
    "two_congruence_proof_review_read_write",
    "campaign_experimental_results_read_v2",
  ],
};

async function main() {
  const ready = await probe(async (url, options) => {
    assert.equal(url, "http://127.0.0.1:8769/api/capabilities");
    assert.equal(options.cache, "no-store");
    assert.equal(options.credentials, "same-origin");
    return { status: 200, ok: true, json: async () => payload };
  }, "http://127.0.0.1:8769/ui/prototype/index.html");
  assert.equal(ready.status, "ready");
  assert.equal(ready.server_build_sha256, buildSha);

  const oldServer = await probe(async () => ({ status: 404, ok: false }), "http://127.0.0.1:8769/ui/prototype/index.html");
  assert.equal(oldServer.status, "stale");
  assert.match(oldServer.message, /canonical Case Desk/);
  assert.match(oldServer.message, /Machine saves are disabled/);

  const wrongContract = await probe(async () => ({ status: 200, ok: true, json: async () => ({ ...payload, contract_id: "older-contract" }) }), "http://127.0.0.1:8769/ui/prototype/index.html");
  assert.equal(wrongContract.status, "stale");

  let rejectRequest;
  const delayedFailure = new Promise((_resolve, reject) => { rejectRequest = reject; });
  const pending = probe(() => delayedFailure, "http://127.0.0.1:8769/ui/prototype/index.html");
  rejectRequest(new Error("server restarted while request was pending"));
  const unavailable = await pending;
  assert.equal(unavailable.status, "unavailable");
  assert.match(unavailable.message, /older Case Desk address on port 8769 is offline/);
  assert.equal(unavailable.canonical_url, "http://127.0.0.1:55135/ui/prototype/index.html");
  const staleAddress = "http://127.0.0.1:55128/ui/prototype/index.html?owner-view=r54#desk";
  assert.equal(canonicalRecoveryHref(staleAddress, unavailable), "http://127.0.0.1:55135/ui/prototype/index.html?owner-view=r54#desk");

  const canonicalOffline = await probe(async () => { throw new Error("canonical preview is offline"); }, "http://127.0.0.1:55135/ui/prototype/index.html");
  assert.equal(canonicalOffline.status, "unavailable");
  assert.equal(canonicalOffline.canonical_url, undefined, "do not offer a dead canonical link when already on the canonical port");
  assert.equal(canonicalRecoveryHref("http://127.0.0.1:55135/ui/prototype/index.html", canonicalOffline), "");
  assert.equal(capabilityResultIsReusable(ready), true, "reuse a verified capability record until reload");
  assert.equal(capabilityResultIsReusable(unavailable), false, "retry a failed capability record after the backoff");
  assert.equal(capabilityRetryAt(unavailable, 1000), 6000);
  assert.equal(capabilityRetryAt(ready, 1000), 0);
  assert.equal(capabilityProbeMayRetry(5999, 6000), false);
  assert.equal(capabilityProbeMayRetry(6000, 6000), true);

  let called = false;
  const fileView = await probe(async () => { called = true; }, "file:///C:/work/project/ui/prototype/index.html");
  assert.equal(fileView.status, "outside_preview");
  assert.equal(called, false);
  process.stdout.write("preview capability probe: 6 scenarios + retry/cache policy passed (current, old 404, wrong contract, stale-port recovery, canonical offline, file mode)\n");
}

main().catch((error) => {
  process.stderr.write(`${error.stack || error}\n`);
  process.exitCode = 1;
});

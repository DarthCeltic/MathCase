const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

class FakeElement {
  constructor(id = "") {
    this.id = id;
    this.children = [];
    this.dataset = {};
    this.value = "";
    this.disabled = false;
    this.hidden = false;
    this.open = false;
    this._text = "";
  }

  set textContent(value) {
    this._text = String(value ?? "");
    this.children = [];
  }

  get textContent() {
    return this._text + this.children.map((child) => child.textContent).join("");
  }

  replaceChildren(...children) {
    this._text = "";
    this.children = children;
    for (const child of children) child.parentNode = this;
  }

  remove() {
    if (!this.parentNode) return;
    this.parentNode.children = this.parentNode.children.filter((child) => child !== this);
    this.parentNode = null;
  }
}

class FakeDocument {
  constructor(ids) {
    this.elements = new Map(ids.map((id) => [id, new FakeElement(id)]));
  }

  getElementById(id) {
    return this.elements.get(id) ?? null;
  }

  createElement() {
    return new FakeElement();
  }
}

function loadWorkspaceHelpers() {
  const html = fs.readFileSync(path.join(__dirname, "..", "ui", "prototype", "index.html"), "utf8");
  const begin = "/* CASE_WORKSPACE_STATE_TEST_BEGIN */";
  const end = "/* CASE_WORKSPACE_STATE_TEST_END */";
  const start = html.indexOf(begin);
  const finish = html.indexOf(end, start + begin.length);
  assert.notEqual(start, -1, "workspace state helper test boundary exists");
  assert.notEqual(finish, -1, "workspace state helper end boundary exists");
  const source = html.slice(start + begin.length, finish);
  const sandbox = { module: { exports: {} }, document: null, technicalSnapshot: null, URLSearchParams, setReviewPacketDraftControlsEnabled() {}, ensureReviewWorkflow(container) { return container?.children?.find((child) => child.id === "review-workflow") ?? null; }, keepTechnicalSnapshot() {} };
  vm.runInNewContext(source + "\nmodule.exports = { clearCaseWorkspace, createCaseContextRequestGuard, tavilyResearchContextMatches, caseAttemptSummary, caseDisplayTitle, friendlyClaimClass, friendlyRunTime, friendlyRunOutcome, friendlyRunLabel, friendlyReviewState, reviewNoteCounts, reviewNoteScopeSummary, parseCaseWorkspaceHash, buildCaseWorkspaceHash };", sandbox);
  return { ...sandbox.module.exports, source: html, setDocument(document) { sandbox.document = document; } };
}

test("case URL accepts a tab-only shortcut while preserving exact run and artifact routes", () => {
  const { parseCaseWorkspaceHash, buildCaseWorkspaceHash } = loadWorkspaceHelpers();
  const shortRoute = parseCaseWorkspaceHash("case/bootstrap-dossier-0000/review");
  assert.equal(shortRoute.caseID, "bootstrap-dossier-0000");
  assert.equal(shortRoute.runID, null);
  assert.equal(shortRoute.tab, "review");
  const exactRoute = parseCaseWorkspaceHash("#case/bootstrap-dossier-0000/bootstrap0000-m4-lean-example/review");
  assert.equal(exactRoute.caseID, "bootstrap-dossier-0000");
  assert.equal(exactRoute.runID, "bootstrap0000-m4-lean-example");
  assert.equal(exactRoute.tab, "review");
  const artifactRoute = parseCaseWorkspaceHash("#case/two-congruence-example/understand?artifact_sha256=" + "a".repeat(64));
  assert.equal(artifactRoute.caseID, "two-congruence-example");
  assert.equal(artifactRoute.artifactSha256, "a".repeat(64));
  const explanationRoute = buildCaseWorkspaceHash("two-congruence-example", null, "explain", "a".repeat(64));
  assert.equal(explanationRoute, "#case/two-congruence-example/explain?artifact_sha256=" + "a".repeat(64));
  assert.deepEqual(JSON.parse(JSON.stringify(parseCaseWorkspaceHash(explanationRoute))), { caseID: "two-congruence-example", runID: null, tab: "explain", artifactSha256: "a".repeat(64), reviewTarget: null, entry: null });
  assert.equal(buildCaseWorkspaceHash("bootstrap-dossier-0000", "bootstrap-run", "review"), "#case/bootstrap-dossier-0000/bootstrap-run/review");
  assert.equal(buildCaseWorkspaceHash("bootstrap-dossier-0000", null, "review"), "#case/bootstrap-dossier-0000/review");
  const draftReview = buildCaseWorkspaceHash("nat-add-assoc", "r0b-solve-local-control-20261023-r3", "review", null, "draft_explanation");
  assert.equal(draftReview, "#case/nat-add-assoc/r0b-solve-local-control-20261023-r3/review?review_target=draft_explanation");
  assert.deepEqual(JSON.parse(JSON.stringify(parseCaseWorkspaceHash(draftReview))), { caseID: "nat-add-assoc", runID: "r0b-solve-local-control-20261023-r3", tab: "review", artifactSha256: null, reviewTarget: "draft_explanation", entry: null });
  assert.throws(() => buildCaseWorkspaceHash("two-congruence-example", null, "understand", "invalid"), /artifact digest is malformed/u);
  assert.throws(() => buildCaseWorkspaceHash("bootstrap-dossier-0000", null, "review", "a".repeat(64)), /artifact digest is unsupported for this case/u);
  assert.throws(() => buildCaseWorkspaceHash("nat-add-assoc", null, "review", null, "unbound"), /review target is malformed/u);
  assert.throws(() => buildCaseWorkspaceHash("nat-add-assoc", null, "explain", null, "draft_explanation"), /unsupported outside the review tab/u);
  assert.throws(() => parseCaseWorkspaceHash("#case/bootstrap-dossier-0000/review?artifact_sha256=" + "a".repeat(64)), /artifact digest is unsupported for this case/u);
  assert.throws(() => parseCaseWorkspaceHash("#case/two-congruence-example/understand?artifact_sha256=bad"), /artifact digest is malformed/u);
  assert.throws(() => parseCaseWorkspaceHash("#case/nat-add-assoc/review?review_target=unknown"), /review target is malformed/u);
  assert.throws(() => parseCaseWorkspaceHash("#case/nat-add-assoc/explain?review_target=draft_explanation"), /unsupported outside the review tab/u);
  assert.throws(() => parseCaseWorkspaceHash("#case/nat-add-assoc/review?review_target=proof&review_target=statement"), /unsupported parameters/u);
  assert.throws(() => parseCaseWorkspaceHash("#case/two-congruence-example/understand?artifact_sha256=" + "a".repeat(64) + "&raw_json=1"), /unsupported parameters/u);
  assert.throws(() => parseCaseWorkspaceHash("case/bootstrap-dossier-0000/run/review/extra"), /invalid case URL shape/u);
  assert.throws(() => parseCaseWorkspaceHash("case/bootstrap-dossier-0000/run/unknown"), /unsupported tab/u);
});

test("failed case/run read detaches every previous claim and disables case-bound actions", () => {
  const { clearCaseWorkspace, setDocument } = loadWorkspaceHelpers();
  const ids = [
    "where", "workspace-title", "workspace-summary", "current-case-title", "current-case-summary",
    "workspace-statement", "workspace-established", "workspace-unresolved", "workspace-scope",
    "workspace-status-row", "selected-case-snapshot", "case-select-controls", "case-select", "run-select",
    "open-current-proof", "review-workflow", "review-target", "review-kind", "reviewer-label", "review-body",
    "review-save-button", "review-save-status", "review-boundary-note", "workspace-run-list",
    "workspace-attempts-content", "workspace-explain-content", "workspace-review-content",
    "workspace-sources-content", "technical-evidence-body", "latest-proof-status", "latest-proof-title",
    "latest-proof-copy", "latest-proof-metrics", "latest-proof-age", "latest-proof-sources",
    "technical-evidence", "review-note-list", "review-storage-state", "review-store-details",
    "review-store-summary", "review-store-detail", "tavily-research-button", "tavily-research-status", "tavily-research-results",
  ];
  const document = new FakeDocument(ids);
  setDocument(document);
  for (const element of document.elements.values()) element.textContent = "Bootstrap List.mem_pair kernel passed; five tiers";
  document.getElementById("case-select").value = "bootstrap-dossier-0000";
  document.getElementById("run-select").value = "bootstrap-run";
  document.getElementById("review-body").value = "draft note from previous case";
  document.getElementById("technical-evidence").open = true;
  document.getElementById("review-store-details").open = true;
  document.getElementById("review-storage-state").textContent = "1 note for Bootstrap";
  document.getElementById("review-store-summary").textContent = "Expanded local storage path";
  document.getElementById("tavily-research-button").disabled = false;
  document.getElementById("tavily-research-status").textContent = "Ready for a bounded Tavily search.";
  document.getElementById("tavily-research-results").replaceChildren(new FakeElement("previous-case-result"));
  const reviewContainer = document.getElementById("workspace-review-content");
  const workflow = document.getElementById("review-workflow");
  const staleReview = new FakeElement("stale-review");
  reviewContainer.replaceChildren(workflow, staleReview);

  clearCaseWorkspace("selected Nat.add_assoc run is not the exact run in the pinned M4/M6 audit");

  for (const id of [
    "workspace-title", "workspace-summary", "current-case-title", "current-case-summary", "workspace-statement",
    "workspace-established", "workspace-unresolved", "workspace-scope", "workspace-status-row", "selected-case-snapshot",
    "workspace-run-list", "workspace-attempts-content", "workspace-explain-content",
    "workspace-sources-content", "technical-evidence-body", "latest-proof-title", "latest-proof-copy", "latest-proof-metrics",
  ]) {
    const text = document.getElementById(id).textContent;
    assert.doesNotMatch(text, /List\.mem_pair|Bootstrap|five tiers|kernel passed/iu, id);
  }
  assert.equal(document.getElementById("case-select").value, "");
  assert.equal(document.getElementById("case-select").disabled, false, "owner can recover by choosing a verified case");
  assert.equal(document.getElementById("run-select").disabled, true);
  assert.equal(document.getElementById("open-current-proof").disabled, true);
  for (const id of ["review-target", "review-kind", "reviewer-label", "review-body", "review-save-button"]) {
    assert.equal(document.getElementById(id).disabled, true, id);
  }
  assert.equal(document.getElementById("review-body").value, "");
  assert.match(document.getElementById("review-note-list").textContent, /Saved notes remain stored/);
  assert.equal(workflow.parentNode, reviewContainer, "the disabled review form and persisted-note panel remain mounted");
  assert.equal(staleReview.parentNode, null, "old review-binding notices are removed");
  assert.equal(document.getElementById("technical-evidence").open, false);
  assert.equal(document.getElementById("review-store-details").open, false);
  assert.equal(document.getElementById("review-store-summary").textContent, "Local feedback storage details");
  assert.equal(document.getElementById("review-storage-state").textContent, "No verified case · note scope unavailable");
  assert.equal(document.getElementById("latest-proof-status").hidden, true);
  assert.equal(document.getElementById("tavily-research-button").disabled, true);
  assert.equal(document.getElementById("tavily-research-results").children.length, 0);
  assert.match(document.getElementById("tavily-research-status").textContent, /Select a verified public case/u);
});

test("pending case reads use pending wording for evidence and proof details", () => {
  const { clearCaseWorkspace, setDocument } = loadWorkspaceHelpers();
  const ids = [
    "workspace-run-list", "workspace-attempts-content", "workspace-explain-content",
    "workspace-sources-content", "technical-evidence-body", "latest-proof-metrics",
    "latest-proof-sources", "technical-evidence",
  ];
  const document = new FakeDocument(ids);
  setDocument(document);

  clearCaseWorkspace("Verifying the selected case", { pending: true, caseID: "two-congruence-example" });

  for (const [id, expected] of [
    ["workspace-run-list", /Checking saved attempts/u],
    ["workspace-attempts-content", /Checking the exact saved attempt details/u],
    ["workspace-explain-content", /Checking the saved explanation source/u],
    ["workspace-sources-content", /Checking the exact saved source references/u],
    ["technical-evidence-body", /Checking exact source paths and proof input/u],
    ["latest-proof-metrics", /Checking the saved proof and metric receipts/u],
    ["latest-proof-sources", /Checking saved proof source references/u],
  ]) {
    const text = document.getElementById(id).textContent;
    assert.match(text, expected, id);
    assert.doesNotMatch(text, /failed read|did not reopen|unavailable/u, id);
  }
});

test("M6 panel title reflects whether the measurement can be attached or is already attached", () => {
  const { source } = loadWorkspaceHelpers();
  assert.match(source, /<h3 id="m6-dossier-title">Checking saved structural measurement<\/h3>/u);
  assert.match(source, /view\.status==="AVAILABLE_TO_ATTACH"[\s\S]{0,180}title\.textContent="Attach the checked measurement"/u);
  assert.match(source, /view\.status==="ATTACHED_AND_REOPENED"[\s\S]{0,130}title\.textContent="Measurement already attached"/u);
  assert.match(source, /title\.textContent="Measurement status unavailable"/u);
});

test("historical M0 notices attach to the exact queue item when problem and status match", () => {
  const { source } = loadWorkspaceHelpers();
  assert.match(source, /queueCardByItemID\.set\(item\.item_id,card\)/u);
  assert.match(source, /queueCardByItemID\.get\(item\.item_id\)/u);
  assert.doesNotMatch(source, /\[\.\.\.list\.children\]\.find\(node=>node\.querySelector\("h3"\)\?\.textContent===item\.problem_id\+" · "\+item\.status\)/u);
});

test("review note counts separate the selected case from the complete local record", () => {
  const { reviewNoteCounts, reviewNoteScopeSummary } = loadWorkspaceHelpers();
  const notes = [
    { target: { case_id: "nat-add-assoc" } },
    { target: { case_id: "bootstrap-dossier-0000" } },
  ];
  const counts = reviewNoteCounts(notes, "bootstrap-dossier-0000");
  assert.equal(counts.caseCount, 1);
  assert.equal(counts.totalCount, 2);
  assert.equal(reviewNoteScopeSummary(notes.slice(0, 1), "bootstrap-dossier-0000"), "0 notes for this case · 1 note across all cases");
  assert.equal(reviewNoteScopeSummary(notes, "bootstrap-dossier-0000"), "1 note for this case · 2 notes across all cases");
});

test("late context responses cannot overwrite the newest selection", () => {
  const { createCaseContextRequestGuard } = loadWorkspaceHelpers();
  const requests = createCaseContextRequestGuard();
  const first = requests.begin();
  let view = "first case loading";
  const newest = requests.begin();
  view = "newer failed-run state";

  if (requests.isCurrent(first)) view = "stale Bootstrap response";
  assert.equal(view, "newer failed-run state");
  assert.equal(requests.isCurrent(newest), true);
  requests.invalidate();
  assert.equal(requests.isCurrent(newest), false);
});

test("case transition clears old Tavily results and rejects a delayed response", async () => {
  const { clearCaseWorkspace, createCaseContextRequestGuard, tavilyResearchContextMatches, source, setDocument } = loadWorkspaceHelpers();
  const document = new FakeDocument(["tavily-research-button", "tavily-research-status", "tavily-research-results"]);
  setDocument(document);
  const requests = createCaseContextRequestGuard();
  const oldContext = { case_id: "forall-n-n-eq-n" };
  const oldRequest = requests.begin();
  let selectedCaseID = oldContext.case_id;
  let selectedContext = oldContext;
  const button = document.getElementById("tavily-research-button");
  const status = document.getElementById("tavily-research-status");
  const results = document.getElementById("tavily-research-results");
  button.disabled = false;
  status.textContent = "Ready for a bounded Tavily search.";
  results.replaceChildren(new FakeElement("old-case-result"));

  let resolveDelayedResponse;
  const delayedResponse = new Promise((resolve) => { resolveDelayedResponse = resolve; });
  const applyResponseWhenReady = async () => {
    const response = await delayedResponse;
    if (!tavilyResearchContextMatches(requests, oldRequest, oldContext.case_id, oldContext, selectedCaseID, selectedContext)) return;
    results.replaceChildren(...response.records.map((record) => new FakeElement(record.case_id)));
    button.disabled = !response.ready;
  };
  const staleApply = applyResponseWhenReady();

  requests.begin();
  selectedCaseID = "two-congruence-example";
  selectedContext = null;
  clearCaseWorkspace("Verifying the selected case", { pending: true, caseID: selectedCaseID });
  assert.equal(button.disabled, true);
  assert.equal(results.children.length, 0);
  assert.match(status.textContent, /hidden while the selected case is being verified/u);

  resolveDelayedResponse({ ready: true, records: [{ case_id: oldContext.case_id }] });
  await staleApply;
  assert.equal(button.disabled, true, "a delayed prior-case readiness result cannot enable search for the new selection");
  assert.equal(results.children.length, 0, "a delayed prior-case response cannot restore its results");
  assert.match(source, /async function refreshTavilyResearch[\s\S]*?requestID=caseContextRequest\.current\(\)[\s\S]*?tavilyResearchContextMatches/u, "the production research read uses the same context-generation guard");
});

test("attempt summary stays bound to the selected case and reports only its linked M6 evidence", () => {
  const { caseAttemptSummary } = loadWorkspaceHelpers();
  const checkedRun = {
    run_id: "bootstrap0000-m4-lean-example",
    status: "PASSED",
    kernel_passed: true,
    axioms_passed: true,
  };
  const bootstrap = caseAttemptSummary({
    case_id: "bootstrap-dossier-0000",
    problem_id: "mathlib_list_mem_pair_v4331",
    title: "Mathlib lemma List.mem_pair",
    runs: [checkedRun],
    selected_run: checkedRun,
    metrics: { state: "NO_M6_RECEIPT_FOR_THIS_CASE" },
  });
  assert.match(bootstrap, /passed the formal proof check and axiom audit/u);
  assert.match(bootstrap, /M6 is not linked to this selected proof: no proof-structure measurement is available for this run/u);
  assert.match(bootstrap, /M6 is not linked to this selected proof/u);
  assert.doesNotMatch(bootstrap, /List\.mem_pair|Nat\.add_assoc|Bootstrap #0000/u);
  assert.doesNotMatch(bootstrap, /233 expression nodes/u);

  const natRun = { ...checkedRun, run_id: "r0b-solve-local-control-20261023-r3" };
  const nat = caseAttemptSummary({
    case_id: "nat-add-assoc",
    problem_id: "nat-add-assoc",
    title: "Associativity of natural-number addition",
    runs: [natRun],
    selected_run: natRun,
    metrics: {
      state: "EXECUTED_PASS",
      metrics: { core_expr_nodes: 233, core_expr_depth: 17, binder_nodes: 4 },
    },
  });
  assert.match(nat, /Proof-structure measurements recorded 233 expression nodes, depth 17, and 4 binders/u);
  assert.match(nat, /not proof quality/u);
  assert.doesNotMatch(nat, /Nat\.add_assoc|Bootstrap #0000|M[0-9]/u);

  const childRun = { run_id: "prime-sqrt2-direct-parent-child-20261028-r2", status: "COMPILED_REUSE_PASS" };
  const child = caseAttemptSummary({
    case_id: "hero-sqrt2-parent-reuse-r2",
    problem_id: "hero-sqrt2-parent-reuse-r2",
    title: "Square root of two: reuse the checked prime lemma",
    claim_class: "COMPILED_PARENT_REUSE",
    runs: [childRun],
    selected_run: childRun,
  });
  assert.match(child, /saved child integration compilation passed with exact parent reuse/u);
  assert.match(child, /no separate standard M4 child receipt or meaning review is linked/u);
  assert.doesNotMatch(child, /does not have a recorded pass for both proof checks/u);
  const childWithoutClaimClass = caseAttemptSummary({
    case_id: "hero-sqrt2-parent-reuse-r2",
    problem_id: "hero-sqrt2-parent-reuse-r2",
    runs: [childRun],
    selected_run: childRun,
  });
  assert.match(childWithoutClaimClass, /saved child integration compilation passed with exact parent reuse/u);
  assert.doesNotMatch(childWithoutClaimClass, /does not have a recorded pass for both proof checks/u);
});

test("owner-facing case labels explain the theorem and keep run identities out of the summary", () => {
  const { caseDisplayTitle, friendlyClaimClass, friendlyRunTime, friendlyRunOutcome, friendlyRunLabel, friendlyReviewState } = loadWorkspaceHelpers();
  assert.equal(caseDisplayTitle({
    case_id: "bootstrap-dossier-0000",
    problem_id: "mathlib_list_mem_pair_v4331",
    title: "Mathlib lemma List.mem_pair",
  }), "Membership in a two-item list");
  assert.equal(caseDisplayTitle({
    case_id: "nat-add-assoc",
    problem_id: "nat-add-assoc",
    title: "Nat.add_assoc",
  }), "Natural-number addition is associative");
  assert.equal(caseDisplayTitle({ title: "Associativity of natural-number addition" }), "Associativity of natural-number addition");
  assert.equal(friendlyClaimClass("BOOTSTRAP/CALIBRATION"), "Known result · setup check");
  const sampleRun = {
    recorded_at_utc: "2026-10-21T03:26:53Z",
    run_id: "secret-run-id-1234567890",
    status: "PASSED",
    kernel_passed: true,
    axioms_passed: true,
  };
  const runLabel = friendlyRunLabel(sampleRun);
  assert.match(friendlyRunTime(sampleRun), /Oct|2026/u);
  assert.equal(friendlyRunOutcome(sampleRun), "Proof checks passed");
  assert.match(runLabel, /Proof checks passed/u);
  assert.match(runLabel, /Oct|2026/u);
  assert.doesNotMatch(runLabel, /secret-run-id|PASSED/u);
  assert.equal(friendlyRunLabel({ status: "PASSED", kernel_passed: true, axioms_passed: false }), "Time not recorded · Proof checks not all passed");
  const childRun = { run_id: "prime-sqrt2-direct-parent-child-20261028-r2", status: "COMPILED_REUSE_PASS" };
  const childContext = { claim_class: "COMPILED_PARENT_REUSE" };
  assert.equal(friendlyRunOutcome(childRun, childContext), "Saved child integration compilation passed · exact parent reused; standard M4 receipt not recorded");
  assert.match(friendlyRunLabel(childRun, childContext), /Saved child integration compilation passed · exact parent reused; standard M4 receipt not recorded/u);
  assert.equal(friendlyRunOutcome(childRun, { case_id: "hero-sqrt2-parent-reuse-r2" }), "Saved child integration compilation passed · exact parent reused; standard M4 receipt not recorded");
  assert.equal(friendlyReviewState("MISSING · no permission for an independent review is recorded", "review_scope"), "Not provided yet · no permission for an independent review is recorded");
  assert.equal(friendlyReviewState("BLOCKED · no clearance yet", "m7"), "Waiting on required input · no clearance yet");
  assert.match(friendlyReviewState("Obtain fresh item-scoped provider-input clearance for an independent reviewer.", "next_action"), /permission to send this case to an independent reviewer/u);
});

function loadLocalPaperJobUI({ requestPending = false } = {}) {
  class PaperElement extends FakeElement {
    constructor(tag = "div") { super(); this.tagName = tag; this.listeners = new Map(); }
    appendChild(child) { this.children.push(child); child.parentNode = this; return child; }
    addEventListener(name, callback) { this.listeners.set(name, callback); }
  }
  const fields = ["paper_id", "paper_version", "case_id", "source_sha256", "statement_sha256"];
  const ids = ["local-paper-job-form", "local-paper-job-admitted", "local-paper-job-run", "local-paper-job-status", "local-paper-job-results", "problem-queue-summary", "problem-queue-intake", "problem-queue-freeze", "problem-queue-pause", "problem-queue-select", ...fields.map(key => "local-paper-job-" + key.replaceAll("_", "-"))];
  const nodes = new Map(ids.map(id => [id, new PaperElement()]));
  nodes.get("problem-queue-select").options = [];
  const document = { getElementById: id => nodes.get(id), createElement: tag => new PaperElement(tag) };
  const html = fs.readFileSync(path.join(__dirname, "..", "ui", "prototype", "index.html"), "utf8");
  const begin = "/* LOCAL_PAPER_JOB_TEST_BEGIN */", end = "/* LOCAL_PAPER_JOB_TEST_END */";
  const start = html.indexOf(begin), finish = html.indexOf(end, start + begin.length);
  assert.ok(start > 0 && finish > start, "local paper handlers remain testable in the existing intake");
  const submit = html.match(/      async function submitProblemQueueAction\(payload\)\{[^\r\n]+/u)?.[0];
  assert.ok(submit, "exercise the existing queue POST helper");
  const stable = html.match(/      function stableReviewJson\(value\)\{[^\r\n]+/u)?.[0];
  assert.ok(stable, "reuse the existing canonical review serializer");
  const queue = { local_paper_jobs: [], local_paper_options: [], items: [], max_items: 8, paused: false };
  const requests = [];
  let responseQueue = queue, responseOK = true, release;
  const pending = requestPending ? new Promise(resolve => { release = resolve; }) : Promise.resolve();
  const sandbox = {
    module: { exports: {} }, document, URL, window: { location: { href: "http://127.0.0.1:55135/ui/prototype/index.html#intake" } },
    problemQueueCurrent: queue, reviewApiAvailable: () => true,
    ensurePreviewCapabilities: async () => ({ status: "ready" }), refreshQueuePlanControl() {},
    appendText(parent, tag, text, className = "") { const child = document.createElement(tag); child.textContent = text; child.className = className; parent.appendChild(child); return child; },
    fetch: async (url, options) => { requests.push({ url, options, payload: JSON.parse(options.body) }); await pending; return { ok: responseOK, json: async () => responseQueue }; },
  };
  sandbox.renderProblemQueue = value => { sandbox.problemQueueCurrent = value; sandbox.module.exports.renderLocalPaperJobs(value); };
  vm.runInNewContext(stable + "\n" + html.slice(start + begin.length, finish) + "\n" + submit + "\nmodule.exports = { bindLocalPaperJobForm, runLocalPaperJob, renderLocalPaperJobs, localPaperJobEvidenceURL };", sandbox);
  const api = sandbox.module.exports;
  api.bindLocalPaperJobForm();
  api.renderLocalPaperJobs(queue);
  return { api, nodes, requests, html, queue, sandbox,
    setResponse(value) { responseQueue = value; }, release() { release?.(); },
    setRefusal(error) { responseOK = false; responseQueue = { error }; },
    setRequest(request) { for (const field of fields) nodes.get("local-paper-job-" + field.replaceAll("_", "-")).value = request[field] || ""; },
    submit() { let prevented = false; nodes.get("local-paper-job-form").listeners.get("submit")({ preventDefault() { prevented = true; } }); assert.equal(prevented, true); },
  };
}

const localPaperOutcome = overrides => ({ reason: "No supported exact target was supplied.", provider_calls: 0, cost_micro_usd: 0, learning_eligibility: false, ...overrides });
function checkedPaperJob() {
  return { job_id: "stable-job", status: "CHECKED_LOCAL_STATEMENT", request: { paper_id: "cleared-local-source", paper_version: "revision-2", case_id: "saved-case", source_sha256: "a".repeat(64), statement_sha256: "b".repeat(64) }, outcome: localPaperOutcome({ statement: "Exact synthetic fixture statement", result: { least_nonnegative: "13", exact_period: "18" }, artifact_sha256: "c".repeat(64), limits: "Pinned inputs only" }) };
}
function checkedPaperResponse(ui, job, action = "PRODUCE_AND_CHECK") {
  return { ...ui.queue, local_paper_jobs: [job], local_paper_job_id: job.job_id, local_paper_job_verified: job.job_id, local_paper_job_action: action };
}
const flushPaperHandlers = async () => { for (let i = 0; i < 5; i += 1) await new Promise(resolve => setImmediate(resolve)); };
function findPaperElement(root, predicate) { if (predicate(root)) return root; for (const child of root.children) { const found = findPaperElement(child, predicate); if (found) return found; } return null; }

test("local statement form posts an unknown source through the existing queue action and shows its unresolved record", async () => {
  const ui = loadLocalPaperJobUI();
  const request = { paper_id: "unknown-source", paper_version: "v1", case_id: "", source_sha256: "", statement_sha256: "" };
  ui.setRequest(request);
  ui.setResponse({ ...ui.queue, local_paper_jobs: [{ job_id: "job-unknown", status: "UNRESOLVED", request, outcome: localPaperOutcome({ reason: "Unknown source <img src=x onerror=alert(1)>" }) }] });
  ui.submit(); await flushPaperHandlers();
  assert.equal(ui.requests.length, 1);
  assert.equal(new URL(ui.requests[0].url).pathname, "/api/problem-queue");
  assert.equal(ui.requests[0].options.method, "POST");
  assert.equal(ui.requests[0].options.credentials, "same-origin");
  assert.deepEqual(ui.requests[0].payload, { schema_version: "mathcase-problem-queue-command-v1", action: "local_paper_job", request });
  const results = ui.nodes.get("local-paper-job-results");
  assert.match(results.textContent, /Unresolved · review needed/u);
  assert.match(results.textContent, /Unknown source <img src=x onerror=alert\(1\)>/u);
  assert.equal(findPaperElement(results, element => element.tagName === "img"), null);
  assert.match(results.textContent, /Whole-paper verification and semantic review are not established/u);
  assert.match(results.textContent, /No Lean or provider call; \$0 provider cost/u);
  assert.equal(ui.nodes.get("local-paper-job-run").disabled, false);
  assert.match(ui.html, /id="local-paper-job-paper-id"[^>]*required/u);
  assert.match(ui.html, /@media\(max-width:760px\).*\.workspace-grid\{grid-template-columns:1fr\}/u);
});

test("duplicate form clicks stay single-flight and replay submits the saved exact binding after form edits", async () => {
  const ui = loadLocalPaperJobUI({ requestPending: true });
  const request = { paper_id: "cleared-local-source", paper_version: "revision-2", case_id: "saved-case", source_sha256: "a".repeat(64), statement_sha256: "b".repeat(64) };
  const job = { job_id: "stable-job", status: "CHECKED_LOCAL_STATEMENT", request, outcome: localPaperOutcome({ statement: "Exact synthetic fixture statement", result: { least_nonnegative: "13", exact_period: "18" }, artifact_sha256: "c".repeat(64), evidence_url: "/api/local-computation-artifact?case_id=saved-case&artifact_sha256=" + "c".repeat(64), limits: "Pinned inputs only" }) };
  ui.setRequest(request); ui.setResponse(checkedPaperResponse(ui, job));
  ui.submit(); await flushPaperHandlers(); ui.submit();
  assert.equal(ui.requests.length, 1, "a second click while pending must not POST again");
  assert.equal(ui.nodes.get("local-paper-job-run").disabled, true);
  ui.release(); await flushPaperHandlers();
  const results = ui.nodes.get("local-paper-job-results");
  assert.match(results.textContent, /Exact local statement checked/u);
  assert.match(results.textContent, /"least_nonnegative": "13"/u);
  const evidence = findPaperElement(results, element => element.tagName === "a");
  assert.equal(evidence.href, "http://127.0.0.1:55135" + job.outcome.evidence_url);
  ui.setRequest({ paper_id: "other-source", paper_version: "other-version" });
  ui.setResponse(checkedPaperResponse(ui, job, "REPLAY"));
  const replay = findPaperElement(results, element => element.tagName === "button");
  replay.listeners.get("click")(); await flushPaperHandlers();
  assert.equal(ui.requests.length, 2);
  assert.deepEqual(ui.requests[1].payload.request, request, "replay must ignore current form edits");
  ui.api.renderLocalPaperJobs({ ...ui.sandbox.problemQueueCurrent, local_paper_job_verified: null });
  assert.match(ui.nodes.get("local-paper-job-results").textContent, /stable-job/u, "reopening the queue retains its immutable job identity");
  assert.match(ui.nodes.get("local-paper-job-results").textContent, /Saved certificate recomputed during this visit/u, "a matching read keeps the earlier replay observation without claiming the read replayed it");
  assert.match(ui.nodes.get("local-paper-job-results").textContent, /Reading the saved job does not run another check/u);
});

test("checked job labels require a request-bound successful POST response, not read metadata", async () => {
  const untouched = loadLocalPaperJobUI(), job = checkedPaperJob();
  untouched.api.renderLocalPaperJobs(checkedPaperResponse(untouched, job));
  assert.match(untouched.nodes.get("local-paper-job-results").textContent, /Saved local check — replay to verify/u);
  for (const change of [
    value => { delete value.local_paper_job_verified; },
    value => { value.local_paper_job_verified = "different-job"; },
    value => { value.local_paper_job_id = "different-job"; },
    value => { delete value.local_paper_job_action; },
    value => { value.local_paper_job_action = "DOCUMENT_UNRESOLVED"; },
    value => { value.local_paper_jobs[0].outcome.artifact_sha256 = "c".repeat(63); },
    value => { value.local_paper_jobs[0].outcome.artifact_sha256 = "C".repeat(64); },
    value => { value.local_paper_jobs[0].request.statement_sha256 = "d".repeat(64); },
    value => { value.local_paper_jobs.push(structuredClone(value.local_paper_jobs[0])); },
  ]) {
    const ui = loadLocalPaperJobUI(), submitted = checkedPaperJob(), response = checkedPaperResponse(ui, structuredClone(submitted));
    change(response); ui.setResponse(response);
    assert.equal(await ui.api.runLocalPaperJob(submitted.request), true);
    const text = ui.nodes.get("local-paper-job-results").textContent;
    assert.match(text, /Saved local check — replay to verify/u);
    assert.doesNotMatch(text, /checked during this visit|recomputed during this visit/u);
  }
});

test("matching read polls retain producer verification by full canonical value during this visit", async () => {
  const ui = loadLocalPaperJobUI(), job = checkedPaperJob();
  ui.setResponse(checkedPaperResponse(ui, job));
  assert.equal(await ui.api.runLocalPaperJob(job.request), true);
  for (let poll = 0; poll < 3; poll++) {
    const reordered = JSON.parse(JSON.stringify(job), (key, value) => value && typeof value === "object" && !Array.isArray(value) ? Object.fromEntries(Object.entries(value).reverse()) : value);
    ui.sandbox.renderProblemQueue({ ...ui.queue, local_paper_jobs: [reordered] });
    const text = ui.nodes.get("local-paper-job-results").textContent;
    assert.match(text, /Exact local statement checked during this visit/u);
    assert.match(text, /The producer ran and the independent arithmetic checker recomputed this exact statement during this visit/u);
    assert.match(text, /Reading the saved job does not run another check/u);
    assert.equal(ui.requests.length, 1, "read polls must not POST or run a checker");
  }
});

test("a rejected queue projection cannot grant checked wording from response metadata", async () => {
  const ui = loadLocalPaperJobUI(), job = checkedPaperJob();
  ui.sandbox.renderProblemQueue({ ...ui.queue, local_paper_jobs: [job] });
  ui.setResponse(checkedPaperResponse(ui, job));
  ui.sandbox.renderProblemQueue = () => { throw new Error("The local problem queue failed its schema or size check."); };
  assert.equal(await ui.api.runLocalPaperJob(job.request), false);
  assert.match(ui.nodes.get("local-paper-job-results").textContent, /Saved local check — replay to verify/u);
  assert.doesNotMatch(ui.nodes.get("local-paper-job-results").textContent, /during this visit/u);
  assert.match(ui.nodes.get("local-paper-job-status").textContent, /Local job request stopped: The local problem queue failed its schema or size check/u);
});

test("visit verification stays separate for two saved jobs across polls and one changed result", async () => {
  const ui = loadLocalPaperJobUI(), first = checkedPaperJob(), second = checkedPaperJob();
  second.job_id = "second-job";
  second.request.case_id = "second-case";
  second.outcome.statement = "Another exact synthetic fixture statement.";
  second.outcome.artifact_sha256 = "d".repeat(64);
  ui.setResponse(checkedPaperResponse(ui, first));
  await ui.api.runLocalPaperJob(first.request);
  ui.setResponse({ ...checkedPaperResponse(ui, second, "REPLAY"), local_paper_jobs: [first, second] });
  await ui.api.runLocalPaperJob(second.request);
  ui.sandbox.renderProblemQueue({ ...ui.queue, local_paper_jobs: [first, second] });
  const cards = ui.nodes.get("local-paper-job-results").children;
  assert.match(cards[0].textContent, /Exact local statement checked during this visit/u);
  assert.match(cards[1].textContent, /Saved certificate recomputed during this visit/u);
  second.outcome.result.least_nonnegative = "14";
  ui.sandbox.renderProblemQueue({ ...ui.queue, local_paper_jobs: [first, second] });
  const changed = ui.nodes.get("local-paper-job-results").children;
  assert.match(changed[0].textContent, /Exact local statement checked during this visit/u);
  assert.match(changed[1].textContent, /Saved local check — replay to verify/u);
});

test("replay observations remain distinct from producer execution across read polls", async () => {
  const ui = loadLocalPaperJobUI(), job = checkedPaperJob();
  ui.setResponse(checkedPaperResponse(ui, job, "REPLAY"));
  await ui.api.runLocalPaperJob(job.request);
  ui.sandbox.renderProblemQueue({ ...ui.queue, local_paper_jobs: [structuredClone(job)] });
  const text = ui.nodes.get("local-paper-job-results").textContent;
  assert.match(text, /Saved certificate recomputed during this visit/u);
  assert.match(text, /producer did not run again/u);
  assert.doesNotMatch(text, /The producer ran and/u);
  assert.equal(ui.requests.length, 1);
});

test("changed request, claim, receipt or result invalidates visit verification even if the artifact hash is reused", async () => {
  for (const change of [
    job => { job.request.statement_sha256 = "d".repeat(64); },
    job => { job.outcome.statement = "A changed claim."; },
    job => { job.outcome.artifact_sha256 = "d".repeat(64); },
    job => { job.outcome.result.least_nonnegative = "14"; },
    job => { job.outcome.limits = "Changed evidence limits."; },
    job => { job.job_id = "rebound-job"; },
  ]) {
    const ui = loadLocalPaperJobUI(), job = checkedPaperJob(), original = structuredClone(job);
    ui.setResponse(checkedPaperResponse(ui, job));
    await ui.api.runLocalPaperJob(job.request);
    change(job);
    ui.sandbox.renderProblemQueue({ ...ui.queue, local_paper_jobs: [job] });
    assert.match(ui.nodes.get("local-paper-job-results").textContent, /Saved local check — replay to verify/u);
    ui.sandbox.renderProblemQueue({ ...ui.queue, local_paper_jobs: [original] });
    assert.match(ui.nodes.get("local-paper-job-results").textContent, /Saved local check — replay to verify/u, "returning old bytes after a changed binding does not restore a discarded observation");
  }
});

test("new page context and infrastructure outcomes never inherit earlier checked labels", async () => {
  const ui = loadLocalPaperJobUI(), job = checkedPaperJob();
  ui.setResponse(checkedPaperResponse(ui, job));
  await ui.api.runLocalPaperJob(job.request);
  const reloaded = loadLocalPaperJobUI();
  reloaded.api.renderLocalPaperJobs(checkedPaperResponse(reloaded, structuredClone(job)));
  assert.match(reloaded.nodes.get("local-paper-job-results").textContent, /Saved local check — replay to verify/u);
  const failed = { ...job, status: "INFRASTRUCTURE_ERROR", outcome: localPaperOutcome({ reason: "A local runtime failed; no mathematical conclusion." }) };
  ui.sandbox.renderProblemQueue({ ...ui.queue, local_paper_jobs: [failed] });
  assert.match(ui.nodes.get("local-paper-job-results").textContent, /Interrupted or failed · review needed/u);
  assert.doesNotMatch(ui.nodes.get("local-paper-job-results").textContent, /during this visit/u);
  ui.sandbox.renderProblemQueue({ ...ui.queue, local_paper_jobs: [job] });
  assert.match(ui.nodes.get("local-paper-job-results").textContent, /Saved local check — replay to verify/u);
});

test("background read polls cannot overwrite in-flight local-job feedback", async () => {
  const ui = loadLocalPaperJobUI({ requestPending: true }), job = checkedPaperJob();
  ui.setResponse(checkedPaperResponse(ui, job));
  const pending = ui.api.runLocalPaperJob(job.request);
  await flushPaperHandlers();
  const message = ui.nodes.get("local-paper-job-status").textContent;
  assert.match(message, /Saving the exact job binding and checking supported local arithmetic/u);
  for (const queue of [{ ...ui.queue, local_paper_jobs: [job] }, null]) {
    ui.sandbox.renderProblemQueue(queue);
    assert.equal(ui.nodes.get("local-paper-job-status").textContent, message);
    assert.equal(ui.nodes.get("local-paper-job-run").disabled, true);
  }
  ui.release();
  assert.equal(await pending, true);
  assert.match(ui.nodes.get("local-paper-job-results").textContent, /Exact local statement checked during this visit/u);
});

test("local statement form refuses malformed pins and paused or unsupported preview writes", async () => {
  const ui = loadLocalPaperJobUI();
  ui.setRequest({ paper_id: "source", source_sha256: "wrong" });
  ui.submit(); await flushPaperHandlers();
  assert.equal(ui.requests.length, 0);
  assert.match(ui.nodes.get("local-paper-job-status").textContent, /64 lowercase hexadecimal/u);
  ui.setRequest({ paper_id: "source" }); ui.sandbox.problemQueueCurrent = { ...ui.queue, paused: true };
  ui.submit(); await flushPaperHandlers();
  assert.equal(ui.requests.length, 0);
  assert.match(ui.nodes.get("local-paper-job-status").textContent, /resume its queue/u);
  ui.api.renderLocalPaperJobs({});
  assert.equal(ui.nodes.get("local-paper-job-run").disabled, true);
  assert.match(ui.nodes.get("local-paper-job-status").textContent, /no local statement-job support/u);
});

test("job evidence links must bind the same local case and artifact and preserve cost boundaries", () => {
  const { api, queue } = loadLocalPaperJobUI();
  const job = { job_id: "job", status: "CHECKED_LOCAL_STATEMENT", request: { paper_id: "source", paper_version: "v1", case_id: "case", source_sha256: "", statement_sha256: "" }, outcome: localPaperOutcome({ artifact_sha256: "c".repeat(64) }) };
  for (const evidence_url of ["javascript:alert(1)", "https://example.invalid/api/local-computation-artifact?case_id=case&artifact_sha256=" + "c".repeat(64), "/api/local-computation-artifact?case_id=other&artifact_sha256=" + "c".repeat(64), "/api/local-computation-artifact?case_id=case&artifact_sha256=" + "d".repeat(64)]) {
    assert.equal(api.localPaperJobEvidenceURL({ ...job, outcome: { ...job.outcome, evidence_url } }), null);
  }
  assert.throws(() => api.renderLocalPaperJobs({ ...queue, local_paper_jobs: [{ ...job, outcome: { ...job.outcome, provider_calls: 1 } }] }), /zero-cost and no-learning boundary/u);
});

test("an interrupted job resumes its original request and keeps a service refusal visible", async () => {
  const ui = loadLocalPaperJobUI();
  const request = { paper_id: "source", paper_version: "v1", case_id: "saved-case", source_sha256: "a".repeat(64), statement_sha256: "b".repeat(64) };
  ui.sandbox.problemQueueCurrent = { ...ui.queue, local_paper_jobs: [{ job_id: "interrupted-job", status: "INFRASTRUCTURE_ERROR", request, outcome: localPaperOutcome({ reason: "Interrupted before completion; no mathematical result is recorded." }) }] };
  ui.api.renderLocalPaperJobs(ui.sandbox.problemQueueCurrent);
  assert.match(ui.nodes.get("local-paper-job-results").textContent, /Interrupted or failed · review needed/u);
  const resume = findPaperElement(ui.nodes.get("local-paper-job-results"), element => element.tagName === "button");
  assert.equal(resume.textContent, "Resume saved job");
  ui.setRefusal("Pinned source unavailable; saved job retained.");
  resume.listeners.get("click")(); await flushPaperHandlers();
  assert.deepEqual(ui.requests[0].payload.request, request);
  assert.match(ui.nodes.get("local-paper-job-status").textContent, /Local job request stopped: Pinned source unavailable; saved job retained/u);
  assert.match(ui.nodes.get("local-paper-job-results").textContent, /interrupted-job/u);
  assert.equal(ui.nodes.get("local-paper-job-run").disabled, false);
});

test("choosing an admitted statement fills only its supplied exact pins and submits through the same form", async () => {
  const ui = loadLocalPaperJobUI();
  const request = { paper_id: "admitted-source", paper_version: "source-revision-3", case_id: "admitted-case", source_sha256: "d".repeat(64), statement_sha256: "e".repeat(64) };
  const option = { ...request, title: "Admitted synthetic arithmetic", statement: "The exact admitted test statement." };
  ui.sandbox.problemQueueCurrent = { ...ui.queue, local_paper_options: [option] };
  ui.api.renderLocalPaperJobs(ui.sandbox.problemQueueCurrent);
  const select = ui.nodes.get("local-paper-job-admitted");
  assert.equal(select.disabled, false);
  assert.equal(select.children.length, 2);
  assert.equal(select.children[1].textContent, "Admitted synthetic arithmetic · source-revision-3");
  select.value = select.children[1].value;
  select.listeners.get("change")();
  for (const [key, value] of Object.entries(request)) assert.equal(ui.nodes.get("local-paper-job-" + key.replaceAll("_", "-")).value, value);
  assert.match(ui.nodes.get("local-paper-job-status").textContent, /The exact admitted test statement/u);
  ui.setResponse({ ...ui.queue, local_paper_options: [option], local_paper_jobs: [{ job_id: "admitted-job", request, status: "UNRESOLVED", outcome: localPaperOutcome() }] });
  ui.submit(); await flushPaperHandlers();
  assert.deepEqual(ui.requests[0].payload.request, request);
  ui.api.renderLocalPaperJobs(ui.queue);
  assert.equal(select.disabled, true);
  assert.equal(ui.nodes.get("local-paper-job-run").disabled, false, "manual unresolved intake stays available without admitted options");
});

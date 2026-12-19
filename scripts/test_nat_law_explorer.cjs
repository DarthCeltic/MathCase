const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const explorer = require("../ui/prototype/nat-law-explorer.js");

const { FIXED_BINDINGS, RUN_ID, STATEMENT, PROOF, BOUNDARY } = explorer.constants;
const hash = async bytes => createHash("sha256").update(Buffer.from(bytes)).digest("hex");

class FakeElement {
  constructor(value = "") {
    this.value = value;
    this.textContent = "";
    this.hidden = true;
    this.disabled = false;
    this.href = "";
    this.dataset = {};
    this.files = [];
    this.attributes = new Map();
    this.listeners = new Map();
  }

  addEventListener(type, listener) {
    const handlers = this.listeners.get(type) || [];
    handlers.push(listener);
    this.listeners.set(type, handlers);
  }

  setAttribute(name, value) { this.attributes.set(name, String(value)); }
  removeAttribute(name) { this.attributes.delete(name); }
  getAttribute(name) { return this.attributes.has(name) ? this.attributes.get(name) : null; }

  click() {
    for (const listener of this.listeners.get("click") || []) listener({ target: this });
  }

  async dispatch(type) {
    for (const listener of this.listeners.get(type) || []) await listener({ target: this });
  }
}

function fixtureContext(tiers = ["PRIMARY_SCHOOL", "HIGH_SCHOOL", "UNDERGRADUATE", "GRADUATE", "DOCTORATE"].map(tier => ({ tier, explanation: "Synthetic validation fixture." }))) {
  const explanation = "Candidate explanation: regroup the same three natural numbers.";
  return {
    schema_version: "mathcase-case-context-v1",
    case_id: "nat-add-assoc",
    problem_id: "nat-add-assoc",
    claim_class: "BOOTSTRAP/CALIBRATION",
    lean_statement: STATEMENT,
    statement_sha256: FIXED_BINDINGS.statement_sha256,
    source_statement_comparison: { status: "TEXT_MATCH", semantic_review: "NOT_PERFORMED" },
    original_source: {
      declaration_name: "Nat.add_assoc",
      revision: FIXED_BINDINGS.source_revision,
      source_sha256: FIXED_BINDINGS.source_sha256,
      local_artifact_path: "data/local/source-cache/leanprover/lean4/819816b2e0a3bf405af45ae5c7af2491d8f5bee6/src/Init/Data/Nat/Basic.lean",
      license: "Apache-2.0"
    },
    selected_run: {
      run_id: RUN_ID,
      status: "PASSED",
      kernel_passed: true,
      axioms_passed: true,
      observed_axioms: ["propext", "Quot.sound"],
      lean_version: "Lean 4.33.1 commit 819816b2e0a3bf405af45ae5c7af2491d8f5bee6",
      proof: PROOF,
      proof_sha256: FIXED_BINDINGS.proof_sha256,
      statement_sha256: FIXED_BINDINGS.statement_sha256,
      receipt_sha256: FIXED_BINDINGS.m4_receipt_sha256
    },
    metrics: {
      state: "EXECUTED_PASS",
      linked_to_m4_generated_source: true,
      run_status: "EXECUTED_PASS",
      receipt_sha256: FIXED_BINDINGS.m6_metrics_receipt_sha256,
      run_receipt_sha256: FIXED_BINDINGS.m6_run_receipt_sha256,
      scope_note: "Elaborated Lean Expr shape only; this is not a proof-improvement judgment.",
      metrics: { schema: "mathcase-lean-expr-metrics-v2", core_expr_nodes: 233, core_expr_depth: 17, binder_nodes: 4 }
    },
    expositor: {
      state: "CANDIDATE_ONLY_NOT_ACCEPTED_M7",
      text: explanation,
      exposition_sha256: FIXED_BINDINGS.candidate_artifact_sha256,
      parent_run_id: RUN_ID,
      parent_proof_sha256: FIXED_BINDINGS.proof_sha256,
      candidate_artifact_path: FIXED_BINDINGS.candidate_artifact_path,
      candidate_artifact_sha256: FIXED_BINDINGS.candidate_artifact_sha256,
      tiers
    },
    dossier: {
      schema_version: "mathcase-dossier-v2",
      path: FIXED_BINDINGS.dossier_path,
      sha256: FIXED_BINDINGS.dossier_sha256,
      readiness: "NOT_READY",
      signed: false
    }
  };
}

async function exerciseImportUiState(context, envelope, dossierPath) {
  const ids = [
    "nat-explorer-n", "nat-explorer-m", "nat-explorer-k", "nat-explorer-run", "nat-explorer-download",
    "nat-explorer-open", "nat-explorer-file", "nat-explorer-status", "nat-explorer-output", "nat-explorer-left",
    "nat-explorer-right", "nat-explorer-left-intermediate", "nat-explorer-right-intermediate", "nat-explorer-result",
    "nat-explorer-run-id", "nat-explorer-proof-status", "nat-explorer-proof", "nat-explorer-statement-hash",
    "nat-explorer-source-hash", "nat-explorer-proof-hash", "nat-explorer-m4-hash", "nat-explorer-m6-hash",
    "nat-explorer-m6-run-hash", "nat-explorer-dossier-hash", "nat-explorer-dossier-link", "nat-explorer-metrics",
    "nat-explorer-explanation", "nat-explorer-explanation-status", "nat-explorer-dossier-status"
  ];
  const elements = new Map(ids.map(id => [`#${id}`, new FakeElement(["nat-explorer-n", "nat-explorer-m", "nat-explorer-k"].includes(id) ? "0" : "")]));
  const inputs = ["#nat-explorer-n", "#nat-explorer-m", "#nat-explorer-k"].map(id => elements.get(id));
  const controls = [...inputs, elements.get("#nat-explorer-run"), elements.get("#nat-explorer-download"), elements.get("#nat-explorer-open"), elements.get("#nat-explorer-file")];
  const panel = {
    hidden: false,
    dataset: {},
    querySelector(selector) {
      const element = elements.get(selector);
      if (!element) throw new Error("Unexpected explorer selector: " + selector);
      return element;
    },
    querySelectorAll(selector) {
      if (selector === "input,button") return controls;
      if (selector === "[data-nat-preset]") return [];
      throw new Error("Unexpected explorer selector list: " + selector);
    }
  };
  const previous = { document: global.document, window: global.window, fetch: global.fetch };
  const dossierBytes = fs.readFileSync(dossierPath);
  const candidateBytes = fs.readFileSync(path.resolve(FIXED_BINDINGS.candidate_artifact_path));
  global.document = { getElementById: () => panel };
  global.window = { location: { href: "http://127.0.0.1:55135/ui/prototype/index.html" } };
  global.fetch = async url => {
    const bytes = String(url).includes("nat-add-assoc-explanation-drafts-r4.json") ? candidateBytes : dossierBytes;
    return { ok: true, arrayBuffer: async () => Uint8Array.from(bytes).buffer };
  };

  try {
    await explorer.render(context);
    const status = elements.get("#nat-explorer-status");
    const output = elements.get("#nat-explorer-output");
    const runButton = elements.get("#nat-explorer-run");
    const fileInput = elements.get("#nat-explorer-file");

    inputs[0].value = "1.5";
    await inputs[0].dispatch("input");
    assert.equal(output.hidden, true, "editing a value clears the previous calculation");
    assert.match(status.textContent, /previous comparison is cleared/);
    runButton.click();
    assert.equal(inputs[0].getAttribute("aria-invalid"), "true", "invalid comparison marks the offending field");
    assert.match(status.textContent, /whole natural number/);

    const envelopeText = JSON.stringify(envelope);
    fileInput.files = [{ size: Buffer.byteLength(envelopeText), text: async () => envelopeText }];
    await fileInput.dispatch("change");
    assert.equal(inputs[0].value, envelope.payload.example.inputs.n);
    assert.equal(inputs[0].getAttribute("aria-invalid"), null, "successful import clears stale invalid styling");
    assert.equal(output.hidden, false, "successful import shows the recomputed result");
    assert.equal(elements.get("#nat-explorer-left").textContent, envelope.payload.example.left_grouping.result);
    assert.match(status.textContent, /reopened and recomputed/);

    inputs[1].value = "2";
    await inputs[1].dispatch("input");
    assert.equal(output.hidden, true, "editing after import clears the imported result");
    assert.match(status.textContent, /previous comparison is cleared/);
    assert.doesNotMatch(status.textContent, /reopened and recomputed/);
    runButton.click();
    assert.equal(output.hidden, false);
    assert.match(status.textContent, /Exact local comparison complete/);

    fileInput.files = [{ size: 1, text: async () => "{" }];
    await fileInput.dispatch("change");
    assert.equal(output.hidden, true, "failed import clears the previous result");
    assert.doesNotMatch(status.textContent, /reopened and recomputed/);
  } finally {
    if (previous.document === undefined) delete global.document; else global.document = previous.document;
    if (previous.window === undefined) delete global.window; else global.window = previous.window;
    if (previous.fetch === undefined) delete global.fetch; else global.fetch = previous.fetch;
  }
}

async function main() {
  assert.deepEqual(explorer.calculate({ n: "0", m: "0", k: "0" }).left_grouping, { intermediate: "0", result: "0" });
  assert.deepEqual(explorer.calculate({ n: "7", m: "7", k: "7" }).right_grouping, { intermediate: "14", result: "21" });
  const beyondSafe = explorer.calculate({ n: "9007199254740992", m: "1", k: "0" });
  assert.equal(beyondSafe.left_grouping.result, "9007199254740993");
  assert.equal(beyondSafe.right_grouping.result, "9007199254740993");
  assert.notEqual(String(Number("9007199254740992") + Number("1")), beyondSafe.left_grouping.result);
  for (const invalid of ["-1", "1.5", "1e3", "1+2", "", " ", "x".repeat(101)]) {
    assert.throws(() => explorer.calculate({ n: invalid, m: "0", k: "0" }), /whole natural number/);
  }

  const context = fixtureContext();
  const binding = await explorer.validateContext(context, hash);
  assert.equal(binding.case_id, "nat-add-assoc");
  assert.equal(binding.proof_sha256, FIXED_BINDINGS.proof_sha256);
  assert.equal(binding.m4.observed_axioms.join(", "), "propext, Quot.sound");
  assert.equal(binding.source.sha256, FIXED_BINDINGS.source_sha256);
  assert.equal(binding.m6_metrics_receipt_sha256, FIXED_BINDINGS.m6_metrics_receipt_sha256);
  assert.equal(binding.boundary.review_status, "DRAFT_ONLY");
  assert.equal(binding.boundary.example_class, "LOCAL_ARITHMETIC_EXAMPLE_ONLY");
  assert.equal(binding.dossier.readiness, "NOT_READY");
  assert.equal(binding.dossier.signed, false);

  const first = await explorer.createEnvelope(binding, { n: "0", m: "0", k: "0" }, hash, "2026-10-25T18:00:00.000Z");
  const second = await explorer.createEnvelope(binding, { n: "9007199254740992", m: "1", k: "0" }, hash, "2026-10-25T18:00:01.000Z");
  assert.equal(Object.hasOwn(first.payload.case_binding, "m4"), false, "the v1 export identity remains stable as display summaries grow");
  assert.deepEqual(first.payload.case_binding, second.payload.case_binding, "changing examples must not change theorem or receipt bindings");
  assert.equal(first.payload.case_binding.proof_sha256, second.payload.case_binding.proof_sha256);
  assert.equal(first.payload.case_binding.m6_metrics_receipt_sha256, second.payload.case_binding.m6_metrics_receipt_sha256);
  const reopened = await explorer.validateEnvelope(JSON.parse(JSON.stringify(second)), binding, hash);
  assert.equal(reopened.inputs.n, "9007199254740992");
  assert.equal(reopened.left_grouping.result, "9007199254740993");
  assert.equal(second.payload.boundary.gate_effect, "NONE");
  assert.equal(second.payload.boundary.training_use, "NOT_AUTHORIZED");
  const wrongResult = JSON.parse(JSON.stringify(second));
  wrongResult.payload.example.left_grouping.result = "9007199254740994";
  wrongResult.payload_sha256 = await explorer.sha256Json(wrongResult.payload, hash);
  await assert.rejects(explorer.validateEnvelope(wrongResult, binding, hash), /exact recomputation/);

  const otherCase = JSON.parse(JSON.stringify(second));
  otherCase.payload.case_binding.case_id = "different-case";
  otherCase.payload_sha256 = await explorer.sha256Json(otherCase.payload, hash);
  await assert.rejects(explorer.validateEnvelope(otherCase, binding, hash), /different case/);

  const changedProof = fixtureContext();
  changedProof.selected_run.proof += "\n-- edited";
  await assert.rejects(explorer.validateContext(changedProof, hash), /pinned Nat.add_assoc/);

  for (const mutate of [
    value => { value.original_source.source_sha256 = "0".repeat(64); },
    value => { value.selected_run.kernel_passed = false; },
    value => { value.selected_run.axioms_passed = false; },
    value => { value.selected_run.observed_axioms = ["unexpected_axiom"]; },
    value => { value.metrics.metrics.core_expr_nodes += 1; },
    value => { value.metrics.run_receipt_sha256 = "0".repeat(64); },
    value => { value.expositor.parent_proof_sha256 = "0".repeat(64); },
    value => { value.dossier.signed = true; },
    value => { value.dossier.readiness = "READY"; },
  ]) {
    const changed = fixtureContext();
    mutate(changed);
    await assert.rejects(explorer.validateContext(changed, hash), /pinned Nat.add_assoc/);
  }
  const syntheticBytes = Buffer.from(JSON.stringify({ schema_version: "synthetic-test-fixture" }));
  await assert.rejects(explorer.validateCandidateArtifactBytes(syntheticBytes, binding, context.expositor.tiers, hash), /pinned content hash/);
  await assert.rejects(explorer.validateDossierBytes(syntheticBytes, binding, hash), /pinned dossier hash/);
  await assert.rejects(explorer.validateCandidateArtifactBytes(syntheticBytes, { ...binding, case_id: "another-case" }, context.expositor.tiers, hash), /candidate explanation binding/);
  await assert.rejects(explorer.validateDossierBytes(syntheticBytes, { ...binding, case_id: "another-case" }, hash), /current dossier binding/);
  assert.deepEqual(second.payload.boundary, BOUNDARY);
  console.log("PASS public units: exact arithmetic, input bounds, synthetic context contracts, negative evidence bindings, export/reopen and tampered-result refusal.");

  const candidatePath = path.resolve(FIXED_BINDINGS.candidate_artifact_path);
  const dossierPath = path.resolve(FIXED_BINDINGS.dossier_path);
  if (process.argv.includes("--no-private-fixtures")) {
    console.log("SKIP private integration: candidate/dossier byte authentication and import/edit UI sequence disabled by --no-private-fixtures.");
    return;
  }
  if (!fs.existsSync(candidatePath) || !fs.existsSync(dossierPath)) {
    console.log("SKIP private integration: pinned candidate/dossier fixtures unavailable; no real byte-authentication or import/edit UI coverage claimed.");
    return;
  }
  const candidateBytes = fs.readFileSync(candidatePath);
  const candidateArtifact = JSON.parse(candidateBytes.toString("utf8"));
  const privateContext = fixtureContext(candidateArtifact.tiers);
  const privateBinding = await explorer.validateContext(privateContext, hash);
  const candidateBinding = await explorer.validateCandidateArtifactBytes(candidateBytes, privateBinding, privateContext.expositor.tiers, hash);
  assert.equal(candidateBinding.sha256, FIXED_BINDINGS.candidate_artifact_sha256);
  assert.equal(candidateBinding.tiers.length, 5, "the exact pinned explanation bundle reopens all five tiers");
  const doctorate = candidateBinding.tiers.find(tier => tier.tier === "DOCTORATE");
  assert.match(doctorate.explanation, /Bare `intro` introduces only the first quantified variable/u);
  assert.doesNotMatch(doctorate.explanation, /exposes n, m, and k/u);
  await assert.rejects(explorer.validateCandidateArtifactBytes(Buffer.concat([candidateBytes, Buffer.from(" ")]), privateBinding, privateContext.expositor.tiers, hash), /pinned content hash/);
  const dossierBytes = fs.readFileSync(dossierPath);
  const dossierBinding = await explorer.validateDossierBytes(dossierBytes, privateBinding, hash);
  assert.equal(dossierBinding.readiness, "NOT_READY");
  await assert.rejects(explorer.validateDossierBytes(Buffer.concat([dossierBytes, Buffer.from(" ")]), privateBinding, hash), /pinned dossier hash/);
  const privateEnvelope = await explorer.createEnvelope(privateBinding, { n: "9007199254740992", m: "1", k: "0" }, hash, "2026-10-25T18:00:01.000Z");
  if (!globalThis.crypto?.subtle) globalThis.crypto = require("node:crypto").webcrypto;
  await exerciseImportUiState(privateContext, privateEnvelope, dossierPath);
  console.log("PASS private integration: pinned candidate/dossier byte authentication, tamper refusal and import/edit UI state sequence.");
}

main().catch(error => { console.error(error); process.exitCode = 1; });

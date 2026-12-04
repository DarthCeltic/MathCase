const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const { webcrypto } = require("node:crypto");
const path = require("node:path");
const vm = require("node:vm");

(async () => {
  const source = await readFile(path.join(__dirname, "..", "visitor", "pipeline.js"), "utf8");
  const workbench = await readFile(path.join(__dirname, "..", "visitor", "workbench.js"), "utf8");
  const trustLabels = await readFile(path.join(__dirname, "..", "visitor", "trust-labels.js"), "utf8");
  const html = await readFile(path.join(__dirname, "..", "visitor", "index.html"), "utf8");
  const indexSource = await readFile(path.join(__dirname, "..", "visitor", "case-index.js"), "utf8");
  const indexContext = vm.createContext({ window: {} });
  vm.runInContext(indexSource, indexContext, { filename: "visitor/case-index.js" });
  const indexEntries = indexContext.window.MathCaseRegistryIndex.entries;
  assert.equal(indexEntries.length, 90);
  assert.equal(indexEntries.filter((entry) => entry.receipt_format).length, 90);
  const trustContext = vm.createContext({ window: {} });
  vm.runInContext(trustLabels, trustContext, { filename: "visitor/trust-labels.js" });
  const trust = trustContext.window.MathCaseTrustLabels;
  assert.deepEqual(trust.visibleSearchTags(["lean/formal-check", "exact-finite-computation"], "bounded_computation"), ["exact-finite-computation"]);
  assert.deepEqual(trust.visibleSearchTags(["lean/formal-check", "exact-finite-computation"], "lean_kernel_checked"), ["lean/formal-check", "exact-finite-computation"]);
  assert.doesNotMatch(trust.formatEvidence("bounded_computation", "historical_saved_receipt", ["lean/formal-check"]), /lean\/formal-check/);
  assert.match(trust.formatEvidence("lean_kernel_checked", "independently_recomputed", ["lean/formal-check"]), /lean\/formal-check/);
  const context = vm.createContext({
    window: { MathCaseRegistryIndex: { entries: [
      { id: "right-triangle-midpoint", title: "Check a right triangle's midpoint", purpose: "integer-coordinate triangle", live_checker: true, capability: "live-connector" },
    ] } },
    crypto: webcrypto, TextEncoder, BigInt,
  });
  vm.runInContext(source, context, { filename: "visitor/pipeline.js" });
  const api = context.window.MathCasePipeline;
  assert.ok(api);
  const good = await api.start("What is 2 + 2?");
  assert.equal(good.deterministicVerdict, "DETERMINISTIC_CHECKED_TRUE");
  assert.equal(good.formalTarget, "(2 + 2 : Nat) = 4");
  assert.equal(good.statementCheck.schema, "mathcase-statement-check-v1");
  assert.equal(good.statementCheck.control_status, "PASS_TRUE_AND_FALSE");
  assert.equal(good.statementCheck.controls.positive.verdict, "ARITHMETIC_TRUE");
  assert.equal(good.statementCheck.controls.changed.verdict, "ARITHMETIC_FALSE");
  assert.equal(good.statementCheck.review.human, "PENDING");
  assert.match(good.leanSource, /norm_num/);
  assert.match(good.claimSha256, /^[0-9a-f]{64}$/);
  const falseClaim = await api.start("2 + 2 = 5");
  assert.equal(falseClaim.deterministicVerdict, "DETERMINISTIC_CHECKED_FALSE");
  const general = await api.start("Every prime divides a square");
  assert.equal(general.status, "NEEDS_FORMALIZATION_REVIEW");
  assert.equal(general.formalTarget, "");
  assert.equal((await api.start("Can the triangle midpoint be checked?"))
    .caseSuggestions[0].caseId, "right-triangle-midpoint");
  assert.match(html, /id="selected-case-replay"/);
  assert.match(html, /id="selected-case-copy-replay"/);
  assert.match(html, /id="pipeline-copy-share"/);
  assert.match(html, /id="pipeline-share-evidence"/);
  assert.match(html, /id="pipeline-suggestion-status"/);
  assert.match(html, /id="pipeline-statement-check"/);
  assert.match(html, /id="selected-case-boundary"/);
  assert.match(html, /id="selected-case-receipt-format"/);
  assert.match(html, /id="selected-case-evidence-files"/);
  assert.match(html, /id="selected-case-evidence-list"/);
  assert.match(html, /id="selected-case-purpose"/);
  assert.match(html, /id="selected-case-evidence"/);
  assert.match(workbench, /replayCommand \|\| selected\?\.replay_command/);
  assert.match(workbench, /Changed-input boundary/);
  assert.match(workbench, /Receipt contract:/);
  assert.match(workbench, /receiptFormat: entry\.receipt_format/);
  assert.match(workbench, /evidenceClass: entry\.evidence_class/);
  assert.match(workbench, /MathCaseTrustLabels/);
  assert.match(html, /trust-labels\.js/);
  assert.match(workbench, /evidenceFiles: entry\.evidence_files/);
  assert.match(workbench, /selected-case-evidence-files/);
  assert.match(workbench, /Why this route:/);
  assert.match(workbench, /Open it on another device to resume the claim/);
  assert.match(workbench, /No bounded catalog route matched this clarification/);
  assert.match(workbench, /Use the package's changed-input control/);
  assert.match(workbench, /maxPipelineShareEvents/);
  assert.match(workbench, /Full diagnostics stay in the exported case or native receipt/);
  assert.match(workbench, /formalization_status: \["formalization_status", "status"\]/);
  assert.match(workbench, /deterministic_verdict: \["deterministic_verdict", "deterministicVerdict"\]/);
  assert.match(workbench, /evidence_status: \["evidence_status", "evidenceStatus"\]/);
  assert.match(workbench, /evidence_invalidated: \["evidence_invalidated", "evidenceInvalidated"\]/);
  assert.match(workbench, /statement_check: \["statement_check", "statementCheck"\]/);
  assert.match(workbench, /Meaning review is still required/);
  assert.match(workbench, /STALE_AFTER_CLARIFICATION/);
  assert.match(workbench, /Earlier evidence is invalidated/);
  console.log("pipeline visitor checks passed");
})().catch((error) => { console.error(error); process.exitCode = 1; });


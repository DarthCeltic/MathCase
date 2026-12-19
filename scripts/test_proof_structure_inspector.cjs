const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const inspector = require("../ui/prototype/proof-structure-inspector.js");

const inventoryPath = path.join(__dirname, "../", inspector.INVENTORY_PATH);
const sha256Bytes = async bytes => crypto.createHash("sha256").update(Buffer.from(bytes)).digest("hex");

function makeContext() {
  return {
    schema_version: "mathcase-case-context-v1",
    case_id: "nat-add-assoc",
    problem_id: "nat-add-assoc",
    claim_class: "BOOTSTRAP/CALIBRATION",
    statement_sha256: "8816c65f45064123345aea7ca20f21156c001e8fdb1c5897b88e5123f32cd7b6",
    original_source: { declaration_name: "Nat.add_assoc", revision: "819816b2e0a3bf405af45ae5c7af2491d8f5bee6" },
    selected_run: {
      run_id: "r0b-solve-local-control-20261023-r3",
      status: "PASSED",
      kernel_passed: true,
      axioms_passed: true,
      observed_axioms: ["propext", "Quot.sound"],
      statement_sha256: "8816c65f45064123345aea7ca20f21156c001e8fdb1c5897b88e5123f32cd7b6",
      proof_sha256: "25a4376e9cf1f423de2ae27137035614b2019cc7f3b0066e8cf0a1ecaf9155b1",
      receipt_sha256: "e4abfaac779a1508eda8534c3f20128c109c4e76575dd04ae63164170dbb4092",
      receipt_path: "data/local/verification/goal-continuation-2026-10-23/solve-local-r0b-control-r3/receipts/lean-3debdf3b11dcf0b051559b2f6a9ed3ad.json"
    },
    metrics: {
      state: "EXECUTED_PASS",
      receipt_sha256: "b8d9ff4222c1a4f024ea18b40412f3cfafbd829a1f860a862c7d57c88164d350",
      run_receipt_sha256: "1327209ab7f64f004c87eacfbb855ae16f30bae82f37a535c58ac3365827bdab",
      metrics: { constant_reference_nodes: 95 }
    }
  };
}

async function main() {
  const fixtureReferences = [
    { name: "Nat", declaration_type_occurrences: 20, proof_value_occurrences: 53, total_occurrences: 73 },
    { name: "HAdd.hAdd", declaration_type_occurrences: 4, proof_value_occurrences: 12, total_occurrences: 16 }
  ];
  assert.deepEqual(inspector.filterReferences(fixtureReferences, "nat"), [fixtureReferences[0]]);
  assert.deepEqual(inspector.filterReferences(fixtureReferences, "missing"), []);
  assert.equal(inspector.scopedCount(fixtureReferences[0], "statement"), 20);
  assert.equal(inspector.scopedCount(fixtureReferences[0], "proof"), 53);
  assert.equal(inspector.scopedCount(fixtureReferences[0], "combined"), 73);

  if (!fs.existsSync(inventoryPath)) {
    console.log("Proof structure inspector: local dependency inventory is absent; saved-evidence integration checks skipped, filter/scope behavior passed.");
    return;
  }
  const bytes = new Uint8Array(fs.readFileSync(inventoryPath));
  const context = makeContext();
  const inventory = JSON.parse(new TextDecoder().decode(bytes));
  assert.equal(await sha256Bytes(bytes), inspector.INVENTORY_SHA256);
  assert.deepEqual(await inspector.validateInventory(inventory, context), {
    statementOccurrences: 33,
    proofOccurrences: 95,
    totalOccurrences: 128,
    uniqueReferences: 9,
    unresolvedCount: 0
  });

  const options = { sha256Bytes };
  const view = await inspector.buildView(bytes, context, { scope: "proof", query: "HAdd.hAdd" }, options);
  assert.equal(view.schema_version, "mathcase-proof-structure-view-v1");
  assert.equal(view.case_binding.selected_case_run_id, "r0b-solve-local-control-20261023-r3");
  assert.equal(view.case_binding.m4_receipt_sha256, context.selected_run.receipt_sha256);
  assert.equal(view.inventory_binding.fresh_m6_reelaboration_binding.metrics_receipt_sha256 !== view.case_metrics_binding.metrics_receipt_sha256, true);
  assert.equal(view.case_metrics_binding.constant_reference_nodes, 95);
  assert.equal(view.references.length, 9, "the evidence export retains all rows while the search query filters presentation");
  assert.equal(inspector.filterReferences(view.references, view.presentation.query).length, 1);
  assert.match(view.evidence_boundaries.m6_identity, /separate fresh re-elaboration/);

  const reopened = await inspector.validateView(JSON.parse(JSON.stringify(view)), bytes, context, options);
  assert.equal(inspector.stableJson(reopened), inspector.stableJson(view));
  await assert.rejects(inspector.buildView(new Uint8Array([...bytes, 10]), context, {}, options), /pinned SHA-256/);
  await assert.rejects(inspector.buildView(bytes, { ...context, case_id: "another-case" }, {}, options), /selected Nat.add_assoc case/);
  await assert.rejects(inspector.buildView(bytes, { ...context, selected_run: { ...context.selected_run, receipt_sha256: "a".repeat(64) } }, {}, options), /selected Nat.add_assoc case/);

  const tamperedView = JSON.parse(JSON.stringify(view));
  tamperedView.case_binding.selected_case_run_id = "different-run";
  const { view_sha256: _ignored, ...tamperedBody } = tamperedView;
  tamperedView.view_sha256 = crypto.createHash("sha256").update(inspector.stableJson(tamperedBody), "utf8").digest("hex");
  await assert.rejects(inspector.validateView(tamperedView, bytes, context, options), /different case, run, M4\/M6, or inventory bytes/);

  console.log("Proof Structure Inspector: pinned inventory, 33/95/128 reconciled counts, 9 exact refs, M4 case/run binding, distinct M6 receipts, search/scopes, serialized reopen, and mismatch refusals passed.");
}

main().catch(error => { console.error(error); process.exitCode = 1; });

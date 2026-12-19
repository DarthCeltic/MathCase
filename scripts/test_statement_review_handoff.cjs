const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { createHash, webcrypto } = require("node:crypto");
const handoff = require("../ui/prototype/statement-review-handoff.js");

async function sha256(bytes) {
  const digest = await webcrypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), value => value.toString(16).padStart(2, "0")).join("");
}

async function digestObject(value) {
  return sha256(new TextEncoder().encode(handoff.stableJson(value)));
}

function preparedExampleRequest({ problem_id, problem_statement_sha256, lean_statement, source_id, source_revision, source_sha256, declaration_name, source_declaration_signature }) {
  return {
    problem_id,
    problem_title: problem_id,
    problem_statement_sha256,
    lean_statement,
    source_references: [{ source_id, revision: source_revision, content_sha256: source_sha256 }],
    source_context: {
      source_revision,
      source_file_sha256: source_sha256,
      declaration_name,
      declaration_signature: source_declaration_signature || lean_statement
    }
  };
}

async function savedListPairRequest() {
  const root = path.resolve(__dirname, "..");
  const readJSON = relativePath => JSON.parse(fs.readFileSync(path.join(root, relativePath), "utf8"));
  const caseRoot = "data/local/staging/bootstrap-dossier-0000";
  const localInputs = [
    `${caseRoot}/catalog.snapshot.v2.json`,
    `${caseRoot}/dossier-revision-v5.json`,
    `${caseRoot}/provider-input-fragment.lean`
  ];
  if (!localInputs.every(relativePath => fs.existsSync(path.join(root, relativePath)))) return null;
  const catalog = readJSON(`${caseRoot}/catalog.snapshot.v2.json`);
  const dossier = readJSON(`${caseRoot}/dossier-revision-v5.json`);
  const receiptPath = `${caseRoot}/receipts/${dossier.m4_receipt.evidence_id}.json`;
  if (!fs.existsSync(path.join(root, receiptPath))) return null;
  const receipt = readJSON(receiptPath);
  const problem = catalog.problems.find(item => item.id === dossier.problem.id);
  assert.ok(problem, "the saved M0 catalogue must contain the dossier's exact problem");
  const source = catalog.sources.find(item => item.id === problem.source_ids[0]);
  assert.ok(source, "the saved M0 catalogue must contain the problem's pinned source");
  const sourceFile = path.join(root, "data", "local", "source-cache", "leanprover-community", "mathlib4",
    source.revision, ...source.item_locator.split("/"));
  if (!fs.existsSync(sourceFile)) return null;
  const sourceHash = createHash("sha256").update(fs.readFileSync(sourceFile)).digest("hex");
  assert.equal(sourceHash, source.content_sha256, "the reopened source bytes must match the M0 source pin");
  const providerFragment = fs.readFileSync(path.join(root, "data", "local", "staging", "bootstrap-dossier-0000", "provider-input-fragment.lean"), "utf8");
  const signatureLine = providerFragment.split(/\r?\n/).find(line => /^lemma\s+List\.mem_pair\b/.test(line));
  assert.ok(signatureLine, "the saved provider-input fragment must identify the upstream declaration signature");
  const sourceDeclarationSignature = signatureLine.replace(/\s*:=\s*by\s*$/, "").trim();
  const declarationName = signatureLine.match(/^lemma\s+([\w.]+)/)?.[1];
  assert.ok(declarationName, "the upstream declaration name must parse from the saved fragment");
  return preparedExampleRequest({
    problem_id: problem.id,
    problem_statement_sha256: receipt.problem_statement_sha256,
    lean_statement: problem.lean_statement,
    source_id: source.id,
    source_revision: source.revision,
    source_sha256: sourceHash,
    declaration_name: declarationName,
    source_declaration_signature: sourceDeclarationSignature
  });
}

async function main() {
  const request = {
    schema_version: "mathcase-statement-review-request-v1",
    request_schema: "schemas/statement-review-request-v1.schema.json",
    status: "PREPARATION_ONLY",
    problem_id: "mathlib_mul_one_div",
    problem_title: "Synthetic theorem",
    problem_statement_sha256: "a".repeat(64),
    informal_statement: "For x and y, x * (1 / y) = x / y.",
    lean_statement: "theorem mul_one_div (x y : G) : x * (1 / y) = x / y",
    m0_binding: {
      snapshot_path: "data/local/staging/catalog.json",
      snapshot_file_sha256: "b".repeat(64),
      snapshot_content_sha256: "c".repeat(64),
      current_intake_source_uses: ["LOCAL_PROOF_ATTEMPT", "LOCAL_STORAGE"]
    },
    source_references: [{ source_id: "source-1", url: "https://example.invalid/source", item_locator: "Mathlib/Algebra/Group/Basic.lean", revision: "revision-1", content_sha256: "d".repeat(64) }],
    review_questions: ["Question one.", "Question two.", "Question three.", "Question four."],
    review_scope: ["Compare the statements."],
    reviewer_trust: { identity_status: "NOT_VERIFIED", response_schema: "schemas/statement-review-response-v1.schema.json" },
    boundary: { gate_effect: "NONE", queue_effect: "NONE", solver_dispatch: "NOT_AUTHORIZED_BY_THIS_PACKET" }
  };
  const contextBody = {
    schema_version: "mathcase-source-bound-declaration-context-v1",
    status: "SOURCE_BYTES_REOPENED",
    source_id: "source-1",
    item_locator: "Mathlib/Algebra/Group/Basic.lean",
    source_revision: "revision-1",
    source_file_sha256: "d".repeat(64),
    declaration_name: "mul_one_div",
    declaration_line: 6,
    declaration_signature: request.lean_statement,
    context_lines: [
      { line: 1, kind: "INHERITED_TYPE_VARIABLE", text: "variable {α β G M : Type*}" },
      { line: 2, kind: "SECTION", text: "section DivInvMonoid" },
      { line: 4, kind: "INHERITED_TYPE_CLASS_ASSUMPTION", text: "variable [DivInvMonoid G]" },
      { line: 6, kind: "DECLARATION_SIGNATURE", text: request.lean_statement }
    ],
    inherited_assumptions: [{ line: 4, kind: "INHERITED_TYPE_CLASS_ASSUMPTION", text: "variable [DivInvMonoid G]" }],
    availability_note: "Source bytes reopened for test fixture."
  };
  request.source_context = { ...contextBody, context_sha256: await digestObject(contextBody) };
  request.request_sha256 = await digestObject(request);
  assert.equal((await handoff.verifyRequest(request, sha256)).problem_id, request.problem_id);

  const queueBoundRequest = JSON.parse(JSON.stringify(request));
  queueBoundRequest.m0_binding.queue_item_binding = {
    item_id: "intake-mathlib_mul_one_div-123456789abc",
    case_id: "queue-mathlib_mul_one_div-123456789abc",
    intake_dossier_sha256: "e".repeat(64)
  };
  delete queueBoundRequest.request_sha256;
  queueBoundRequest.request_sha256 = await digestObject(queueBoundRequest);
  assert.equal((await handoff.verifyRequest(queueBoundRequest, sha256)).m0_binding.queue_item_binding.item_id, "intake-mathlib_mul_one_div-123456789abc");

  const tampered = { ...request, problem_title: "Changed after the request digest was made" };
  await assert.rejects(() => handoff.verifyRequest(tampered, sha256), /request hash/);
  const alteredContext = JSON.parse(JSON.stringify(request));
  alteredContext.source_context.inherited_assumptions[0].text = "variable [CommGroup G]";
  await assert.rejects(() => handoff.verifyRequest(alteredContext, sha256), /source context digest/);

  const mulOneDivRequest = preparedExampleRequest({
    problem_id: "mathlib_mul_one_div",
    problem_statement_sha256: "22c462c37589ae2d83868591c2f6afde2439cd54b669af127f06b0c2411a4fa8",
    lean_statement: "theorem mul_one_div (x y : G) : x * (1 / y) = x / y",
    source_id: "mathlib_group_basic_v4331",
    source_revision: "0df444a360eaa60ab8c11dca51a86af692955474",
    source_sha256: "1ba194c84c72d56d485334bb05b2a943627c3a73de91a0b939ab6fd5ea17d1b1",
    declaration_name: "mul_one_div"
  });
  const plainLanguage = handoff.ownerExplanation(mulOneDivRequest);
  assert.match(plainLanguage.goal, /reciprocal/);
  assert.equal(plainLanguage.example, "12 × (1 ÷ 3) = 12 ÷ 3 = 4");
  assert.equal(plainLanguage.another_example, "8 × (1 ÷ 2) = 8 ÷ 2 = 4");
  assert.match(plainLanguage.example_scope, /illustration only/);
  assert.match(plainLanguage.expert_scope, /DivInvMonoid G/);
  assert.match(handoff.ownerExplanation(request).example, /has not been prepared/);

  const natAssocRequest = preparedExampleRequest({
    problem_id: "nat-add-assoc",
    problem_statement_sha256: "8816c65f45064123345aea7ca20f21156c001e8fdb1c5897b88e5123f32cd7b6",
    lean_statement: "forall (n m k : Nat), (n + m) + k = n + (m + k)",
    source_id: "lean4-init-nat-basic",
    source_revision: "819816b2e0a3bf405af45ae5c7af2491d8f5bee6",
    source_sha256: "92edcd298633bc57f70cf6c9cea73a3b6f984b91b3c8cc8fcc72f57bada0ee36",
    declaration_name: "Nat.add_assoc"
  });
  assert.equal(handoff.ownerExplanation(natAssocRequest).example, "(2 + 3) + 4 = 2 + (3 + 4) = 9");
  const staleNatRevision = JSON.parse(JSON.stringify(natAssocRequest));
  staleNatRevision.source_context.source_revision = "stale-revision";
  assert.match(handoff.ownerExplanation(staleNatRevision).example, /has not been prepared/);
  assert.match(handoff.ownerExplanation({ ...natAssocRequest, problem_id: "nat_add_assoc" }).example, /has not been prepared/);
  const listPairRequest = await savedListPairRequest();
  if (listPairRequest) {
    assert.notEqual(listPairRequest.lean_statement, listPairRequest.source_context.declaration_signature,
      "the exact M0 proposition and the upstream declaration signature are distinct representations");
    assert.equal(handoff.ownerExplanation(listPairRequest).example, "In [3, 5], the value 5 appears because it matches one of the two entries.");
    const changedListStatement = { ...listPairRequest, lean_statement: "a ∈ [b, c]" };
    assert.match(handoff.ownerExplanation(changedListStatement).example, /has not been prepared/);
    const changedListSourceSignature = { ...listPairRequest, source_context: { ...listPairRequest.source_context, declaration_signature: "lemma List.mem_pair {a b : α} : a ∈ [b]" } };
    assert.match(handoff.ownerExplanation(changedListSourceSignature).example, /has not been prepared/);
    assert.match(handoff.ownerExplanation({ ...listPairRequest, problem_id: "mathcase_list_mem_pair_v4331" }).example, /has not been prepared/);
  } else {
    assert.match(handoff.ownerExplanation({ problem_id: "mathcase_list_mem_pair_v4331" }).example, /has not been prepared/);
    console.log("SKIP saved List.mem_pair binding: local M0/source evidence is unavailable in this checkout");
  }

  const queueReviewRoute = handoff.buildQueueReviewRoute("intake-mathlib_mul_one_div-1fe1ddf38256");
  assert.equal(queueReviewRoute, "#intake/review/intake-mathlib_mul_one_div-1fe1ddf38256");
  assert.equal(handoff.parseQueueReviewRoute(queueReviewRoute), "intake-mathlib_mul_one_div-1fe1ddf38256");
  assert.equal(handoff.parseQueueReviewRoute("#intake"), null);
  assert.throws(() => handoff.parseQueueReviewRoute("#intake/review"), /exact queue item/);
  assert.throws(() => handoff.parseQueueReviewRoute("#intake/review/invalid/id"), /exact queue item/);
  assert.throws(() => handoff.buildQueueReviewRoute("../other"), /invalid queue item ID/);

  const ownerFeedback = handoff.createOwnerFeedbackRecord(
    queueBoundRequest,
    "EXPLORE_AS_WRITTEN",
    "REQUEST_QUALIFIED_REVIEW",
    "2026-10-26T12:00:00.000Z"
  );
  assert.equal(ownerFeedback.status, "OWNER_FEEDBACK_ONLY");
  assert.equal(ownerFeedback.queue_item_binding.item_id, "intake-mathlib_mul_one_div-123456789abc");
  assert.equal(ownerFeedback.boundary.trusted_mathematical_acceptance, false);
  assert.equal(ownerFeedback.boundary.statement_gate_effect, "NONE");
  assert.equal(ownerFeedback.boundary.queue_effect, "NONE");
  assert.equal(ownerFeedback.boundary.proof_execution_effect, "NONE");
  assert.throws(
    () => handoff.createOwnerFeedbackRecord(request, "EXPLORE_AS_WRITTEN", "matches"),
    /supported choices/
  );

  const envelope = await handoff.createHandoffEnvelope(request, sha256, "2026-10-25T00:00:00.000Z");
  assert.equal(envelope.schema_version, "mathcase-statement-review-handoff-v1");
  assert.equal(envelope.response_template.request_sha256, request.request_sha256);
  assert.equal(envelope.boundary.gate_effect, "NONE");
  assert.equal(envelope.boundary.queue_effect, "NONE");

  const response = handoff.createResponseTemplate(request);
  await assert.rejects(() => handoff.validateResponseDraft(response, request, sha256), /incomplete/);
  response.reviewer = { reviewer_id: "reviewer-r1", issuer: "independent-org", subject: "person-42" };
  response.recorded_at = "2026-10-25T10:00:00.000Z";
  response.disposition = "PASS";
  response.back_translation = "For all x and y in G, x times the inverse of y is x divided by y.";
  response.rationale = "The informal and Lean statements have matching scope and assumptions.";
  response.differences = [];
  response.unresolved_assumptions = [];
  response.reviewer_attestation = {
    schema_version: "mathcase-reviewer-attestation-v1",
    evidence_id: "reviewer_attestation_r1",
    reviewer_id: "reviewer-r1",
    issuer: "independent-org",
    subject: "person-42",
    problem_statement_sha256: request.problem_statement_sha256,
    recorded_at: response.recorded_at
  };
  const checked = await handoff.validateResponseDraft(response, request, sha256);
  assert.equal(checked.identity_status, "NOT_VERIFIED");
  assert.equal(checked.gate_effect, "NONE");
  assert.equal(checked.queue_effect, "NONE");
  assert.equal(checked.attestation_sha256, await sha256(new TextEncoder().encode(checked.attestation_text)));
  const outOfScopeResponse = { ...response, disposition: "OUT_OF_SCOPE" };
  assert.equal((await handoff.validateResponseDraft(outOfScopeResponse, request, sha256)).disposition, "OUT_OF_SCOPE");

  const wrongBinding = { ...response, problem_statement_sha256: "d".repeat(64) };
  await assert.rejects(() => handoff.validateResponseDraft(wrongBinding, request, sha256), /exact review request/);
  const wrongIdentity = JSON.parse(JSON.stringify(response));
  wrongIdentity.reviewer_attestation.reviewer_id = "different-reviewer";
  await assert.rejects(() => handoff.validateResponseDraft(wrongIdentity, request, sha256), /identity fields/);

  process.stdout.write("PASS statement-review request hash, response binding, exact attestation bytes, and untrusted boundary\n");
}

main().catch(error => {
  process.stderr.write(String(error && error.stack || error) + "\n");
  process.exitCode = 1;
});

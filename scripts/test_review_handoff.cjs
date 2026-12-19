const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const handoff = require("../ui/prototype/review-handoff.js");

const sha256 = async bytes => createHash("sha256").update(Buffer.from(bytes)).digest("hex");
const digestText = text => createHash("sha256").update(text, "utf8").digest("hex");

function makePacket() {
  const proofText = "by simp";
  const proofSha = digestText(proofText);
  const m4StatementSha = "1".repeat(64);
  const m4ReceiptSha = "b".repeat(64);
  const m6ReceiptSha = "d".repeat(64);
  const m6RunReceiptSha = "e".repeat(64);
  const packet = {
    schema_version: "mathcase-review-packet-v1",
    status: "DRAFT",
    case_id: "bootstrap-dossier-0000",
    problem_id: "mathlib_list_mem_pair_v4331",
    claim_class: "BOOTSTRAP/CALIBRATION",
    selected_run_id: "run-pinned-1",
    source_statement: {
      text: "Membership in a two-item list means equality with the first or second item.",
      locator: { title: "Mathlib List.Basic", revision: "pinned-revision", license: "Apache-2.0" },
      statement_audit: { status: "NOT_PASSED" },
      assumptions_note: "No extra hypotheses recorded."
    },
    formal_statement: { text: "a ∈ [b, c] ↔ a = b ∨ a = c", scope: ["α", "a, b, c"], hypotheses_note: "No distinctness assumptions." },
    proof: {
      text: proofText,
      sha256: proofSha,
      m4_run: { status: "PASSED", kernel_passed: true, axioms_passed: true, proof_sha256: proofSha, statement_sha256: m4StatementSha, receipt_sha256: m4ReceiptSha, lean_version: "Lean 4 pinned" },
      observed_axioms: [],
      structure_metrics: { state: "EXECUTED_PASS", receipt_sha256: m6ReceiptSha, run_receipt_sha256: m6RunReceiptSha, metrics: { core_expr_nodes: 1175, core_expr_depth: 37 }, scope_note: "Structural description only; no quality judgment." }
    },
    proof_lineage: { note: "The selected run binds the exact proof.", m6_metrics: { linked_to_selected_run: true, source_matches_selected_m4_generated_source: true, receipt_sha256: m6ReceiptSha, run_receipt_sha256: m6RunReceiptSha } },
    expositions: [],
    review_questions: [
      { id: "statement_fidelity", prompt: "Does the source preserve the theorem?", source_hint: "Compare both statements." },
      { id: "proof_alignment", prompt: "Does this match the checked proof?", source_hint: "Use the exact receipt." }
    ],
    review_state: { reviewer_identity: "MISSING", review_scope: "MISSING", independence: "NOT_ESTABLISHED", m7: "BLOCKED", next_action: "Owner decision required." },
    content_bindings: { proof_sha256: proofSha, m4_statement_sha256: m4StatementSha, m4_receipt_sha256: m4ReceiptSha, m6_metrics_receipt_sha256: m6ReceiptSha, m6_run_receipt_sha256: m6RunReceiptSha, source_sha256: "c".repeat(64) },
    sources: [{ path: "receipts/m4.json", sha256: "d".repeat(64) }, { path: "sources/List.Basic.lean", sha256: "e".repeat(64) }]
  };
  for (let index = 0; index < 5; index++) {
    const tier = ["HIGH_SCHOOL", "ASSOCIATE", "BACHELOR", "MASTER", "DOCTORATE"][index];
    const text = index === 0 ? "Example text: <script>alert(1)</script>" : "Draft for " + tier;
    const structured = { audience_question: "How does membership expand?", key_idea: "One of two equalities." };
    packet.expositions.push({ tier, text, structured_output: structured, text_sha256: digestText(text), structured_output_sha256: digestText(handoff.stableJson(structured)) });
  }
  packet.packet_sha256 = digestText(handoff.stableJson(packet));
  return packet;
}

function makeDraft(packet, note = "Current draft note.") {
  return {
    schema_version: "mathcase-review-packet-draft-v1",
    id: "packet-draft-test-a1b2c3d4",
    created_at: "2026-10-25T12:00:00.000Z",
    status: "DRAFT",
    case_id: packet.case_id,
    selected_run_id: packet.selected_run_id,
    packet_sha256: packet.packet_sha256,
    content_bindings: packet.content_bindings,
    reviewer_label: "Self-described reviewer",
    identity_status: "UNVERIFIED_SELF_DESCRIPTION",
    findings: packet.review_questions.map(question => ({ question_id: question.id, answer: "UNSURE", source_location: "HIGH_SCHOOL", note })),
    supersedes_draft_id: null,
    gate_effect: "NONE",
    training_use: "NOT_AUTHORIZED"
  };
}

function makeView(packet, savedDraft = makeDraft(packet)) {
  return {
    schema_version: "mathcase-review-packet-view-v1",
    packet,
    saved_draft: savedDraft,
    stale_saved_draft_count: 2,
    store_record_count: savedDraft ? 3 : 2,
    store_head_sha256: "f".repeat(64),
    store_path: "data/local/staging/case-feedback/review-packet-drafts.jsonl"
  };
}

async function main() {
  const packet = makePacket();
  const view = makeView(packet);
  const envelope = await handoff.buildEnvelope(view, packet, sha256, "2026-10-25T12:34:56.000Z");
  assert.equal(envelope.schema_version, "mathcase-review-handoff-v1");
  assert.deepEqual(envelope.payload.packet, packet, "the embedded packet remains unchanged");
  assert.deepEqual(envelope.payload.saved_draft, view.saved_draft, "only the matching saved draft is included");
  assert.equal(envelope.payload.draft_journal.stale_saved_draft_count, 2);
  assert.equal(envelope.payload.draft_journal.stale_draft_answers_exported, false);
  assert.equal(Object.hasOwn(envelope.payload.draft_journal, "store_record_count"), false, "the export does not disclose counts for unrelated cases");
  assert.equal(envelope.payload.reading_guide.status, "UNSCORED_REFERENCE");
  assert.equal(envelope.payload.reading_guide.packet_sha256, packet.packet_sha256);
  assert.equal(envelope.payload.evidence_references_not_embedded.length, 2);
  assert.ok(envelope.payload.evidence_references_not_embedded.every(item => item.status === "REFERENCED_NOT_EMBEDDED"));
  assert.equal(envelope.payload.boundary.gate_effect, "NONE");
  assert.equal(envelope.payload.boundary.training_use, "NOT_AUTHORIZED");
  assert.equal(envelope.payload_sha256, await sha256(new TextEncoder().encode(handoff.stableJson(envelope.payload))));

  const html = handoff.renderStandaloneHtml(envelope);
  for (const tier of packet.expositions) assert.ok(html.includes(tier.tier), "HTML includes each tier");
  assert.ok(html.includes("&lt;script&gt;alert(1)&lt;/script&gt;"), "untrusted tier text is HTML-escaped");
  assert.doesNotMatch(html, /<script\b/i, "offline document contains no scripts");
  assert.ok(html.includes("Current draft note."));
  assert.ok(packet.expositions.every(tier => html.includes(tier.structured_output_sha256)), "HTML includes each exact structured-output hash");
  assert.ok(html.includes("REFERENCED_NOT_EMBEDDED"));
  assert.ok(html.includes("Unscored reading guide"));

  const withoutDraft = await handoff.buildEnvelope(makeView(packet, null), packet, sha256, "2026-10-25T12:34:56.000Z");
  assert.equal(withoutDraft.payload.saved_draft, null);
  assert.equal(withoutDraft.payload.draft_journal.stale_saved_draft_count, 2);
  assert.doesNotMatch(handoff.renderStandaloneHtml(withoutDraft), /Current draft note\./);

  const mismatched = makeDraft(packet);
  mismatched.packet_sha256 = "0".repeat(64);
  await assert.rejects(() => handoff.buildEnvelope(makeView(packet, mismatched), packet, sha256), /does not match this exact review packet/);

  const badTier = makePacket();
  badTier.expositions[0].text += " changed";
  badTier.packet_sha256 = digestText(handoff.stableJson(Object.fromEntries(Object.entries(badTier).filter(([key]) => key !== "packet_sha256"))));
  await assert.rejects(() => handoff.buildEnvelope(makeView(badTier, null), badTier, sha256), /tier failed its exact text or structured-output hash/);

  const zip = handoff.createZip(envelope);
  assert.equal(Buffer.from(zip).subarray(0, 4).toString("binary"), "PK\x03\x04");
  const zipText = Buffer.from(zip).toString("utf8");
  assert.ok(zipText.includes("review-handoff.html"));
  assert.ok(zipText.includes("review-handoff.json"));
  assert.ok(zipText.includes("README.txt"));
  assert.throws(() => handoff.buildZip([{ name: "../unsafe.html", content: "x" }]), /unsafe file name/);

  process.stdout.write("review handoff envelope, tier hashes, stale-draft exclusion, HTML escaping, and ZIP checks passed\n");
}

main().catch(error => { process.stderr.write(String(error.stack || error) + "\n"); process.exitCode = 1; });

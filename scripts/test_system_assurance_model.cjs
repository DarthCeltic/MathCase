const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const htmlPath = path.join(__dirname, "..", "ui", "prototype", "index.html");
const html = fs.readFileSync(htmlPath, "utf8");
const startMarker = "/* MATHCASE_SYSTEM_ASSURANCE_MODEL_BEGIN */";
const endMarker = "/* MATHCASE_SYSTEM_ASSURANCE_MODEL_END */";
const start = html.indexOf(startMarker);
const end = html.indexOf(endMarker, start + startMarker.length);
assert.notEqual(start, -1, "the production assurance model must remain in the served UI");
assert.notEqual(end, -1, "the assurance model must have a bounded test region");

const context = vm.createContext({});
vm.runInContext(
  html.slice(start, end + endMarker.length)
    + "\nthis.assessSystemAssurance = assessSystemAssurance;",
  context,
);

const allClear = {
  current_tree_qualified: true,
  qualification_path: "qualification.json",
  qualification_sha256: "a".repeat(64),
  known_math_verified: true,
  known_math_path: "known-math.json",
  known_math_sha256: "b".repeat(64),
  pair_bank_complete: true,
  pair_bank_path: "pair-bank.json",
  pair_bank_sha256: "c".repeat(64),
  dossier_ready: true,
  dossier_path: "dossier.json",
  dossier_sha256: "d".repeat(64),
  heldout_measured: true,
  heldout_waiting: false,
  heldout_path: "evaluation.json",
  heldout_sha256: "e".repeat(64),
  research_result_verified: true,
  research_path: "research-dossier.json",
  research_sha256: "f".repeat(64),
};

const assess = context.assessSystemAssurance;
const current = assess({
  ...allClear,
  dossier_ready: false,
  heldout_measured: false,
  heldout_waiting: true,
  research_result_verified: false,
});
assert.equal(current.machine_verified, 3);
assert.equal(current.machine_total, 6);
assert.equal(current.percent, 25);
assert.equal(current.final_100, false, "human review cannot compensate for incomplete machine evidence");
assert.equal(current.checks.find((item) => item.id === "heldout").status, "WAITING");

const machineReady = assess(allClear, null);
assert.equal(machineReady.machine_ready, true);
assert.equal(machineReady.human_reviewed, 0);
assert.equal(machineReady.percent, 50, "machine checks alone must never reach 100 percent");
assert.equal(machineReady.final_100, false);

const allHumanReviewed = {
  schema_version: "mathcase-system-human-review-v2",
  scope_id: "mathcase-system-assurance-v1",
  identity_status: "LOCAL_SELF_ATTESTATION_UNAUTHENTICATED",
  gate_effect: "NONE",
  training_use: "NOT_AUTHORIZED",
  reviewed_components: Object.fromEntries(machineReady.checks.map((item) => [item.id, item.evidence_fingerprint])),
};
const complete = assess(allClear, allHumanReviewed);
assert.equal(complete.percent, 100);
assert.equal(complete.final_100, true);

const staleReview = {
  ...allHumanReviewed,
  reviewed_components: { ...allHumanReviewed.reviewed_components, software: "0".repeat(64) },
};
const stale = assess(allClear, staleReview);
assert.equal(stale.human_reviewed, 5, "changed evidence must reopen that human review");
assert.equal(stale.final_100, false);

const wrongScope = assess(allClear, { ...allHumanReviewed, scope_id: "other-checklist" });
assert.equal(wrongScope.human_reviewed, 0, "review marks from another checklist scope must not count");
const claimedIdentity = assess(allClear, { ...allHumanReviewed, identity_status: "AUTHENTICATED" });
assert.equal(claimedIdentity.human_reviewed, 0, "unauthenticated local records must not claim a trusted reviewer");

const forgedShape = assess(allClear, {
  schema_version: "unknown-review-schema",
  reviewed_components: allHumanReviewed.reviewed_components,
});
assert.equal(forgedShape.human_reviewed, 0, "unknown local review records must not be credited");

assert.match(html, /id="system-assurance-panel"/);
assert.match(html, /renderSystemAssurance\(/);
assert.match(html, /\/api\/system-assurance-reviews/);
assert.match(html, /mathcase-system-human-review-v2/);
assert.doesNotMatch(html, /mathcase-system-assurance-owner-review-v1/, "human acknowledgments must not live only in browser storage");
assert.match(html, /This checklist does not measure mathematical ability/);
assert.match(html, /does not cover all nine system modules and seven independent verification gates/);
assert.doesNotMatch(html, /of six summary checks/);
assert.match(html, /full-system review remains separate/);
assert.doesNotMatch(html, /M0–M8|V1–V7/, "the owner-facing assurance copy avoids internal shorthand");
assert.match(html, /Human review marks are saved in a local append-only log/);
assert.match(html, /id="evidence-record-dialog"/, "evidence opens in the readable in-app record view");
assert.match(html, /Technical details · exact JSON/, "the exact source JSON stays behind a disclosure");
assert.match(html, /rawJSON\.textContent=text/, "saved JSON is rendered as text, never executable markup");
assert.match(html, /Only same-origin local evidence records and the read-only Proof Desk summary can be opened here/);
console.log("System assurance model: 7 scenarios passed; evidence viewer keeps JSON behind technical details.");

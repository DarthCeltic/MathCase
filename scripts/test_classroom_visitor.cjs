"use strict";

const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { webcrypto } = require("node:crypto");
const vm = require("node:vm");

class FakeNode {
  constructor() {
    this.children = [];
    this.listeners = new Map();
    this.classNames = new Set();
    this.classList = {
      toggle: (name, enabled) => enabled ? this.classNames.add(name) : this.classNames.delete(name)
    };
    this.value = "";
    this.files = [];
    this.disabled = false;
    this._text = "";
  }
  addEventListener(name, listener) { this.listeners.set(name, listener); }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this._text = ""; this.children = [...nodes]; }
  click() {}
  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() { return this._text + this.children.map((child) => child.textContent).join(""); }
}

function makeFile(value) {
  const bytes = Buffer.from(typeof value === "string" ? value : JSON.stringify(value), "utf8");
  return {
    size: bytes.byteLength,
    arrayBuffer: async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)
  };
}

async function trigger(nodes, id, eventName) {
  const listener = nodes[id].listeners.get(eventName);
  assert.ok(listener, `missing ${eventName} handler for ${id}`);
  await listener();
}

async function main() {
  const ids = [
    "teacher-case", "make-assignment", "teacher-case-status", "assignment-prompt",
    "assignment-file", "assignment-status", "learner-assignment", "learner-notes",
    "learner-source", "make-submission", "review-assignment", "submission-file",
    "review-status", "review-content", "review-decision", "review-notes", "make-review",
    "learner-submission-file", "learner-review-content", "learner-review-file", "learner-review-status"
  ];
  const nodes = Object.fromEntries(ids.map((id) => [id, new FakeNode()]));
  nodes["review-decision"].value = "needs_revision";
  const context = {
    document: {
      getElementById: (id) => nodes[id],
      createElement: () => new FakeNode()
    },
    crypto: webcrypto,
    TextEncoder,
    TextDecoder,
    Uint8Array,
    Date,
    Math,
    Blob,
    URL: { createObjectURL: (blob) => { context.lastBlob = blob; return "blob:test"; }, revokeObjectURL() {} },
    setTimeout() {}
  };
  vm.createContext(context);
  vm.runInContext(readFileSync("visitor/classroom-case.js", "utf8"), context, { filename: "classroom-case.js" });
  vm.runInContext(readFileSync("visitor/classroom.js", "utf8"), context, { filename: "classroom.js" });

  const target = "∀ n : Nat, n + 0 = n";
  const digest = Buffer.from(await webcrypto.subtle.digest("SHA-256", new TextEncoder().encode(target))).toString("hex");
  const casePacket = {
    schema_version: "mathcase-visitor-case-v1",
    title: "Zero on the right",
    statement: "For every natural number, adding zero on the right leaves it unchanged.",
    formal_target: target,
    source: "theorem nat_add_zero : ∀ n : Nat, n + 0 = n := by simp"
  };
  nodes["teacher-case"].files = [makeFile(casePacket)];
  await trigger(nodes, "teacher-case", "change");
  assert.equal(nodes["make-assignment"].disabled, false, "valid teacher case should enable assignment creation");
  nodes["assignment-prompt"].value = "Explain why the identity holds.";
  await trigger(nodes, "make-assignment", "click");
  const assignment = JSON.parse(await context.lastBlob.text());
  assert.equal(assignment.statement, casePacket.statement);
  assert.equal(assignment.lean_statement, target);
  assert.equal(assignment.learner_prompt, "Explain why the identity holds.");
  assert.equal(Object.hasOwn(assignment, "source"), false, "teacher proof source must not leak into assignment");

  nodes["assignment-file"].files = [makeFile(assignment)];
  await trigger(nodes, "assignment-file", "change");
  const learnerView = nodes["learner-assignment"].textContent;
  assert.ok(learnerView.includes(casePacket.statement), "learner sees the plain problem");
  assert.ok(learnerView.includes(target), "learner sees the exact Lean target");
  assert.ok(learnerView.includes(assignment.learner_prompt), "learner sees the teacher's prompt");
  assert.equal(nodes["make-submission"].disabled, false, "valid assignment should enable submission");

  const submission = {
    schema_version: "mathcase-class-submission-v1",
    submission_id: "submission-1",
    assignment_id: assignment.assignment_id,
    lean_statement_sha256: assignment.lean_statement_sha256,
    learner_notes: "Use the additive identity.",
    proof_source: "theorem nat_add_zero : ∀ n : Nat, n + 0 = n := by simp"
  };
  nodes["review-assignment"].files = [makeFile(assignment)];
  await trigger(nodes, "review-assignment", "change");
  nodes["submission-file"].files = [makeFile(submission)];
  await trigger(nodes, "submission-file", "change");
  assert.equal(nodes["make-review"].disabled, false, "matching assignment and submission should enable review");
  assert.ok(nodes["review-content"].textContent.includes(submission.proof_source), "review shows the matching submission");
  nodes["review-notes"].value = "Old feedback";

  nodes["submission-file"].files = [makeFile("{")];
  await trigger(nodes, "submission-file", "change");
  assert.equal(nodes["make-review"].disabled, true, "invalid replacement must disable review export");
  assert.equal(nodes["review-content"].textContent, "", "invalid replacement must clear the prior learner's work");
  assert.equal(nodes["review-notes"].value, "", "invalid replacement must clear feedback for the previous submission");

  let releaseSlowRead;
  const delayedValid = {
    size: 1,
    arrayBuffer: () => new Promise((resolve) => { releaseSlowRead = resolve; })
  };
  nodes["submission-file"].files = [delayedValid];
  const staleRead = trigger(nodes, "submission-file", "change");
  nodes["submission-file"].files = [makeFile("{")];
  await trigger(nodes, "submission-file", "change");
  const delayedBytes = Buffer.from(JSON.stringify(submission));
  releaseSlowRead(delayedBytes.buffer.slice(delayedBytes.byteOffset, delayedBytes.byteOffset + delayedBytes.byteLength));
  await staleRead;
  assert.equal(nodes["make-review"].disabled, true, "a delayed older read must not re-enable a newer invalid selection");
  assert.equal(nodes["review-content"].textContent, "", "a delayed older read must not restore stale review content");

  // Learner-review flow: the teacher's review file is stored by download, then the learner restores it.
  nodes["submission-file"].files = [makeFile(submission)];
  await trigger(nodes, "submission-file", "change");
  assert.equal(nodes["make-review"].disabled, false);
  nodes["review-decision"].value = "needs_revision";
  nodes["review-notes"].value = "Name the lemma you used.";
  await trigger(nodes, "make-review", "click");
  const reviewText = await context.lastBlob.text();
  const review = JSON.parse(reviewText);
  assert.equal(review.schema_version, "mathcase-class-review-v1");
  assert.equal(review.decision, "needs_revision");
  assert.equal(review.submission_id, submission.submission_id);
  const learnerOpen = async (id, value) => { nodes[id].files = [makeFile(value)]; await trigger(nodes, id, "change"); };
  // Feedback first: it waits for the submission.
  await learnerOpen("learner-review-file", review);
  assert.ok(nodes["learner-review-status"].textContent.includes("Feedback loaded"), "feedback alone is held, not shown");
  assert.equal(nodes["learner-review-content"].textContent, "", "nothing is shown before the submission is chosen");
  // Then the original submission: the matching feedback is restored and shown.
  await learnerOpen("learner-submission-file", submission);
  assert.ok(nodes["learner-review-status"].textContent.includes("Feedback matches the exact submission file"), "matching pair is accepted");
  const shown = nodes["learner-review-content"].textContent;
  assert.ok(shown.includes(submission.learner_notes), "the learner's own notes are shown back");
  assert.ok(shown.includes("Name the lemma you used."), "the teacher feedback is shown");
  assert.ok(shown.includes("Needs revision"), "the decision is shown");
  // A submission that differs by one byte is a different file: refused.
  await learnerOpen("learner-submission-file", { ...submission, learner_notes: "Use the additive identity!" });
  assert.ok(nodes["learner-review-status"].textContent.includes("do not match"), "a changed submission file is refused");
  assert.equal(nodes["learner-review-content"].textContent, "", "a refused pair shows no feedback");
  // Back to the original: restored again.
  await learnerOpen("learner-submission-file", submission);
  assert.ok(nodes["learner-review-status"].textContent.includes("Feedback matches"), "re-choosing the original restores the feedback");
  // Feedback for another statement, a foreign schema and a bad decision are refused.
  await learnerOpen("learner-review-file", { ...review, lean_statement_sha256: "0".repeat(64) });
  assert.ok(nodes["learner-review-status"].textContent.includes("do not match"), "feedback for another statement is refused");
  await learnerOpen("learner-review-file", { ...review, schema_version: "other" });
  assert.equal(nodes["learner-review-content"].textContent, "", "a foreign review file shows nothing");
  await learnerOpen("learner-review-file", { ...review, decision: "approved" });
  assert.equal(nodes["learner-review-content"].textContent, "", "an unknown decision shows nothing");

  process.stdout.write("classroom visitor handoff tests passed: learner brief, proof omission, bound review, invalid replacement, stale-read race, and the learner-review round trip\n");
}

main().catch((error) => {
  process.stderr.write(String(error.stack || error) + "\n");
  process.exitCode = 1;
});

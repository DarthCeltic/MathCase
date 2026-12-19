"use strict";

const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { webcrypto } = require("node:crypto");
const vm = require("node:vm");

class FakeNode {
  constructor() {
    this.children = [];
    this.listeners = new Map();
    this.classes = new Set();
    this.classList = {
      add: (value) => this.classes.add(value),
      remove: (value) => this.classes.delete(value),
      toggle: (value, on) => (on ? this.classes.add(value) : this.classes.delete(value))
    };
    this.disabled = false;
    this.files = [];
    this.value = "";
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
  const content = typeof value === "string" ? value : JSON.stringify(value);
  return { name: "synthetic-lab-qa.json", size: Buffer.byteLength(content), text: async () => content };
}

async function trigger(nodes, id, eventName) {
  const listener = nodes[id].listeners.get(eventName);
  assert.ok(listener, `missing ${eventName} handler for ${id}`);
  await listener();
}

async function main() {
  const ids = ["run-files", "status", "summary", "runs", "download-report", "clear-report",
    "partition-check", "partition-colors", "partition-data", "partition-example", "partition-export", "partition-file", "partition-import", "partition-n", "partition-result", "partition-status"];
  const nodes = Object.fromEntries(ids.map((id) => [id, new FakeNode()]));
  const context = {
    document: {
      getElementById: (id) => nodes[id],
      createElement: () => new FakeNode()
    },
    crypto: webcrypto,
    TextEncoder,
    Uint8Array,
    Date,
    Math,
    Blob,
    URL: { createObjectURL: (blob) => { context.lastBlob = blob; return "blob:test"; }, revokeObjectURL() {} },
    setTimeout() {}
  };
  vm.runInNewContext(readFileSync("visitor/lab.js", "utf8"), context, { filename: "lab.js" });

  const statement = "True";
  const targetHash = Buffer.from(await webcrypto.subtle.digest("SHA-256", new TextEncoder().encode(statement))).toString("hex");
  const run = {
    schema_version: "mathcase-provider-solve-v1",
    evidence_class: "synthetic-fixture",
    recorded_at_utc: "2026-11-21T00:00:00Z",
    run_id: "synthetic-lab-qa",
    problem_id: "synthetic-fixture-only",
    lean_statement: statement,
    lean_statement_sha256: targetHash,
    provider_id: "synthetic-fixture",
    model_id: "none",
    solved: true,
    attempts: [
      {
        stage: "S0",
        outcome: "REJECTED",
        candidate_sha256: "0".repeat(64),
        started_at: "2026-11-21T00:00:00Z",
        finished_at: "2026-11-21T00:00:08Z",
        cost_known: true,
        cost_micros: 400,
        failure_class: "synthetic_rejection",
        failure_summary: "Synthetic failure with embedded fence ``` kept verbatim."
      },
      {
        stage: "S1",
        outcome: "PASS",
        candidate_sha256: "1".repeat(64),
        verified_proof_sha256: "2".repeat(64),
        started_at: "2026-11-21T00:00:08Z",
        finished_at: "2026-11-21T00:00:18Z",
        cost_known: false
      }
    ]
  };

  nodes["run-files"].files = [makeFile(run)];
  await trigger(nodes, "run-files", "change");
  assert.equal(nodes.status.textContent, "Loaded 1 run packet(s) locally. Denominator includes every selected packet.");
  assert.equal(nodes["download-report"].disabled, false);
  assert.ok(nodes.summary.textContent.includes("attempts: 2"));
  assert.ok(nodes.summary.textContent.includes("cost unknown"));

  await trigger(nodes, "download-report", "click");
  const report = await context.lastBlob.text();
  assert.ok(report.includes("not a benchmark"));
  assert.ok(report.includes("Run-packet denominator: 1"));
  assert.ok(report.includes("Attempt denominator: 2"));
  assert.ok(report.includes("Synthetic failure with embedded fence ``` kept verbatim."));
  assert.ok(report.includes("````\nSynthetic failure with embedded fence ``` kept verbatim."));
  assert.ok(report.includes("0 attempt(s) have unknown cost") === false);
  assert.ok(report.includes("1 attempt(s) have unknown cost"));

  nodes["run-files"].files = [makeFile("{")];
  await trigger(nodes, "run-files", "change");
  assert.ok(nodes.status.textContent.includes("not valid provider-solve records"));
  assert.equal(nodes["download-report"].disabled, true, "invalid replacement must not leave the previous report enabled");

  // Partition checker: compare the page against an independent brute-force count.
  const oracle = (n, colors) => {
    let checked = 0;
    let bad = 0;
    for (let a = 1; a <= n; a += 1) for (let b = a + 1; a + b <= n; b += 1) {
      checked += 1;
      if (colors[a - 1] === colors[b - 1] && colors[b - 1] === colors[a + b - 1]) bad += 1;
    }
    return { checked, bad };
  };
  const runPartition = async (n, colorCount, colors) => {
    nodes["partition-n"].value = String(n);
    nodes["partition-colors"].value = String(colorCount);
    nodes["partition-data"].value = colors.join(",");
    await trigger(nodes, "partition-check", "click");
    return nodes["partition-result"].textContent;
  };
  for (const [n, colorCount, colors] of [
    [12, 3, [1, 2, 3, 1, 2, 3, 1, 2, 3, 1, 2, 3]],
    [12, 1, Array(12).fill(1)],
    [9, 2, [1, 1, 2, 2, 1, 1, 2, 2, 1]],
    [1, 1, [1]],
  ]) {
    const expected = oracle(n, colors);
    const shown = await runPartition(n, colorCount, colors);
    assert.ok(shown.includes(`${expected.checked} admissible triples`), `checked count for n=${n}`);
    if (expected.bad === 0) assert.ok(!shown.includes("Not a valid partition"), `n=${n} must be valid`);
    else assert.ok(shown.includes(`Not a valid partition: ${expected.bad} violation`), `n=${n} must report ${expected.bad}`);
  }
  assert.equal(nodes["partition-export"].disabled, false, "a checked coloring can be exported");
  await runPartition(12, 3, [1, 2, 3]);
  assert.ok(nodes["partition-status"].textContent.includes("Enter exactly 12 color labels"), "wrong length is refused");
  assert.equal(nodes["partition-export"].disabled, true, "a refused input must clear the previous receipt");
  await runPartition(12, 3, [1, 2, 3, 4, 1, 2, 3, 1, 2, 3, 1, 2]);
  assert.ok(nodes["partition-status"].textContent.includes("Every color must be a whole number from 1 through 3"), "out-of-range color is refused");

  // Parity with the independent count over many deterministic pseudo-random colorings.
  let state = 20261218;
  const next = (limit) => { state = (state * 1103515245 + 12345) % 2147483648; return 1 + (state >> 8) % limit; };
  let violationsSeen = 0;
  let validSeen = 0;
  for (let round = 0; round < 300; round += 1) {
    const n = next(40);
    const colorCount = next(4);
    const colors = Array.from({ length: n }, () => next(colorCount));
    const expected = oracle(n, colors);
    const shown = await runPartition(n, colorCount, colors);
    assert.ok(shown.includes(`${expected.checked} admissible triples`), `round ${round}: checked count`);
    if (expected.bad === 0) { validSeen += 1; assert.ok(!shown.includes("Not a valid partition"), `round ${round}: must be valid`); }
    else { violationsSeen += 1; assert.ok(shown.includes(`${expected.bad} violation`), `round ${round}: must report ${expected.bad}`); }
  }
  assert.ok(violationsSeen > 20 && validSeen > 20, "the parity range must contain both valid and invalid colorings");
  // Parity with the Python reproduction checker (reproduction/weak-schur-5-candidate-checker-v1, find_conflicts):
  // six n = 208, five-color colorings from the same generator, conflict counts computed there.
  let pythonState = 7n;
  const pythonNext = (limit) => { pythonState = (pythonState * 1103515245n + 12345n) % 2147483648n; return 1 + Number((pythonState >> 8n) % BigInt(limit)); };
  const pythonCounts = [430, 451, 443, 404, 411, 428];
  for (const expectedCount of pythonCounts) {
    const colors = Array.from({ length: 208 }, () => pythonNext(5));
    const shown = await runPartition(208, 5, colors);
    assert.ok(shown.includes(`Not a valid partition: ${expectedCount} violation`), `Python parity: ${expectedCount} conflicts`);
  }
  // Boundaries: smallest sizes, the n = 208 and 12-color limits, and just past them.
  assert.ok((await runPartition(2, 1, [1, 1])).includes("0 admissible triples"), "n = 2 has no admissible triple");
  assert.ok((await runPartition(3, 1, [1, 1, 1])).includes("Not a valid partition: 1 violation"), "n = 3 has the single triple 1 + 2 = 3");
  const largest = await runPartition(208, 12, Array.from({ length: 208 }, (_, index) => 1 + (index % 12)));
  assert.ok(largest.includes(`${oracle(208, Array.from({ length: 208 }, (_, index) => 1 + (index % 12))).checked} admissible triples`), "n = 208 with 12 colors is accepted");
  await runPartition(209, 3, Array(209).fill(1));
  assert.ok(nodes["partition-status"].textContent.includes("from 1 through 208"), "n = 209 is refused");
  await runPartition(5, 13, [1, 1, 1, 1, 1]);
  assert.ok(nodes["partition-status"].textContent.includes("from 1 through 12"), "13 colors are refused");
  await runPartition(0, 1, []);
  assert.ok(nodes["partition-status"].textContent.includes("from 1 through 208"), "n = 0 is refused");
  // Receipt round trip, then tamper refusals.
  await runPartition(12, 1, Array(12).fill(1));
  await trigger(nodes, "partition-export", "click");
  const receiptText = await context.lastBlob.text();
  const receipt = JSON.parse(receiptText);
  assert.equal(receipt.schema_version, "mathcase-visitor-partition-receipt-v1");
  assert.equal(receipt.result.violation_count, oracle(12, Array(12).fill(1)).bad);
  const importFile = async (value) => {
    nodes["partition-file"].files = [{ size: value.length, text: async () => value }];
    await trigger(nodes, "partition-file", "change");
  };
  await importFile(receiptText);
  assert.ok(nodes["partition-status"].textContent.includes("Receipt imported, hash-verified, and recomputed locally"));
  assert.ok(nodes["partition-result"].textContent.includes(`Not a valid partition: ${receipt.result.violation_count} violation`));
  const edited = JSON.parse(receiptText); edited.data.colors[0] = 1; edited.result.violation_count = 0; edited.result.violations = [];
  await importFile(JSON.stringify(edited));
  assert.ok(nodes["partition-status"].textContent.includes("Receipt result does not match recomputation"), "an edited result is refused");
  const recolored = JSON.parse(receiptText); recolored.data.colors[1] = 1; recolored.data.colors[2] = 1;
  const different = JSON.parse(receiptText); different.data.colors = Array(12).fill(1); different.data.colors[3] = 1; different.input_sha256 = "0".repeat(64);
  await importFile(JSON.stringify(different));
  assert.ok(nodes["partition-status"].textContent.includes("content hash does not match"), "a wrong hash is refused");
  await importFile("{\"schema_version\": \"other\"}");
  assert.ok(nodes["partition-status"].textContent.includes("not a MathCase partition receipt"), "a foreign file is refused");

  process.stdout.write("lab visitor tests passed: denominators, binding, cost unknowns, retained failure text, invalid replacement, and the partition checker (parity, boundaries, receipts)\n");
}

main().catch((error) => {
  process.stderr.write(String(error.stack || error) + "\n");
  process.exitCode = 1;
});

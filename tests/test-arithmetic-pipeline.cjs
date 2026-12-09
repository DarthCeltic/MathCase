const assert = require("node:assert/strict");
const fs = require("node:fs");
const test = require("node:test");
const vm = require("node:vm");

function pipeline() {
  const sandbox = { window: {}, crypto: globalThis.crypto, TextEncoder };
  vm.runInNewContext(fs.readFileSync("visitor/pipeline.js", "utf8"), sandbox, { filename: "visitor/pipeline.js" });
  return sandbox.window.MathCasePipeline;
}

test("browser arithmetic matches exact decimal interpretation", async () => {
  const api = pipeline();
  const trueClaim = await api.start(".5 * 2 = 1");
  assert.equal(trueClaim.deterministicVerdict, "DETERMINISTIC_CHECKED_TRUE");
  assert.match(trueClaim.formalTarget, /Rat/);
  const falseClaim = await api.start(".5 * 2 = 10");
  assert.equal(falseClaim.deterministicVerdict, "DETERMINISTIC_CHECKED_FALSE");
  const signed = await api.start("-0.5 + 1 = 0.5");
  assert.equal(signed.deterministicVerdict, "DETERMINISTIC_CHECKED_TRUE");
});

test("browser declines notation whose meaning is not finite decimal arithmetic", async () => {
  const api = pipeline();
  for (const claim of ["3 = 3!", "1 = 0.999..."]) {
    const state = await api.start(claim);
    assert.equal(state.status, "NEEDS_FORMALIZATION_REVIEW");
    assert.equal(state.deterministicVerdict, "NOT_INTERPRETED");
  }
});

function hostReply(data, status = 200) {
  return async () => ({ ok: status === 200, status, json: async () => ({ jsonrpc: "2.0", id: 1, result: { structuredContent: { data } } }) });
}
const HOST_DATA = {
  schema: "mathcase-plain-question-v1", question: "Is 97 prime?", answer_sentence: "True — 97 is prime",
  how_worked: ["Read the question", "Tested every divisor up to 9"], not_checked: "Checked with exact arithmetic. Not yet proved in Lean.",
  status: "NATIVE_CHECKED", questions: [], receipt: { case_id: "bounded-concrete-math", receipt_sha256: "ab".repeat(32) },
  receipt_sha256: "ab".repeat(32)
};

test("asking the host posts one plain-question call and returns its fields unchanged", async () => {
  const api = pipeline();
  let seen;
  const card = await api.askHost("  Is 97 prime?  ", { fetch: async (url, init) => { seen = { url, init }; return hostReply(HOST_DATA)(); } });
  assert.equal(seen.url, "https://mathcase-mcp.onrender.com/mcp");
  assert.equal(seen.init.method, "POST");
  const sent = JSON.parse(seen.init.body);
  assert.deepEqual(sent.params, { name: "mathcase_plain_question", arguments: { claim: "Is 97 prime?" } });
  assert.equal(card.answerSentence, HOST_DATA.answer_sentence);
  assert.deepEqual(card.howWorked, HOST_DATA.how_worked);
  assert.equal(card.notChecked, HOST_DATA.not_checked);
  assert.deepEqual(JSON.parse(card.receiptText), HOST_DATA.receipt);
  assert.equal(card.receiptFileName, "mathcase-receipt-abababababab.json");
  assert.equal(card.replayCommand, "python scripts/mathcase_case_cli.py replay mathcase-receipt-abababababab.json");
});

test("a host decline shows its sentence with no receipt, file name or replay command", async () => {
  const api = pipeline();
  const decline = { ...HOST_DATA, answer_sentence: "I could not read that as one supported exact arithmetic question, so I did not run a checker.", receipt: null, receipt_sha256: null, status: "NEEDS_FORMALIZATION_REVIEW" };
  const card = await api.askHost("hello", { fetch: hostReply(decline) });
  assert.match(card.answerSentence, /did not run a checker/);
  assert.equal(card.receipt, null);
  assert.equal(card.receiptText, "");
  assert.equal(card.receiptFileName, "");
  assert.equal(card.replayCommand, "");
});

test("host failures are errors with a code, never an invented answer", async () => {
  const api = pipeline();
  const code = async (fetch, question = "Is 97 prime?") => { try { await api.askHost(question, { fetch }); } catch (error) { return error.code; } return "NO_ERROR"; };
  assert.equal(await code(async () => { throw new TypeError("network"); }), "HOST_UNREACHABLE");
  assert.equal(await code(async () => { const e = new Error("aborted"); e.name = "AbortError"; throw e; }), "HOST_TIMEOUT");
  assert.equal(await code(hostReply({}, 503)), "HOST_HTTP_503");
  assert.equal(await code(async () => ({ ok: true, status: 200, json: async () => ({ error: { message: "bad" } }) })), "HOST_REFUSED");
  assert.equal(await code(hostReply({ schema: "something-else", answer_sentence: "x" })), "HOST_REPLY_UNEXPECTED");
  assert.equal(await code(async () => ({ ok: true, status: 200, json: async () => { throw new SyntaxError("x"); } })), "HOST_REPLY_UNREADABLE");
  assert.equal(await code(hostReply(HOST_DATA), "   "), "QUESTION_EMPTY");
});

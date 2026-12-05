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

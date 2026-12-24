"use strict";

// The line under a checked answer on the board must not say more than MathCase checked.

const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { webcrypto } = require("node:crypto");
const vm = require("node:vm");

class FakeNode {
  constructor() {
    this.children = [];
    this.listeners = new Map();
    this.dataset = {};
    this.style = {};
    this.value = "";
    this.hidden = false;
    this._text = "";
    this.classList = { add() {}, remove() {}, toggle() {}, contains: () => false };
  }
  get parentElement() { return this._parent || (this._parent = new FakeNode()); }
  addEventListener(name, callback) { this.listeners.set(name, callback); }
  append(...nodes) { this.children.push(...nodes); }
  appendChild(node) { this.children.push(node); return node; }
  prepend(...nodes) { this.children.unshift(...nodes); }
  insertBefore(node) { this.children.push(node); return node; }
  after() {}
  replaceChildren(...nodes) { this._text = ""; this.children = [...nodes]; }
  setAttribute() {}
  removeAttribute() {}
  getAttribute() { return null; }
  querySelector() { return new FakeNode(); }
  querySelectorAll() { return []; }
  contains() { return false; }
  focus() {}
  select() {}
  scrollIntoView() {}
  click() {}
  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() { return this._text + this.children.map((child) => child.textContent || "").join(""); }
}

function loadBoard() {
  const html = readFileSync("visitor/index.html", "utf8");
  const nodes = {};
  for (const [, id] of html.matchAll(/\sid="([^"]+)"/g)) {
    nodes[id] = new FakeNode();
    nodes[id].id = id;
  }
  const store = new Map();
  const clipboard = { text: "" };
  const context = {
    document: {
      querySelectorAll: (selector) => (selector === "[id]" ? Object.values(nodes) : []),
      querySelector: () => null,
      getElementById: (id) => nodes[id] || null,
      createElement: () => new FakeNode(),
      createDocumentFragment: () => new FakeNode(),
      addEventListener() {},
      body: new FakeNode()
    },
    localStorage: {
      getItem: (key) => (store.has(key) ? store.get(key) : null),
      setItem: (key, value) => store.set(key, String(value)),
      removeItem: (key) => store.delete(key),
      key: (index) => [...store.keys()][index] ?? null,
      get length() { return store.size; }
    },
    location: { hash: "", pathname: "/visitor/", search: "", href: "http://localhost/visitor/", origin: "http://localhost" },
    history: { replaceState() {} },
    navigator: { clipboard: { writeText: async (text) => { clipboard.text = text; } } },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener() {},
    crypto: webcrypto,
    TextEncoder,
    TextDecoder,
    URL,
    URLSearchParams,
    Blob,
    setTimeout,
    clearTimeout
  };
  context.window = context;
  vm.createContext(context);
  for (const name of ["visitor/pipeline.js", "visitor/workbench.js"]) {
    vm.runInContext(readFileSync(name, "utf8"), context, { filename: name });
  }
  return { context, nodes, clipboard };
}

function answer(restsOn, extra = {}) {
  const receipt = { receipt_sha256: "0".repeat(64) };
  if (restsOn !== undefined) receipt.evidence = { rests_on: restsOn };
  return {
    claim: "Is 91 prime?",
    plainAnswer: "An answer.",
    answer: { headline: "An answer.", rows: [] },
    deterministicVerdict: "CONCRETE_COMPUTED",
    checkedBy: "exact computation",
    formalTarget: "",
    nativeReceipt: receipt,
    ...extra
  };
}

const LEAN = " Not checked: a Lean kernel proof for this statement yet.";
const PLAIN = "Checked: exact computation." + LEAN;
const CITED = "Checked: exact computation, resting on a cited result named in the answer. MathCase did not check that result itself." + LEAN;
const CITED_WORDS = ", resting on a cited result named in the answer. MathCase did not check that result itself";
const GENERALIZED_WORDS = ", resting on the generalized Riemann hypothesis for Dirichlet L-functions. MathCase did not check that hypothesis";
const ASSUMED_WORDS = ", resting on the assumption stated in the answer. MathCase did not check that assumption itself";
const UNKNOWN_WORDS = ", resting on something this board does not recognise. MathCase did not check that";
const ASSUMED = "Checked: exact computation" + ASSUMED_WORDS + "." + LEAN;
const UNKNOWN = "Checked: exact computation, resting on something this board does not recognise. MathCase did not check that." + LEAN;

async function main() {
  const { context, nodes, clipboard } = loadBoard();
  if (process.argv[2] === "--lines") {
    const lines = {};
    for (const [name, receipt] of Object.entries(JSON.parse(readFileSync(0, "utf8")))) {
      context.renderPipeline(answer(undefined, { nativeReceipt: receipt }));
      lines[name] = nodes["pipeline-answer-note"].textContent;
    }
    process.stdout.write(JSON.stringify(lines));
    return;
  }
  const note = () => nodes["pipeline-answer-note"].textContent;
  const meta = () => nodes["pipeline-case-meta"].textContent;
  const show = (state) => { context.renderPipeline(state); return note(); };

  assert.equal(show(answer("exact computation")), PLAIN);
  assert.equal(show(answer(undefined)), PLAIN);
  for (const [checker, label] of [
    ["exact fraction arithmetic", "exact fraction arithmetic"],
    ["exact polynomial computation", "exact polynomial computation"],
    ["exact motion calculation", "exact motion calculation"]
  ]) {
    assert.equal(show(answer(undefined, { checkedBy: checker })), `Checked: ${label}.${LEAN}`);
  }

  // The source audit reports no proof of the generalized hypothesis, so the board does not call it a result.
  const generalized = answer("generalized Riemann hypothesis, proof reported by others");
  assert.equal(show(generalized), "Checked: exact computation" + GENERALIZED_WORDS + "." + LEAN);
  context.item = { statement: "Is 91 prime?", formalTarget: "", theoremName: "", source: "", pipeline: generalized };
  const reviewed = vm.runInContext("claimReviewView(item)", context);
  assert.equal(reviewed.state, "cited");
  assert.equal(reviewed.sentence, "MathCase answered this" + GENERALIZED_WORDS + ". No Lean statement was written for it, so Lean has not checked it.");
  const earlier = answer(undefined, {
    nativeReceipt: { receipt_sha256: "0".repeat(64), evidence: { rests_on: "certified Riemann proof", method: "miller-strong-probable-prime-test" } }
  });
  assert.equal(show(earlier), "Checked: exact computation" + GENERALIZED_WORDS + "." + LEAN);

  for (const value of [
    "Riemann hypothesis, proof reported by others",
    "certified Riemann proof",
    "proved theorem"
  ]) {
    assert.equal(show(answer(value)), CITED, value);
  }
  assert.equal(show(answer("stated assumption")), ASSUMED);
  for (const value of ["something new", "", "toString"]) {
    assert.equal(show(answer(value)), UNKNOWN, value);
  }

  // A saved answer may carry the receipt only inside the formalization.
  const nested = answer(undefined, {
    nativeReceipt: undefined,
    deterministicVerdict: "NATIVE_CHECKED",
    formalization: { native_receipt: { evidence: { rests_on: "proved theorem" } } }
  });
  assert.equal(show(nested), CITED);

  // The timing line on the same card must not call a conditional verdict "checked".
  const timed = (restsOn) => {
    show(answer(restsOn, { browserEngine: { pyodide_version: "0", check_ms: 5 }, problemCategory: "Number theory" }));
    return meta();
  };
  assert.ok(timed("exact computation").includes("Browser Python 0 checked this claim in 5 ms after load."), meta());
  assert.ok(timed(undefined).includes("Browser Python 0 checked this claim in 5 ms after load."), meta());
  for (const value of ["proved theorem", "stated assumption", "something new"]) {
    assert.ok(timed(value).includes("Browser Python 0 ran this calculation in 5 ms after load."), meta());
    assert.ok(!meta().includes("checked this claim"), meta());
  }

  // Copying the answer carries the same line.
  const listener = nodes["pipeline-copy-answer"].listeners.get("click");
  context.shown = answer("proved theorem");
  vm.runInContext("cases.get(activeId).pipeline = shown; renderPipeline(shown);", context);
  await listener({ target: nodes["pipeline-copy-answer"] });
  assert.ok(clipboard.text.includes(CITED), clipboard.text);
  assert.ok(!clipboard.text.includes(PLAIN), clipboard.text);

  // A structured receipt keeps rests_on under result.
  const underResult = (value) => answer(undefined, { nativeReceipt: { receipt_sha256: "0".repeat(64), result: { rests_on: value } } });
  assert.equal(show(underResult("proved theorem")), CITED);
  assert.equal(show(underResult("exact computation")), PLAIN);
  assert.equal(show(answer(undefined, { nativeReceipt: { receipt_sha256: "0".repeat(64), result: true } })), PLAIN);

  const CASES = [["exact computation", ""], [undefined, ""], ["proved theorem", CITED_WORDS],
    ["stated assumption", ASSUMED_WORDS], ["something new", UNKNOWN_WORDS]];
  const digest = async (text) => Buffer.from(await webcrypto.subtle.digest("SHA-256", new TextEncoder().encode(text))).toString("hex");
  for (const [value, words] of CASES) {
    const state = answer(value, { answer: { headline: "An answer.", rows: [["Verdict code", "X"], ["Method", "exact computation"]] } });
    const stored = JSON.stringify(state);

    // The method row, on the card and in the downloaded Lean check.
    show(state);
    assert.equal(nodes["pipeline-answer-rows"].textContent,
      "Verdict codeXMethodexact computation" + (words ? words + "." : ""), String(value));
    const target = "1 = 1";
    const report = {
      verdict: "LEAN_PROVED", statement: target, statementSha256: await digest(target),
      claim: { accepted: true, exitCode: 0, statement: target, axioms: [], source: "s", sourceSha256: await digest("s") }
    };
    const packet = await context.leanCheckPacket({ ...state, formalTarget: target }, report);
    assert.ok(packet.working_notes.split("\n").includes("Method: exact computation" + (words ? words + "." : "")), packet.working_notes);
    assert.equal(JSON.stringify(state), stored, "the saved answer is not changed");

    // The note about this visit.
    context.shown = state;
    for (const [confirmedTarget, start] of [
      [undefined, "This question was checked in this browser during this visit"],
      ["91 = 7 * 13", "Only your confirmed calculation was checked during this visit"]
    ]) {
      context.shown = { ...state, confirmedTarget };
      vm.runInContext("cases.get(activeId).pipeline = shown; checksThisVisit.add(pipelineRunKey(activeId, shown)); renderEarlierNotice(cases.get(activeId));", context);
      assert.equal(nodes["pipeline-view-note"].textContent, start + words + ".", String(value));
    }

    // The two "only what you confirmed" lines.
    show({ ...state, confirmedTarget: "91 = 7 * 13" });
    assert.equal(nodes["pipeline-target-scope"].textContent,
      "Checked only the calculation you confirmed: 91 = 7 * 13" + words + ". Your original wording was not independently verified.");
    assert.equal(context.guidedCheckedStatus(state),
      "Checked only your confirmed calculation" + words + ". See its verdict above; the original wording was not independently verified.");

    // The state card when a Lean statement was written for an exact-checked answer.
    context.item = { statement: "Is 91 prime?", formalTarget: target, theoremName: "t", source: "", pipeline: { ...state, formalTarget: target } };
    const view = vm.runInContext("claimReviewView(item)", context);
    assert.equal(view.state, "answered");
    assert.equal(view.sentence, words
      ? "MathCase answered this with exact arithmetic" + words + ". It wrote the Lean statement below. No Lean checker has accepted that statement yet."
      : "MathCase answered this with exact arithmetic and wrote the Lean statement below. No Lean checker has accepted that statement yet.");
  }

  // Idoneal receipts carry no rests_on. The checker's kind or operation says what they rest on.
  const KANI = ", resting on a cited result (Kani 2011, Remark 35(b): n is idoneal exactly when it is not ab + bc + ca with 0 < a < b < c). MathCase did not check that result itself";
  for (const receipt of [{ operation: "is_idoneal" }, { kind: "idoneal", result: { expected: "idoneal" } }]) {
    const state = answer(undefined, {
      nativeReceipt: { receipt_sha256: "0".repeat(64), ...receipt },
      answer: { headline: "An answer.", rows: [["Method", "exact computation"]] }
    });
    assert.equal(show(state), "Checked: exact computation" + KANI + "." + LEAN);
    assert.equal(nodes["pipeline-answer-rows"].textContent, "Methodexact computation" + KANI + ".");
    context.item = { statement: "Is 91 prime?", formalTarget: "", theoremName: "", source: "", pipeline: state };
    const view = vm.runInContext("claimReviewView(item)", context);
    assert.equal(view.state, "cited");
    assert.equal(view.sentence, "MathCase answered this" + KANI + ". No Lean statement was written for it, so Lean has not checked it.");
  }

  console.log("PASS_BOARD_CHECKED_LINE");
}

main().catch((error) => { console.error(error); process.exitCode = 1; });

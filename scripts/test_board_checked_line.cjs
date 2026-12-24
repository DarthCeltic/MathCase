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
const ASSUMED = "Checked: exact computation, resting on the assumption stated in the answer." + LEAN;
const UNKNOWN = "Checked: exact computation, resting on something this board does not recognise. MathCase did not check that." + LEAN;

async function main() {
  const { context, nodes, clipboard } = loadBoard();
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

  for (const value of [
    "generalized Riemann hypothesis, proof reported by others",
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

  console.log("PASS_BOARD_CHECKED_LINE");
}

main().catch((error) => { console.error(error); process.exitCode = 1; });

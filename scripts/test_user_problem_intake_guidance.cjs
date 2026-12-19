"use strict";

const assert = require("node:assert/strict");
const { createHash, webcrypto } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

class TestElement {
  constructor(tagName = "div") {
    this.tagName = tagName;
    this.children = [];
    this.listeners = new Map();
    this.dataset = {};
    this.className = "";
    this.disabled = false;
    this.isConnected = true;
    this._textContent = "";
    this.value = "";
  }
  set textContent(value) { this._textContent = String(value); this.children = []; }
  get textContent() { return this._textContent + this.children.map((child) => child.textContent || "").join(""); }
  appendChild(child) { this.children.push(child); return child; }
  replaceChildren(...children) { this._textContent = ""; this.children = [...children]; }
  addEventListener(name, callback) { this.listeners.set(name, callback); }
  setAttribute() {}
  append(...items) { for (const item of items) this.appendChild(item); }
}

function findElement(root, predicate) {
  if (predicate(root)) return root;
  for (const child of root.children || []) {
    const match = findElement(child, predicate);
    if (match) return match;
  }
  return null;
}

const response = (value) => ({ ok: true, json: async () => value });

(async () => {
  const informalStatement = "How long until crust at a given place changes through erosion or tectonic processes?";
  const leanStatement = null;
  const draft = {
    schema_version: "mathcase-user-problem-drafts-v1",
    draft_id: "draft-empirical-guidance",
    title: "A location-based research question",
    informal_statement: informalStatement,
    lean_statement: leanStatement,
    statement_sha256: createHash("sha256").update(JSON.stringify({ informal_statement: informalStatement, lean_statement: leanStatement })).digest("hex"),
    status: "NEEDS_FORMALIZATION",
    provenance: { kind: "USER_ENTERED_UNVERIFIED", identity: "UNAUTHENTICATED", source_review: "NOT_PERFORMED" },
    use_scope: { local_solver: "NOT_AUTHORIZED", provider_input: "NOT_AUTHORIZED", training: "NOT_AUTHORIZED", public_export: "NOT_AUTHORIZED" },
  };
  const nodes = new Map(["user-problem-draft-list", "user-problem-selected-detail", "user-problem-draft-status", "user-problem-save", "user-problem-form"].map((id) => [id, new TestElement(id)]));
  const document = {
    readyState: "complete",
    getElementById: (id) => nodes.get(id) || null,
    createElement: (tag) => new TestElement(tag),
    createTextNode: (text) => { const node = new TestElement("#text"); node.textContent = text; return node; },
  };
  const storage = new Map();
  const window = {
    location: { protocol: "http:", hostname: "127.0.0.1", href: "http://127.0.0.1:55135/ui/prototype/index.html#intake" },
    localStorage: { getItem: (key) => storage.get(key) || null, setItem: (key, value) => storage.set(key, String(value)) },
  };
  const requests = [];
  const fetch = async (url) => {
    requests.push(String(url));
    switch (new URL(url).pathname) {
      case "/api/capabilities": return response({ contract_id: "mathcase-local-preview-contract-r38", capabilities: ["user_authored_problem_drafts_v1", "user_authored_case_prepare_v1", "user_authored_case_provider_context_v1"] });
      case "/api/user-problem-drafts": return response({ schema_version: "mathcase-user-problem-drafts-v1", records: [draft], record_count: 1, execution_scope: { provider_calls: 0, proof_attempts: 0 } });
      case "/api/user-problem-cases": return response({ schema_version: "mathcase-user-problem-cases-v1", records: [], templates: [] });
      case "/api/draft-research": return response({ schema_version: "mathcase-draft-research-v1", draft_id: draft.draft_id, statement_sha256: draft.statement_sha256, suggested_query: "continental crust geological timescales", records: [], can_request_fresh_preflight: false, draft_attempt_already_reserved: false });
      default: throw new Error(`Unexpected fetch URL: ${url}`);
    }
  };
  const sourcePath = path.join(__dirname, "..", "ui", "prototype", "user-problem-intake.js");
  const htmlPath = path.join(__dirname, "..", "ui", "prototype", "index.html");
  const html = fs.readFileSync(htmlPath, "utf8");
  assert.match(html, /Ask a question in your own words\. MathCase will help shape what can be researched or checked\./);
  assert.match(html, /<summary>How formal checking and requests work<\/summary>/);
  assert.ok(html.indexOf('id="user-problem-form"') < html.indexOf('id="user-problem-selected-detail"'), "new question and Save should precede selected-draft guidance");
  vm.runInNewContext(fs.readFileSync(sourcePath, "utf8"), { document, window, fetch, crypto: webcrypto, TextEncoder, URL }, { filename: sourcePath });
  for (let i = 0; i < 8 && !nodes.get("user-problem-draft-status").textContent; i += 1) await new Promise((resolve) => setImmediate(resolve));

  const rendered = nodes.get("user-problem-selected-detail").textContent;
  assert.match(nodes.get("user-problem-draft-status").textContent, /Private drafts and prepared cases are reopened locally/);
  assert.match(rendered, /MathCase can help shape this question/);
  assert.match(rendered, /Empirical timescale estimate/);
  assert.match(rendered, /Define what observable event “reabsorbed” or “lost” means/);
  assert.match(rendered, /Identify the rock unit, tectonic setting, and process at the named place/);
  assert.match(rendered, /Find source-backed geological rates or models, with uncertainty/);
  assert.match(rendered, /mantle is mostly solid rock/);
  assert.match(rendered, /Public geology starting sources · curated, not searched for this draft/);
  assert.match(rendered, /Find cited sources with Tavily · 1 free credit/);
  assert.ok(rendered.indexOf("Make a research plan") < rendered.indexOf("How MathCase would investigate"), "the primary action should precede the folded steps");
  assert.ok(rendered.indexOf("Find cited sources with Tavily") < rendered.indexOf("How MathCase would investigate"), "source research should be discoverable before the folded steps");
  assert.doesNotMatch(fs.readFileSync(sourcePath, "utf8"), /C:\\Users\\|AppData\\Local/i);
  const action = findElement(nodes.get("user-problem-selected-detail"), (element) => element.tagName === "button" && element.textContent === "Make a research plan");
  assert.ok(action, "the selected draft should present an immediate research-plan action");
  action.listeners.get("click")();
  const detail = nodes.get("user-problem-selected-detail");
  assert.match(detail.textContent, /Research plan/);
  assert.match(detail.textContent, /Conditional math model/);
  assert.match(detail.textContent, /time = amount of change ÷ rate/);
  const outcome = findElement(detail, (element) => element.id === "research-plan-outcome-draft-empirical-guidance");
  const processField = findElement(detail, (element) => element.id === "research-plan-process-draft-empirical-guidance");
  const evidence = findElement(detail, (element) => element.id === "research-plan-evidence-draft-empirical-guidance");
  assert.ok(outcome && processField && evidence, "the worksheet should expose its three editable fields");
  outcome.value = "A source-defined endpoint";
  processField.value = "A process established by geology sources";
  evidence.value = "Cited rates with uncertainties";
  const savePlan = findElement(detail, (element) => element.tagName === "button" && element.textContent === "Save research plan locally");
  savePlan.listeners.get("click")();
  const savedPlan = JSON.parse(storage.get("mathcase-research-plan-v1:draft-empirical-guidance"));
  assert.equal(savedPlan.outcome, outcome.value);
  assert.equal(savedPlan.process, processField.value);
  assert.equal(savedPlan.evidence, evidence.value);
  assert.equal(requests.filter((url) => url.includes("/api/draft-research")).length, 1, "opening the selected draft may read saved research status once");
  assert.equal(requests.filter((url) => url.includes("/api/") && !url.includes("/api/draft-research")).length, 3, "opening and saving the plan must not add a provider request");
  assert.doesNotMatch(detail.textContent, /we estimate|estimated result|source retrieval complete/i);
  assert.doesNotMatch(rendered, /needs a formal Lean statement before it can enter the Proof Desk/);
  process.stdout.write("PASS: rendered empirical intake exposes an editable, locally saved research-plan workflow without research or provider calls.\n");
})().catch((error) => {
  process.stderr.write(`${error.stack || error}\n`);
  process.exitCode = 1;
});

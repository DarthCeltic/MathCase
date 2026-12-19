const assert = require("node:assert/strict");
const { fixture } = require("./research-ledger-integrity.test.js");

class Element {
  constructor(id = "") {
    this.id = id;
    this.children = [];
    this.dataset = {};
    this.files = [];
    this.hidden = false;
    this.listeners = {};
    this.value = "";
    this._textContent = "";
  }

  set textContent(value) {
    this._textContent = String(value);
    this.children = [];
  }

  get textContent() {
    return this._textContent + this.children.map((child) => child.textContent).join("");
  }

  addEventListener(name, callback) {
    this.listeners[name] = callback;
  }

  append(...children) {
    this.children.push(...children);
  }

  replaceChildren(...children) {
    this._textContent = "";
    this.children = [...children];
  }
}

const elements = new Map();
for (const id of [
  "snapshot-file", "snapshot-text", "load-snapshot", "connect-local-store", "snapshot-status", "results", "summary", "case-filter", "case-list",
]) {
  elements.set(id, new Element(id));
}
globalThis.window = {
  MathCaseResearchLedgerIntegrity: require("../ui/prototype/research-ledger-integrity.js"),
  location: { hostname: "127.0.0.1", port: "8766" },
};
globalThis.document = {
  querySelector(selector) {
    return selector === "[data-research-ledger]" ? new Element("root") : null;
  },
  getElementById(id) {
    return elements.get(id) || null;
  },
  createElement() {
    return new Element();
  },
};
require("../ui/prototype/research-ledger.js");

async function main() {
  const textInput = elements.get("snapshot-text");
  const load = elements.get("load-snapshot");
  const status = elements.get("snapshot-status");
  const results = elements.get("results");
  const caseList = elements.get("case-list");

  textInput.value = JSON.stringify(fixture());
  await load.listeners.click();
  assert.match(status.textContent, /Verified 2 event hashes/);
  assert.equal(results.hidden, false);
  assert.match(caseList.textContent, /HASHES_MATCH/);
  assert.match(caseList.textContent, /UNSIGNED/);
  assert.match(caseList.textContent, /NOT_REPLAYED_IN_BROWSER/);
  assert.match(caseList.textContent, /Case created/);
  assert.match(caseList.textContent, /Statement review recorded/);
  assert.match(caseList.textContent, /Decision: YES/);
  assert.match(caseList.textContent, /identity is not authenticated/);
  assert.match(caseList.textContent, /Technical payload/);
  assert.match(caseList.textContent, /M0_REVIEWED/);
  assert.doesNotMatch(caseList.textContent, /M4 passed/);

  const tampered = fixture();
  tampered.record.events[1].kind = "ATTEMPT_STARTED";
  textInput.value = JSON.stringify(tampered);
  await load.listeners.click();
  assert.match(status.textContent, /preimage does not encode/);
  assert.equal(results.hidden, true);
  assert.equal(caseList.children.length, 0);

  const sample = fixture();
  const record = sample.record;
  const summary = {
    schema_version: "mathcase-research-case-cli-v1",
    action: "LIST",
    count: 1,
    cases: [{
      case_id: record.case_id,
      binding: record.binding,
      status: {
        lifecycle: "ACTIVE",
        m0_status: "YES",
        attempt_authorization_status: "NOT_AUTHORIZED",
        proof_attempt_status: "NOT_ATTEMPTED",
        evidence_status: "NONE",
        m4_status: "UNASSESSED",
        attempts_started: 0,
        failures_recorded: 0,
      },
      event_count: 1,
      last_event_at_utc: record.events[0].at_utc,
      last_event_sha256: record.events[0].event_sha256,
    }],
  };
  textInput.value = JSON.stringify(summary);
  await load.listeners.click();
  assert.match(status.textContent, /summary record/);
  assert.match(status.textContent, /event chains were not checked/);
  assert.match(caseList.textContent, /NOT_AUTHORIZED/);
  assert.equal(results.hidden, false);

  const localListing = JSON.parse(textInput.value);
  globalThis.fetch = async (url) => {
    if (url === "/api/research-cases") return { ok: true, json: async () => localListing };
    if (url === "/api/research-case-export?case_id=" + encodeURIComponent(record.case_id)) {
      return { ok: true, json: async () => sample };
    }
    throw new Error("unexpected local bridge route " + url);
  };
  await elements.get("connect-local-store").listeners.click();
  assert.match(status.textContent, /local case summaries/);
  const openHistory = caseList.children[0].children[3].children[0];
  await openHistory.listeners.click();
  assert.match(status.textContent, /Verified 2 event hashes/);
  assert.match(caseList.textContent, /Statement review recorded/);

  console.log("PASS: ledger verifies imports, labels summary-only snapshots, and connects to the loopback bridge");
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});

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
    this._textContent = "";
  }

  set textContent(value) {
    this._textContent = String(value);
    this.children = [];
  }

  get textContent() {
    return this._textContent + this.children.map((child) => child.textContent || "").join("");
  }

  appendChild(child) {
    this.children.push(child);
    return child;
  }

  replaceChildren(...children) {
    this._textContent = "";
    this.children = [...children];
  }

  addEventListener(name, callback) {
    this.listeners.set(name, callback);
  }
}

function response(value) {
  return { ok: true, json: async () => value };
}

async function renderedLabels(sourceKind) {
  const informalStatement = "For every natural number n, n plus zero is n.";
  const leanStatement = "theorem agent_add_zero (n : Nat) : n + 0 = n";
  const statementHash = createHash("sha256")
    .update(JSON.stringify({ informal_statement: informalStatement, lean_statement: leanStatement }))
    .digest("hex");
  const draft = {
    schema_version: "mathcase-user-problem-drafts-v1",
    draft_id: "draft-label-regression",
    title: "Authorship label regression",
    informal_statement: informalStatement,
    lean_statement: leanStatement,
    statement_sha256: statementHash,
    status: "UNSIGNED_WAITING_FOR_REVIEW",
    provenance: {
      kind: "USER_ENTERED_UNVERIFIED",
      identity: "UNAUTHENTICATED",
      source_review: "NOT_PERFORMED",
    },
    use_scope: {
      local_solver: "NOT_AUTHORIZED",
      provider_input: "NOT_AUTHORIZED",
      training: "NOT_AUTHORIZED",
      public_export: "NOT_AUTHORIZED",
    },
  };
  const records = new Map();
  for (const id of ["user-problem-draft-list", "user-problem-draft-status", "user-problem-save", "user-problem-form"]) {
    records.set(id, new TestElement(id));
  }
  const document = {
    readyState: "complete",
    getElementById: (id) => records.get(id) || null,
    createElement: (tagName) => new TestElement(tagName),
  };
  const window = {
    location: { protocol: "http:", hostname: "127.0.0.1", href: "http://127.0.0.1:55135/ui/prototype/index.html#intake" },
  };
  const fetch = async (url) => {
    switch (new URL(url).pathname) {
      case "/api/capabilities":
        return response({
          contract_id: "mathcase-local-preview-contract-r38",
          capabilities: ["user_authored_problem_drafts_v1", "user_authored_case_prepare_v1", "user_authored_case_provider_context_v1"],
        });
      case "/api/user-problem-drafts":
        return response({
          schema_version: "mathcase-user-problem-drafts-v1",
          records: [draft],
          record_count: 1,
          execution_scope: { provider_calls: 0, proof_attempts: 0 },
        });
      case "/api/user-problem-cases":
        return response({
          schema_version: "mathcase-user-problem-cases-v1",
          records: [{ draft_id: draft.draft_id, case_id: "case-label-regression", profile_id: "profile-label-regression", source_kind: sourceKind }],
          templates: [{ profile_id: "profile-label-regression", model_id: "test/model", input_price_micros_per_million_tokens: 1, output_price_micros_per_million_tokens: 1 }],
        });
      default:
        throw new Error(`Unexpected fetch URL: ${url}`);
    }
  };
  const sourcePath = path.join(__dirname, "..", "ui", "prototype", "user-problem-intake.js");
  const source = fs.readFileSync(sourcePath, "utf8");
  vm.runInNewContext(source, { document, window, fetch, crypto: webcrypto, TextEncoder, URL }, { filename: sourcePath });

  for (let i = 0; i < 8 && !records.get("user-problem-draft-status").textContent; i += 1) {
    await new Promise((resolve) => setImmediate(resolve));
  }
  assert.match(records.get("user-problem-draft-status").textContent, /Private drafts and prepared cases are reopened locally/);
  return records.get("user-problem-draft-list").textContent;
}

(async () => {
  const agentLabels = await renderedLabels("AGENT_AUTHORED_INTEGRATION_CONTROL");
  assert.match(agentLabels, /agent-authored integration control under task scope; no human review or signature/);
  assert.doesNotMatch(agentLabels, /entered by the owner|owner self-attestation/);

  const ownerLabels = await renderedLabels("OWNER_AUTHORED");
  assert.match(ownerLabels, /owner self-attestation recorded; identity unauthenticated and unsigned/);
  assert.doesNotMatch(ownerLabels, /agent-authored integration control/);

  process.stdout.write("PASS: prepared-case authorship labels preserve agent and unsigned owner boundaries.\n");
})().catch((error) => {
  process.stderr.write(`${error.stack || error}\n`);
  process.exitCode = 1;
});

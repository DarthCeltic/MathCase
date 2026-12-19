const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const crypto = require("node:crypto");
const path = require("node:path");

(async () => {
  const bytes = Buffer.from("unaltered saved proof\n");
  let networkCalls = 0;
  const listeners = new Map();
  const context = {
    URL, URLSearchParams, Response, Uint8Array,
    crypto: crypto.webcrypto,
    location: { href: "https://example.invalid/ui/prototype/index.html", origin: "https://example.invalid", pathname: "/ui/prototype/index.html", hash: "" },
    history: { replaceState() {} }, navigator: {},
    document: { documentElement: { dataset: {} }, addEventListener(name, handler) { listeners.set(name, handler); } },
    window: { fetch: async () => { networkCalls++; return new Response(bytes); }, MathCaseSavedDemoData: {
      schema: "mathcase-saved-demo-v1", caseIds: ["hero"],
      responses: { "/api/case-context?case_id=hero&run_id=saved": { case_id: "hero" } },
      files: { "/proof.lean": crypto.createHash("sha256").update(bytes).digest("hex"), "/changed.lean": "0".repeat(64) },
    } },
  };
  vm.createContext(context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, "../ui/prototype/saved-demo.js"), "utf8"), context);
  const fetch = context.window.fetch;
  const example = context.window.MathCaseSavedDemo.divisibilityExample;
  assert.equal(example("4", "2").counterexample, true);
  assert.equal(example("2", "2").prime, true);
  assert.equal(example("2", "2").counterexample, false);
  assert.equal(example("6", "6").divisorKind, "composite");
  assert.equal(example("1", "0").divisorKind, "neither prime nor composite");
  assert.equal(example("2", "3").dividesSquare, false);
  assert.equal(example("999983", "1000000000000").square, "1000000000000000000000000");
  assert.equal(example("999983", "1").prime, true);
  for (const [d, n] of [["0", "2"], ["-2", "2"], ["4", "2.5"], ["4", "1e6"], ["1000001", "2"], ["2", "1000000000001"]]) assert.throws(() => example(d, n));
  assert.equal((await (await fetch("/api/case-context?run_id=saved&case_id=hero")).json()).case_id, "hero");
  assert.equal(networkCalls, 0, "saved API responses must not hit a server");
  assert.equal(await (await fetch("/proof.lean")).text(), bytes.toString());
  assert.equal(networkCalls, 1);
  assert.equal((await fetch("/changed.lean")).status, 409, "modified evidence must fail hash verification");
  const before = networkCalls;
  assert.equal((await fetch("/api/proofdesk-runs", { method: "POST", body: "{}" })).status, 405);
  assert.equal((await fetch("https://api.example.invalid/provider")).status, 403);
  assert.equal((await fetch("/api/private-owner-records")).status, 404);
  assert.equal((await fetch("/unknown-file.json")).status, 404);
  assert.equal(networkCalls, before, "blocked requests must never reach native fetch");
  console.log("Saved demo transport: in-memory API, hash checks, external and mutation refusal passed.");
})().catch(error => { console.error(error); process.exitCode = 1; });

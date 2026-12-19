/* Saved Case Desk transport: no server API, credentials, or execution. */
(() => {
  "use strict";
  const data = window.MathCaseSavedDemoData;
  if (!data || data.schema !== "mathcase-saved-demo-v1") throw new Error("Saved demo manifest is missing.");
  const nativeFetch = window.fetch.bind(window);
  const audit = { apiReads: 0, fileReads: 0, refusedRequests: 0, externalRequests: 0, mutations: 0 };
  function divisibilityExample(divisorText, numberText) {
    if (!/^(0|[1-9]\d{0,12})$/.test(divisorText) || !/^(0|[1-9]\d{0,12})$/.test(numberText)) {
      throw new Error("Use whole decimal numbers: divisor 1–1,000,000; n 0–1,000,000,000,000.");
    }
    const divisor = BigInt(divisorText), number = BigInt(numberText);
    if (divisor < 1n || divisor > 1000000n || number > 1000000000000n) {
      throw new Error("Use divisor 1–1,000,000 and n 0–1,000,000,000,000.");
    }
    const square = number * number;
    let prime = divisor >= 2n;
    for (let factor = 2n; prime && factor * factor <= divisor; factor++) {
      if (divisor % factor === 0n) prime = false;
    }
    const dividesSquare = square % divisor === 0n, dividesNumber = number % divisor === 0n;
    return Object.freeze({ divisor: String(divisor), number: String(number), square: String(square), prime,
      divisorKind: prime ? "prime" : divisor === 1n ? "neither prime nor composite" : "composite",
      dividesSquare, dividesNumber, counterexample: dividesSquare && !dividesNumber });
  }
  const state = Object.freeze({ mode: "SAVED_EXECUTION_READ_ONLY", caseIds: Object.freeze(data.caseIds), audit, divisibilityExample });
  Object.defineProperty(window, "MathCaseSavedDemo", { value: state, writable: false });
  document.documentElement.dataset.savedDemo = "true";
  if (!location.hash || !location.hash.startsWith("#case/")) {
    history.replaceState(null, "", "#case/hero-composite-counterexample-r1/understand");
  }

  const reply = (value, status = 200) => new Response(JSON.stringify(value), {
    status, headers: { "Content-Type": "application/json; charset=utf-8" },
  });
  function routeKey(url) {
    const params = new URLSearchParams(url.search);
    params.sort();
    return url.pathname + (params.size ? "?" + params.toString() : "");
  }
  async function savedFetch(input, init = {}) {
    const url = new URL(typeof input === "string" || input instanceof URL ? input : input.url, location.href);
    const method = String(init.method || (typeof input === "object" && input.method) || "GET").toUpperCase();
    if (url.origin !== location.origin) {
      audit.refusedRequests++; audit.externalRequests++;
      return reply({ error: "This saved demo cannot contact external services." }, 403);
    }
    if (method !== "GET" && method !== "HEAD") {
      audit.refusedRequests++; audit.mutations++;
      return reply({ error: "Saved execution only. Writes and new runs are disabled." }, 405);
    }
    const key = routeKey(url);
    if (Object.prototype.hasOwnProperty.call(data.responses, key)) {
      audit.apiReads++;
      return reply(data.responses[key]);
    }
    if (url.pathname.startsWith("/api/") || !Object.prototype.hasOwnProperty.call(data.files, url.pathname)) {
      audit.refusedRequests++;
      return reply({ error: "This record is outside the three saved demonstration cases." }, 404);
    }
    audit.fileReads++;
    const response = await nativeFetch(url.href, { method: "GET", credentials: "omit", cache: "no-store", redirect: "error" });
    if (!response.ok) return response;
    const bytes = await response.arrayBuffer();
    const digest = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)), byte => byte.toString(16).padStart(2, "0")).join("");
    if (digest !== data.files[url.pathname]) return reply({ error: "The saved record failed its manifest hash check." }, 409);
    return new Response(method === "HEAD" ? null : bytes, { status: response.status, headers: response.headers });
  }
  Object.defineProperty(window, "fetch", { value: savedFetch, writable: false });
  // These transports are not used by the reader; prevent accidental future use.
  window.XMLHttpRequest = class { constructor() { throw new Error("Network execution is disabled in the saved demo."); } };
  window.WebSocket = class { constructor() { throw new Error("Network execution is disabled in the saved demo."); } };
  window.EventSource = class { constructor() { throw new Error("Network execution is disabled in the saved demo."); } };
  try { Object.defineProperty(navigator, "sendBeacon", { value: () => false }); } catch { /* CSP and the static host still prohibit API execution. */ }
  document.addEventListener("submit", event => event.preventDefault(), true);
  document.addEventListener("click", event => {
    const link = event.target.closest?.("a[href]");
    if (!link) return;
    const url = new URL(link.href, location.href);
    const caseLink = url.origin === location.origin && url.pathname === location.pathname && url.hash.startsWith("#case/");
    if (caseLink || (url.origin === location.origin && Object.prototype.hasOwnProperty.call(data.files, url.pathname))) return;
    // Keep ordinary reading tabs and internal same-document disclosures available.
    if (url.origin === location.origin && url.pathname === location.pathname && url.hash.startsWith("#")) return;
    event.preventDefault();
  }, true);
  document.addEventListener("DOMContentLoaded", () => {
    for (const input of document.querySelectorAll("textarea, input, [contenteditable]")) {
      if (input.matches(".reading-example input[data-local-example]")) continue;
      if (input instanceof HTMLInputElement || input instanceof HTMLTextAreaElement) input.disabled = true;
      else input.setAttribute("contenteditable", "false");
    }
    if (data.tavily) {
      const section = document.createElement("details");
      section.className = "saved-demo-tavily";
      const summary = document.createElement("summary"); summary.textContent = "Separate saved Tavily runtime";
      const text = document.createElement("p");
      text.textContent = `The nat-add-assoc case made a Tavily runtime request on ${data.tavily.completed_at_utc}. Its saved receipt records ${data.tavily.result_count} results. This separate search is not evidence of retrieval feeding the prime-divisibility proof. Source snippets are excluded.`;
      const query = document.createElement("p"); query.textContent = "Query: " + data.tavily.query;
      const link = document.createElement("a"); link.href = "/saved-demo/tavily-runtime.json"; link.textContent = "Open the source-free receipt summary"; link.target = "_blank"; link.rel = "noopener";
      section.append(summary, text, query, link);
      document.querySelector(".saved-demo-banner")?.append(section);
    }
  });
})();

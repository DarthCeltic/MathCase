(() => {
  const root = document.querySelector("[data-research-ledger]");
  if (!root) return;

  const fileInput = document.getElementById("snapshot-file");
  const textInput = document.getElementById("snapshot-text");
  const loadButton = document.getElementById("load-snapshot");
  const connectButton = document.getElementById("connect-local-store");
  const status = document.getElementById("snapshot-status");
  const results = document.getElementById("results");
  const summary = document.getElementById("summary");
  const filter = document.getElementById("case-filter");
  const caseList = document.getElementById("case-list");
  const integrity = window.MathCaseResearchLedgerIntegrity;
  const maxSnapshotBytes = 8 * 1024 * 1024;
  let cases = [];
  let verifiedExport = null;
  let localBridgeConnected = false;

  function requireString(value, label) {
    if (typeof value !== "string" || !value.trim()) throw new Error(`${label} is missing.`);
    return value;
  }

  function validateSnapshot(value) {
    if (!value || typeof value !== "object" || Array.isArray(value) ||
        value.schema_version !== "mathcase-research-case-cli-v1" || value.action !== "LIST" ||
        !Array.isArray(value.cases) || value.count !== value.cases.length) {
      throw new Error("This is not a MathCase research-case list snapshot.");
    }
    if (value.cases.length > 10000) throw new Error("The snapshot exceeds the 10,000-case display limit.");
    const seen = new Set();
    for (const [index, item] of value.cases.entries()) {
      const prefix = `Case ${index + 1}`;
      const caseID = requireString(item?.case_id, `${prefix} ID`);
      const problemID = requireString(item?.binding?.problem_id, `${prefix} problem ID`);
      requireString(item?.last_event_at_utc, `${prefix} last event time`);
      const state = item?.status;
      if (!state || typeof state !== "object") throw new Error(`${prefix} status is missing.`);
      for (const field of ["lifecycle", "m0_status", "attempt_authorization_status", "proof_attempt_status", "evidence_status", "m4_status"]) {
        requireString(state[field], `${prefix} ${field}`);
      }
      for (const field of ["statement_sha256", "catalog_snapshot_sha256"]) {
        if (!/^[0-9a-f]{64}$/.test(item.binding[field] || "")) throw new Error(`${prefix} ${field} is invalid.`);
      }
      if (item.binding.lean_statement_sha256 && !/^[0-9a-f]{64}$/.test(item.binding.lean_statement_sha256)) {
        throw new Error(`${prefix} lean_statement_sha256 is invalid.`);
      }
      if (!Number.isInteger(item.event_count) || item.event_count < 1 ||
          !Number.isInteger(state.attempts_started) || state.attempts_started < 0 ||
          !Number.isInteger(state.failures_recorded) || state.failures_recorded < 0) {
        throw new Error(`${prefix} event or attempt counts are invalid.`);
      }
      if (!/^[0-9a-f]{64}$/.test(item.last_event_sha256 || "")) throw new Error(`${prefix} last event hash is invalid.`);
      if (seen.has(caseID)) throw new Error(`The snapshot repeats case ID ${caseID}.`);
      seen.add(caseID);
    }
    return value.cases;
  }

  function addMetric(label, value) {
    const card = document.createElement("div");
    card.className = "metric";
    const name = document.createElement("span");
    name.textContent = label;
    const number = document.createElement("strong");
    number.textContent = String(value);
    card.append(name, number);
    summary.append(card);
  }

  function addState(parent, label, value) {
    const card = document.createElement("div");
    card.className = "state";
    card.dataset.value = value;
    const name = document.createElement("span");
    name.textContent = label;
    const current = document.createElement("strong");
    current.textContent = value;
    card.append(name, current);
    parent.append(card);
  }

  function addBinding(parent, label, value) {
    const row = document.createElement("div");
    row.className = "binding";
    const name = document.createElement("span");
    name.textContent = label;
    const digest = document.createElement("code");
    digest.textContent = value;
    row.append(name, digest);
    parent.append(row);
  }

  function describeEvent(event) {
    const payload = event.payload && typeof event.payload === "object" && !Array.isArray(event.payload)
      ? event.payload
      : {};
    const text = (value, fallback = "Not recorded") =>
      typeof value === "string" && value.trim() ? value : fallback;

    switch (event.kind) {
      case "CASE_CREATED":
        return {
          title: "Case created",
          description: "The event records the case against its pinned statement and catalog snapshot.",
        };
      case "M0_REVIEWED":
        return {
          title: "Statement review recorded",
          description: `Decision: ${text(payload.decision)}. Reviewer label: ${text(payload.reviewer_id)} (identity is not authenticated). This records statement review only; it does not grant source-use rights.`,
        };
      case "KNOWLEDGE_SEARCHED": {
        const scope = payload.graph_scope === "PUBLIC_SAFE_PARTIAL_SLICE"
          ? "public-safe graph"
          : payload.graph_scope === "OWNER_LOCAL_ONLY"
            ? "owner-local graph"
            : text(payload.graph_scope, "unrecognized graph scope");
        const count = Number.isInteger(payload.match_count) && payload.match_count >= 0
          ? String(payload.match_count)
          : "not recorded";
        return {
          title: "Knowledge graph search recorded",
          description: `Searched the ${scope}; exact-match count: ${count}.`,
        };
      }
      case "PAUSED":
        return { title: "Case paused", description: `Reason: ${text(payload.reason)}.` };
      case "RESUMED":
        return { title: "Case resumed", description: `Reason: ${text(payload.reason)}.` };
      case "ATTEMPT_STARTED":
        return {
          title: "Proof attempt marked started",
          description: "The event records an authorized start. It does not establish that a worker completed or that Lean accepted a proof.",
        };
      case "ATTEMPT_FINISHED": {
        const outcome = text(payload.outcome);
        const receipt = text(payload.receipt_sha256, text(payload.failure_receipt_sha256, "No receipt hash recorded"));
        return {
          title: "Proof attempt result recorded",
          description: `Outcome: ${outcome}. Receipt: ${receipt}. M4 remains a separate status.`,
        };
      }
      case "CANDIDATE_ATTACHED":
        return {
          title: "Candidate evidence attached",
          description: `Attempt: ${text(payload.attempt_id)}. Candidate SHA-256: ${text(payload.candidate_sha256)}. Attachment does not promote M4.`,
        };
      default:
        return {
          title: "Unrecognized event recorded",
          description: `The viewer does not interpret event type ${text(event.kind)}. Inspect its bound technical payload below.`,
        };
    }
  }

  function renderCard(item) {
    const card = document.createElement("article");
    card.className = "case-card";
    const heading = document.createElement("div");
    heading.className = "case-title";
    const title = document.createElement("div");
    const name = document.createElement("h3");
    name.textContent = item.binding.problem_id;
    const caseID = document.createElement("p");
    caseID.className = "case-id";
    caseID.textContent = item.case_id;
    title.append(name, caseID);
    const lifecycle = document.createElement("span");
    lifecycle.className = "case-id";
    lifecycle.textContent = item.status.lifecycle;
    heading.append(title, lifecycle);
    card.append(heading);

    const states = document.createElement("div");
    states.className = "states";
    addState(states, "Statement review · M0", item.status.m0_status);
    addState(states, "Attempt authorization", item.status.attempt_authorization_status);
    addState(states, "Proof attempt", item.status.proof_attempt_status);
    addState(states, "Evidence attachment", item.status.evidence_status);
    addState(states, "M4 gate", item.status.m4_status);
    addState(states, "Failures preserved", String(item.status.failures_recorded));
    card.append(states);

    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = `Bindings and history · ${item.event_count} events`;
    const bindings = document.createElement("div");
    bindings.className = "bindings";
    addBinding(bindings, "Informal statement binding", item.binding.statement_sha256);
    addBinding(bindings, "Lean statement binding", item.binding.lean_statement_sha256 || "Not recorded");
    addBinding(bindings, "Catalog snapshot", item.binding.catalog_snapshot_sha256);
    addBinding(bindings, "Last event · UTC", item.last_event_at_utc);
    addBinding(bindings, "Last event hash", item.last_event_sha256);
    details.append(summary, bindings);
    card.append(details);
    if (localBridgeConnected) {
      const actions = document.createElement("div");
      actions.className = "actions";
      const openButton = document.createElement("button");
      openButton.className = "button";
      openButton.type = "button";
      openButton.textContent = "Load and verify event history";
      openButton.addEventListener("click", () => loadLiveCase(item.case_id));
      actions.append(openButton);
      card.append(actions);
    }
    return card;
  }

  function renderVerifiedCard(record) {
    const card = document.createElement("article");
    card.className = "case-card";
    const heading = document.createElement("div");
    heading.className = "case-title";
    const title = document.createElement("div");
    const name = document.createElement("h3");
    name.textContent = record.binding.problem_id;
    const caseID = document.createElement("p");
    caseID.className = "case-id";
    caseID.textContent = record.case_id;
    title.append(name, caseID);
    const badge = document.createElement("span");
    badge.className = "case-id";
    badge.textContent = "UNSIGNED EXPORT";
    heading.append(title, badge);
    card.append(heading);

    const states = document.createElement("div");
    states.className = "states";
    addState(states, "Event hash chain", "HASHES_MATCH");
    addState(states, "Export authenticity", "UNSIGNED");
    addState(states, "Transition replay", "NOT_REPLAYED_IN_BROWSER");
    card.append(states);

    const details = document.createElement("details");
    details.open = true;
    const summary = document.createElement("summary");
    summary.textContent = `Verified event chain · ${record.events.length} events`;
    const bindings = document.createElement("div");
    bindings.className = "bindings";
    addBinding(bindings, "Informal statement binding", record.binding.statement_sha256);
    addBinding(bindings, "Lean statement binding", record.binding.lean_statement_sha256 || "Not recorded");
    addBinding(bindings, "Catalog snapshot", record.binding.catalog_snapshot_sha256);
    details.append(summary, bindings);

    const events = document.createElement("div");
    events.className = "event-history";
    for (const event of record.events) {
      const item = document.createElement("details");
      const presentation = describeEvent(event);
      const eventSummary = document.createElement("summary");
      eventSummary.textContent = `${event.sequence}. ${presentation.title} · ${event.at_utc}`;
      const description = document.createElement("p");
      description.className = "event-description";
      description.textContent = presentation.description;
      const eventBindings = document.createElement("div");
      eventBindings.className = "bindings";
      addBinding(eventBindings, "Recorded event type", event.kind);
      addBinding(eventBindings, "Previous event hash", event.previous_event_sha256 || "First event");
      addBinding(eventBindings, "Event hash", event.event_sha256);
      const rawDetails = document.createElement("details");
      rawDetails.className = "event-raw-details";
      const rawSummary = document.createElement("summary");
      rawSummary.textContent = "Technical payload";
      const payload = document.createElement("pre");
      payload.className = "event-payload";
      payload.textContent = JSON.stringify(event.payload, null, 2);
      rawDetails.append(rawSummary, payload);
      item.append(eventSummary, description, eventBindings, rawDetails);
      events.append(item);
    }
    details.append(events);
    card.append(details);
    return card;
  }

  function renderCases() {
    const query = filter.value.trim().toLowerCase();
    if (verifiedExport) {
      const record = verifiedExport.record;
      const searchable = `${record.case_id} ${record.binding.problem_id} ${record.events.map((event) => event.kind).join(" ")}`.toLowerCase();
      caseList.replaceChildren();
      if (query && !searchable.includes(query)) {
        const empty = document.createElement("p");
        empty.className = "empty";
        empty.textContent = "No cases match this filter.";
        caseList.append(empty);
        return;
      }
      caseList.append(renderVerifiedCard(record));
      return;
    }
    const visible = cases.filter((item) =>
      `${item.case_id} ${item.binding.problem_id} ${item.status.m0_status} ${item.status.proof_attempt_status}`.toLowerCase().includes(query));
    caseList.replaceChildren();
    if (visible.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty";
      empty.textContent = query ? "No cases match this filter." : "No cases are in this snapshot.";
      caseList.append(empty);
      return;
    }
    for (const item of visible) caseList.append(renderCard(item));
  }

  function renderSummary() {
    if (verifiedExport) {
      const record = verifiedExport.record;
      summary.replaceChildren();
      addMetric("Verified event hashes", verifiedExport.eventCount);
      addMetric("Last event", record.events[record.events.length - 1].kind);
      addMetric("Last event time · UTC", verifiedExport.lastEventAtUTC);
      return;
    }
    const m0Reviewed = cases.filter((item) => item.status.m0_status === "YES" || item.status.m0_status === "NO").length;
    const attempts = cases.reduce((total, item) => total + item.status.attempts_started, 0);
    const failures = cases.reduce((total, item) => total + item.status.failures_recorded, 0);
    const attached = cases.filter((item) => item.status.evidence_status === "CANDIDATE_ATTACHED").length;
    summary.replaceChildren();
    addMetric("Saved cases", cases.length);
    addMetric("M0 reviewed", m0Reviewed);
    addMetric("Proof attempts started", attempts);
    addMetric("Failures retained", failures);
    addMetric("Candidate attachments", attached);
    addMetric("M4 passed", cases.filter((item) => item.status.m4_status === "PASS").length);
  }

  async function loadSnapshot() {
    status.textContent = "";
    localBridgeConnected = false;
    try {
      let raw = textInput.value.trim();
      if (!raw && fileInput.files.length) {
        const file = fileInput.files[0];
        if (file.size > maxSnapshotBytes) throw new Error("The selected file exceeds the 8 MB limit.");
        raw = await file.text();
      }
      raw = raw.replace(/^\uFEFF/, "");
      if (!raw || new TextEncoder().encode(raw).length > maxSnapshotBytes) throw new Error("Select or paste a case listing or single-case export up to 8 MB.");
      const snapshot = JSON.parse(raw);
      if (snapshot?.schema_version === "mathcase-research-case-export-v1") {
        if (!integrity?.verifyExport) throw new Error("The event-chain verifier did not load. Reload the page before importing this export.");
        verifiedExport = await integrity.verifyExport(snapshot);
        cases = [];
      } else {
        verifiedExport = null;
        cases = validateSnapshot(snapshot);
      }
      renderSummary();
      renderCases();
      results.hidden = false;
      status.textContent = verifiedExport
        ? `Verified ${verifiedExport.eventCount} event hashes for ${verifiedExport.record.binding.problem_id}. The export is unsigned; transition semantics are not replayed in the browser.`
        : `Loaded ${cases.length} summary record${cases.length === 1 ? "" : "s"}. This listing contains no events, so its event chains were not checked.`;
    } catch (error) {
      cases = [];
      verifiedExport = null;
      summary.replaceChildren();
      caseList.replaceChildren();
      results.hidden = true;
      status.textContent = error instanceof Error ? error.message : "Could not read this snapshot.";
    }
  }

  async function connectLocalStore() {
    status.textContent = "";
    try {
      if (window.location?.hostname !== "127.0.0.1") {
        throw new Error("The live evidence connection is available only from a loopback page served by the local ledger command.");
      }
      const response = await fetch("/api/research-cases", {
        method: "GET",
        credentials: "omit",
        cache: "no-store",
      });
      if (!response.ok) throw new Error("The loopback research service is unavailable. Start scripts/serve_research_ledger.py with an explicit evidence-root path.");
      const snapshot = await response.json();
      cases = validateSnapshot(snapshot);
      verifiedExport = null;
      localBridgeConnected = true;
      renderSummary();
      renderCases();
      results.hidden = false;
      status.textContent = "Loaded " + cases.length + " local case summaries. Select a case to retrieve and verify its complete event chain.";
    } catch (error) {
      status.textContent = error instanceof Error ? error.message : "Could not connect to the local research service.";
    }
  }

  async function loadLiveCase(caseID) {
    status.textContent = "";
    try {
      const response = await fetch("/api/research-case-export?case_id=" + encodeURIComponent(caseID), {
        method: "GET",
        credentials: "omit",
        cache: "no-store",
      });
      if (!response.ok) throw new Error("The local service could not export this case.");
      const payload = await response.json();
      if (!integrity?.verifyExport) throw new Error("The event-chain verifier did not load. Reload the page before connecting.");
      verifiedExport = await integrity.verifyExport(payload);
      cases = [];
      localBridgeConnected = false;
      renderSummary();
      renderCases();
      results.hidden = false;
      status.textContent = "Verified " + verifiedExport.eventCount + " event hashes for " +
        verifiedExport.record.binding.problem_id + ". The export is unsigned; the browser does not replay transition rules or authenticate its author.";
    } catch (error) {
      status.textContent = error instanceof Error ? error.message : "Could not verify this local case export.";
    }
  }

  loadButton.addEventListener("click", loadSnapshot);
  if (connectButton) connectButton.addEventListener("click", connectLocalStore);
  filter.addEventListener("input", renderCases);
})();

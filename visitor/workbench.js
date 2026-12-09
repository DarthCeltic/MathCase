"use strict";

const elements = Object.fromEntries(
  Array.from(document.querySelectorAll("[id]"), (element) => [element.id, element])
);
const prefix = "mathcase.visitor.v1.case.";
const selectionKey = "mathcase.visitor.v1.selection";
const guideLevelKey = "mathcase.visitor.v1.guide-level";
const maxCaseBytes = 4 * 1024 * 1024;
const maxPipelineShareEvents = 24;
const maxPipelineShareEventNote = 240;
const maxPipelineShareText = 1200;
const cases = new Map();
const unsaved = new Set();
const registryIndex = window.MathCaseRegistryIndex &&
  window.MathCaseRegistryIndex.schema === "mathcase-visitor-case-index-v1"
  ? window.MathCaseRegistryIndex : null;
const outcomes = {
  compiler_accepted: "Lean accepted the source",
  compiler_rejected: "Lean rejected the source",
  target_accepted: "Lean proved the exact formal target from the named theorem",
  target_rejected: "Lean rejected the exact formal target check",
  toolchain_error: "the toolchain encountered an error",
  timeout: "the check timed out"
};
const starters = {
  counterexample: {
    title: "A composite divisor counterexample",
    statement: "A composite number can divide a square without dividing its root: 4 divides 2², but 4 does not divide 2.",
    formalTarget: "(4 : Nat) ∣ 2 ^ 2 ∧ ¬ (4 : Nat) ∣ 2",
    theoremName: "composite_divisor_counterexample",
    source: "theorem composite_divisor_counterexample : (4 : Nat) ∣ 2 ^ 2 ∧ ¬ (4 : Nat) ∣ 2 := by\n  decide\n",
    filename: "CompositeCounterexample.lean"
  },
  prime: {
    title: "A prime divisor of a square",
    statement: "If a prime divides the square of a natural number, it divides the number itself.",
    formalTarget: "∀ (p n : Nat), p.Prime → p ∣ n ^ 2 → p ∣ n",
    theoremName: "prime_dvd_square_implies_prime_dvd",
    source: "import Mathlib.Data.Nat.Prime.Basic\n\ntheorem prime_dvd_square_implies_prime_dvd (p n : Nat) (hp : p.Prime) (h : p ∣ n ^ 2) : p ∣ n := by\n  exact hp.dvd_of_dvd_pow h\n",
    filename: "PrimeDivisorOfSquare.lean"
  },
  transfer: {
    title: "Transfer challenge: prime divides a product square",
    statement: "Use the prime-divides-square result to show that if prime p divides (a*b)², then p divides a or p divides b.",
    formalTarget: "∀ (p a b : Nat), p.Prime → p ∣ (a * b) ^ 2 → p ∣ a ∨ p ∣ b",
    theoremName: "prime_dvd_factor_of_product_square",
    source: "import Mathlib.Data.Nat.Prime.Basic\n\ntheorem prime_dvd_factor_of_product_square (p a b : Nat) (hp : p.Prime) (h : p ∣ (a * b) ^ 2) : p ∣ a ∨ p ∣ b := by\n  -- First use primality on the square, then on the product.\n  ",
    filename: "PrimeProductSquareTransfer.lean"
  }
};
let activeId = "";
let comparison = 0;
let targetComparison = 0;

function readCase(value) {
  if (!value) return null;
  const item = JSON.parse(value);
  if (typeof item?.id !== "string" || typeof item.title !== "string" ||
      typeof item.statement !== "string" || typeof item.source !== "string") return null;
  item.formalTarget = typeof item.formalTarget === "string" ? item.formalTarget : "";
  item.theoremName = typeof item.theoremName === "string" ? item.theoremName : "";
  item.receipt = normalizeStoredReceipt(item.receipt);
  item.catalogReceipt = normalizeStoredCatalogReceipt(item.catalogReceipt);
  return item;
}

function newCase(title = "", statement = "", source = "", filename = "", formalTarget = "", theoremName = "") {
  const id = crypto.randomUUID?.() || Date.now() + "-" + Math.random().toString(36).slice(2);
  return { id, title, statement, formalTarget, theoremName, source, filename, receipt: null, catalogReceipt: null };
}

function save(item) {
  cases.set(item.id, item);
  try {
    localStorage.setItem(prefix + item.id, JSON.stringify(item));
    unsaved.delete(item.id);
  } catch {
    // Preserve the working copy in memory if browser storage is full or disabled.
    unsaved.add(item.id);
  }
  showSaveState();
}

function showSaveState() {
  const failed = unsaved.has(activeId);
  elements["save-state"].textContent = failed ? "Browser save failed · copy your statement and download the source" : "Saved in this browser";
  elements["save-state"].classList.toggle("error", failed);
}

function active() { return cases.get(activeId); }

function updateCase(id, changes) {
  let item = cases.get(id);
  if (!unsaved.has(id)) {
    try {
      const latest = readCase(localStorage.getItem(prefix + id));
      if (latest) item = latest;
    } catch { /* Keep the in-memory draft available. */ }
  }
  save({ ...item, ...changes });
}

function report(message = "", error = false) {
  elements.feedback.textContent = message;
  elements.feedback.classList.toggle("error", error);
}

function visibleName(item) { return item.title.trim() || "Untitled case"; }

function renderCases() {
  const fragment = document.createDocumentFragment();
  for (const item of cases.values()) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "case-link";
    button.dataset.caseId = item.id;
    if (item.id === activeId) button.setAttribute("aria-current", "true");
    const name = document.createElement("span");
    name.className = "case-name";
    name.textContent = visibleName(item);
    const excerpt = document.createElement("span");
    excerpt.className = "case-excerpt";
    excerpt.textContent = item.statement.trim() || "No statement yet";
    button.append(name, excerpt);
    fragment.append(button);
  }
  elements.cases.replaceChildren(fragment);
}

function registryMatches(query) {
  if (!registryIndex || !Array.isArray(registryIndex.entries)) return [];
  const tokens = String(query || "").toLocaleLowerCase().match(/[a-z0-9]+/gu) || [];
  if (!tokens.length) return [];
  return registryIndex.entries.filter((entry) => {
    const haystack = [entry.id, entry.title, entry.purpose, entry.path,
      entry.status, entry.capability, ...(entry.evidence_class || [])]
      .join(" ").toLocaleLowerCase();
    return tokens.every((token) => haystack.includes(token));
  }).sort((left, right) => Number(right.live_checker) - Number(left.live_checker) ||
    left.title.localeCompare(right.title));
}

function renderRegistryResults(query = "") {
  const status = elements["registry-status"];
  const results = elements["registry-results"];
  if (!status || !results) return;
  if (!registryIndex) {
    status.textContent = "The local case index is unavailable; keep the question as a reviewable claim.";
    results.replaceChildren();
    return;
  }
  const text = String(query).trim();
  if (text.length < 2) {
    status.textContent = "Type at least two letters to search the registry.";
    results.replaceChildren();
    return;
  }
  const matches = registryMatches(text);
  results.replaceChildren(...matches.slice(0, 8).map((entry) => {
    const article = document.createElement("article");
    article.className = "registry-result";
    const copy = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = entry.title;
    const detail = document.createElement("small");
    detail.textContent = `${entry.id} · ${entry.live_checker ? "live bounded checker" : "package replay / explanation"}`;
    copy.append(title, detail);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "secondary";
    button.textContent = entry.live_checker ? "Use this case" : "Open replay path";
    button.addEventListener("click", () => selectRegistryCase(entry));
    article.append(copy, button);
    return article;
  }));
  status.textContent = matches.length
    ? `${matches.length} registry ${matches.length === 1 ? "case" : "cases"} found. Choose one without losing your original question.`
    : "No registry case matched. The original question remains available for review.";
}

function selectRegistryCase(entry) {
  const item = active();
  if (!item || !entry) return;
  const current = item.pipeline && typeof item.pipeline === "object"
    ? JSON.parse(JSON.stringify(item.pipeline)) : {
      schema: "mathcase-plain-pipeline-v1",
      pipelineId: `board-selection-${item.id}`,
      claim: item.statement || "",
      status: "NEEDS_FORMALIZATION_REVIEW",
      deterministicVerdict: "NOT_RUN",
      formalTarget: "",
      leanSource: "",
      events: []
    };
  current.claim = item.statement || current.claim || "";
  current.selectedCase = selectionFromRegistryEntry(entry);
  current.status = entry.live_checker ? "CASE_SELECTED_LIVE" : "CASE_SELECTED_REVIEW";
  current.deterministicVerdict = "NOT_RUN";
  current.formalTarget = "";
  current.leanSource = "";
  current.teaching = entry.live_checker
    ? `I kept your words and selected ${entry.title}. Review its assumptions, then use the bounded checker when its inputs match your question.`
    : `I kept your words and opened ${entry.title} as a package replay. It is evidence to inspect, not a live checker in this board.`;
  current.questions = [
    "Does this case's scope and assumptions match what you meant?",
    entry.live_checker ? "What exact input should the bounded checker receive?" : "Which package replay or source should you inspect next?"
  ];
  current.breakdown = [
    "Preserve the original question",
    `Selected registry case: ${entry.title}`,
    entry.live_checker ? "Review inputs and run the bounded checker" : "Open the package replay and inspect its evidence",
    "Record the result, limitation, or next clarification"
  ];
  current.events = Array.isArray(current.events) ? current.events : [];
  current.events.push({ type: "case_selected", caseId: entry.id, availability: current.selectedCase.availability });
  updateCase(activeId, { pipeline: current });
  renderPipeline(current);
  elements["registry-status"].textContent = `Selected ${entry.title}. Your original question was preserved.`;
}

function selectionFromRegistryEntry(entry) {
  return {
    caseId: entry.id,
    title: entry.title,
    availability: entry.live_checker ? "live" : "package-replay",
    status: entry.status,
    capability: entry.capability,
    purpose: entry.purpose,
    evidenceClass: entry.evidence_class || [],
    claimClass: entry.claim_class || "bounded_computation",
    checkClass: entry.check_class || "historical_saved_receipt",
    sourceUrl: entry.source_url,
    kind: entry.kind || "package",
    exampleInput: entry.example_input || null,
    inputSchema: entry.input_schema || null,
    receiptFormat: entry.receipt_format || null,
    evidenceFiles: entry.evidence_files || [],
    cliCommand: entry.cli_command || `python -B scripts/mathcase_case_cli.py check ${entry.id} --inputs '{"action":"run"}'`,
    replayCommand: entry.replay_command || "",
    boardUrl: entry.board_url || ""
  };
}

function filename(item) {
  const text = (item.filename || visibleName(item)).replace(/\.lean$/i, "");
  const clean = text.replace(/[^A-Za-z0-9_-]+/g, "_").replace(/^[-_]+|[-_]+$/g, "").slice(0, 96);
  const base = /^(con|prn|aux|nul|com[1-9]|lpt[1-9])$/i.test(clean) ? "Case_" + clean : clean;
  return (base || "MyCase") + ".lean";
}

function casePacketFilename(item) {
  return filename(item).replace(/\.lean$/i, ".mathcase.json");
}

function validLeanName(value) {
  return /^(?:_root_\.)?[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*$/.test(value.trim());
}

function targetBindingReady(item) {
  return Boolean(item.formalTarget.trim() && validLeanName(item.theoremName || ""));
}

function updateActions() {
  const item = active();
  const packet = casePacketFilename(item);
  const receipt = packet.replace(/\.mathcase\.json$/i, ".receipt.json");
  elements["check-command"].textContent = "python scripts/check_visitor_case.py --case-packet " + packet + " --receipt " + receipt;
  elements["check-scope"].textContent = targetBindingReady(item)
    ? "The generated check asks Lean to prove the exact proposition above from “" + item.theoremName.trim() + "” and prints that theorem’s axioms. It does not decide whether the plain-language sentence means the same thing."
    : "For an exact-target check, open the technical section above, fill the exact proposition and its Lean declaration name. Without both, Lean checks only the source code.";
  elements["web-editor"].disabled = !item.source.trim();
  elements["web-editor-inline"].disabled = !item.source.trim();
  elements["run-lean"].disabled = !item.source.trim();
  elements["copy-ai"].disabled = !item.source.trim() && !item.statement.trim();
  elements["ai-panel"].hidden = true;
  elements["ai-panel"].open = false;
  elements["copy-status"].textContent = "";
}

function openCase(id) {
  activeId = id;
  closeEditor();
  const item = active();
  elements["case-title"].value = item.title;
  elements.statement.value = item.statement;
  elements["formal-target"].value = item.formalTarget || "";
  elements["theorem-name"].value = item.theoremName || "";
  elements.lean.value = item.source;
  try { localStorage.setItem(selectionKey, id); } catch { /* The case still opens. */ }
  showSaveState();
  renderCases();
  updateActions();
  compareReceipt();
  renderCatalogReceipt(item.catalogReceipt);
  compareTarget();
  renderPipeline(item.pipeline || null);
  report();
}

async function compareTarget() {
  const revision = ++targetComparison;
  const target = active()?.formalTarget || "";
  if (!target.trim()) {
    elements["target-hash"].textContent = "Not set";
    return;
  }
  try {
    const digest = await sourceDigest(target);
    if (revision === targetComparison) elements["target-hash"].textContent = digest;
  } catch {
    if (revision === targetComparison) elements["target-hash"].textContent = "Unavailable outside HTTPS or localhost";
  }
}

function addCase(item) {
  save(item);
  openCase(item.id);
  elements["case-title"].focus();
}

function renderPipeline(state) {
  if (!elements["pipeline-result"]) return;
  elements["pipeline-result"].hidden = !state;
  if (!state) {
    elements["pipeline-status"].textContent = "Write a problem in plain words, then start the local pipeline.";
    elements["pipeline-claim"].value = "";
    return;
  }
  elements["pipeline-claim"].value = state.claim || "";
  elements["pipeline-category"].textContent = state.problemCategory
    ? state.problemCategory + (state.problemSubcategory ? " · " + state.problemSubcategory : "")
    : "Not classified";
  elements["pipeline-stage"].textContent = state.status || "Review";
  elements["pipeline-verdict"].textContent = state.deterministicVerdict || "Not interpreted";
  const selected = state.selectedCase || state.selected_case;
  elements["pipeline-selected-case"].textContent = selected
    ? `${selected.title || selected.caseId || selected.case_id || "Selected case"} · ${selected.availability || "review"}`
    : "None selected yet";
  const selectedLink = elements["pipeline-selected-case-link"];
  if (selectedLink) {
    const href = selected?.sourceUrl || selected?.source_url || "";
    selectedLink.hidden = !href;
    if (href) selectedLink.href = href;
  }
  const actionPanel = elements["selected-case-action"];
  const actionCopy = elements["selected-case-action-copy"];
  const purpose = elements["selected-case-purpose"];
  const evidence = elements["selected-case-evidence"];
  const boundary = elements["selected-case-boundary"];
  const receiptFormat = elements["selected-case-receipt-format"];
  const evidenceFilesPanel = elements["selected-case-evidence-files"];
  const evidenceFilesList = elements["selected-case-evidence-list"];
  const exampleBlock = elements["selected-case-example"];
  const replayBlock = elements["selected-case-replay"];
  const inputButton = elements["selected-case-copy-input"];
  const commandButton = elements["selected-case-copy-command"];
  const replayButton = elements["selected-case-copy-replay"];
  const shareButton = elements["pipeline-copy-share"];
  const shareEvidence = elements["pipeline-share-evidence"];
  if (shareButton) {
    const shareUrl = state ? encodePipelineShare(state, active()?.catalogReceipt) : "";
    shareButton.hidden = !shareUrl;
    shareButton.dataset.copyValue = shareUrl;
  }
  if (shareEvidence) {
    const totalEvents = Array.isArray(state.events) ? state.events.length : 0;
    const shareEvents = Math.min(totalEvents, maxPipelineShareEvents);
    const receipt = state.receiptSummary || state.receipt || active()?.catalogReceipt;
    const receiptDigest = receipt && typeof receipt.receipt_sha256 === "string"
      ? receipt.receipt_sha256 : "";
    shareEvidence.hidden = !state;
    shareEvidence.textContent = state
      ? `The share link carries this claim, its bounded clarification, ${shareEvents}${shareEvents < totalEvents ? ` of ${totalEvents}` : ""} continuation event${shareEvents === 1 ? "" : "s"}${receiptDigest ? `, and receipt digest ${receiptDigest}` : ""}. Full diagnostics stay in the exported case or native receipt.`
      : "";
  }
  if (actionPanel && actionCopy && exampleBlock && inputButton && commandButton) {
    const example = selected?.exampleInput || selected?.example_input || null;
    const command = selected?.cliCommand || selected?.cli_command || "";
    const replay = selected?.replayCommand || selected?.replay_command || "";
    actionPanel.hidden = !selected;
    if (purpose) {
      purpose.hidden = !selected || !selected.purpose;
      purpose.textContent = selected?.purpose ? `Why this route: ${selected.purpose}` : "";
    }
    if (evidence) {
      const classes = selected?.evidenceClass || selected?.evidence_class || [];
      evidence.hidden = !selected || !classes.length;
      const claim = selected?.claimClass || selected?.claim_class || "bounded_computation";
      const check = selected?.checkClass || selected?.check_class || "historical_saved_receipt";
      evidence.textContent = selected
        ? (window.MathCaseTrustLabels?.formatEvidence
          ? window.MathCaseTrustLabels.formatEvidence(claim, check, classes)
          : `Claim: ${claim}. Check: ${check}. Search tags: ${classes.filter((tag) => claim === "lean_kernel_checked" || tag !== "lean/formal-check").join(", ") || "none"}.`)
        : "";
    }
    if (boundary) {
      boundary.hidden = !selected;
      boundary.textContent = selected?.availability === "live"
        ? "Changed-input boundary: alter one bounded input, run the shared checker, and compare the new receipt. This board never executes the checker itself."
        : selected
          ? "Changed-input boundary: follow the package's documented negative control. This card is replay-only and does not execute package code."
          : "";
    }
    if (receiptFormat) {
      const format = selected?.receiptFormat || selected?.receipt_format || null;
      receiptFormat.hidden = !selected || !format;
      receiptFormat.textContent = format
        ? `Receipt contract: ${format.kind || "declared"}. ${format.verification || "Replay the returned receipt with the package or shared checker."}`
        : "";
    }
    if (evidenceFilesPanel && evidenceFilesList) {
      const files = Array.isArray(selected?.evidenceFiles)
        ? selected.evidenceFiles.filter((file) => typeof file === "string" && file)
        : [];
      evidenceFilesPanel.hidden = !selected || files.length === 0;
      evidenceFilesList.replaceChildren(...files.map((file) => {
        const item = document.createElement("li");
        item.textContent = file;
        return item;
      }));
    }
    inputButton.hidden = !example;
    commandButton.hidden = !command;
    exampleBlock.hidden = !example;
    exampleBlock.textContent = example ? JSON.stringify(example, null, 2) : "";
    if (replayBlock) {
      replayBlock.hidden = !replay;
      replayBlock.textContent = replay;
    }
    if (replayButton) {
      replayButton.hidden = !replay;
      replayButton.dataset.copyValue = replay;
    }
    if (selected) {
      if (selected.availability === "live" && example) {
        actionCopy.textContent = "The static board prepared a bounded live connector. Copy the example request into the shared MCP or CLI checker; this page does not silently execute a backend. Change one input and replay the returned receipt.\n\n" +
          (selected.kind === "connector-only" ? "Connector source: " + (selected.sourceUrl || "the selected catalog module") : "Package action: the shared runner uses {action: run}.");
      } else if (selected.availability === "live") {
        actionCopy.textContent = "This package has a shared bounded runner. Copy the CLI action, or call mathcase_check_case with {action: run}; the static board records your selection but does not claim a result until that checker runs. Change one input, rerun, and compare the new receipt.";
      } else {
        actionCopy.textContent = "This is a package replay or explanation entry. Open its pinned source and run the documented command; the board will not present archive evidence as a live checker. Use the package's changed-input control when you need a negative test.";
      }
    } else {
      actionCopy.textContent = "";
    }
    inputButton.dataset.copyValue = example ? JSON.stringify({case_id: selected.caseId || selected.case_id, inputs: example}, null, 2) : "";
    commandButton.dataset.copyValue = command;
  }
  elements["pipeline-teaching"].textContent = state.teaching || "Review the interpretation before continuing.";
  const clarification = state.clarification || state.formalization?.clarification || null;
  const meaning = state.proposedMeaning || state.formalization?.proposed_meaning || clarification?.meaning || "";
  const domain = state.domain || state.formalization?.domain || clarification?.domain || "";
  const assumptions = state.assumptions || state.formalization?.assumptions || clarification?.assumptions || [];
  const exactTarget = state.exactTarget || state.formalization?.exact_target || clarification?.exact_target || "";
  if (elements["pipeline-meaning"] && document.activeElement !== elements["pipeline-meaning"]) elements["pipeline-meaning"].value = meaning;
  if (elements["pipeline-domain"] && document.activeElement !== elements["pipeline-domain"]) elements["pipeline-domain"].value = domain;
  if (elements["pipeline-assumptions"] && document.activeElement !== elements["pipeline-assumptions"]) elements["pipeline-assumptions"].value = Array.isArray(assumptions) ? assumptions.join("\n") : "";
  if (elements["pipeline-exact-target"] && document.activeElement !== elements["pipeline-exact-target"]) elements["pipeline-exact-target"].value = exactTarget;
  if (elements["pipeline-clarification-status"]) {
    elements["pipeline-clarification-status"].textContent = state.clarificationStatus === "RECORDED"
      ? "Clarification saved locally. The target remains a proposal until a checker receipt exists."
      : "";
  }
  elements["pipeline-claim-hash"].textContent = state.claimSha256 || "Not available";
  const suggestionsPanel = elements["pipeline-suggestions"];
  const suggestionList = elements["pipeline-suggestion-list"];
  const suggestionStatus = elements["pipeline-suggestion-status"];
  const suggestions = state.caseSuggestions || state.case_suggestions || [];
  if (suggestionsPanel && suggestionList) {
    suggestionsPanel.hidden = !suggestions.length;
    suggestionList.replaceChildren(...suggestions.map((suggestion) => {
      const article = document.createElement("article");
      article.className = "registry-result";
      const copy = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = suggestion.title || suggestion.caseId || suggestion.case_id || "Catalog case";
      const detail = document.createElement("small");
      detail.textContent = `${suggestion.caseId || suggestion.case_id || "case"} · ${suggestion.availability || "review"}`;
      copy.append(title, detail);
      const entry = registryIndex?.entries?.find((candidate) => candidate.id === (suggestion.caseId || suggestion.case_id));
      const button = document.createElement("button");
      button.type = "button";
      button.className = "secondary";
      button.textContent = entry ? "Review this case" : "Open evidence";
      button.disabled = !entry;
      if (entry) button.addEventListener("click", () => selectRegistryCase(entry));
      article.append(copy, button);
      return article;
    }));
  }
  if (suggestionStatus) {
    const clarified = state.clarificationStatus === "RECORDED"
      || state.clarification_status === "RECORDED";
    suggestionStatus.hidden = !clarified;
    suggestionStatus.textContent = clarified && !suggestions.length
      ? "No bounded catalog route matched this clarification. MathCase kept your target open; choose a checker or proof source explicitly."
      : clarified
        ? "Review the bounded catalog routes above; selecting one does not execute its checker."
        : "";
  }
  const statementCheck = state.statementCheck || state.statement_check || null;
  const statementCheckPanel = elements["pipeline-statement-check"];
  const statementCheckSummary = elements["pipeline-statement-check-summary"];
  if (statementCheckPanel && statementCheckSummary) {
    statementCheckPanel.hidden = !statementCheck;
    if (statementCheck) {
      const controlled = statementCheck.control_status === "PASS_TRUE_AND_FALSE";
      statementCheckSummary.textContent = controlled
        ? "MathCase ran one typed true control and one changed false control. Human review is still pending: this is a meaning record, not a proof that the words and formal statement are equivalent."
        : `Meaning review is still required. ${statementCheck.reason || "No safe changed-input control is available for this route."}`;
    } else {
      statementCheckSummary.textContent = "";
    }
  }
  elements["pipeline-target"].textContent = state.formalTarget || "No exact target proposed yet.";
  elements["pipeline-source"].textContent = state.leanSource || "No Lean candidate proposed yet.";
  elements["pipeline-lean-details"].hidden = !state.formalTarget;
  const breakdown = Array.isArray(state.breakdown) ? state.breakdown : [];
  elements["pipeline-breakdown"].replaceChildren(...breakdown.map((step) => {
    const li = document.createElement("li"); li.textContent = step; return li;
  }));
  const ai = state.aiGuidance;
  elements["pipeline-ai-guidance"].textContent = ai
    ? `${ai.role}. Preserve: ${(ai.mustPreserve || []).join(", ")}. It may: ${(ai.mayDo || []).join(", ")}. It must not: ${(ai.mustNotDo || []).join(", ")}.`
    : "Keep the original words and assumptions visible to any AI helping with the next step.";
  const events = Array.isArray(state.events) ? state.events : [];
  elements["pipeline-events"].textContent = events.length
    ? events.map((event, index) => `${index + 1}. ${event.type}${event.note ? ": " + event.note : ""}`).join("\n")
    : "No continuation events yet.";
  const evidenceStatus = state.evidenceStatus || state.evidence_status || state.formalization?.evidence_status || "CURRENT";
  if (evidenceStatus === "INVALIDATED") {
    const invalidation = state.evidenceInvalidated || state.evidence_invalidated || state.formalization?.evidence_invalidated || {};
    const reason = typeof invalidation.reason === "string" && invalidation.reason
      ? ` ${invalidation.reason}` : " Review the changed interpretation before relying on older results.";
    elements["pipeline-status"].textContent = `Earlier evidence is invalidated; it is not a current verdict.${reason}`;
  } else {
    elements["pipeline-status"].textContent = state.status === "READY_FOR_LEAN_CHECK"
      ? "The local pre-check found a concrete arithmetic target. Review it, then open Lean or add your own result."
      : "This claim is saved as a reviewable starting point. Add an interpretation, result, or issue to keep going.";
  }
}

function recordPipelineClarification() {
  const item = active();
  const current = item?.pipeline;
  if (!current) {
    elements["pipeline-clarification-status"].textContent = "Start a pipeline before recording a clarification.";
    return;
  }
  const meaning = elements["pipeline-meaning"].value.trim();
  const domain = elements["pipeline-domain"].value.trim();
  const assumptions = elements["pipeline-assumptions"].value.split(/\r?\n/u).map((line) => line.trim()).filter(Boolean);
  const exactTarget = elements["pipeline-exact-target"].value.trim();
  if (!meaning || !domain) {
    elements["pipeline-clarification-status"].textContent = "Add the intended meaning and mathematical domain first.";
    return;
  }
  if (meaning.length > 1000 || domain.length > 160 || assumptions.length > 12 || assumptions.some((value) => value.length > 500) || exactTarget.length > 2000) {
    elements["pipeline-clarification-status"].textContent = "Keep the meaning under 1,000 characters, domain under 160, target under 2,000, and use at most 12 assumptions.";
    return;
  }
  const next = JSON.parse(JSON.stringify(current));
  const clarification = { meaning, domain, assumptions, exact_target: exactTarget };
  next.clarification = clarification;
  next.clarificationStatus = "RECORDED";
  next.proposedMeaning = meaning;
  next.domain = domain;
  next.assumptions = assumptions;
  next.exactTarget = exactTarget;
  const priorResultEvents = Array.isArray(next.events)
    ? next.events.filter((event) => event && event.type === "add_result") : [];
  const hadEvidence = Boolean(
    next.formalTarget || next.leanSource ||
    (next.deterministicVerdict && next.deterministicVerdict !== "NOT_INTERPRETED") ||
    next.evidenceStatus === "INVALIDATED"
  );
  next.formalTarget = "";
  next.leanSource = "";
  next.events = Array.isArray(next.events) ? next.events : [];
  next.deterministicVerdict = "NOT_INTERPRETED";
  next.evidenceStatus = priorResultEvents.length || hadEvidence ? "INVALIDATED" : "CURRENT";
  next.evidenceInvalidated = priorResultEvents.length || hadEvidence ? {
    reason: "Clarification may change the meaning, domain, assumptions or exact target.",
    fields: ["deterministicVerdict", "formalTarget", "leanSource"].concat(priorResultEvents.length ? ["results"] : []),
    stale_result_count: priorResultEvents.length,
  } : null;
  next.statementCheck = {
    schema: "mathcase-statement-check-v1",
    status: "MEANING_REVIEW_REQUIRED",
    control_status: "NOT_AVAILABLE",
    original_words: next.claim,
    formal_statement: exactTarget,
    domain,
    assumptions,
    checker: "not-selected",
    review: {
      machine: "MathCase clarification record",
      human: "PENDING",
      note: "A clarified target remains a proposal until a checker and a changed-input control exist."
    },
    reason: exactTarget
      ? "Review the proposed formal target against the original words before selecting a checker."
      : "No exact target has been selected, so a meaning control cannot run yet."
  };
  for (const event of priorResultEvents) event.status = "STALE_AFTER_CLARIFICATION";
  next.status = exactTarget ? "FORMALIZATION_PROPOSED" : "CLARIFICATION_RECORDED";
  next.teaching = exactTarget
    ? "I recorded your meaning, domain and assumptions and kept the exact target as a proposal. Review it against the original wording, then choose a pinned checker or proof source."
    : "I recorded your meaning, domain and assumptions without inventing an exact target. Choose the conclusion that should be checked before asking for a proof or calculation.";
  next.questions = exactTarget
    ? ["Does this exact target faithfully express the clarified question?", "Which pinned checker or proof source should test it?"]
    : ["What exact conclusion should the selected checker or Lean proposition test?"];
  next.caseSuggestions = window.MathCasePipeline.suggestCases([
    next.claim, meaning, domain, exactTarget, ...assumptions
  ].join(" "));
  if (next.caseSuggestions.length) {
    next.teaching += ` I found ${next.caseSuggestions.length} bounded catalog suggestion${next.caseSuggestions.length === 1 ? "" : "s"}; review the scope before selecting one.`;
    next.questions.push("Does one of the suggested bounded cases match your clarified question?");
  }
  next.breakdown = [
    "Preserve the original question",
    `Record the clarified meaning and domain (${domain})`,
    "Review the assumptions that could change the answer",
    exactTarget ? "Review the user-supplied exact target against the original wording" : "Choose an exact proposition after recording the clarification",
    exactTarget ? "Choose a pinned checker and save its receipt" : "Choose an exact proposition before running Lean",
    "Record a result, explanation request, or debugging issue and iterate"
  ];
  next.events.push({ type: "clarify_claim", clarification });
  updateCase(activeId, { pipeline: next });
  renderPipeline(next);
  elements["pipeline-clarification-status"].textContent = "Clarification saved locally. The target remains a proposal until a checker receipt exists.";
}

async function startLocalPipeline() {
  const claim = elements["pipeline-claim"].value.trim();
  if (!claim) {
    elements["pipeline-status"].textContent = "Write the problem first, in your own words.";
    elements["pipeline-claim"].focus();
    return;
  }
  const button = elements["pipeline-run"];
  button.disabled = true;
  elements["pipeline-status"].textContent = "Reading the claim locally…";
  try {
    const state = await window.MathCasePipeline.start(claim);
    let destination = active();
    if (destination.statement.trim() && destination.statement.trim() !== claim) {
      destination = newCase("", "", "", "PipelineClaim.lean");
      save(destination);
      activeId = destination.id;
      renderCases();
    }
    const changes = {
      title: destination.title.trim() || "Pipeline: " + claim.slice(0, 56),
      statement: claim,
      pipeline: state,
      filename: destination.filename || "PipelineClaim.lean"
    };
    if (state.status === "READY_FOR_LEAN_CHECK") {
      changes.formalTarget = state.formalTarget;
      changes.theoremName = "mathcase_pipeline_claim";
      changes.source = state.leanSource;
    } else {
      changes.formalTarget = "";
      changes.theoremName = "";
      changes.source = "";
    }
    updateCase(destination.id, changes);
    openCase(destination.id);
    renderPipeline(state);
  } catch (error) {
    elements["pipeline-status"].textContent = error?.message || "The local pipeline could not start.";
  } finally {
    button.disabled = false;
  }
}

async function appendPipelineEvent(type) {
  const item = active();
  const current = item?.pipeline;
  if (!current) {
    elements["pipeline-status"].textContent = "Start a pipeline before adding a result or issue.";
    return;
  }
  const note = elements["pipeline-note"].value.trim();
  if ((type === "add_result" || type === "report_issue") && !note) {
    elements["pipeline-note"].focus();
    elements["pipeline-status"].textContent = "Write the result or issue first.";
    return;
  }
  const next = JSON.parse(JSON.stringify(current));
  const event = { type, iteration: next.iteration || 0 };
  if (note) {
    event.note = note;
    event.noteSha256 = await window.MathCasePipeline.digest(note);
  }
  next.events = Array.isArray(next.events) ? next.events : [];
  next.events.push(event);
  next.status = type === "add_result" ? "USER_RESULT_ATTACHED"
    : type === "report_issue" ? "DEBUG_REVIEW" : "EXPLANATION_READY";
  updateCase(activeId, { pipeline: next });
  elements["pipeline-note"].value = "";
  renderPipeline(next);
}

function decodePipelineShare() {
  const prefix = "#pipeline=";
  if (!location.hash.startsWith(prefix)) return null;
  const token = location.hash.slice(prefix.length).replace(/-/gu, "+").replace(/_/gu, "/");
  if (!token || token.length > 12000) return null;
  try {
    const padded = token + "=".repeat((4 - token.length % 4) % 4);
    const binary = atob(padded);
    const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
    const parsed = JSON.parse(new TextDecoder().decode(bytes));
    if (!parsed || typeof parsed.claim !== "string" || parsed.claim.length > 4000) return null;
    const formalization = parsed.formalization && typeof parsed.formalization === "object"
      ? parsed.formalization : {};
    const formalTarget = formalization.formal_target || formalization.formalTarget || "";
    const leanSource = formalization.lean_source || formalization.leanSource || "";
    const clarification = formalization.clarification || null;
    const rawEvidenceStatus = formalization.evidence_status || formalization.evidenceStatus;
    const evidenceStatus = rawEvidenceStatus === "INVALIDATED" ? "INVALIDATED" : "CURRENT";
    const selectedCase = parsed.selected_case && typeof parsed.selected_case === "object"
      ? parsed.selected_case : {};
    const normalizeEvidenceInvalidated = (value) => {
      if (!value || typeof value !== "object" || Array.isArray(value)) return null;
      const fields = Array.isArray(value.fields)
        ? value.fields.filter((field) => typeof field === "string").slice(0, 24).map((field) => field.slice(0, 120))
        : [];
      const staleResultCount = Number.isInteger(value.stale_result_count)
        ? Math.max(0, Math.min(value.stale_result_count, 1000))
        : Number.isInteger(value.staleResultCount)
          ? Math.max(0, Math.min(value.staleResultCount, 1000)) : 0;
      return {
        reason: typeof value.reason === "string" ? value.reason.slice(0, 500) : "",
        fields,
        stale_result_count: staleResultCount,
      };
    };
    const rawEvents = Array.isArray(parsed.events) ? parsed.events : [];
    const events = rawEvents.slice(0, maxPipelineShareEvents).flatMap((event) => {
      if (!event || typeof event !== "object" || Array.isArray(event) ||
          typeof event.type !== "string" || event.type.length > 80) return [];
      const normalized = { type: event.type, iteration: Number.isInteger(event.iteration) ? event.iteration : 0 };
      for (const field of ["caseId", "availability", "note", "noteSha256", "status"]) {
        if (typeof event[field] === "string" && event[field].length <= (field === "note" ? maxPipelineShareEventNote : 200)) {
          normalized[field] = event[field];
        }
      }
      if (event.clarification && typeof event.clarification === "object" && !Array.isArray(event.clarification)) {
        const clarification = event.clarification;
        normalized.clarification = {
          meaning: typeof clarification.meaning === "string" ? clarification.meaning.slice(0, maxPipelineShareText) : "",
          domain: typeof clarification.domain === "string" ? clarification.domain.slice(0, 160) : "",
          assumptions: Array.isArray(clarification.assumptions)
            ? clarification.assumptions.filter((value) => typeof value === "string").slice(0, 12).map((value) => value.slice(0, 300)) : [],
          exact_target: typeof clarification.exact_target === "string" ? clarification.exact_target.slice(0, maxPipelineShareText) : ""
        };
      }
      return [normalized];
    });
    const receipt = parsed.receipt && typeof parsed.receipt === "object" && !Array.isArray(parsed.receipt)
      ? parsed.receipt : null;
    const receiptSummary = receipt && typeof receipt.receipt_sha256 === "string" && /^[0-9a-f]{64}$/iu.test(receipt.receipt_sha256)
      ? {
        schema: typeof receipt.schema === "string" ? receipt.schema.slice(0, 160) : "",
        receipt_sha256: receipt.receipt_sha256.toLowerCase(),
        status: typeof receipt.status === "string" ? receipt.status.slice(0, 120) : "",
        deterministic_verdict: typeof receipt.deterministic_verdict === "string" ? receipt.deterministic_verdict.slice(0, 120) : "",
        case_id: typeof receipt.case_id === "string" ? receipt.case_id.slice(0, 160) : ""
      } : null;
    const state = {
      schema: parsed.schema || "mathcase-plain-pipeline-v1",
      pipelineId: parsed.pipeline_id || parsed.pipelineId || "shared",
      claim: parsed.claim,
      status: formalization.formalization_status === "READY_FOR_LEAN_CHECK" || formalTarget
        ? "READY_FOR_LEAN_CHECK" : "NEEDS_FORMALIZATION_REVIEW",
      deterministicVerdict: formalization.deterministic_verdict || formalization.deterministicVerdict || "NOT_INTERPRETED",
      evidenceStatus,
      evidenceInvalidated: normalizeEvidenceInvalidated(formalization.evidence_invalidated || formalization.evidenceInvalidated),
      formalTarget,
      leanSource,
      problemCategory: formalization.problem_category || formalization.problemCategory || "",
      problemSubcategory: formalization.problem_subcategory || formalization.problemSubcategory || "",
      proposedMeaning: formalization.proposed_meaning || formalization.proposedMeaning || "",
      domain: formalization.domain || "",
      assumptions: Array.isArray(formalization.assumptions) ? formalization.assumptions : [],
      exactTarget: formalization.exact_target || formalization.exactTarget || "",
      clarificationStatus: formalization.clarification_status || formalization.clarificationStatus || "",
      clarificationRequired: Boolean(formalization.clarification_required || formalization.clarificationRequired),
      clarification,
      statementCheck: formalization.statement_check || formalization.statementCheck || null,
      caseSuggestions: Array.isArray(formalization.case_suggestions)
        ? formalization.case_suggestions : [],
      breakdown: Array.isArray(formalization.breakdown) ? formalization.breakdown : [],
      aiGuidance: formalization.ai_guidance || formalization.aiGuidance || null,
      selectedCaseId: typeof selectedCase.case_id === "string" ? selectedCase.case_id : "",
      selectedCaseAvailability: typeof selectedCase.availability === "string" ? selectedCase.availability : "",
      teaching: formalization.teaching || "Review the interpretation before continuing.",
      questions: Array.isArray(formalization.questions) ? formalization.questions : [],
      events: [{ type: "shared_link_opened", iteration: 0 }, ...events],
      receiptSummary,
      claimSha256: ""
    };
    return state;
  } catch {
    return null;
  }
}

function encodePipelineShare(state, catalogReceipt = null) {
  if (!state || typeof state.claim !== "string" || !state.claim.trim()) return "";
  const formalization = state.formalization && typeof state.formalization === "object"
    ? state.formalization : {};
  const fields = {
    formalization_status: ["formalization_status", "status"],
    deterministic_verdict: ["deterministic_verdict", "deterministicVerdict"],
    formal_target: ["formal_target", "formalTarget"],
    lean_source: ["lean_source", "leanSource"],
    teaching: ["teaching"],
    questions: ["questions"],
    proposed_meaning: ["proposed_meaning", "proposedMeaning"],
    assumptions: ["assumptions"],
    domain: ["domain"],
    exact_target: ["exact_target", "exactTarget"],
    clarification_required: ["clarification_required", "clarificationRequired"],
    clarification_status: ["clarification_status", "clarificationStatus"],
    clarification: ["clarification"],
    case_suggestions: ["case_suggestions", "caseSuggestions"],
    problem_category: ["problem_category", "problemCategory"],
    problem_subcategory: ["problem_subcategory", "problemSubcategory"],
    breakdown: ["breakdown"],
    ai_guidance: ["ai_guidance", "aiGuidance"],
    evidence_status: ["evidence_status", "evidenceStatus"],
    evidence_invalidated: ["evidence_invalidated", "evidenceInvalidated"],
    statement_check: ["statement_check", "statementCheck"]
  };
  const formalizationPayload = {};
  for (const [wireName, names] of Object.entries(fields)) {
    const name = names.find((candidate) => Object.hasOwn(formalization, candidate) || Object.hasOwn(state, candidate));
    if (name) {
      const value = Object.hasOwn(formalization, name) ? formalization[name] : state[name];
      if (wireName === "evidence_invalidated") {
        if (value && typeof value === "object" && !Array.isArray(value)) {
          formalizationPayload[wireName] = {
            reason: typeof value.reason === "string" ? value.reason.slice(0, 500) : "",
            fields: Array.isArray(value.fields)
              ? value.fields.filter((field) => typeof field === "string").slice(0, 24).map((field) => field.slice(0, 120)) : [],
            stale_result_count: Number.isInteger(value.stale_result_count)
              ? Math.max(0, Math.min(value.stale_result_count, 1000))
              : Number.isInteger(value.staleResultCount)
                ? Math.max(0, Math.min(value.staleResultCount, 1000)) : 0,
          };
        }
      } else if (wireName === "evidence_status") {
        if (value === "INVALIDATED" || value === "CURRENT") formalizationPayload[wireName] = value;
      } else {
        formalizationPayload[wireName] = value;
      }
    }
  }
  const compact = {
    pipeline_id: state.pipelineId || state.pipeline_id || "shared",
    claim: state.claim,
    formalization: formalizationPayload,
  };
  const selected = state.selectedCase || state.selected_case;
  if (selected && (selected.caseId || selected.case_id)) {
    compact.selected_case = {
      case_id: selected.caseId || selected.case_id,
      availability: selected.availability || "review",
    };
  }
  const events = Array.isArray(state.events) ? state.events.slice(-maxPipelineShareEvents).flatMap((event) => {
    if (!event || typeof event !== "object" || Array.isArray(event) || typeof event.type !== "string") return [];
    const normalized = { type: event.type.slice(0, 80), iteration: Number.isInteger(event.iteration) ? event.iteration : 0 };
    for (const field of ["caseId", "availability", "note", "noteSha256", "status"]) {
      if (typeof event[field] === "string" && event[field].length <= (field === "note" ? maxPipelineShareEventNote : 200)) {
        normalized[field] = event[field];
      }
    }
    if (event.clarification && typeof event.clarification === "object" && !Array.isArray(event.clarification)) {
      normalized.clarification = {
        meaning: typeof event.clarification.meaning === "string" ? event.clarification.meaning.slice(0, maxPipelineShareText) : "",
        domain: typeof event.clarification.domain === "string" ? event.clarification.domain.slice(0, 160) : "",
        assumptions: Array.isArray(event.clarification.assumptions)
          ? event.clarification.assumptions.filter((value) => typeof value === "string").slice(0, 12).map((value) => value.slice(0, 300)) : [],
        exact_target: typeof event.clarification.exact_target === "string" ? event.clarification.exact_target.slice(0, maxPipelineShareText) : ""
      };
    }
    return [normalized];
  }) : [];
  if (events.length) compact.events = events;
  const receipt = state.receiptSummary || state.receipt || catalogReceipt;
  if (receipt && typeof receipt === "object" && typeof receipt.receipt_sha256 === "string" && /^[0-9a-f]{64}$/iu.test(receipt.receipt_sha256)) {
    compact.receipt = {
      schema: typeof receipt.schema === "string" ? receipt.schema.slice(0, 160)
        : typeof receipt.receipt_schema === "string" ? receipt.receipt_schema.slice(0, 160) : "",
      receipt_sha256: receipt.receipt_sha256.toLowerCase(),
      status: typeof receipt.status === "string" ? receipt.status.slice(0, 120)
        : typeof receipt.verdict === "string" ? receipt.verdict.slice(0, 120) : "",
      deterministic_verdict: typeof receipt.deterministic_verdict === "string" ? receipt.deterministic_verdict.slice(0, 120) : "",
      case_id: typeof receipt.case_id === "string" ? receipt.case_id.slice(0, 160) : ""
    };
  }
  try {
    const bytes = new TextEncoder().encode(JSON.stringify(compact));
    let binary = "";
    for (let index = 0; index < bytes.length; index += 0x8000) {
      binary += String.fromCharCode(...bytes.subarray(index, index + 0x8000));
    }
    const token = btoa(binary).replace(/\+/gu, "-").replace(/\//gu, "_").replace(/=+$/u, "");
    if (token.length > 7000) return "";
    return `${location.origin}${location.pathname}#pipeline=${token}`;
  } catch {
    return "";
  }
}

function receiptFields(data) {
  if (!data || typeof data.status !== "string" || !Object.hasOwn(outcomes, data.status) ||
      typeof data.source_sha256 !== "string" || !/^[0-9a-f]{64}$/i.test(data.source_sha256)) {
    throw new Error("Choose a receipt generated by scripts/check_visitor_case.py.");
  }
  if (data.schema_version === "mathcase-visitor-lean-check-v2" && data.scope === "target_and_axioms") {
    for (const field of ["statement_sha256", "formal_target_sha256", "generated_input_sha256"]) {
      if (typeof data[field] !== "string" || !/^[0-9a-f]{64}$/i.test(data[field])) {
        throw new Error("The target-bound receipt is missing a required input digest.");
      }
    }
    if (typeof data.theorem_name !== "string" || typeof data.generated_target_name !== "string" ||
        !Array.isArray(data.axiom_names) ||
        !data.axiom_names.every((name) => typeof name === "string")) {
      throw new Error("The target-bound receipt is missing its theorem names or axiom list.");
    }
    for (const field of ["stdout_sha256", "stderr_sha256"]) {
      if (typeof data[field] !== "string" || !/^[0-9a-f]{64}$/i.test(data[field])) {
        throw new Error("The target-bound receipt is missing an output digest.");
      }
    }
    if ((data.status === "target_accepted" && data.exit_code !== 0) ||
        (data.status === "target_rejected" && (!Number.isInteger(data.exit_code) || data.exit_code === 0))) {
      throw new Error("The target status does not agree with the recorded Lean exit code.");
    }
    return {
      schema_version: data.schema_version,
      scope: data.scope,
      status: data.status,
      exit_code: Number.isInteger(data.exit_code) ? data.exit_code : null,
      source_sha256: data.source_sha256.toLowerCase(),
      statement_sha256: data.statement_sha256.toLowerCase(),
      formal_target_sha256: data.formal_target_sha256.toLowerCase(),
      theorem_name: data.theorem_name,
      generated_target_name: data.generated_target_name,
      generated_input_sha256: data.generated_input_sha256.toLowerCase(),
      stdout_sha256: data.stdout_sha256.toLowerCase(),
      stderr_sha256: data.stderr_sha256.toLowerCase(),
      axiom_names: data.axiom_names.slice(0, 200),
      axiom_audit_status: data.axiom_audit_status === "reported" ? "reported" : "unavailable",
      receipt_file_sha256: typeof data.receipt_file_sha256 === "string" && /^[0-9a-f]{64}$/i.test(data.receipt_file_sha256)
        ? data.receipt_file_sha256.toLowerCase() : "",
      diagnostics: receiptDiagnostics(data)
    };
  }
  if (data.schema_version !== "mathcase-visitor-lean-check-v1" || data.scope !== "compiler_only") {
    throw new Error("Choose a MathCase visitor receipt, not an unrelated JSON file.");
  }
  return {
    schema_version: data.schema_version,
    scope: data.scope,
    status: data.status,
    source_sha256: data.source_sha256.toLowerCase(),
    receipt_file_sha256: typeof data.receipt_file_sha256 === "string" && /^[0-9a-f]{64}$/i.test(data.receipt_file_sha256)
      ? data.receipt_file_sha256.toLowerCase() : "",
    diagnostics: receiptDiagnostics(data)
  };
}

function receiptDiagnostics(data) {
  const output = [];
  for (const field of ["stdout", "stderr", "error"]) {
    const value = data[field];
    if (typeof value === "string" && value) {
      const limit = 8192;
      output.push(field + "\n" + value.slice(0, limit) + (value.length > limit ? "\n[output truncated]" : ""));
    }
  }
  return output.join("\n\n");
}

function normalizeStoredReceipt(data) {
  if (!data || typeof data !== "object") return null;
  if (data.schema_version) {
    try { return receiptFields(data); } catch { return null; }
  }
  // Older case exports stored only a status, source digest, and short diagnostics.
  if (typeof data.status === "string" && Object.hasOwn(outcomes, data.status) &&
      typeof data.digest === "string" && /^[0-9a-f]{64}$/i.test(data.digest)) {
    return {
      schema_version: "mathcase-visitor-imported-receipt-v0",
      scope: "source_only",
      status: data.status,
      source_sha256: data.digest.toLowerCase(),
      diagnostics: typeof data.diagnostics === "string" ? data.diagnostics.slice(0, 8192) : ""
    };
  }
  return null;
}

function catalogReceiptFields(packet, fallbackCaseId = "") {
  if (!packet || typeof packet !== "object" || Array.isArray(packet)) {
    throw new Error("Choose a JSON catalog result.");
  }
  let data = packet;
  let receipt = packet;
  let sources = [];
  let contract = "native-receipt";
  if (packet.contract === "mathcase-connect-v1") {
    if (!packet.data || typeof packet.data !== "object" || Array.isArray(packet.data)) {
      throw new Error("The connector envelope is missing its data object.");
    }
    data = packet.data;
    receipt = data.receipt;
    sources = Array.isArray(packet.sources) ? packet.sources.filter((value) => typeof value === "string") : [];
    contract = packet.contract;
  }
  if (!receipt || typeof receipt !== "object" || Array.isArray(receipt) ||
      typeof receipt.schema !== "string" || !/^[0-9a-zA-Z._-]{1,160}$/.test(receipt.schema) ||
      typeof receipt.receipt_sha256 !== "string" || !/^[0-9a-f]{64}$/i.test(receipt.receipt_sha256)) {
    throw new Error("The shared result must contain a native receipt schema and SHA-256 digest.");
  }
  const declaredCaseId = typeof data.case_id === "string" ? data.case_id
    : (typeof receipt.case_id === "string" ? receipt.case_id : "");
  const verdict = typeof data.verdict === "string" ? data.verdict
    : (typeof receipt.verdict === "string" ? receipt.verdict
      : (typeof receipt.status === "string" ? receipt.status : ""));
  if (!verdict) throw new Error("The shared result is missing its verdict or status.");
  const boardUrl = typeof data.board_url === "string" ? data.board_url : "";
  const scope = typeof data.scope === "string" ? data.scope
    : (typeof receipt.scope === "string" ? receipt.scope : "");
  return {
    schema_version: "mathcase-visitor-catalog-receipt-v1",
    contract,
    case_id: declaredCaseId,
    selected_case_context: !declaredCaseId && fallbackCaseId ? fallbackCaseId : "",
    case_id_declared: Boolean(declaredCaseId),
    verdict,
    receipt_schema: receipt.schema,
    receipt_sha256: receipt.receipt_sha256.toLowerCase(),
    board_url: boardUrl,
    sources,
    scope,
    envelope: packet
  };
}

function normalizeStoredCatalogReceipt(data) {
  if (!data || typeof data !== "object" || Array.isArray(data)) return null;
  if (data.schema_version === "mathcase-visitor-catalog-receipt-v1" && data.envelope) {
    try {
      const normalized = catalogReceiptFields(data.envelope, typeof data.case_id === "string" ? data.case_id : "");
      normalized.imported_file_sha256 = typeof data.imported_file_sha256 === "string" && /^[0-9a-f]{64}$/i.test(data.imported_file_sha256)
        ? data.imported_file_sha256.toLowerCase() : "";
      normalized.raw_json = typeof data.raw_json === "string" && data.raw_json.length <= maxCaseBytes
        ? data.raw_json : "";
      return normalized;
    } catch { return null; }
  }
  try { return catalogReceiptFields(data); } catch { return null; }
}

async function sourceDigest(source) {
  const bytes = new TextEncoder().encode(source);
  return byteDigest(bytes);
}

async function byteDigest(bytes) {
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return Array.from(hash, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function compareReceipt() {
  const revision = ++comparison;
  const item = active();
  const receipt = item.receipt;
  elements["receipt-panel"].hidden = !receipt;
  if (!receipt) return;
  elements.diagnostics.textContent = receipt.diagnostics || "";
  elements["diagnostics-panel"].hidden = !receipt.diagnostics;
  elements["receipt-hash"].textContent = receipt.receipt_file_sha256 || "Raw receipt-file hash was not retained in this saved case.";
  elements["receipt-exit-code"].textContent = Number.isInteger(receipt.exit_code) ? String(receipt.exit_code) : "Not available";
  elements["receipt-axioms"].textContent = receipt.axiom_audit_status === "reported"
    ? "[" + receipt.axiom_names.join(", ") + "]"
    : "Not reported by this receipt";
  elements["receipt-theorem"].textContent = receipt.theorem_name || "Source only";
  elements["generated-input-hash"].textContent = receipt.generated_input_sha256 || "Not bound by this receipt";
  elements["stdout-hash"].textContent = receipt.stdout_sha256 || "Not bound by this receipt";
  elements["stderr-hash"].textContent = receipt.stderr_sha256 || "Not bound by this receipt";
  elements["source-hash"].textContent = "Computing…";
  elements["target-hash-current"].textContent = "Computing…";
  elements["statement-hash-current"].textContent = "Computing…";
  elements["receipt-status"].textContent = "Comparing the current source…";
  try {
    const [sourceHash, targetHash, statementHash] = await Promise.all([
      sourceDigest(item.source), sourceDigest(item.formalTarget || ""), sourceDigest(item.statement || "")
    ]);
    if (revision !== comparison) return;
    elements["source-hash"].textContent = sourceHash;
    elements["target-hash-current"].textContent = targetHash;
    elements["statement-hash-current"].textContent = statementHash;
    const sourceMatches = sourceHash === receipt.source_sha256;
    const targetMatches = receipt.scope !== "target_and_axioms" || targetHash === receipt.formal_target_sha256;
    const statementMatches = receipt.scope !== "target_and_axioms" || statementHash === receipt.statement_sha256;
    const nameMatches = receipt.scope !== "target_and_axioms" || (item.theoremName || "") === receipt.theorem_name;
    if (!sourceMatches || !targetMatches || !statementMatches || !nameMatches) {
      const changed = [];
      if (!sourceMatches) changed.push("proof source");
      if (!targetMatches) changed.push("Lean proposition");
      if (!statementMatches) changed.push("plain-language claim");
      if (!nameMatches) changed.push("theorem name");
      elements["receipt-status"].textContent = "Receipt does not match the current " + changed.join(", ") + ". Check the saved bytes again.";
      return;
    }
    if (receipt.scope === "target_and_axioms") {
      const accepted = receipt.status === "target_accepted";
      const sorryWarning = receipt.axiom_names.includes("sorryAx")
        ? " The receipt lists sorryAx, so treat this as unfinished rather than a completed proof."
        : "";
      const auditWarning = receipt.axiom_audit_status !== "reported"
        ? " The axiom audit is unavailable; do not treat this as an axiom-clean result."
        : "";
      elements["receipt-status"].textContent = accepted
        ? "Lean accepted the exact formal target for these source bytes. A person still checks that the plain statement means this proposition. Reported axioms: " + elements["receipt-axioms"].textContent + "." + sorryWarning + auditWarning
        : "The receipt matches these exact bytes; it reports " + outcomes[receipt.status] + ". Read the preserved diagnostics before changing the proof.";
    } else {
      elements["receipt-status"].textContent = "This older receipt matches the source only and reports " + outcomes[receipt.status] + ". It does not bind the claim, target, or axiom list.";
    }
  } catch {
    if (revision !== comparison) return;
    elements["source-hash"].textContent = "Unavailable";
    elements["receipt-status"].textContent = "Digest comparison is unavailable. Open MathCase on HTTPS or localhost to compare the file.";
  }
}

function renderCatalogReceipt(receipt) {
  const panel = elements["catalog-receipt-panel"];
  if (!panel) return;
  panel.hidden = !receipt;
  if (!receipt) return;
  const selected = active()?.pipeline?.selectedCase;
  const mismatch = selected?.caseId && receipt.case_id && selected.caseId !== receipt.case_id;
  elements["catalog-receipt-case"].textContent = receipt.case_id || "Not declared by this native receipt";
  elements["catalog-receipt-verdict"].textContent = receipt.verdict;
  elements["catalog-receipt-schema"].textContent = receipt.receipt_schema;
  elements["catalog-receipt-digest"].textContent = receipt.receipt_sha256;
  elements["catalog-receipt-file-hash"].textContent = receipt.imported_file_sha256 || "Not retained";
  elements["catalog-receipt-board"].textContent = receipt.board_url || "No board link declared";
  elements["catalog-receipt-sources"].textContent = receipt.sources.length ? receipt.sources.join("\n") : "No source list declared";
  elements["catalog-receipt-scope"].textContent = receipt.scope || "No scope declared";
  elements["catalog-receipt-json"].textContent = receipt.raw_json || JSON.stringify(receipt.envelope, null, 2);
  elements["catalog-receipt-status"].textContent = mismatch
    ? `Imported result is for ${receipt.case_id}, but this board selected ${selected.caseId}. Select the matching case before sharing it.`
    : receipt.case_id_declared
      ? "Imported shared-check result preserved. This static board did not recompute it; replay the exact receipt with the shared CLI or MCP before treating it as verified."
      : "Imported native receipt preserved without a declared case ID. This static board did not bind it to the selected case; replay the exact receipt and inspect its schema before sharing.";
  elements["catalog-receipt-status"].classList.toggle("error", Boolean(mismatch));
}

function restore() {
  let selection;
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (!key?.startsWith(prefix)) continue;
      try {
        const item = readCase(localStorage.getItem(key));
        if (item && key === prefix + item.id) cases.set(item.id, item);
      } catch { /* Other saved cases remain usable. */ }
    }
    selection = localStorage.getItem(selectionKey);
  } catch { /* Save reports when the browser restricts storage. */ }
  const shared = decodePipelineShare();
  if (shared) {
    if (shared.selectedCaseId && registryIndex) {
      const entry = registryIndex.entries.find((candidate) => candidate.id === shared.selectedCaseId);
      if (entry) shared.selectedCase = selectionFromRegistryEntry(entry);
    }
    const title = "Pipeline: " + shared.claim.slice(0, 56);
    const item = newCase(title, shared.claim, shared.leanSource,
      "PipelineClaim.lean", shared.formalTarget, shared.formalTarget ? "mathcase_pipeline_claim" : "");
    item.pipeline = shared;
    save(item);
    history.replaceState(null, "", location.pathname + "#case-title");
    openCase(item.id);
    void window.MathCasePipeline.digest(shared.claim).then((digest) => {
      const current = active();
      if (current?.id === item.id && current.pipeline === shared) {
        shared.claimSha256 = digest;
        updateCase(item.id, { pipeline: shared });
        renderPipeline(shared);
      }
    }).catch(() => { /* The case remains usable without a browser digest. */ });
    elements["case-title"].scrollIntoView({ block: "start" });
    return;
  }
  const starterID = new URLSearchParams(location.search).get("starter");
  if (Object.hasOwn(starters, starterID)) {
    const starter = starters[starterID];
    const existing = [...cases.values()].find((candidate) =>
      candidate.filename === starter.filename && candidate.statement === starter.statement &&
      candidate.formalTarget === starter.formalTarget && candidate.theoremName === starter.theoremName &&
      candidate.source === starter.source);
    const item = existing || newCase(starter.title, starter.statement, starter.source,
      starter.filename, starter.formalTarget, starter.theoremName);
    if (!existing) save(item);
    history.replaceState(null, "", location.pathname + "#case-title");
    openCase(item.id);
    elements["case-title"].scrollIntoView({ block: "start" });
    return;
  }
  if (!cases.size) {
    const starter = newCase(starters.counterexample.title, starters.counterexample.statement,
      starters.counterexample.source, starters.counterexample.filename,
      starters.counterexample.formalTarget, starters.counterexample.theoremName);
    save(starter);
  }
  openCase(cases.has(selection) ? selection : cases.keys().next().value);
}

elements["new-case"].addEventListener("click", () => addCase(newCase()));
elements.cases.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-case-id]");
  if (!button) return;
  openCase(button.dataset.caseId);
  elements["case-title"].focus();
});

elements["case-title"].addEventListener("input", () => {
  updateCase(activeId, { title: elements["case-title"].value, filename: "" });
  renderCases();
  updateActions();
});
elements.statement.addEventListener("input", () => {
  updateCase(activeId, { statement: elements.statement.value });
  renderCases();
  updateActions();
});
elements["formal-target"].addEventListener("input", () => {
  updateCase(activeId, { formalTarget: elements["formal-target"].value });
  compareTarget();
  updateActions();
});
elements["theorem-name"].addEventListener("input", () => {
  updateCase(activeId, { theoremName: elements["theorem-name"].value });
  updateActions();
  compareReceipt();
});
elements.lean.addEventListener("input", () => {
  closeEditor();
  const previous = active().source;
  const edited = elements.lean.value;
  // Textareas normalize newlines. Retain CRLF for files imported from Windows.
  const source = previous.includes("\r\n") && !/(^|[^\r])\n/.test(previous)
    ? edited.replace(/\n/g, "\r\n")
    : edited;
  updateCase(activeId, { source });
  updateActions();
  compareReceipt();
});

elements["import-source"].addEventListener("click", () => elements["source-file"].click());
elements["source-file"].addEventListener("change", async () => {
  const file = elements["source-file"].files[0];
  elements["source-file"].value = "";
  if (!file) return;
  try {
    // Keep a UTF-8 BOM in the file contents for byte-exact export and checking.
    const source = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await file.arrayBuffer());
    addCase(newCase(file.name.replace(/\.lean$/i, ""), "", source, file.name));
  } catch {
    report("Could not read this file as UTF-8 Lean source.", true);
  }
});

elements.download.addEventListener("click", () => {
  const item = active();
  const url = URL.createObjectURL(new Blob([item.source], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename(item);
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
  elements["case-export-status"].textContent = "Lean source download prepared.";
});

function downloadText(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

elements["export-case"].addEventListener("click", () => {
  const item = active();
  const packet = {
    schema_version: "mathcase-visitor-case-v2",
    id: item.id,
    title: item.title,
    statement: item.statement,
    formal_target: item.formalTarget || "",
    theorem_name: item.theoremName || "",
    source: item.source,
    filename: filename(item),
    pipeline: item.pipeline || null,
    receipt: item.receipt || null,
    catalog_receipt: item.catalogReceipt || null,
    exported_at_utc: new Date().toISOString()
  };
  downloadText(filename(item).replace(/\.lean$/i, "") + ".mathcase.json", JSON.stringify(packet, null, 2) + "\n", "application/json;charset=utf-8");
  elements["case-export-status"].textContent = "Case packet saved: plain claim, exact Lean proposition, proof draft (not a checked proof), and any visitor-supplied receipt.";
});

elements["import-case"].addEventListener("click", () => elements["case-file"].click());
elements["case-file"].addEventListener("change", async () => {
  const file = elements["case-file"].files[0];
  elements["case-file"].value = "";
  if (!file) return;
  if (file.size > maxCaseBytes) { report("Case import is limited to 4 MiB.", true); return; }
  try {
    const packet = JSON.parse(await file.text());
    if (!new Set(["mathcase-visitor-case-v1", "mathcase-visitor-case-v2"]).has(packet?.schema_version) ||
        typeof packet.title !== "string" || typeof packet.statement !== "string" ||
        typeof packet.formal_target !== "string" || typeof packet.source !== "string" ||
        packet.title.length > 400 || packet.statement.length > 40000 ||
        packet.formal_target.length > 40000 || packet.source.length > 2 * 1024 * 1024) {
      throw new Error("unsupported-shape");
    }
    const item = newCase(packet.title, packet.statement, packet.source,
      typeof packet.filename === "string" ? packet.filename : "ImportedCase.lean", packet.formal_target,
      typeof packet.theorem_name === "string" ? packet.theorem_name : "");
    item.receipt = normalizeStoredReceipt(packet.receipt);
    item.catalogReceipt = normalizeStoredCatalogReceipt(packet.catalog_receipt);
    item.pipeline = packet.pipeline && typeof packet.pipeline === "object" ? packet.pipeline : null;
    addCase(item);
    report("Imported as a new local case. Nothing in the file was executed.");
  } catch {
    report("Could not import this file as a MathCase case packet.", true);
  }
});

function editorUrl() {
  const item = active();
  let source = item.source;
  if (targetBindingReady(item)) {
    const binding = "MathCaseWorkbenchTarget_" + item.id.replace(/[^A-Za-z0-9_]/g, "_");
    source += "\n\n-- Generated by MathCase to check the exact proposition above.\n" +
      "theorem " + binding + " : (" + item.formalTarget + ") := by\n  exact " + item.theoremName.trim() +
      "\n#print axioms " + binding + "\n";
  }
  return "https://live.lean-lang.org/#code=" + encodeURIComponent(source);
}

function closeEditor() {
  elements["live-frame"].replaceChildren();
  elements["live-panel"].hidden = true;
  elements["run-lean"].setAttribute("aria-expanded", "false");
}

function loadEditor() {
  const frame = document.createElement("iframe");
  frame.title = "Lean web editor for " + visibleName(active());
  frame.referrerPolicy = "no-referrer";
  frame.src = editorUrl();
  elements["live-frame"].replaceChildren(frame);
  elements["live-panel"].hidden = false;
  elements["run-lean"].setAttribute("aria-expanded", "true");
  elements["live-connection-status"].textContent = "The online editor is opening in this page. Its Lean version follows the hosted service and may differ from MathCase’s pinned local checker.";
  frame.scrollIntoView({ block: "nearest" });
}

elements["run-lean"].addEventListener("click", loadEditor);
elements["retry-lean"].addEventListener("click", () => {
  elements["live-connection-status"].textContent = "Reloading the online editor from the code currently in this workbench…";
  loadEditor();
});
elements["close-lean"].addEventListener("click", () => {
  closeEditor();
  elements["run-lean"].focus();
});
elements["web-editor"].addEventListener("click", () => window.open(editorUrl(), "_blank", "noopener,noreferrer"));
elements["web-editor-inline"].addEventListener("click", () => window.open(editorUrl(), "_blank", "noopener,noreferrer"));

async function copyPrompt(text) {
  const field = elements["ai-prompt"];
  const panel = elements["ai-panel"];
  panel.hidden = false;
  try {
    await navigator.clipboard.writeText(text);
    elements["copy-status"].textContent = "Prompt copied. Paste it into your AI, review its interpretation and exact target, then paste the target and Lean source above.";
  } catch {
    panel.open = true;
    field.focus();
    field.select();
    elements["copy-status"].textContent = "Copy the selected prompt, then paste it into your AI.";
  }
}

elements["copy-ai"].addEventListener("click", async () => {
  const item = active();
  const parts = item.formalTarget.trim()
    ? [
      "Please propose a Lean 4 proof for the case below. Return a complete source file with a theorem declaration whose elaborated type is this exact proposition (allowing only binder notation or definitional equality, not a different claim). Preserve every hypothesis. Do not weaken, strengthen, or replace the target. Avoid sorry, admit, and added axioms. If you cannot prove this exact target, say so instead of changing it.",
      "Case title\n" + visibleName(item),
      "Case statement\n" + item.statement,
      "Exact Lean proposition to prove\n" + item.formalTarget,
      "Declaration name to prove that exact proposition\n" + (item.theoremName || "[not set]"),
      "Current Lean source\n" + item.source
    ]
    : [
      "Turn the visitor's plain-language claim below into a reviewable Lean 4 draft. Do not silently choose a meaning when the wording is ambiguous. Return four labeled sections: (1) your interpretation in ordinary language, (2) assumptions or questions that could change the claim, (3) one exact Lean proposition with all binders and hypotheses shown, and (4) complete Lean source with a named theorem for that proposition. Use no sorry, admit, or added axioms. If the claim is underspecified or false as written, say so and give a conservative candidate only. This is a proposal for human review, not a proof or a claim that the English and Lean statements already match.",
      "Case title\n" + visibleName(item),
      "Original plain-language claim\n" + item.statement,
      "Current Lean source, if any\n" + (item.source || "[none yet]")
    ];
  if (item.receipt?.diagnostics) {
    try {
      if (await sourceDigest(item.source) === item.receipt.digest) {
        parts.push("Compiler output from a visitor-supplied receipt with a matching source digest\n" + item.receipt.diagnostics);
      }
    } catch { /* The source and statement still form a complete prompt. */ }
  }
  if (active() !== item) return;
  const text = parts.join("\n\n");
  elements["ai-prompt"].value = text;
  await copyPrompt(text);
});
elements["copy-edited"].addEventListener("click", () => copyPrompt(elements["ai-prompt"].value));

elements["pipeline-run"].addEventListener("click", startLocalPipeline);

let hostAnswer = null;
async function askTheHost() {
  const status = elements["host-ask-status"];
  const button = elements["host-ask-run"];
  const card = elements["host-ask-card"];
  card.hidden = true;
  hostAnswer = null;
  const question = elements["host-ask-question"].value.trim();
  if (!question) {
    status.textContent = "Write a question first.";
    status.classList.add("error");
    elements["host-ask-question"].focus();
    return;
  }
  button.disabled = true;
  status.classList.remove("error");
  status.textContent = "Asking the MathCase host… a sleeping free host can take up to a minute.";
  const timer = new AbortController();
  const timeout = setTimeout(() => timer.abort(), 70000);
  try {
    hostAnswer = await window.MathCasePipeline.askHost(question, { signal: timer.signal });
    elements["host-ask-answer"].textContent = hostAnswer.answerSentence;
    elements["host-ask-state"].textContent = hostAnswer.receipt
      ? "A checker ran and produced a receipt."
      : "No checker ran, so there is no answer to trust here.";
    const worked = elements["host-ask-worked"];
    worked.replaceChildren(...hostAnswer.howWorked.map((line) => Object.assign(document.createElement("li"), { textContent: line })));
    elements["host-ask-not-checked"].textContent = hostAnswer.notChecked;
    elements["host-ask-receipt"].hidden = !hostAnswer.receipt;
    elements["host-ask-sha"].textContent = hostAnswer.receiptSha256;
    elements["host-ask-command"].textContent = hostAnswer.replayCommand;
    card.hidden = false;
    status.textContent = "";
  } catch (error) {
    status.classList.add("error");
    status.textContent = error?.message || "The MathCase host could not answer.";
  } finally {
    clearTimeout(timeout);
    button.disabled = false;
  }
}
elements["host-ask-run"].addEventListener("click", askTheHost);
elements["host-ask-download"].addEventListener("click", () => {
  if (!hostAnswer?.receipt) return;
  const url = URL.createObjectURL(new Blob([hostAnswer.receiptText], { type: "application/json" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: hostAnswer.receiptFileName });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
elements["host-ask-copy-command"].addEventListener("click", async () => {
  if (!hostAnswer?.replayCommand) return;
  try {
    await navigator.clipboard.writeText(hostAnswer.replayCommand);
    elements["host-ask-status"].textContent = "Replay command copied.";
  } catch {
    elements["host-ask-status"].textContent = "Copy was unavailable; select the command above.";
  }
});
elements["registry-search"]?.addEventListener("input", (event) => renderRegistryResults(event.target.value));
elements["pipeline-add-result"].addEventListener("click", () => appendPipelineEvent("add_result"));
elements["pipeline-report-issue"].addEventListener("click", () => appendPipelineEvent("report_issue"));
elements["pipeline-explain"].addEventListener("click", () => appendPipelineEvent("request_explanation"));
elements["pipeline-clarify"]?.addEventListener("click", recordPipelineClarification);
elements["pipeline-copy-source"].addEventListener("click", async () => {
  const source = elements["pipeline-source"].textContent;
  if (!source || source.startsWith("No Lean")) return;
  try {
    await navigator.clipboard.writeText(source);
    elements["pipeline-status"].textContent = "Lean candidate copied. It is not a receipt until the pinned checker accepts it.";
  } catch {
    elements["pipeline-status"].textContent = "Copy was unavailable; select the Lean candidate above.";
  }
});
elements["pipeline-copy-share"]?.addEventListener("click", async (event) => {
  const value = event.currentTarget.dataset.copyValue || "";
  if (!value) return;
  try {
    await navigator.clipboard.writeText(value);
    elements["pipeline-status"].textContent = "Share link copied. Open it on another device to resume the claim and review state.";
  } catch {
    elements["pipeline-status"].textContent = "Copy was unavailable; use the share link shown in the browser address bar.";
  }
});
elements["pipeline-open-lean"].addEventListener("click", () => {
  if (active()?.source) loadEditor();
});

async function copySelectedCaseValue(button, label) {
  const value = button?.dataset.copyValue || "";
  if (!value) return;
  try {
    await navigator.clipboard.writeText(value);
    elements["pipeline-status"].textContent = `${label} copied. Run it through the shared checker, then save the returned receipt.`;
  } catch {
    elements["pipeline-status"].textContent = `Copy was unavailable; select the ${label.toLowerCase()} shown above.`;
  }
}
elements["selected-case-copy-input"]?.addEventListener("click", (event) => copySelectedCaseValue(event.currentTarget, "Example inputs"));
elements["selected-case-copy-command"]?.addEventListener("click", (event) => copySelectedCaseValue(event.currentTarget, "CLI command"));
elements["selected-case-copy-replay"]?.addEventListener("click", (event) => copySelectedCaseValue(event.currentTarget, "Replay command"));

elements["import-receipt"].addEventListener("click", () => elements["receipt-file"].click());
elements["receipt-file"].addEventListener("change", async () => {
  const id = activeId;
  const file = elements["receipt-file"].files[0];
  elements["receipt-file"].value = "";
  if (!file) return;
  if (file.size > maxCaseBytes) { report("Receipt import is limited to 4 MiB.", true); return; }
  try {
    const raw = new Uint8Array(await file.arrayBuffer());
    const rawText = new TextDecoder("utf-8", { fatal: true }).decode(raw);
    const receipt = receiptFields(JSON.parse(rawText));
    receipt.receipt_file_sha256 = await byteDigest(raw);
    updateCase(id, { receipt });
    if (id === activeId) {
      report();
      updateActions();
      compareReceipt();
    }
  } catch {
    if (id === activeId) report("Choose a valid JSON receipt generated by scripts/check_visitor_case.py.", true);
  }
});

elements["import-catalog-receipt"]?.addEventListener("click", () => elements["catalog-receipt-file"].click());
elements["catalog-receipt-file"]?.addEventListener("change", async () => {
  const id = activeId;
  const file = elements["catalog-receipt-file"].files[0];
  elements["catalog-receipt-file"].value = "";
  if (!file) return;
  if (file.size > maxCaseBytes) {
    elements["catalog-receipt-import-status"].textContent = "Shared receipt import is limited to 4 MiB.";
    elements["catalog-receipt-import-status"].classList.add("error");
    return;
  }
  try {
    const raw = new Uint8Array(await file.arrayBuffer());
    const rawText = new TextDecoder("utf-8", { fatal: true }).decode(raw);
    const fallbackCaseId = active()?.pipeline?.selectedCase?.caseId || "";
    const catalogReceipt = catalogReceiptFields(JSON.parse(rawText), fallbackCaseId);
    catalogReceipt.imported_file_sha256 = await byteDigest(raw);
    catalogReceipt.raw_json = rawText;
    const selectedCaseId = active()?.pipeline?.selectedCase?.caseId || "";
    if (selectedCaseId && catalogReceipt.case_id && selectedCaseId !== catalogReceipt.case_id) {
      throw new Error(`This result is for ${catalogReceipt.case_id}; select that case before importing it.`);
    }
    updateCase(id, { catalogReceipt });
    if (id === activeId) {
      elements["catalog-receipt-import-status"].textContent = "Shared result imported and preserved in this case packet.";
      elements["catalog-receipt-import-status"].classList.remove("error");
      renderCatalogReceipt(catalogReceipt);
    }
  } catch (error) {
    if (id === activeId) {
      elements["catalog-receipt-import-status"].textContent = error instanceof Error
        ? error.message : "Choose a valid MathCase MCP or CLI JSON result.";
      elements["catalog-receipt-import-status"].classList.add("error");
    }
  }
});

window.addEventListener("storage", (event) => {
  if (!event.key?.startsWith(prefix) || !event.newValue) return;
  let item;
  try { item = readCase(event.newValue); } catch { return; }
  if (!item || event.key !== prefix + item.id || unsaved.has(item.id)) return;
  if (item.id === activeId && active().source !== item.source) closeEditor();
  cases.set(item.id, item);
  if (item.id === activeId) {
    const fields = [[elements["case-title"], item.title], [elements.statement, item.statement], [elements["formal-target"], item.formalTarget || ""], [elements["theorem-name"], item.theoremName || ""], [elements.lean, item.source]];
    for (const [field, value] of fields) {
      if (field.value !== value.replace(/\r\n?/g, "\n")) field.value = value;
    }
    updateActions();
    compareReceipt();
    renderCatalogReceipt(item.catalogReceipt);
    compareTarget();
  }
  renderCases();
});

elements["guide-level"].addEventListener("change", () => setGuideLevel(elements["guide-level"].value));
function setGuideLevel(value) {
  const level = new Set(["new", "math", "lean"]).has(value) ? value : "new";
  elements["guide-level"].value = level;
  for (const copy of document.querySelectorAll("[data-guide-level]")) {
    copy.hidden = copy.dataset.guideLevel !== level;
  }
  try { localStorage.setItem(guideLevelKey, level); } catch { /* Guidance still works for this visit. */ }
}
let savedGuideLevel = "new";
try { savedGuideLevel = localStorage.getItem(guideLevelKey) || "new"; } catch { /* Use beginner guidance. */ }
setGuideLevel(savedGuideLevel);
restore();

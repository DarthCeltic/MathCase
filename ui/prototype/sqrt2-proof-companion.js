(() => {
  "use strict";

  const DOSSIER_PATH = "/ui/prototype/sqrt2-math-case-dossier-r2.json";
  const EXPECTED_DOSSIER_SHA256 = "30edd4fdd411adb2331b18ceaafb641f4d89b609050c8b896025e47b803f951a";
  const REVIEW_PREFIX = "mathcase-local-sqrt2-review-v2:";
  const $ = (id) => document.getElementById(id);
  let currentDossier = null;
  let currentDossierSha = null;
  let dossierBytes = null;

  async function sha256(bytes) {
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    return [...new Uint8Array(digest)].map((value) => value.toString(16).padStart(2, "0")).join("");
  }

  async function readBytes(path) {
    const response = await fetch(path, { cache: "no-store", credentials: "same-origin" });
    if (!response.ok) throw new Error(`Could not reopen ${path} (HTTP ${response.status}).`);
    return new Uint8Array(await response.arrayBuffer());
  }

  function addText(parent, tag, text, className) {
    const node = document.createElement(tag);
    node.textContent = String(text);
    if (className) node.className = className;
    parent.appendChild(node);
    return node;
  }

  function setStatus(message, state) {
    const node = $("proof-status");
    node.textContent = message;
    node.dataset.state = state || "";
  }

  function renderMetrics(dossier) {
    const host = $("case-metrics");
    host.replaceChildren();
    const metric = dossier.mathematical_structure;
    const values = [
      ["Lean declarations checked together", metric.checked_declarations],
      ["Helper lemmas", metric.helper_lemmas],
      ["Source lines", metric.source_lines],
      ["Successful checks of this exact source", metric.direct_lean_kernel_checks],
      ["Pantograph / provider calls", "not run / 0"],
      ["M6 proof-shape measurement", metric.m6_proof_shape_measurement],
    ];
    for (const [label, value] of values) {
      const card = document.createElement("div");
      card.className = "metric";
      addText(card, "strong", label);
      addText(card, "span", value);
      host.appendChild(card);
    }
  }

  function renderChunks(dossier) {
    const host = $("proof-chunks");
    host.replaceChildren();
    for (const chunk of dossier.proof_chunks) {
      const item = document.createElement("li");
      item.className = "step";
      addText(item, "strong", chunk.title);
      addText(item, "p", chunk.explanation);
      addText(item, "code", `${chunk.declarations.join(" · ")} · source lines ${chunk.source_lines.join("–")}`);
      host.appendChild(item);
    }
  }

  function renderDrafts(drafts) {
    const host = $("explanation-drafts");
    host.replaceChildren();
    for (const draft of drafts.five_explanation_drafts || []) {
      const card = document.createElement("article");
      card.className = "draft";
      addText(card, "h3", `${draft.tier.replaceAll("_", " ")} · ${draft.title}`);
      addText(card, "p", draft.purpose, "small");
      addText(card, "p", draft.explanation);
      addText(card, "p", `Example: ${draft.example}`);
      addText(card, "small", `Boundary: ${draft.boundary}`);
      host.appendChild(card);
    }
  }

  function savedReviewKey(sha) {
    return REVIEW_PREFIX + sha;
  }

  function readSavedReview(sha, allowedKeys) {
    try {
      const raw = localStorage.getItem(savedReviewKey(sha));
      if (!raw) return null;
      const value = JSON.parse(raw);
      if (value?.schema_version !== "mathcase-local-sqrt2-review-v2" || value.dossier_sha256 !== sha
        || value.identity_status !== "UNVERIFIED_LOCAL_BROWSER_NOTE" || value.gate_effect !== "NONE"
        || value.m7_effect !== "NONE" || value.training_effect !== "NOT_AUTHORIZED"
        || typeof value.recorded_at_utc !== "string" || !Number.isFinite(Date.parse(value.recorded_at_utc))
        || !value.items || typeof value.items !== "object" || Array.isArray(value.items)) return null;
      const ratings = new Set(["NOT_REVIEWED", "CLEAR", "NEEDS_REVISION"]);
      const entries = Object.entries(value.items);
      if (entries.length !== allowedKeys.size || entries.some(([key, item]) =>
        !allowedKeys.has(key) || !item || typeof item !== "object" || !ratings.has(item.rating)
        || typeof item.comment !== "string" || item.comment.length > 2000)) return null;
      return value;
    } catch {
      return null;
    }
  }

  function renderReview(dossier, drafts, sha) {
    const host = $("review-rows");
    const form = $("review-form");
    host.replaceChildren();
    const rows = [
      { key: "STATEMENT", label: "Informal question matches the exact Lean statement" },
      ...dossier.proof_chunks.map((chunk) => ({ key: chunk.id, label: `${chunk.id} · ${chunk.title}` })),
      ...drafts.five_explanation_drafts.map((draft) => ({ key: draft.tier, label: `${draft.tier.replaceAll("_", " ")} explanation` })),
    ];
    const allowedKeys = new Set(rows.map((row) => row.key));
    const existing = readSavedReview(sha, allowedKeys);
    const controls = [];
    for (const row of rows) {
      const wrapper = document.createElement("div");
      wrapper.className = "review-row";
      const ratingLabel = document.createElement("label");
      addText(ratingLabel, "span", row.label);
      const select = document.createElement("select");
      for (const [value, label] of [["NOT_REVIEWED", "Not reviewed"], ["CLEAR", "Clear / matches"], ["NEEDS_REVISION", "Needs revision"]]) {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = label;
        select.appendChild(option);
      }
      select.value = existing?.items?.[row.key]?.rating || "NOT_REVIEWED";
      ratingLabel.appendChild(select);
      const noteLabel = document.createElement("label");
      addText(noteLabel, "span", "Optional note");
      const note = document.createElement("textarea");
      note.maxLength = 2000;
      note.value = existing?.items?.[row.key]?.comment || "";
      noteLabel.appendChild(note);
      wrapper.append(ratingLabel, noteLabel);
      host.appendChild(wrapper);
      controls.push({ key: row.key, select, note });
    }
    form.onsubmit = (event) => {
      event.preventDefault();
      const items = Object.fromEntries(controls.map(({ key, select, note }) => [key, { rating: select.value, comment: note.value.trim() }]));
      if (!Object.values(items).some((item) => item.rating !== "NOT_REVIEWED" || item.comment)) {
        $("review-status").textContent = "Choose a rating or add a note before saving.";
        return;
      }
      const record = {
        schema_version: "mathcase-local-sqrt2-review-v2",
        dossier_sha256: sha,
        recorded_at_utc: new Date().toISOString(),
        identity_status: "UNVERIFIED_LOCAL_BROWSER_NOTE",
        items,
        gate_effect: "NONE",
        m7_effect: "NONE",
        training_effect: "NOT_AUTHORIZED",
      };
      try {
        localStorage.setItem(savedReviewKey(sha), JSON.stringify(record));
        $("review-status").textContent = `Saved locally ${record.recorded_at_utc} · reviewer identity unverified · no M7 or gate effect.`;
      } catch {
        $("review-status").textContent = "This browser could not store local notes. The review form remains available.";
      }
    };
    $("review-status").textContent = existing
      ? `Saved locally ${existing.recorded_at_utc} · reviewer identity unverified · no M7 or gate effect.`
      : "No local review note is saved for this exact case dossier in this browser.";
  }

  function renderDossierSummary(dossier, sha) {
    const host = $("dossier-summary");
    host.replaceChildren();
    const fields = [
      ["Case state", dossier.status],
      ["Local Lean proof", dossier.proof.result],
      ["Standard M4 receipt", dossier.dossier_state.standard_m4_receipt],
      ["M6 / M7", `${dossier.dossier_state.m6} / ${dossier.dossier_state.m7}`],
      ["Official M8 state", dossier.dossier_state.m8],
      ["Gate / training", `${dossier.dossier_state.case_gate_promotion} / ${dossier.dossier_state.training_use}`],
    ];
    for (const [label, value] of fields) {
      const card = document.createElement("div");
      card.className = "metric";
      addText(card, "strong", label);
      addText(card, "span", value);
      host.appendChild(card);
    }
    $("dossier-digest").textContent = `Exact reopened dossier SHA-256: ${sha}. Independent review remains pending; the UI's local notes cannot satisfy that review.`;
  }

  async function reopenCase() {
    setStatus("Reopening the hash-bound dossier and each proof evidence file…");
    $("proof-content").hidden = true;
    $("download-dossier").disabled = true;
    try {
      const bytes = await readBytes(DOSSIER_PATH);
      const dossierSha = await sha256(bytes);
      if (dossierSha !== EXPECTED_DOSSIER_SHA256) throw new Error("The case dossier hash does not match the companion's pinned identity.");
      const dossier = JSON.parse(new TextDecoder().decode(bytes));
      if (dossier.schema_version !== "mathcase-local-proof-case-dossier-v1" || dossier.case_id !== "sqrt2-irrational-equivalence-local-r2") {
        throw new Error("The reopened case dossier has an unsupported identity or schema.");
      }
      const reopened = {};
      for (const [kind, reference] of Object.entries(dossier.evidence_files)) {
        if (typeof reference.sha256 !== "string") continue;
        const evidenceBytes = await readBytes(`/${reference.path}`);
        const digest = await sha256(evidenceBytes);
        if (digest !== reference.sha256) throw new Error(`Hash mismatch for ${kind}: ${reference.path}.`);
        reopened[kind] = evidenceBytes;
      }
      const sourceBytes = reopened.source;
      const outputBytes = reopened.lean_output;
      const runRecordBytes = reopened.run_record;
      const draftBytes = reopened.explanation_drafts;
      if (!sourceBytes || !outputBytes || !runRecordBytes || !draftBytes) throw new Error("One or more required case evidence files are missing from the dossier.");
      const record = JSON.parse(new TextDecoder().decode(runRecordBytes));
      const drafts = JSON.parse(new TextDecoder().decode(draftBytes));
      if (record.result !== "PASS" || record.exit_code !== 0 || record.source_sha256 !== dossier.proof.source_sha256
        || record.checked_declarations.length !== dossier.proof.checked_declaration_count
        || JSON.stringify(record.observed_axioms) !== JSON.stringify(dossier.proof.observed_axioms)
        || record.sorryAx_observed !== false) throw new Error("The Lean run record does not reconcile with the reopened case dossier.");
      if (drafts.proof_source_sha256 !== dossier.proof.source_sha256 || drafts.five_explanation_drafts?.length !== 5) {
        throw new Error("The five explanation drafts are not bound to the checked proof source.");
      }
      const source = new TextDecoder().decode(sourceBytes);
      if (!source.includes("theorem sqrt_two_irrational_iff_no_coprime_pair")
        || !source.includes("Irrational (Real.sqrt (2 : ℝ))")
        || !source.includes("Nat.Coprime p q")
        || !source.includes("p ^ 2 = 2 * q ^ 2 → False")
        || /\birrational_sqrt_two\b/.test(source)) {
        throw new Error("The exact two-way theorem or its declared statement is absent from the reopened Lean source.");
      }
      currentDossier = dossier;
      currentDossierSha = dossierSha;
      dossierBytes = bytes;
      $("answer-summary").hidden = false;
      $("informal-statement").textContent = dossier.informal_statement;
      $("formal-statement").textContent = dossier.formal_statement;
      $("axiom-summary").textContent = `Observed axioms: ${record.observed_axioms.join(", ")}. sorryAx absent. These are descriptive checks, not an independent proof-quality or calibrated M6 measurement.`;
      renderMetrics(dossier);
      renderChunks(dossier);
      $("proof-source").textContent = source;
      $("lean-output").textContent = new TextDecoder().decode(outputBytes);
      renderDrafts(drafts);
      renderReview(dossier, drafts, dossierSha);
      renderDossierSummary(dossier, dossierSha);
      const evidenceHost = $("evidence-bindings");
      evidenceHost.replaceChildren();
      for (const [kind, reference] of Object.entries(dossier.evidence_files)) {
        const p = document.createElement("p");
        const link = document.createElement("a");
        link.className = "link";
        link.href = `/${reference.path}`;
        link.target = "_blank";
        link.rel = "noreferrer";
        link.textContent = reference.path;
        p.append(document.createTextNode(`${kind} · `), link, document.createTextNode(reference.sha256 ? ` · SHA-256 ${reference.sha256}` : ""));
        evidenceHost.appendChild(p);
      }
      $("dossier-json").textContent = new TextDecoder().decode(bytes);
      $("download-dossier").disabled = false;
      $("proof-content").hidden = false;
      setStatus(`Reopened exact case dossier and verified ${Object.keys(reopened).length} source-bound evidence files · Lean accepted ${record.checked_declarations.length} declarations together.`, "pass");
    } catch (error) {
      setStatus(String(error?.message || error), "fail");
    }
  }

  $("reopen-dossier").addEventListener("click", reopenCase);
  $("download-dossier").addEventListener("click", () => {
    if (!dossierBytes || !currentDossier) return;
    const url = URL.createObjectURL(new Blob([dossierBytes], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${currentDossier.case_id}-dossier.json`;
    link.click();
    URL.revokeObjectURL(url);
  });
  reopenCase();
})();

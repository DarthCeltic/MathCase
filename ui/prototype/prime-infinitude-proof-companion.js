(() => {
  "use strict";
  const DOSSIER_PATH = "/ui/prototype/prime-infinitude-proof-companion-dossier.json";
  const EXPECTED_DOSSIER_SHA = "cb6ad853b5813f9195335cc722d68b410763a2cebf0b1b36c2f036f947efd1fa";
  const REVIEW_PREFIX = "mathcase-prime-infinitude-local-review-v1:";
  const $ = (id) => document.getElementById(id);
  const hex = (bytes) => Array.from(new Uint8Array(bytes)).map((x) => x.toString(16).padStart(2,"0")).join("");
  async function digest(bytes) { return hex(await crypto.subtle.digest("SHA-256", bytes)); }
  async function readBytes(path) {
    const response = await fetch(path, {cache:"no-store", credentials:"same-origin"});
    if (!response.ok) throw new Error("Could not reopen " + path + " (HTTP " + response.status + ").");
    return new Uint8Array(await response.arrayBuffer());
  }
  function decode(bytes) { return new TextDecoder().decode(bytes); }
  function add(parent, tag, value, className) {
    const node = document.createElement(tag);
    node.textContent = String(value);
    if (className) node.className = className;
    parent.appendChild(node);
    return node;
  }
  function setStatus(message, state) { $("status").textContent = message; $("status").dataset.state = state || ""; }
  function linkForRef(parent, ref) {
    const link = document.createElement("a");
    link.className = "link";
    link.href = "/" + ref.path;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = ref.path;
    parent.appendChild(link);
  }
  async function openEvidence(ref, name) {
    const bytes = await readBytes("/" + ref.path);
    const actual = await digest(bytes);
    if (actual !== ref.sha256) throw new Error("Evidence hash mismatch for " + name + ".");
    return bytes;
  }
  function renderReview(dossier, drafts, dossierSha) {
    const rowsHost = $("review-rows");
    const form = $("review-form");
    rowsHost.replaceChildren();
    const questions = drafts.review_questions.map((question, index) => ({key:"question_" + index, label:question}));
    const draftRows = drafts.drafts.map((draft) => ({key:"draft_" + draft.tier, label:draft.tier.replaceAll("_"," ") + " explanation"}));
    const rows = [...questions, ...draftRows];
    const allowed = new Set(rows.map((row) => row.key));
    let prior = null;
    try {
      const value = JSON.parse(localStorage.getItem(REVIEW_PREFIX + dossierSha) || "null");
      if (value && value.dossier_sha256 === dossierSha && value.identity_status === "UNVERIFIED_LOCAL_BROWSER_NOTE" && value.gate_effect === "NONE" && value.items && Object.keys(value.items).length === allowed.size && Object.keys(value.items).every((key) => allowed.has(key))) prior = value;
    } catch {}
    const controls = [];
    for (const row of rows) {
      const wrap = document.createElement("div");
      wrap.className = "review-row";
      const left = document.createElement("label");
      left.textContent = row.label;
      const select = document.createElement("select");
      for (const pair of [["NOT_REVIEWED","Not reviewed"],["CLEAR","Looks correct"],["NEEDS_REVISION","Needs revision"]]) {
        const option = document.createElement("option");
        option.value = pair[0];
        option.textContent = pair[1];
        select.appendChild(option);
      }
      const note = document.createElement("textarea");
      note.maxLength = 2000;
      note.setAttribute("aria-label","Optional note for " + row.label);
      select.value = prior && prior.items[row.key] ? prior.items[row.key].rating : "NOT_REVIEWED";
      note.value = prior && prior.items[row.key] ? prior.items[row.key].comment : "";
      const right = document.createElement("label");
      right.textContent = "Optional note";
      right.appendChild(note);
      left.appendChild(select);
      wrap.append(left,right);
      rowsHost.appendChild(wrap);
      controls.push({key:row.key,select,note});
    }
    form.onsubmit = (event) => {
      event.preventDefault();
      const items = {};
      for (const control of controls) items[control.key] = {rating:control.select.value,comment:control.note.value.trim()};
      if (!Object.values(items).some((item) => item.rating !== "NOT_REVIEWED" || item.comment)) {
        $("review-status").textContent = "Choose a rating or write a note first.";
        return;
      }
      const record = {schema_version:"mathcase-prime-infinitude-local-review-v1",dossier_sha256:dossierSha,recorded_at_utc:new Date().toISOString(),identity_status:"UNVERIFIED_LOCAL_BROWSER_NOTE",independent_review_status:"PENDING",items,gate_effect:"NONE",m7_effect:"NONE",training_effect:"NOT_AUTHORIZED"};
      try {
        localStorage.setItem(REVIEW_PREFIX + dossierSha, JSON.stringify(record));
        $("review-status").textContent = "Saved locally " + record.recorded_at_utc + "; identity is unverified and independent review remains pending.";
      } catch {
        $("review-status").textContent = "Browser storage is unavailable; the review form remains usable.";
      }
    };
    $("review-status").textContent = prior ? "Local notes reopened; reviewer identity remains unverified." : "No local notes are saved for this dossier in this browser.";
  }
  function buildWitness() {
    const status = $("example-output");
    const raw = $("bound").value;
    if (!/^(0|[1-9][0-9]*)$/.test(raw) || Number(raw) > 12) {
      status.textContent = "Enter a whole-number bound from 0 through 12.";
      status.dataset.state = "fail";
      return;
    }
    const n = Number(raw);
    let factorial = 1n;
    for (let k = 2n; k <= BigInt(n); k++) factorial *= k;
    const number = factorial + 1n;
    let divisor = 2n;
    while (divisor * divisor <= number && number % divisor !== 0n) divisor++;
    const prime = divisor * divisor > number ? number : divisor;
    if (prime <= BigInt(n)) {
      status.textContent = "The local witness check failed; inspect the arithmetic before relying on this example.";
      status.dataset.state = "fail";
      return;
    }
    status.textContent = n + "! + 1 = " + number.toString() + "; its smallest prime factor is " + prime.toString() + ", which is greater than " + n + ". This is a finite illustration, not the universal proof.";
    status.dataset.state = "pass";
  }
  async function reopen() {
    setStatus("Reopening the exact source-bound dossier and checking every evidence hash…","");
    $("content").hidden = true;
    try {
      const dossierBytes = await readBytes(DOSSIER_PATH);
      const dossierSha = await digest(dossierBytes);
      if (dossierSha !== EXPECTED_DOSSIER_SHA) throw new Error("The dossier digest does not match this page build.");
      const dossier = JSON.parse(decode(dossierBytes));
      if (dossier.schema_version !== "mathcase-local-proof-case-dossier-v1" || dossier.case_id !== "prime-infinitude-euclid-local-r10" || dossier.novelty !== "KNOWN_RESULT") throw new Error("Unsupported case identity or result classification.");
      const opened = {};
      for (const [key, ref] of Object.entries(dossier.evidence_files)) opened[key] = await openEvidence(ref,key);
      const binding = JSON.parse(decode(opened.source_binding));
      const location = JSON.parse(decode(opened.source_location_reconciliation));
      const receipt = JSON.parse(decode(opened.kernel_receipt));
      const metrics = JSON.parse(decode(opened.proof_metrics));
      const chunks = JSON.parse(decode(opened.proof_chunks));
      const drafts = JSON.parse(decode(opened.explanation_drafts));
      const reviewPacket = JSON.parse(decode(opened.independent_review_packet));
      const source = decode(opened.proof_source);
      const stdout = decode(opened.lean_stdout);
      const sourceText = decode(opened.pinned_statement_source);
      if (binding.source_sha256 !== dossier.source.sha256 || location.verified_declaration_line !== dossier.source.line || location.original_recorded_source_line === location.verified_declaration_line) throw new Error("The reconciled source location or source hash does not match.");
      if (!sourceText.split(/\r?\n/).some((line) => line.trim() === dossier.source.exact_excerpt)) throw new Error("The pinned source excerpt does not match the stated declaration.");
      if (receipt.status !== "KERNEL_CHECKED" || receipt.exit_code !== 0 || receipt.checked !== true || receipt.candidate_sha256 !== dossier.proof.candidate_source_sha256 || receipt.project_source_revision !== dossier.source.revision || receipt.reference_proof_source.candidate_imports_reference_declaration !== false) throw new Error("The Lean kernel receipt does not match the proof dossier.");
      if (stdout.indexOf("sorryAx") >= 0 || !source.includes("strictly_larger : n < p") || !source.includes("pp.not_dvd_one") || !source.includes("n ≤ p ∧ Nat.Prime p")) throw new Error("The proof source does not match the checked claim or axiom boundary.");
      if (metrics.candidate_source_sha256 !== dossier.proof.candidate_source_sha256 || metrics.lean_kernel_check_status !== "KERNEL_CHECKED" || metrics.sorryAx_present !== false || metrics.pantograph_search.tactic_attempts !== 0 || chunks.chunks.length !== 5 || drafts.drafts.length !== 5 || reviewPacket.status !== "PENDING_INDEPENDENT_REVIEW" || reviewPacket.reviewer !== null) throw new Error("Proof metrics, explanation drafts, or review hold do not match the dossier.");
      $("question").textContent = dossier.question;
      $("lean-statement").textContent = dossier.formal_statements[0];
      $("source-pin").textContent = "Pinned source: " + dossier.source.declaration + " · line " + dossier.source.line + " · Mathlib " + dossier.source.revision + " · " + dossier.source.license + ".";
      $("source-reconciliation").textContent = "Source-location note: the earlier item binding recorded line " + location.original_recorded_source_line + ", which is the declaration comment. This dossier points to the verified declaration on line " + location.verified_declaration_line + ". The pinned source bytes are unchanged; statement review is still pending.";
      const stepHost = $("proof-steps");
      stepHost.replaceChildren();
      for (const chunk of chunks.chunks) {
        const item = document.createElement("li");
        item.className = "step";
        add(item,"strong",chunk.theorem);
        add(item,"p",chunk.mathematical_step);
        stepHost.appendChild(item);
      }
      $("lean-source").textContent = source;
      $("lean-output").textContent = stdout;
      const metricHost = $("metrics");
      metricHost.replaceChildren();
      const metricPairs = [
        ["Lean result", receipt.status + " · exit " + receipt.exit_code],
        ["Kernel-check time", Number(metrics.lean_kernel_check_wall_seconds).toFixed(3) + " seconds"],
        ["Lean toolchain", receipt.toolchain_version],
        ["Observed axioms", metrics.observed_lean_axioms.join(", ")],
        ["sorryAx", metrics.sorryAx_present ? "present" : "absent"],
        ["Pantograph search", metrics.pantograph_search.status + " · " + metrics.pantograph_search.tactic_attempts + " tactics"]
      ];
      for (const pair of metricPairs) {
        const card = document.createElement("div");
        card.className = "metric";
        add(card,"strong",pair[0]);
        add(card,"span",pair[1]);
        metricHost.appendChild(card);
      }
      $("search-boundary").textContent = "The checked proof was manually authored as a replay of Euclid's known argument. Pantograph timed out during container setup before tactic search began; it did not produce this proof.";
      $("m6-boundary").textContent = "M6 proof-shape metrics were not measured. Kernel acceptance establishes that Lean checked the term; it does not constitute independent review, novelty, calibrated proof quality, or gate promotion.";
      const draftHost = $("explanation-drafts");
      draftHost.replaceChildren();
      for (const draft of drafts.drafts) {
        const card = document.createElement("article");
        card.className = "draft";
        add(card,"h3",draft.tier.replaceAll("_"," ") + " · " + draft.title);
        add(card,"p",draft.explanation);
        add(card,"p","Purpose: " + draft.purpose,"small");
        add(card,"p","Boundary: " + draft.boundary,"small");
        draftHost.appendChild(card);
      }
      const evidenceHost = $("evidence");
      evidenceHost.replaceChildren();
      for (const [key,ref] of Object.entries(dossier.evidence_files)) {
        const card = document.createElement("div");
        card.className = "metric";
        add(card,"strong",key.replaceAll("_"," "));
        linkForRef(card,ref);
        add(card,"span","SHA-256 " + ref.sha256);
        evidenceHost.appendChild(card);
      }
      renderReview(dossier,drafts,dossierSha);
      $("dossier-json").textContent = JSON.stringify(dossier,null,2);
      $("dossier-digest").textContent = "Exact dossier SHA-256: " + dossierSha + " · case " + dossier.case_id + " · no gate effect.";
      $("download-dossier").href = DOSSIER_PATH;
      $("content").hidden = false;
      setStatus("Exact question, proof source, Lean receipt, five drafts, review hold, and dossier hashes agree.","pass");
      buildWitness();
    } catch (error) {
      setStatus("Reopen failed: " + error.message,"fail");
    }
  }
  $("calculate").addEventListener("click",buildWitness);
  $("bound").addEventListener("keydown",(event) => { if (event.key === "Enter") buildWitness(); });
  $("reopen-dossier").addEventListener("click",reopen);
  reopen();
})();

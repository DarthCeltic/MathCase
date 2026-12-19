(() => {
  "use strict";

  const DOSSIER_PATH = "/ui/prototype/three-congruence-proof-companion-dossier.json";
  const EXPECTED_DOSSIER_SHA256 = "a3216897365a3f652ea03fd478c5d5bd9e4e431f2e76654dab2818090ae311ae";
  const ORIGINAL_RUN_RECORD_SHA256 = "6b2f4116cf7d41eddd29796b146e93d5d729558b87fc752bfdf08f0f74a4169a";
  const REVIEW_PREFIX = "mathcase-local-crt-review-v1:";
  const $ = (id) => document.getElementById(id);
  let reopenedBytes = null;
  let reopenedDossierSha = null;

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

  function appendLink(parent, label, path) {
    const row = document.createElement("p");
    addText(row, "strong", `${label}: `);
    const link = document.createElement("a");
    link.className = "link";
    link.href = `/${path}`;
    link.textContent = path;
    link.target = "_blank";
    link.rel = "noreferrer";
    row.appendChild(link);
    parent.appendChild(row);
  }

  function renderMetrics(dossier) {
    const host = $("case-metrics");
    host.replaceChildren();
    const metrics = [
      ["Pairwise shared gcd", dossier.mathematical_structure.pairwise_gcd],
      ["Generalized CRT merges", dossier.mathematical_structure.merge_steps.length],
      ["Combined period", dossier.mathematical_structure.combined_period],
      ["Solutions in one period", dossier.mathematical_structure.solutions_in_one_period],
      ["Lean declarations checked", dossier.proof.checked_declarations.length],
      ["M6 proof-shape metrics", dossier.mathematical_structure.m6_proof_shape_metrics],
    ];
    for (const [label, value] of metrics) {
      const card = document.createElement("div");
      card.className = "metric";
      addText(card, "strong", label);
      addText(card, "span", value);
      host.appendChild(card);
    }
    const m6 = dossier.m6_preflight_attempt;
    $("m6-status").textContent = m6?.status === "PRECONDITION_FAILED_NOT_MEASURED"
      ? `M6 metrics were not measured: the isolated preflight found ${m6.error}. No metric values were created; the failure receipt is recorded below.`
      : "No M6 proof-shape measurement is recorded for this case.";
  }

  function renderProofChunks(dossier) {
    const host = $("proof-chunks");
    host.replaceChildren();
    for (const chunk of dossier.proof_chunks) {
      const item = document.createElement("li");
      item.className = "step";
      addText(item, "strong", chunk.title);
      addText(item, "p", chunk.explanation);
      addText(item, "code", chunk.declaration);
      host.appendChild(item);
    }
  }

  function renderArithmeticDerivation(dossier) {
    const derivation = dossier.arithmetic_derivation;
    if (derivation?.status !== "EXPLANATORY_DERIVATION_BOUND_TO_KNOWN_RESULT"
      || !Array.isArray(derivation.steps) || derivation.steps.length !== 4) {
      throw new Error("The case record has no complete hash-bound arithmetic derivation.");
    }
    const host = $("arithmetic-steps");
    host.replaceChildren();
    for (const step of derivation.steps) {
      if (typeof step.title !== "string" || typeof step.explanation !== "string"
        || !Array.isArray(step.equations) || step.equations.length === 0
        || step.equations.some((equation) => typeof equation !== "string")) {
        throw new Error("An arithmetic derivation step is incomplete.");
      }
      const item = document.createElement("li");
      item.className = "math-step";
      addText(item, "strong", step.title);
      const equations = document.createElement("div");
      equations.className = "equations";
      for (const equation of step.equations) addText(equations, "code", equation);
      item.appendChild(equations);
      addText(item, "p", step.explanation);
      host.appendChild(item);
    }
  }

  function renderSolverCrossCheck(dossier) {
    const solver = window.MathCaseMultiCongruence;
    if (!solver?.computeCertificate || !solver?.verifyCertificate) throw new Error("The local multi-congruence solver did not load.");
    const certificate = solver.computeCertificate([
      { residue: "2", modulus: "6" },
      { residue: "5", modulus: "9" },
      { residue: "11", modulus: "15" },
    ]);
    const verification = solver.verifyCertificate(certificate);
    const firstMerge = certificate.steps?.[0]?.pair_certificate;
    const secondMerge = certificate.steps?.[1]?.pair_certificate;
    const checksPassed = verification.valid === true
      && Object.values(verification.checks || {}).length > 0
      && Object.values(verification.checks || {}).every(Boolean)
      && certificate.inputs?.length === 3
      && certificate.steps?.length === 2
      && String(firstMerge?.gcd_certificate?.d) === String(dossier.mathematical_structure.pairwise_gcd)
      && firstMerge?.solution_family?.least_nonnegative === "14"
      && firstMerge?.solution_family?.exact_period === "18"
      && String(secondMerge?.gcd_certificate?.d) === String(dossier.mathematical_structure.pairwise_gcd)
      && secondMerge?.solution_family?.least_nonnegative === "86"
      && secondMerge?.solution_family?.exact_period === "90"
      && certificate.solution_family?.least_nonnegative === String(dossier.mathematical_structure.least_nonnegative_residue)
      && certificate.solution_family?.exact_period === String(dossier.mathematical_structure.combined_period);
    if (!checksPassed) throw new Error("MathCase's multi-congruence certificate did not reproduce the Lean case's two merges and final family.");
    const checkCount = Object.keys(verification.checks).length;
    $("solver-check-summary").textContent = `MathCase's multi-congruence solver produced 6,9 → 14 mod 18, then 18,15 → 86 mod 90. Its separate certificate checker passed ${checkCount} checks, and the hash-bound Lean theorem proves the same family.`;
    $("solver-certificate").textContent = JSON.stringify({ certificate, verification }, null, 2);
  }

  function renderDrafts(dossier) {
    const host = $("explanation-drafts");
    host.replaceChildren();
    for (const draft of dossier.explanation_drafts) {
      const card = document.createElement("article");
      card.className = "draft";
      addText(card, "h3", `${draft.tier.replaceAll("_", " ")} · ${draft.status}`);
      addText(card, "p", draft.text);
      addText(card, "small", draft.authorship);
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
      if (value?.schema_version !== "mathcase-local-crt-review-v1" || value.dossier_sha256 !== sha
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

  function showSavedReview(record) {
    $("review-status").textContent = `Saved locally ${record.recorded_at_utc} · reviewer identity unverified · no M7 or gate effect.`;
    const history = $("review-history");
    history.replaceChildren();
    addText(history, "p", "This note is stored in this browser and bound to the exact case-record SHA-256. It does not alter the dossier bytes.", "small");
  }

  function renderReview(dossier, sha) {
    const host = $("review-rows");
    const form = $("review-form");
    host.replaceChildren();
    const allowedKeys = new Set(["STATEMENT", "FINITE_LIST_GENERALIZATION", ...dossier.proof.checked_declarations, ...dossier.explanation_drafts.map((draft) => draft.tier)]);
    const existing = readSavedReview(sha, allowedKeys);
    const rows = [
      { key: "STATEMENT", label: "The informal question matches the formal theorem" },
      { key: "FINITE_LIST_GENERALIZATION", label: "The complete-family theorem for finite lists" },
      ...dossier.proof_chunks.map((chunk) => ({ key: chunk.declaration, label: chunk.title })),
      ...dossier.explanation_drafts.map((draft) => ({ key: draft.tier, label: `${draft.tier.replaceAll("_", " ")} explanation` })),
    ];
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
        schema_version: "mathcase-local-crt-review-v1",
        dossier_sha256: sha,
        recorded_at_utc: new Date().toISOString(),
        identity_status: "UNVERIFIED_LOCAL_BROWSER_NOTE",
        items,
        gate_effect: "NONE",
        m7_effect: "NONE",
        training_effect: "NOT_AUTHORIZED",
      };
      localStorage.setItem(savedReviewKey(sha), JSON.stringify(record));
      showSavedReview(record);
    };
    if (existing) showSavedReview(existing);
    else $("review-status").textContent = "No local review note is saved for this exact case record in this browser.";
  }

  function renderDossier(dossier, sha, bytes, runRecordSha, stdoutSha, enumerationSha, generalSourceSha, generalRunSha, generalOutputSha) {
    const host = $("dossier-summary");
    host.replaceChildren();
    const fields = [
      ["Owner scope", dossier.dossier_state.m0],
      ["Direct Lean check", dossier.dossier_state.lean_typecheck],
      ["Standard M4 receipt", dossier.dossier_state.typed_m4_receipt],
      ["M6 / M7", `${dossier.dossier_state.m6} / ${dossier.dossier_state.m7}`],
      ["Unsigned record", dossier.dossier_state.m8],
      ["Gate / delivery", `${dossier.dossier_state.acceptance_gates} / ready=${dossier.dossier_state.delivery_ready}`],
    ];
    for (const [label, value] of fields) {
      const card = document.createElement("div");
      card.className = "metric";
      addText(card, "strong", label);
      addText(card, "span", value);
      host.appendChild(card);
    }
    $("dossier-digest").textContent = `Reopened exact unsigned case record · ${bytes.byteLength} bytes · SHA-256 ${sha}. Reopening does not run Lean or change a gate.`;
    const bindings = $("evidence-bindings");
    bindings.replaceChildren();
    addText(bindings, "p", `Case record SHA-256: ${sha}`);
    addText(bindings, "p", `Lean source SHA-256: ${dossier.proof.source_sha256}`);
    addText(bindings, "p", `Lean run metadata view SHA-256: ${runRecordSha}`);
    addText(bindings, "p", `Original saved run-record SHA-256 (private archive): ${ORIGINAL_RUN_RECORD_SHA256}`);
    addText(bindings, "p", `Lean stdout SHA-256: ${stdoutSha}`);
    addText(bindings, "p", `Finite enumeration output SHA-256: ${enumerationSha}`);
    addText(bindings, "p", `Finite-list Lean source SHA-256: ${generalSourceSha}`);
    addText(bindings, "p", `Finite-list Lean run-record SHA-256: ${generalRunSha}`);
    addText(bindings, "p", `Finite-list Lean output SHA-256: ${generalOutputSha}`);
    appendLink(bindings, "Exact Lean source", dossier.proof.source_path);
    appendLink(bindings, "Lean run metadata (narrative release view)", dossier.proof.run_record_path);
    appendLink(bindings, "Lean output", dossier.proof.stdout_path);
    appendLink(bindings, "Finite check output", dossier.finite_check.output_path);
    appendLink(bindings, "Reusable finite-list Lean source", dossier.finite_list_generalization.source_path);
    appendLink(bindings, "Finite-list Lean run record", dossier.finite_list_generalization.run_record_path);
    appendLink(bindings, "Finite-list Lean output", dossier.finite_list_generalization.stdout_path);
    appendLink(bindings, "Finite-list proof notes", "proofs/first-rung/evidence/generalized-crt-list-r1/README.md");
    appendLink(bindings, "Finite-list proof-script attempt history", "proofs/first-rung/evidence/generalized-crt-list-r1/attempt-history.md");
    appendLink(bindings, "Finite-check enumerator", "proofs/first-rung/evidence/three-congruence-r2/enumerate_period.py");
    appendLink(bindings, "Initial derivation", "proofs/first-rung/evidence/three-congruence-r2/initial-derivation.md");
    appendLink(bindings, "Evidence readme", "proofs/first-rung/evidence/three-congruence-r2/README.md");
    appendLink(bindings, "Evidence checksums", "proofs/first-rung/evidence/three-congruence-r2/SHA256SUMS.txt");
    appendLink(bindings, "Preserved earlier Lean failure 1", "proofs/first-rung/evidence/three-congruence-r2/attempt-01-failure.txt");
    appendLink(bindings, "Preserved earlier Lean failure 2", "proofs/first-rung/evidence/three-congruence-r2/attempt-02-failure.txt");
    const m6 = dossier.m6_preflight_attempt;
    if (m6?.status === "PRECONDITION_FAILED_NOT_MEASURED" && m6.metric_values_created === false) {
      addText(bindings, "p", `M6 was attempted but no metrics were created: ${m6.error}.`);
      addText(bindings, "p", `Preserved run receipt: ${m6.run_receipt_path} · SHA-256 ${m6.run_receipt_sha256}`);
    }
    $("dossier-json").textContent = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  }

  function validateNarrativeRunView(record) {
    if (record?.record_view !== "NARRATIVE_ONLY_RELEASE_VIEW"
      || record.original_record_sha256 !== ORIGINAL_RUN_RECORD_SHA256) {
      throw new Error("The Lean metadata must be the declared narrative-only release view of the preserved saved record.");
    }
  }

  function validateFiniteListRunRecord(record, expected, sourceSha, outputSha) {
    const expectedDeclarations = Array.isArray(expected?.checked_declarations) ? expected.checked_declarations : null;
    const expectedAxioms = Array.isArray(expected?.observed_axioms) ? expected.observed_axioms : null;
    const declarationsMatch = expectedDeclarations !== null && Array.isArray(record?.theorems)
      && record.theorems.length === expectedDeclarations.length
      && record.theorems.every((name, index) => name === expectedDeclarations[index]);
    const axiomsMatch = expectedAxioms !== null && Array.isArray(record?.observed_axioms)
      && JSON.stringify(record.observed_axioms) === JSON.stringify(expectedAxioms);
    if (record?.schema_version !== "mathcase-local-lean-proof-check-v1"
      || record.run_id !== "finite-generalized-crt-list-20261027-r1"
      || record.verification_kind !== "DIRECT_LOCAL_LEAN_KERNEL_CHECK_MANUALLY_AUTHORED_KNOWN_RESULT"
      || record.result !== "PASS" || record.exit_code !== 0
      || record.source_sha256 !== sourceSha || record.lean_output_sha256 !== outputSha
      || record.sorryAx_present !== expected.sorryAx_observed || record.sorryAx_present !== false
      || record.proof_origin !== expected.proof_origin
      || record.independent_review !== expected.independent_review
      || record.metrics !== expected.metrics
      || record.official_m4_receipt !== expected.m4
      || record.m6 !== expected.m6 || record.m7 !== "NOT_PERFORMED" || record.m8 !== "NOT_PERFORMED"
      || record.gate_promotion !== false
      || record.provider_calls !== 0 || record.provider_cost_usd !== 0
      || record.training !== false || record.public_export !== false
      || record.queue_or_dossier_mutation !== "NONE"
      || !axiomsMatch || !declarationsMatch) {
      throw new Error("The reopened finite-list Lean run record does not match its exact identity or declared limits.");
    }
  }

  async function reopen() {
    setStatus("Reopening the case record and checking every linked digest…", "");
    const dossierBytes = await readBytes(DOSSIER_PATH);
    const dossierSha = await sha256(dossierBytes);
    if (dossierSha !== EXPECTED_DOSSIER_SHA256) throw new Error("The case-record bytes do not match the pinned SHA-256.");
    const dossier = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(dossierBytes));
    if (dossier?.schema_version !== "mathcase-formal-proof-companion-dossier-v1"
      || dossier.companion_id !== "three-congruence-example-formal-companion"
      || dossier.revision !== 5 || dossier.case_id !== "three-congruence-compatible-noncoprime"
      || dossier.m6_preflight_attempt?.status !== "PRECONDITION_FAILED_NOT_MEASURED"
      || dossier.m6_preflight_attempt.metric_values_created !== false
      || dossier.novelty !== "KNOWN_RESULT"
      || dossier.proof?.source_path !== "proofs/first-rung/MathCaseThreeCongruence.lean"
      || dossier.proof?.checked_declarations?.length !== 4
      || dossier.finite_list_generalization?.status !== "PASSED_DIRECT_LOCAL_LEAN_CHECK"
      || dossier.finite_list_generalization?.checked_declarations?.length !== 3
      || dossier.finite_list_generalization?.independent_review !== "PENDING"
      || dossier.finite_list_generalization?.metrics !== "NOT_MEASURED"
      || dossier.dossier_state?.acceptance_gates !== "UNCHANGED") throw new Error("The case record identity or evidence boundary is unsupported.");

    const [sourceBytes, runBytes, stdoutBytes, enumerationBytes, generalSourceBytes, generalRunBytes, generalOutputBytes] = await Promise.all([
      readBytes(`/${dossier.proof.source_path}`),
      readBytes(`/${dossier.proof.run_record_path}`),
      readBytes(`/${dossier.proof.stdout_path}`),
      readBytes(`/${dossier.finite_check.output_path}`),
      readBytes(`/${dossier.finite_list_generalization.source_path}`),
      readBytes(`/${dossier.finite_list_generalization.run_record_path}`),
      readBytes(`/${dossier.finite_list_generalization.stdout_path}`),
    ]);
    const [sourceSha, runRecordSha, stdoutSha, enumerationSha, generalSourceSha, generalRunSha, generalOutputSha] = await Promise.all([
      sha256(sourceBytes), sha256(runBytes), sha256(stdoutBytes), sha256(enumerationBytes),
      sha256(generalSourceBytes), sha256(generalRunBytes), sha256(generalOutputBytes),
    ]);
    if (sourceSha !== dossier.proof.source_sha256 || runRecordSha !== dossier.proof.run_record_sha256
      || stdoutSha !== dossier.proof.stdout_sha256 || enumerationSha !== dossier.finite_check.output_sha256) {
      throw new Error("A linked proof or finite-check file differs from the case record's exact digest.");
    }
    if (generalSourceSha !== dossier.finite_list_generalization.source_sha256
      || generalRunSha !== dossier.finite_list_generalization.run_record_sha256
      || generalOutputSha !== dossier.finite_list_generalization.stdout_sha256) {
      throw new Error("A finite-list proof file differs from the exact digest in the case record.");
    }
    const runRecord = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(runBytes));
    validateNarrativeRunView(runRecord);
    const stdoutText = new TextDecoder("utf-8", { fatal: true }).decode(stdoutBytes);
    const enumerationText = new TextDecoder("utf-8", { fatal: true }).decode(enumerationBytes);
    const generalSourceText = new TextDecoder("utf-8", { fatal: true }).decode(generalSourceBytes);
    const generalOutputText = new TextDecoder("utf-8", { fatal: true }).decode(generalOutputBytes);
    const generalRunRecord = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(generalRunBytes));
    if (runRecord?.schema_version !== "mathcase-local-lean-formalization-v1"
      || runRecord.run_id !== "three-congruence-compatible-noncoprime-2026-10-27-lean-formalization-r2"
      || runRecord.source_sha256 !== sourceSha || runRecord.stdout_sha256 !== stdoutSha
      || runRecord.exit_code !== 0 || runRecord.sorryAx_observed !== false
      || runRecord.verification_status !== "LOCAL_LEAN_TYPECHECK_KNOWN_RESULT_CHUNKED"
      || runRecord.independent_review !== "PENDING"
      || runRecord.standard_m4_receipt !== "NOT_CREATED"
      || runRecord.m6 !== "NOT_PERFORMED" || runRecord.m7 !== "NOT_PERFORMED" || runRecord.m8 !== "NOT_PERFORMED"
      || runRecord.gate_promotion !== false || runRecord.provider_calls !== 0 || runRecord.provider_cost_usd !== 0
      || runRecord.axiom_output?.join("|") !== dossier.proof.observed_axioms.join("|")
      || !Array.isArray(runRecord.checked_declarations)
      || runRecord.checked_declarations.join("|") !== dossier.proof.checked_declarations.join("|")) {
      throw new Error("The reopened Lean run record does not match the case identity or declared limits.");
    }
    if (!stdoutText.includes("threeCongruenceExample_all_solutions") || stdoutText.includes("sorryAx")
      || !enumerationText.includes("period=90") || !enumerationText.includes("solutions_in_one_period=[86]")) {
      throw new Error("The saved Lean output or full-period check does not confirm the recorded result.");
    }
    validateFiniteListRunRecord(generalRunRecord, dossier.finite_list_generalization, generalSourceSha, generalOutputSha);
    if (!generalSourceText.includes("theorem holds_iff_complete_family")
      || !generalSourceText.includes("theorem threeSharedFactorExample_allSolutions")
      || dossier.finite_list_generalization.checked_declarations.some((name) => !generalOutputText.includes(name))
      || generalOutputText.includes("sorryAx")) {
      throw new Error("The finite-list source or Lean output does not confirm every recorded theorem.");
    }
    const sourceText = new TextDecoder("utf-8", { fatal: true }).decode(sourceBytes);
    if (dossier.proof.checked_declarations.some((name) => !sourceText.includes(`theorem ${name}`))) {
      throw new Error("The exact source no longer contains every declaration claimed by the case record.");
    }

    $("answer-summary").hidden = false;
    $("informal-statement").textContent = dossier.problem.informal_question;
    $("formal-statement").textContent = dossier.problem.formal_statement_lean;
    $("axiom-summary").textContent = `Lean ${runRecord.lean_toolchain || "4.33.1"} exited 0. The exact output reports ${runRecord.axiom_output.join(", ")} and no sorryAx. This is a direct local kernel check, not a standard MathCase M4 receipt.`;
    $("proof-source").textContent = sourceText;
    $("lean-output").textContent = stdoutText;
    $("generalization-statement").textContent = dossier.finite_list_generalization.formal_statement_lean;
    $("generalization-status").textContent = `Lean ${generalRunRecord.lean_version} accepted ${dossier.finite_list_generalization.checked_declarations.length} reusable finite-list declarations at the pinned Mathlib revision. Observed axioms: ${generalRunRecord.observed_axioms.join(", ")}; no sorryAx. Metrics and independent review remain pending.`;
    $("generalization-source").textContent = generalSourceText;
    $("generalization-output").textContent = generalOutputText;
    $("finite-check-summary").textContent = `The saved local enumeration checked every residue from 0 through 89 and found one match, 86. Its hash matches the dossier. This finite check corroborates the representative; Lean proves the infinite family.`;
    $("finite-check-output").textContent = enumerationText;
    renderMetrics(dossier);
    renderArithmeticDerivation(dossier);
    renderProofChunks(dossier);
    renderSolverCrossCheck(dossier);
    renderDrafts(dossier);
    renderReview(dossier, dossierSha);
    renderDossier(dossier, dossierSha, dossierBytes, runRecordSha, stdoutSha, enumerationSha, generalSourceSha, generalRunSha, generalOutputSha);
    reopenedBytes = dossierBytes;
    reopenedDossierSha = dossierSha;
    $("download-dossier").disabled = false;
    $("proof-content").hidden = false;
    setStatus(`Exact case record reopened · ${dossier.proof.checked_declarations.length} concrete and ${dossier.finite_list_generalization.checked_declarations.length} finite-list Lean declarations plus one-period enumeration digest verified.`, "pass");
  }

  function fail(error) {
    $("proof-content").hidden = true;
    $("download-dossier").disabled = true;
    setStatus(String(error && error.message || error), "fail");
  }

  function downloadDossier() {
    if (!reopenedBytes || !reopenedDossierSha) return;
    const url = URL.createObjectURL(new Blob([reopenedBytes], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `mathcase-${reopenedDossierSha}.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  }

  $("reopen-dossier").addEventListener("click", () => { void reopen().catch(fail); });
  $("download-dossier").addEventListener("click", downloadDossier);
  void reopen().catch(fail);
})();

(() => {
  "use strict";

  const DOSSIER_PATH = "two-congruence-proof-companion-dossier.json";
  const EXPECTED = Object.freeze({
    dossierSha256: "e70cd69a25d8adae498e83a8d8f8c987b2b0fec083ca100dedabbbe8a22bf017",
    originalDossierSha256: "1abe4af1ff03f2911660ca0e766a7ae8c12687207732a54ebe7e6b30391c90bd",
    parentCaseId: "two-congruence-example",
    parentDossierPath: "proofs/first-rung/evidence/two-congruence-parent-r1/parent-dossier.json",
    parentDossierSha256: "620eb0c9b8014090559494b4488f6e14360c4433d8224b1c7c2e220938ffdf6c",
    parentDossierViewSha256: "02b0ac54c69a84dd35206d5265362863e85d76b47e507d6083770abbcdc2528c",
    parentArtifactPath: "proofs/first-rung/evidence/two-congruence-parent-r1/parent-arithmetic-artifact.json",
    parentArtifactSha256: "2dc3dfd9bd0fbfc4a6b9ea92464674f7fa4cf1e03a16aaf2779aabe64fa8f157",
    sourcePath: "proofs/first-rung/MathCaseTwoCongruence.lean",
    sourceSha256: "376587e4ac73de7a5eadb9264ca01fdbd68af7e4bdb00eaa7f5f55c1462cc54b",
    metricsPath: "proofs/first-rung/evidence/two-congruence-m6-r3/metrics-receipt.json",
    metricsSha256: "64377cc117167f96008c85443f24e54409b5ac2f199cfe03ee1e76c037a02ab6",
    runPath: "proofs/first-rung/evidence/two-congruence-m6-r3/run-receipt.json",
    runSha256: "1578f889355fbe4bac64878f96ec54ae33ccf2c2346cad5ad300e4892905e319",
    preflightPath: "proofs/first-rung/evidence/two-congruence-m6-r3/lean-version-preflight.json",
    preflightSha256: "726fcd8bdf5caa6e8c90263b46deba2ec0d78d7e102b4a2194e5b9c632170b77",
    preflightToolchain: "Lean 4.33.1",
    snapshotPath: "proofs/first-rung/evidence/two-congruence-m6-r3/snapshot/snapshot-manifest.json",
    snapshotSha256: "ee29ea51b9d6e088ed8f60f4d724e179c57ca36bebd3d203f2b90255115f4647",
    stdoutPath: "proofs/first-rung/evidence/two-congruence-m6-r3/stdout.bin",
    stderrPath: "proofs/first-rung/evidence/two-congruence-m6-r3/stderr.bin",
    axioms: ["propext", "Quot.sound"],
    familySourcePath: "proofs/first-rung/MathCaseCongruenceFamily.lean",
    familySourceSha256: "8f8b32333351236935cbb548f4daaf6bcae1c63e25d66c248fcf131393e510a1",
    familyPassAttemptPath: "proofs/first-rung/evidence/congruence-family-r2/attempt.json",
    familyPassAttemptSha256: "3b6d433b667135bb957ebb5fe58c6d3c2af0c37055d6275f2b8767ce6039d61e",
    familyPassOutputPath: "proofs/first-rung/evidence/congruence-family-r2/lean-output.txt",
    familyPassOutputSha256: "d20927a80a6bac9ca948ffdd1604f8025b6e75230facd8e97931dbb98bb23353",
    familyFailAttemptPath: "proofs/first-rung/evidence/congruence-family-r1/attempt.json",
    familyFailAttemptSha256: "0ac9702e1dc2021cfc2b49fa4236cb2a77c2451dc7e0734e7320bce8ecae5b78",
    familyFailSourcePath: "proofs/first-rung/evidence/congruence-family-r1/source.lean",
    familyFailSourceSha256: "b734c3e220096b9af9b9534505e576127601279539216700869b92e5c2990768",
    familyFailOutputPath: "proofs/first-rung/evidence/congruence-family-r1/lean-output.txt",
    familyFailOutputSha256: "32dca652dd4db34dbd501a61c2f4991db1c7af0ef59fdd4a1a0fbec2d6d03c14",
    generalizedCRTSourcePath: "proofs/first-rung/MathCaseGeneralizedCRT.lean",
    generalizedCRTSourceSha256: "d71846002e1885e5b102d930889da9cbd6b51e8467af7f6e4fc0b242d1dadc05",
    generalizedCRTPassAttemptPath: "proofs/first-rung/evidence/generalized-crt-r8/attempt.json",
    generalizedCRTPassAttemptSha256: "219b7bb8073aee9d411fe172154e31f8c3fa8eb6d848eff4dc46bb513e782851",
    generalizedCRTPassOutputPath: "proofs/first-rung/evidence/generalized-crt-r8/lean-output.txt",
    generalizedCRTPassOutputSha256: "c0a094f215822e8ed585b24f4fee09cf0ee38ba3136a7ef048ce0a8efa683e76",
    generalizedCRTFailAttemptPath: "proofs/first-rung/evidence/generalized-crt-r1/attempt.json",
    generalizedCRTFailAttemptSha256: "ebf9486382aa19e4f884df4177c80dca4ef545caebf18ca937d4cff8b21dce68",
    generalizedCRTFailOutputPath: "proofs/first-rung/evidence/generalized-crt-r1/lean-output.txt",
    generalizedCRTFailOutputSha256: "4043cc038bfaad189f6657d871a1d8dceeef4d76afc9fcb7ddf77933fa1081c3",
    attempts: [
      {
        attempt: "two-congruence-m6-r1",
        status: "FAILED_PREFLIGHT",
        run_receipt_path: "proofs/first-rung/evidence/two-congruence-m6-r1/run-receipt.json",
        run_receipt_sha256: "d3153697168fc768f6fc456b3cf8104611db2277183a0e5886745ff15785beda",
        preflight_path: "proofs/first-rung/evidence/two-congruence-m6-r1/lean-version-preflight.json",
        preflight_sha256: "546f8feaa8473c30659fbaec2ebbe9534a436e17fc18f80ecb59fdc29197c796",
        source_sha256: "3b068e10c5d76c8dbb6f3d6825cce9bbf3ed79039fc8f90e93fc5b73fba4ee72",
      },
      {
        attempt: "two-congruence-m6-r2",
        status: "EXECUTED_FAIL_OR_INCOMPLETE",
        run_receipt_path: "proofs/first-rung/evidence/two-congruence-m6-r2/run-receipt.json",
        run_receipt_sha256: "910ddac407cd072176cbf7ed05647bbb62bcdf83b3ced360b97ee6fbf25a806d",
        preflight_path: "proofs/first-rung/evidence/two-congruence-m6-r2/lean-version-preflight.json",
        preflight_sha256: "4edf15210da3eb2e801ea22e5a08f9a0f0c11e73099ef1b491feaf5d136547ba",
        source_sha256: "3b068e10c5d76c8dbb6f3d6825cce9bbf3ed79039fc8f90e93fc5b73fba4ee72",
      },
    ],
    tiers: ["HIGH_SCHOOL", "ASSOCIATE", "BACHELOR", "MASTER", "DOCTORATE"],
  });
  const $ = (id) => document.getElementById(id);

  async function digest(bytes) {
    const hash = await crypto.subtle.digest("SHA-256", bytes);
    return [...new Uint8Array(hash)].map((value) => value.toString(16).padStart(2, "0")).join("");
  }

  async function readBytes(path) {
    const response = await fetch(path, { cache: "no-store", credentials: "same-origin" });
    if (!response.ok) throw new Error(`Could not reopen ${path} (HTTP ${response.status}).`);
    return new Uint8Array(await response.arrayBuffer());
  }

  async function readJson(path) {
    const bytes = await readBytes(path);
    return { bytes, value: JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)) };
  }

  function status(message, state) {
    const node = $("proof-status");
    node.textContent = message;
    node.dataset.state = state;
  }

  function addText(parent, tag, text, className) {
    const node = document.createElement(tag);
    node.textContent = String(text);
    if (className) node.className = className;
    parent.appendChild(node);
    return node;
  }

  function positiveBigIntMod(value, modulus) {
    if (modulus <= 0n) return -1n;
    return ((value % modulus) + modulus) % modulus;
  }

  function gcdBigInt(left, right) {
    let a = left < 0n ? -left : left;
    let b = right < 0n ? -right : right;
    while (b !== 0n) [a, b] = [b, a % b];
    return a;
  }

  function verifyParentNarrativeView(record, transportSha, expectedTransportSha) {
    if (transportSha !== EXPECTED.parentDossierViewSha256
      || expectedTransportSha !== EXPECTED.parentDossierViewSha256
      || record?.record_view !== "NARRATIVE_ONLY_RELEASE_VIEW"
      || record.original_record_sha256 !== EXPECTED.parentDossierSha256) {
      throw new Error("The parent metadata view transport or original saved identity does not match.");
    }
    return record.original_record_sha256;
  }

  function verifyDossierShape(dossier) {
    if (!dossier || dossier.schema_version !== "mathcase-formal-proof-companion-dossier-v1"
      || dossier.companion_id !== "two-congruence-example-formal-companion"
      || dossier.revision !== 8
      || dossier.record_view !== "NARRATIVE_ONLY_RELEASE_VIEW"
      || dossier.original_record_sha256 !== EXPECTED.originalDossierSha256
      || dossier.parent_arithmetic_case?.m8_dossier_view_sha256 !== EXPECTED.parentDossierViewSha256 || dossier.case_id !== EXPECTED.parentCaseId
      || dossier.formal_statement_lean !== "(x % 6 = 1 ∧ x % 9 = 4) ↔ ∃ k : Int, x = 13 + 18 * k"
      || dossier.proof?.source_path !== EXPECTED.sourcePath
      || dossier.proof?.status !== "PINNED_LEAN_EXECUTION_PASSED"
      || dossier.proof?.source_sha256 !== EXPECTED.sourceSha256
      || dossier.proof?.lean_toolchain !== "leanprover/lean4:v4.33.1"
      || dossier.proof?.metrics_receipt_path !== EXPECTED.metricsPath
      || dossier.proof?.metrics_receipt_sha256 !== EXPECTED.metricsSha256
      || dossier.proof?.run_receipt_path !== EXPECTED.runPath
      || dossier.proof?.run_receipt_sha256 !== EXPECTED.runSha256
      || dossier.proof?.preflight_receipt_path !== EXPECTED.preflightPath
      || dossier.proof?.preflight_receipt_sha256 !== EXPECTED.preflightSha256
      || dossier.proof?.snapshot_manifest_path !== EXPECTED.snapshotPath
      || dossier.proof?.snapshot_manifest_sha256 !== EXPECTED.snapshotSha256
      || dossier.proof?.sorryAx_observed !== false
      || JSON.stringify(dossier.proof?.observed_axioms) !== JSON.stringify(EXPECTED.axioms)
      || dossier.dossier_state?.m0 !== "UNASSESSED"
      || dossier.dossier_state?.m4_typed_receipt !== "NOT_ISSUED"
      || dossier.dossier_state?.m7 !== "DRAFT_ONLY_NOT_ACCEPTED"
      || dossier.dossier_state?.gate_effect !== "NONE"
      || dossier.dossier_state?.provider_calls !== 0
      || dossier.dossier_state?.training_authorized !== false
      || dossier.dossier_state?.public_export_authorized !== false
      || dossier.parent_arithmetic_case?.case_id !== EXPECTED.parentCaseId
      || dossier.parent_arithmetic_case?.m8_dossier_sha256 !== "620eb0c9b8014090559494b4488f6e14360c4433d8224b1c7c2e220938ffdf6c"
      || dossier.parent_arithmetic_case?.m8_dossier_path !== EXPECTED.parentDossierPath
      || dossier.parent_arithmetic_case?.checked_arithmetic_artifact_sha256 !== EXPECTED.parentArtifactSha256
      || dossier.parent_arithmetic_case?.checked_arithmetic_artifact_path !== EXPECTED.parentArtifactPath
      || dossier.review?.status !== "NOT_REVIEWED"
      || dossier.review?.gate_effect !== "NONE"
      || dossier.review?.m7_effect !== "NONE"
      || dossier.review?.training_effect !== "NONE"
      || dossier.general_family_proof?.status !== "PASSED_LOCAL_LEAN_CHECK"
      || dossier.general_family_proof?.result_class !== "KNOWN_MATH_FORMALIZATION"
      || dossier.general_family_proof?.theorem !== "twoCongruences_allSolutions_fromSeed"
      || dossier.general_family_proof?.formal_statement !== "(x ≡ r₁ [ZMOD m] ∧ x ≡ r₂ [ZMOD n]) ↔ ∃ k : Int, x = x₀ + m.lcm n * k"
      || dossier.general_family_proof?.application_to_pinned_case?.all_solutions !== "13 + 18*k"
      || dossier.general_family_proof?.application_to_pinned_case?.gcd !== "3"
      || dossier.general_family_proof?.application_to_pinned_case?.residue_difference !== "3"
      || dossier.general_family_proof?.application_to_pinned_case?.bezout_witness?.x !== "-1"
      || dossier.general_family_proof?.application_to_pinned_case?.bezout_witness?.y !== "1"
      || dossier.general_family_proof?.application_to_pinned_case?.raw_common_solution !== "-5"
      || dossier.general_family_proof?.application_to_pinned_case?.normalization_step !== "-5 + 18 = 13"
      || dossier.general_family_proof?.application_to_pinned_case?.normalization_step !== "-5 + 18 = 13"
      || dossier.general_family_proof?.source_path !== EXPECTED.familySourcePath
      || dossier.general_family_proof?.source_sha256 !== EXPECTED.familySourceSha256
      || dossier.general_family_proof?.passing_attempt?.attempt_path !== EXPECTED.familyPassAttemptPath
      || dossier.general_family_proof?.passing_attempt?.attempt_sha256 !== EXPECTED.familyPassAttemptSha256
      || dossier.general_family_proof?.passing_attempt?.output_path !== EXPECTED.familyPassOutputPath
      || dossier.general_family_proof?.passing_attempt?.output_sha256 !== EXPECTED.familyPassOutputSha256
      || dossier.general_family_proof?.passing_attempt?.exit_code !== 0
      || dossier.general_family_proof?.preserved_failed_attempt?.attempt_path !== EXPECTED.familyFailAttemptPath
      || dossier.general_family_proof?.preserved_failed_attempt?.attempt_sha256 !== EXPECTED.familyFailAttemptSha256
      || dossier.general_family_proof?.preserved_failed_attempt?.source_path !== EXPECTED.familyFailSourcePath
      || dossier.general_family_proof?.preserved_failed_attempt?.source_sha256 !== EXPECTED.familyFailSourceSha256
      || dossier.general_family_proof?.preserved_failed_attempt?.output_path !== EXPECTED.familyFailOutputPath
      || dossier.general_family_proof?.preserved_failed_attempt?.output_sha256 !== EXPECTED.familyFailOutputSha256
      || dossier.general_family_proof?.preserved_failed_attempt?.exit_code !== 1
      || dossier.general_family_proof?.gate_effect !== "NONE"
      || dossier.general_family_proof?.provider_calls !== 0
      || dossier.general_family_proof?.training_use !== false
      || dossier.general_family_proof?.sorryAx_observed !== false
      || JSON.stringify(dossier.general_family_proof?.observed_axioms) !== JSON.stringify(EXPECTED.axioms)
      || dossier.generalized_crt_proof?.status !== "PASSED_LOCAL_LEAN_CHECK"
      || dossier.generalized_crt_proof?.result_class !== "KNOWN_MATH_FORMALIZATION"
      || dossier.generalized_crt_proof?.source_path !== EXPECTED.generalizedCRTSourcePath
      || dossier.generalized_crt_proof?.source_sha256 !== EXPECTED.generalizedCRTSourceSha256
      || !dossier.generalized_crt_proof?.theorems?.includes("generalizedCRT_exists_iff_gcd_int")
      || JSON.stringify(dossier.generalized_crt_proof?.integer_criterion_observed_axioms) !== JSON.stringify(["propext", "Quot.sound"])
      || dossier.generalized_crt_proof?.integer_criterion_sorryAx_observed !== false
      || !dossier.generalized_crt_proof?.theorems?.includes("generalizedCRT_integer_solution_family")
      || JSON.stringify(dossier.generalized_crt_proof?.integer_solution_family_observed_axioms) !== JSON.stringify(["propext", "Quot.sound"])
      || dossier.generalized_crt_proof?.integer_solution_family_sorryAx_observed !== false
      || !dossier.generalized_crt_proof?.theorems?.includes("twoCongruenceExample_integer_solution_family")
      || dossier.generalized_crt_proof?.concrete_integer_solution_family_formal_statement !== "∀ x : Int, (Int.ModEq 6 x 1 ∧ Int.ModEq 9 x 4) ↔ ∃ k : Int, x = 13 + 18 * k"
      || JSON.stringify(dossier.generalized_crt_proof?.concrete_integer_solution_family_observed_axioms) !== JSON.stringify(["propext", "Quot.sound"])
      || dossier.generalized_crt_proof?.concrete_integer_solution_family_sorryAx_observed !== false
      || dossier.generalized_crt_proof?.passing_attempt?.attempt_path !== EXPECTED.generalizedCRTPassAttemptPath
      || dossier.generalized_crt_proof?.passing_attempt?.attempt_sha256 !== EXPECTED.generalizedCRTPassAttemptSha256
      || dossier.generalized_crt_proof?.passing_attempt?.output_path !== EXPECTED.generalizedCRTPassOutputPath
      || dossier.generalized_crt_proof?.passing_attempt?.output_sha256 !== EXPECTED.generalizedCRTPassOutputSha256
      || dossier.generalized_crt_proof?.preserved_failed_attempt?.attempt_path !== EXPECTED.generalizedCRTFailAttemptPath
      || dossier.generalized_crt_proof?.preserved_failed_attempt?.attempt_sha256 !== EXPECTED.generalizedCRTFailAttemptSha256
      || dossier.generalized_crt_proof?.preserved_failed_attempt?.output_path !== EXPECTED.generalizedCRTFailOutputPath
      || dossier.generalized_crt_proof?.preserved_failed_attempt?.output_sha256 !== EXPECTED.generalizedCRTFailOutputSha256
      || !Array.isArray(dossier.generalized_crt_proof?.recent_failed_attempts)
      || dossier.generalized_crt_proof.recent_failed_attempts.length !== 2
      || dossier.generalized_crt_proof?.sorryAx_observed !== false
      || JSON.stringify(dossier.generalized_crt_proof?.observed_axioms) !== JSON.stringify(["propext", "Classical.choice", "Quot.sound"])
      || dossier.generalized_crt_proof?.gate_effect !== "NONE"
      || dossier.generalized_crt_proof?.provider_calls !== 0
      || dossier.generalized_crt_proof?.training_use !== false
      || !Array.isArray(dossier.explanation_drafts) || dossier.explanation_drafts.length !== 5
      || dossier.explanation_drafts.some((draft, index) => draft?.tier !== EXPECTED.tiers[index]
        || draft.status !== "DRAFT_ONLY" || typeof draft.text !== "string" || !draft.text.trim())
      || !Array.isArray(dossier.preserved_m6_attempts) || dossier.preserved_m6_attempts.length !== EXPECTED.attempts.length
      || dossier.preserved_m6_attempts.some((attempt, index) => {
        const expected = EXPECTED.attempts[index];
        return !attempt || Object.entries(expected).some(([key, value]) => attempt[key] !== value)
          || typeof attempt.summary !== "string" || !attempt.summary.trim();
      })) {
      throw new Error("The proof companion dossier has an unsupported shape.");
    }
  }

  async function reopen() {
    $("proof-content").hidden = true;
    $("answer-summary").hidden = true;
    $("claim-boundary").hidden = true;
    $("download-dossier").disabled = true;
    status("Reopening the exact dossier, proof source, and pinned Lean receipts…", "pending");
    const route = new URLSearchParams(window.location.search);
    if (route.get("case_id") !== EXPECTED.parentCaseId
      || route.get("artifact_sha256") !== EXPECTED.parentArtifactSha256) {
      throw new Error("Open this companion from the matching two-congruence case and exact arithmetic artifact.");
    }
    const dossierRecord = await readJson(DOSSIER_PATH);
    const dossierSha = await digest(dossierRecord.bytes);
    if (dossierSha !== EXPECTED.dossierSha256) throw new Error("The proof companion dossier bytes differ from the pinned local record.");
    const dossier = dossierRecord.value;
    verifyDossierShape(dossier);

    const proof = dossier.proof;
    const [sourceBytes, metricsRecord, runRecord, preflightRecord, snapshotRecord, stdoutBytes, stderrBytes, oldRuns] = await Promise.all([
      readBytes("/" + proof.source_path),
      readJson("/" + proof.metrics_receipt_path),
      readJson("/" + proof.run_receipt_path),
      readJson("/" + proof.preflight_receipt_path),
      readJson("/" + proof.snapshot_manifest_path),
      readBytes("/" + EXPECTED.stdoutPath),
      readBytes("/" + EXPECTED.stderrPath),
      Promise.all(EXPECTED.attempts.map(async (expected, index) => {
        const attempt = dossier.preserved_m6_attempts[index];
        const [oldRunRecord, preflightRecord] = await Promise.all([
          readJson("/" + expected.run_receipt_path),
          readJson("/" + expected.preflight_path),
        ]);
        return {
          attempt,
          oldRunRecord,
          preflightRecord,
          oldRunSha: await digest(oldRunRecord.bytes),
          preflightSha: await digest(preflightRecord.bytes),
        };
      })),
    ]);
    const familyProof = dossier.general_family_proof;
    const [familySourceBytes, familyPassAttemptRecord, familyPassOutputBytes, familyFailAttemptRecord,
      familyFailSourceBytes, familyFailOutputBytes, parentDossierRecord, parentArtifactRecord] = await Promise.all([
      readBytes("/" + familyProof.source_path),
      readJson("/" + familyProof.passing_attempt.attempt_path),
      readBytes("/" + familyProof.passing_attempt.output_path),
      readJson("/" + familyProof.preserved_failed_attempt.attempt_path),
      readBytes("/" + familyProof.preserved_failed_attempt.source_path),
      readBytes("/" + familyProof.preserved_failed_attempt.output_path),
      readJson("/" + dossier.parent_arithmetic_case.m8_dossier_path),
      readJson("/" + dossier.parent_arithmetic_case.checked_arithmetic_artifact_path),
    ]);
    const generalizedCRT = dossier.generalized_crt_proof;
    const [generalizedCRTSourceBytes, generalizedCRTPassAttemptRecord, generalizedCRTPassOutputBytes,
      generalizedCRTFailAttemptRecord, generalizedCRTFailOutputBytes, generalizedCRTRecentFailures] = await Promise.all([
      readBytes("/" + generalizedCRT.source_path),
      readJson("/" + generalizedCRT.passing_attempt.attempt_path),
      readBytes("/" + generalizedCRT.passing_attempt.output_path),
      readJson("/" + generalizedCRT.preserved_failed_attempt.attempt_path),
      readBytes("/" + generalizedCRT.preserved_failed_attempt.output_path),
      Promise.all(generalizedCRT.recent_failed_attempts.map(async (attempt) => {
        const [attemptRecord, sourceBytes, outputBytes] = await Promise.all([
          readJson("/" + attempt.attempt_path),
          readBytes("/" + attempt.source_path),
          readBytes("/" + attempt.output_path),
        ]);
        return {
          attempt,
          attemptRecord,
          attemptRecordSha: await digest(attemptRecord.bytes),
          sourceSha: await digest(sourceBytes),
          outputSha: await digest(outputBytes),
          output: new TextDecoder("utf-8", { fatal: true }).decode(outputBytes),
        };
      })),
    ]);
    const sourceSha = await digest(sourceBytes);
    const metricsSha = await digest(metricsRecord.bytes);
    const runSha = await digest(runRecord.bytes);
    const preflightSha = await digest(preflightRecord.bytes);
    const snapshotSha = await digest(snapshotRecord.bytes);
    const stdoutSha = await digest(stdoutBytes);
    const stderrSha = await digest(stderrBytes);
    const metrics = metricsRecord.value;
    const run = runRecord.value;
    const snapshot = snapshotRecord.value;
    const stdout = new TextDecoder("utf-8", { fatal: true }).decode(stdoutBytes);
    const stderr = new TextDecoder("utf-8", { fatal: true }).decode(stderrBytes);
    const familyPassOutput = new TextDecoder("utf-8", { fatal: true }).decode(familyPassOutputBytes);
    const familyFailOutput = new TextDecoder("utf-8", { fatal: true }).decode(familyFailOutputBytes);
    const familySourceSha = await digest(familySourceBytes);
    const familyPassAttemptSha = await digest(familyPassAttemptRecord.bytes);
    const familyPassOutputSha = await digest(familyPassOutputBytes);
    const familyFailAttemptSha = await digest(familyFailAttemptRecord.bytes);
    const familyFailSourceSha = await digest(familyFailSourceBytes);
    const familyFailOutputSha = await digest(familyFailOutputBytes);
    const generalizedCRTSourceSha = await digest(generalizedCRTSourceBytes);
    const generalizedCRTPassAttemptSha = await digest(generalizedCRTPassAttemptRecord.bytes);
    const generalizedCRTPassOutputSha = await digest(generalizedCRTPassOutputBytes);
    const generalizedCRTFailAttemptSha = await digest(generalizedCRTFailAttemptRecord.bytes);
    const generalizedCRTFailOutputSha = await digest(generalizedCRTFailOutputBytes);
    const generalizedCRTPassOutput = new TextDecoder("utf-8", { fatal: true }).decode(generalizedCRTPassOutputBytes);
    const generalizedCRTFailOutput = new TextDecoder("utf-8", { fatal: true }).decode(generalizedCRTFailOutputBytes);
    const generalizedCRTPassAttempt = generalizedCRTPassAttemptRecord.value;
    const generalizedCRTFailAttempt = generalizedCRTFailAttemptRecord.value;
    const parentDossierViewSha = await digest(parentDossierRecord.bytes);
    const parentDossierSha = verifyParentNarrativeView(parentDossierRecord.value, parentDossierViewSha, dossier.parent_arithmetic_case.m8_dossier_view_sha256);
    const parentArtifactSha = await digest(parentArtifactRecord.bytes);
    const parentArtifact = parentArtifactRecord.value;
    const parentCertificate = parentArtifact.record?.certificate;
    const parentEquation = parentCertificate?.linear_equation_certificate;
    const caseApplication = familyProof.application_to_pinned_case;
    const parentModulus1 = BigInt(parentCertificate?.inputs?.modulus1 ?? 0);
    const parentModulus2 = BigInt(parentCertificate?.inputs?.modulus2 ?? 0);
    const parentGcd = BigInt(parentCertificate?.gcd_certificate?.d ?? 0);
    const parentBezoutX = BigInt(parentCertificate?.gcd_certificate?.x ?? 0);
    const parentBezoutY = BigInt(parentCertificate?.gcd_certificate?.y ?? 0);
    const parentDifference = BigInt(parentCertificate?.residue_difference ?? 0);
    const parentRawSolution = BigInt(parentCertificate?.inputs?.residue1 ?? 0) + parentModulus1 * parentBezoutX;
    const parentPeriod = parentGcd > 0n ? (parentModulus1 / parentGcd) * parentModulus2 : 0n;
    const parentNormalizedSolution = parentPeriod > 0n
      ? positiveBigIntMod(parentRawSolution, parentPeriod) : -1n;
    const familyPassAttempt = familyPassAttemptRecord.value;
    const familyFailAttempt = familyFailAttemptRecord.value;
    const axioms = metrics.axiom_observations?.[proof.theorem];
    const checks = {
      source: sourceSha === proof.source_sha256 && sourceSha === metrics.source_sha256,
      metrics: metricsSha === proof.metrics_receipt_sha256 && metrics.status === "METRICS_RECORDED"
        && metrics.evidence_class === "PINNED_ISOLATED_EXECUTION" && metrics.declaration === proof.theorem,
      run: runSha === proof.run_receipt_sha256 && run.status === "EXECUTED_PASS" && run.exit_code === 0
        && run.source_sha256 === sourceSha && run.declaration === proof.theorem
        && run.lean_version_preflight_path === "lean-version-preflight.json"
        && run.lean_version_preflight_sha256 === preflightSha,
      preflight: preflightSha === proof.preflight_receipt_sha256 && preflightRecord.value.status === "PASS"
        && preflightRecord.value.exit_code === 0 && preflightRecord.value.timed_out === false
        && preflightRecord.value.expected_lean_toolchain === EXPECTED.preflightToolchain,
      snapshot: snapshotSha === proof.snapshot_manifest_sha256 && snapshot.snapshot_id === metrics.snapshot_id,
      rawOutput: stdoutSha === metrics.stdout_sha256 && stderrSha === metrics.stderr_sha256 && stderr.length === 0,
      axioms: Array.isArray(axioms) && JSON.stringify(axioms) === JSON.stringify(proof.observed_axioms)
        && !axioms.includes("sorryAx") && !/\bsorryAx\b/u.test(stdout),
      expression: metrics.metrics?.core_expr_nodes === dossier.metrics.core_expression_nodes
        && metrics.metrics?.core_expr_depth === dossier.metrics.core_expression_depth
        && metrics.metrics?.binder_nodes === dossier.metrics.binder_nodes
        && metrics.metrics?.constant_reference_nodes === dossier.metrics.constant_reference_nodes,
      parentArithmetic: parentDossierSha === dossier.parent_arithmetic_case.m8_dossier_sha256
        && parentDossierSha === EXPECTED.parentDossierSha256
        && parentArtifactSha === dossier.parent_arithmetic_case.checked_arithmetic_artifact_sha256
        && parentArtifactSha === EXPECTED.parentArtifactSha256
        && parentArtifact.status === "CHECKED_LOCAL_ARITHMETIC"
        && parentArtifact.case_id === EXPECTED.parentCaseId
        && parentArtifact.result_sha256 === parentArtifact.record?.content_sha256
        && parentCertificate?.outcome === "ALL_INTEGER_SOLUTIONS"
        && parentCertificate?.inputs?.residue1 === "1" && parentCertificate?.inputs?.modulus1 === "6"
        && parentCertificate?.inputs?.residue2 === "4" && parentCertificate?.inputs?.modulus2 === "9"
        && parentModulus1 > 0n && parentModulus2 > 0n
        && gcdBigInt(parentModulus1, parentModulus2) === parentGcd
        && parentModulus1 % parentGcd === 0n && parentModulus2 % parentGcd === 0n
        && parentGcd.toString() === caseApplication.gcd
        && parentDifference.toString() === caseApplication.residue_difference
        && parentDifference % parentGcd === 0n
        && parentModulus1 * parentBezoutX + parentModulus2 * parentBezoutY === parentDifference
        && parentEquation?.outcome === "ALL_INTEGER_SOLUTIONS"
        && parentEquation?.solution_family?.particular?.x === caseApplication.bezout_witness.x
        && parentEquation?.solution_family?.particular?.y === caseApplication.bezout_witness.y
        && parentRawSolution.toString() === caseApplication.raw_common_solution
        && positiveBigIntMod(parentRawSolution, parentModulus1) === 1n
        && positiveBigIntMod(parentRawSolution, parentModulus2) === 4n
        && parentPeriod.toString() === caseApplication.least_common_multiple
        && parentPeriod % parentModulus1 === 0n && parentPeriod % parentModulus2 === 0n
        && parentNormalizedSolution.toString() === caseApplication.least_nonnegative
        && parentCertificate?.solution_family?.least_nonnegative === caseApplication.least_nonnegative
        && parentCertificate?.solution_family?.exact_period === caseApplication.least_common_multiple,
      generalFamilySource: familySourceSha === familyProof.source_sha256
        && familySourceSha === EXPECTED.familySourceSha256
        && new TextDecoder("utf-8", { fatal: true }).decode(familySourceBytes).includes(familyProof.theorem),
      generalFamilyPass: familyPassAttemptSha === familyProof.passing_attempt.attempt_sha256
        && familyPassAttemptSha === EXPECTED.familyPassAttemptSha256
        && familyPassAttempt.attempt_id === "congruence-family-r2"
        && familyPassAttempt.exit_code === 0 && familyPassAttempt.result === "PASSED_LOCAL_LEAN_CHECK"
        && familyPassAttempt.source_sha256 === familySourceSha && familyPassAttempt.gate_effect === "NONE"
        && familyPassAttempt.source_path === familyProof.source_path
        && familyPassAttempt.captured_output_path === familyProof.passing_attempt.output_path
        && familyPassAttempt.evidence_class === "LOCAL_WORKSPACE_EXECUTION" && familyPassAttempt.isolated === false
        && familyPassAttempt.lean_version_observed === familyProof.passing_attempt.lean_version_observed
        && familyPassAttempt.provider_calls === 0 && familyPassAttempt.training_use === false
        && familyPassOutputSha === familyProof.passing_attempt.output_sha256
        && familyPassOutputSha === EXPECTED.familyPassOutputSha256
        && familyPassAttempt.output_sha256 === familyPassOutputSha
        && familyPassOutput.includes("'twoCongruences_allSolutions_fromSeed' depends on axioms: [propext, Quot.sound]")
        && !/\bsorryAx\b/u.test(familyPassOutput),
      generalFamilyFailedAttemptPreserved: familyFailAttemptSha === familyProof.preserved_failed_attempt.attempt_sha256
        && familyFailAttemptSha === EXPECTED.familyFailAttemptSha256
        && familyFailAttempt.attempt_id === "congruence-family-r1"
        && familyFailAttempt.exit_code === 1 && familyFailAttempt.result === "FAILED_TACTIC_IMPORT_AND_UNSOLVED_CANCELLATION"
        && familyFailSourceSha === familyProof.preserved_failed_attempt.source_sha256
        && familyFailSourceSha === EXPECTED.familyFailSourceSha256
        && familyFailAttempt.source_sha256 === familyFailSourceSha
        && familyFailAttempt.captured_output_path === familyProof.preserved_failed_attempt.output_path
        && familyFailAttempt.gate_effect === "NONE" && familyFailAttempt.provider_calls === 0
        && familyFailOutputSha === familyProof.preserved_failed_attempt.output_sha256
        && familyFailOutputSha === EXPECTED.familyFailOutputSha256
        && familyFailOutput.includes("error: unknown tactic"),
      generalizedCRTSource: generalizedCRTSourceSha === generalizedCRT.source_sha256
        && generalizedCRTSourceSha === EXPECTED.generalizedCRTSourceSha256
        && new TextDecoder("utf-8", { fatal: true }).decode(generalizedCRTSourceBytes)
          .includes("theorem generalizedCRT_integer_solution_family"),
      generalizedCRTPass: generalizedCRTPassAttemptSha === generalizedCRT.passing_attempt.attempt_sha256
        && generalizedCRTPassAttemptSha === EXPECTED.generalizedCRTPassAttemptSha256
        && generalizedCRTPassAttempt.status === "PASSED"
        && generalizedCRTPassAttempt.exit_code === 0
        && generalizedCRTPassAttempt.source_sha256 === generalizedCRTSourceSha
        && generalizedCRTPassAttempt.evidence_class === "LOCAL_WORKSPACE_EXECUTION"
        && generalizedCRTPassAttempt.isolated === false
        && generalizedCRTPassAttempt.sorryAx_observed === false
        && generalizedCRTPassAttempt.attempt_id === "generalized-crt-r8"
        && generalizedCRTPassAttempt.output_sha256 === generalizedCRTPassOutputSha
        && generalizedCRTPassOutputSha === generalizedCRT.passing_attempt.output_sha256
        && generalizedCRTPassOutputSha === EXPECTED.generalizedCRTPassOutputSha256
        && ["generalizedCRT_exists_iff_gcd", "generalizedCRT_exists_iff_gcd_int", "generalizedCRT_integer_solution_family", "generalizedCRT_canonical_solution",
          "generalizedCRT_allSolutions_unique_mod_lcm", "twoCongruenceExample_crt_representative_is_13",
          "twoCongruenceExample_integer_solution_family",
          "incompatibleCRTExample_has_no_solution"]
          .every((name) => generalizedCRTPassOutput.includes(`'${name}' depends on axioms:`))
        && new TextDecoder("utf-8", { fatal: true }).decode(generalizedCRTSourceBytes)
          .includes("theorem twoCongruenceExample_crt_period_is_18")
        && generalizedCRTPassOutput.includes("'generalizedCRT_exists_iff_gcd_int' depends on axioms: [propext, Quot.sound]")
        && generalizedCRTPassOutput.includes("'generalizedCRT_integer_solution_family' depends on axioms: [propext, Quot.sound]")
        && generalizedCRTPassOutput.includes("'twoCongruenceExample_integer_solution_family' depends on axioms: [propext, Quot.sound]")
        && !/\bsorryAx\b/u.test(generalizedCRTPassOutput),
      generalizedCRTFailurePreserved: generalizedCRTFailAttemptSha === generalizedCRT.preserved_failed_attempt.attempt_sha256
        && generalizedCRTFailAttemptSha === EXPECTED.generalizedCRTFailAttemptSha256
        && generalizedCRTFailAttempt.status === "FAILED"
        && generalizedCRTFailAttempt.exit_code === 1
        && generalizedCRTFailAttempt.source_snapshot_status === "NOT_RETAINED_AT_ATTEMPT_TIME"
        && generalizedCRTFailOutputSha === generalizedCRT.preserved_failed_attempt.output_sha256
        && generalizedCRTFailOutputSha === EXPECTED.generalizedCRTFailOutputSha256
        && generalizedCRTFailOutput.includes("Nat.lcm 6 9")
        && generalizedCRTFailOutput.includes("[MOD 18]"),
      generalizedCRTRecentFailuresPreserved: generalizedCRTRecentFailures.length === 2
        && generalizedCRTRecentFailures.every(({ attempt, attemptRecord, attemptRecordSha, sourceSha, outputSha, output }) => {
          const record = attemptRecord.value;
          return (attempt.attempt_id === "generalized-crt-r6" || attempt.attempt_id === "generalized-crt-r7")
            && attemptRecordSha === attempt.attempt_sha256
            && attempt.attempt_sha256 === (record.attempt_id === "generalized-crt-r6"
              ? "5b40598e502a37c1a3c87f53b44fcf3e4c2990bc9d30fd201765f2dc48bd23eb"
              : "3e11b795b108efec266f73d09853f0e487ad1fd66f1a7c1f09ab53cd47f0a26a")
            && attempt.source_sha256 === sourceSha && record.source_sha256 === sourceSha
            && attempt.output_sha256 === outputSha && record.output_sha256 === outputSha
            && record.status === "FAILED" && record.exit_code === 1 && record.sorryAx_observed === true
            && output.includes("error:") && /\bsorryAx\b/u.test(output);
        }),
    };
    for (const item of oldRuns) {
      const expectedPreflight = item.attempt.attempt.endsWith("r1") ? "FAILED_TIMEOUT_CONTAINER_CLEANUP" : "PASS";
      checks[item.attempt.attempt] = item.oldRunSha === item.attempt.run_receipt_sha256
        && item.preflightSha === item.attempt.preflight_sha256
        && item.oldRunRecord.value.status === item.attempt.status
        && item.oldRunRecord.value.source_sha256 === item.attempt.source_sha256
        && item.preflightRecord.value.status === expectedPreflight;
    }
    const failed = Object.entries(checks).filter(([, passed]) => !passed).map(([name]) => name);
    if (failed.length) throw new Error("Evidence did not reopen consistently: " + failed.join(", ") + ".");

    $("formal-statement").textContent = dossier.formal_statement_lean;
    $("proof-source").textContent = new TextDecoder("utf-8", { fatal: true }).decode(sourceBytes);
    $("axiom-summary").textContent = `Pinned Lean 4.33.1 execution passed. Reported axioms: ${axioms.join(", ")}. The output contains no sorryAx.`;
    renderGeneralFamilyProof(familyProof, familySourceBytes, familySourceSha, familyPassOutput, familyFailOutput,
      familyPassAttemptSha, familyPassOutputSha, familyFailAttemptSha, familyFailSourceSha, familyFailOutputSha,
      parentDossierSha, parentArtifactSha);
    renderGeneralizedCRTProof(generalizedCRT, generalizedCRTSourceBytes, generalizedCRTPassOutput,
      generalizedCRTFailOutput, generalizedCRTSourceSha, generalizedCRTPassAttemptSha,
      generalizedCRTPassOutputSha, generalizedCRTFailAttemptSha, generalizedCRTFailOutputSha);
    $("metric-scope").textContent = metrics.scope_note;
    renderMetrics(dossier.metrics);
    renderAttempts(oldRuns);
    renderDrafts(dossier.explanation_drafts);
    renderDossier(dossier, dossierSha, dossierRecord.bytes, sourceSha, preflightSha, metricsSha, runSha, snapshotSha,
      familySourceSha, familyPassAttemptSha, familyPassOutputSha, familyFailAttemptSha,
      generalizedCRTSourceSha, generalizedCRTPassAttemptSha, generalizedCRTPassOutputSha,
      generalizedCRTFailAttemptSha, generalizedCRTFailOutputSha, parentDossierSha, parentArtifactSha);
    renderReview(dossier, dossierSha);
    $("download-dossier").disabled = false;
    $("download-dossier").onclick = () => download(dossierRecord.bytes, "mathcase-two-congruence-proof-companion-dossier.json");
    $("answer-summary").hidden = false;
    $("claim-boundary").hidden = false;
    $("proof-content").hidden = false;
    status("Proof dossier reopened. The concrete solution family, generalized CRT criterion, preserved attempts, and pinned metrics all match their hashes.", "pass");
    return { dossier, dossierSha };
  }

  function refuseReopen(error) {
    $("proof-content").hidden = true;
    $("answer-summary").hidden = true;
    $("claim-boundary").hidden = true;
    $("download-dossier").disabled = true;
    status(String(error?.message || error), "fail");
  }

  function renderMetrics(metrics) {
    const host = $("proof-metrics");
    host.replaceChildren();
    for (const [label, value] of [
      ["Core expression nodes", metrics.core_expression_nodes],
      ["Expression depth", metrics.core_expression_depth],
      ["Binder nodes", metrics.binder_nodes],
      ["Constant-reference nodes", metrics.constant_reference_nodes],
    ]) {
      const card = document.createElement("div");
      card.className = "metric";
      addText(card, "strong", label);
      addText(card, "span", value);
      host.appendChild(card);
    }
  }

  function renderGeneralFamilyProof(familyProof, sourceBytes, sourceSha, passOutput, failOutput,
    passAttemptSha, passOutputSha, failAttemptSha, failSourceSha, failOutputSha, parentDossierSha, parentArtifactSha) {
    $("family-formal-statement").textContent = familyProof.formal_statement;
    $("family-informal-statement").textContent = familyProof.informal_statement;
    $("family-assumptions").textContent = familyProof.assumptions;
    const application = familyProof.application_to_pinned_case;
    $("family-application").textContent = `Applying the theorem to the reopened arithmetic case gives all solutions: x = ${application.all_solutions}.`;
    const derivation = $("family-derivation");
    derivation.replaceChildren();
    for (const line of [
      `The residue difference is ${application.residue_difference}; gcd(6, 9) = ${application.gcd}, so the system is compatible.`,
      `The certificate's Bézout identity is ${application.bezout_witness.identity}.`,
      `Using that coefficient gives a common representative 1 + 6 × (${application.bezout_witness.x}) = ${application.raw_common_solution}.`,
      `The least nonnegative representative is ${application.normalization_step}.`,
      `The exact period is lcm(6, 9) = ${application.least_common_multiple}; the general theorem proves every common solution is in this family.`,
    ]) addText(derivation, "li", line);
    $("family-boundary").textContent = familyProof.proof_boundary;
    $("family-proof-source").textContent = new TextDecoder("utf-8", { fatal: true }).decode(sourceBytes);
    $("family-pass-output").textContent = passOutput;
    $("family-fail-output").textContent = failOutput;
    $("family-source-link").href = "/" + familyProof.source_path;
    $("family-pass-attempt-link").href = "/" + familyProof.passing_attempt.attempt_path;
    $("family-pass-output-link").href = "/" + familyProof.passing_attempt.output_path;
    $("family-fail-attempt-link").href = "/" + familyProof.preserved_failed_attempt.attempt_path;
    $("family-evidence-summary").textContent = `Lean 4.33.1 accepted the general family theorem in a local Windows workspace check. Observed axioms: ${familyProof.observed_axioms.join(", ")}; sorryAx observed: ${familyProof.sorryAx_observed}. The exact parent arithmetic artifact reopened successfully, and the earlier failed attempt is retained.`;
    $("family-evidence-hashes").textContent = `Original parent dossier identity SHA-256 ${parentDossierSha} · metadata view transport SHA-256 ${EXPECTED.parentDossierViewSha256} · parent arithmetic artifact SHA-256 ${parentArtifactSha} · source SHA-256 ${sourceSha} · passing attempt SHA-256 ${passAttemptSha} · passing output SHA-256 ${passOutputSha} · preserved failed attempt SHA-256 ${failAttemptSha} · failed source SHA-256 ${failSourceSha} · failed output SHA-256 ${failOutputSha}`;
  }

  function renderGeneralizedCRTProof(crtProof, sourceBytes, passOutput, failOutput, sourceSha,
    passAttemptSha, passOutputSha, failAttemptSha, failOutputSha) {
    $("crt-informal-statement").textContent = crtProof.informal_statement;
    $("crt-formal-statement").textContent = `Integer criterion: ${crtProof.formal_statement}`;
    $("crt-natural-formal-statement").textContent = `Natural canonical form: ${crtProof.natural_formal_statement}`;
    $("crt-integer-family-formal-statement").textContent = `Complete integer solution family: ${crtProof.integer_solution_family_formal_statement}`;
    $("crt-concrete-family-formal-statement").textContent = `Pinned example, fully classified over integers: ${crtProof.concrete_integer_solution_family_formal_statement}`;
    const recentFailures = $("crt-recent-failures");
    recentFailures.replaceChildren(document.createTextNode("Preserved compile failures: "));
    for (const [index, attempt] of crtProof.recent_failed_attempts.entries()) {
      if (index) recentFailures.appendChild(document.createTextNode(" · "));
      const attemptLink = document.createElement("a");
      attemptLink.href = "/" + attempt.attempt_path;
      attemptLink.textContent = `${attempt.attempt_id} receipt`;
      recentFailures.appendChild(attemptLink);
      recentFailures.appendChild(document.createTextNode(" / "));
      const sourceLink = document.createElement("a");
      sourceLink.href = "/" + attempt.source_path;
      sourceLink.textContent = "source";
      recentFailures.appendChild(sourceLink);
      recentFailures.appendChild(document.createTextNode(" / "));
      const outputLink = document.createElement("a");
      outputLink.href = "/" + attempt.output_path;
      outputLink.textContent = "compiler output";
      recentFailures.appendChild(outputLink);
    }
    const application = crtProof.application_to_pinned_case;
    const incompatible = crtProof.incompatible_example;
    $("crt-application").textContent = `Here gcd(${application.modulus1}, ${application.modulus2}) = ${application.gcd} divides the residue difference ${application.residue_difference}; the canonical representative is ${application.canonical_representative}, below period ${application.least_common_multiple}. Lean proves the full integer answer directly: x = ${application.all_integer_solutions}.`;
    const derivation = $("crt-derivation");
    derivation.replaceChildren();
    for (const line of [
      `Existence test: a solution exists exactly when the residue difference is divisible by the gcd of the two moduli.`,
      crtProof.integer_witness_construction,
      `Compatible case: ${application.residue2} − ${application.residue1} = ${application.residue_difference} = ${application.gcd} × 1, so the gcd condition passes.`,
      `The Lean CRT construction chooses ${application.canonical_representative} as its representative in [0, ${application.least_common_multiple}); every natural solution agrees with it modulo ${application.least_common_multiple}.`,
      `The pinned integer theorem proves both directions: every solution is ${application.all_integer_solutions}, and every value in that family satisfies both congruences.`,
      `Incompatible check: changing the second residue to ${incompatible.residue2} makes the difference ${incompatible.residue_difference}, which is not divisible by gcd ${incompatible.gcd}; Lean proves there is no natural solution.`,
    ]) addText(derivation, "li", line);
    $("crt-boundary").textContent = crtProof.proof_boundary;
    $("crt-proof-source").textContent = new TextDecoder("utf-8", { fatal: true }).decode(sourceBytes);
    $("crt-pass-output").textContent = passOutput;
    $("crt-fail-output").textContent = failOutput;
    $("crt-source-link").href = "/" + crtProof.source_path;
    $("crt-pass-attempt-link").href = "/" + crtProof.passing_attempt.attempt_path;
    $("crt-pass-output-link").href = "/" + crtProof.passing_attempt.output_path;
    $("crt-fail-attempt-link").href = "/" + crtProof.preserved_failed_attempt.attempt_path;
    $("crt-evidence-summary").textContent = `Lean 4.33.1 accepted all three integer theorems with axioms ${crtProof.integer_criterion_observed_axioms.join(", ")} and no sorryAx. The pinned example theorem directly proves x = 13 + 18k for every integer solution. The separate Nat canonical construction also uses Classical.choice. This was a local workspace check; failed attempts remain preserved.`;
    $("crt-evidence-hashes").textContent = `Source SHA-256 ${sourceSha} · passing attempt SHA-256 ${passAttemptSha} · passing output SHA-256 ${passOutputSha} · preserved failed attempt SHA-256 ${failAttemptSha} · failed output SHA-256 ${failOutputSha}`;
  }

  function renderAttempts(attempts) {
    const host = $("attempt-history");
    host.replaceChildren();
    for (const { attempt, oldRunSha, preflightSha } of attempts) {
      const card = document.createElement("article");
      card.className = "draft";
      addText(card, "h3", `${attempt.attempt} · ${attempt.status}`);
      addText(card, "p", attempt.summary);
      const evidence = document.createElement("details");
      addText(evidence, "summary", "Receipt hashes and files");
      addText(evidence, "small", `Run receipt SHA-256 ${oldRunSha} · preflight receipt SHA-256 ${preflightSha}`);
      const links = document.createElement("p");
      const runLink = document.createElement("a");
      runLink.className = "link";
      runLink.href = "/" + attempt.run_receipt_path;
      runLink.textContent = "Run receipt";
      runLink.target = "_blank";
      runLink.rel = "noreferrer";
      const preflightLink = document.createElement("a");
      preflightLink.className = "link";
      preflightLink.href = "/" + attempt.preflight_path;
      preflightLink.textContent = "Preflight receipt";
      preflightLink.target = "_blank";
      preflightLink.rel = "noreferrer";
      links.append(runLink, document.createTextNode(" · "), preflightLink);
      evidence.appendChild(links);
      card.appendChild(evidence);
      host.appendChild(card);
    }
  }

  function renderDrafts(drafts) {
    const host = $("explanation-drafts");
    host.replaceChildren();
    for (const draft of drafts) {
      const card = document.createElement("article");
      card.className = "draft";
      addText(card, "h3", `${draft.tier.replaceAll("_", " ")} · ${draft.status}`);
      addText(card, "p", draft.text);
      addText(card, "small", draft.authorship);
      host.appendChild(card);
    }
  }

  function renderDossier(dossier, sha, bytes, sourceSha, preflightSha, metricsSha, runSha, snapshotSha,
    familySourceSha, familyPassAttemptSha, familyPassOutputSha, familyFailAttemptSha,
    generalizedCRTSourceSha, generalizedCRTPassAttemptSha, generalizedCRTPassOutputSha,
    generalizedCRTFailAttemptSha, generalizedCRTFailOutputSha, parentDossierSha, parentArtifactSha) {
    const host = $("dossier-summary");
    host.replaceChildren();
    const fields = [
      ["Companion narrative release view", `${dossier.companion_id} · revision ${dossier.revision}`],
      ["Parent arithmetic M8", "revision 2 · unchanged"],
      ["M0 / M4", `${dossier.dossier_state.m0} · typed M4 ${dossier.dossier_state.m4_typed_receipt}`],
      ["M7 / review", `${dossier.dossier_state.m7} · ${dossier.review.status}`],
      ["Signature / readiness", `${dossier.dossier_state.signature} · ready=${dossier.dossier_state.delivery_ready}`],
      ["Gate effect", dossier.dossier_state.gate_effect],
    ];
    for (const [label, value] of fields) {
      const card = document.createElement("div");
      card.className = "metric";
      addText(card, "strong", label);
      addText(card, "span", value);
      host.appendChild(card);
    }
    $("dossier-digest").textContent = `Reopened companion record · ${bytes.byteLength} bytes. V1–V7 remain pending; this is a separate unsigned companion record.`;
    const bindings = $("evidence-bindings");
    bindings.replaceChildren();
    for (const [label, value] of [
      ["Dossier JSON SHA-256", sha],
      ["Parent arithmetic dossier SHA-256", dossier.parent_arithmetic_case.m8_dossier_sha256],
      ["Parent arithmetic artifact SHA-256", dossier.parent_arithmetic_case.checked_arithmetic_artifact_sha256],
      ["Original parent dossier identity SHA-256", parentDossierSha],
      ["Parent metadata view transport SHA-256", EXPECTED.parentDossierViewSha256],
      ["Original companion record SHA-256 (private archive)", EXPECTED.originalDossierSha256],
      ["Reopened parent arithmetic artifact SHA-256", parentArtifactSha],
      ["Lean source SHA-256", sourceSha],
      ["M6 version preflight SHA-256", preflightSha],
      ["M6 metrics receipt SHA-256", metricsSha],
      ["Lean run receipt SHA-256", runSha],
      ["Snapshot manifest SHA-256", snapshotSha],
      ["General family theorem source SHA-256", familySourceSha],
      ["General family passing attempt SHA-256", familyPassAttemptSha],
      ["General family passing output SHA-256", familyPassOutputSha],
      ["General family preserved failure receipt SHA-256", familyFailAttemptSha],
      ["Generalized CRT theorem source SHA-256", generalizedCRTSourceSha],
      ["Generalized CRT passing attempt SHA-256", generalizedCRTPassAttemptSha],
      ["Generalized CRT passing output SHA-256", generalizedCRTPassOutputSha],
      ["Generalized CRT preserved failure receipt SHA-256", generalizedCRTFailAttemptSha],
      ["Generalized CRT preserved failure output SHA-256", generalizedCRTFailOutputSha],
    ]) {
      const row = document.createElement("div");
      addText(row, "strong", label);
      addText(row, "code", value);
      bindings.appendChild(row);
    }
    $("dossier-json").textContent = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  }

  function reviewKey(sha) {
    return `mathcase-local-proof-review-v1:${sha}`;
  }

  function renderReview(dossier, sha) {
    const host = $("review-rows");
    const form = $("review-form");
    host.replaceChildren();
    const existing = readSavedReview(sha);
    const controls = [];
    const allRows = [
      { key: "STATEMENT", label: "Formal statement matches the question" },
      { key: "GENERAL_FAMILY", label: "General solution-family theorem and assumptions" },
      ...dossier.explanation_drafts.map((draft) => ({ key: draft.tier, label: `${draft.tier.replaceAll("_", " ")} explanation` })),
    ];
    for (const row of allRows) {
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
        schema_version: "mathcase-local-proof-review-v1",
        dossier_sha256: sha,
        recorded_at_utc: new Date().toISOString(),
        identity_status: "UNVERIFIED_LOCAL_BROWSER_NOTE",
        items,
        gate_effect: "NONE",
        m7_effect: "NONE",
        training_effect: "NONE",
      };
      localStorage.setItem(reviewKey(sha), JSON.stringify(record));
      showSavedReview(record);
    };
    if (existing) showSavedReview(existing);
    else $("review-status").textContent = "No local review note is saved for this exact dossier in this browser.";
  }

  function readSavedReview(sha) {
    try {
      const raw = localStorage.getItem(reviewKey(sha));
      if (!raw) return null;
      const value = JSON.parse(raw);
      if (value?.schema_version !== "mathcase-local-proof-review-v1" || value.dossier_sha256 !== sha
        || value.identity_status !== "UNVERIFIED_LOCAL_BROWSER_NOTE" || value.gate_effect !== "NONE"
        || value.m7_effect !== "NONE" || value.training_effect !== "NONE"
        || typeof value.recorded_at_utc !== "string" || !Number.isFinite(Date.parse(value.recorded_at_utc))
        || !value.items || typeof value.items !== "object" || Array.isArray(value.items)) return null;
      const allowedRatings = new Set(["NOT_REVIEWED", "CLEAR", "NEEDS_REVISION"]);
      const allowedKeys = new Set(["STATEMENT", "GENERAL_FAMILY", ...EXPECTED.tiers]);
      const entries = Object.entries(value.items);
      if (entries.length !== allowedKeys.size || entries.some(([key, item]) =>
        !allowedKeys.has(key) || !item || typeof item !== "object" || !allowedRatings.has(item.rating)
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
    addText(history, "p", "This note is stored only in this browser and is bound to this exact dossier record.", "small");
  }

  function download(bytes, filename) {
    const url = URL.createObjectURL(new Blob([bytes], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  }

  $("reopen-dossier").addEventListener("click", async () => {
    try { await reopen(); }
    catch (error) { refuseReopen(error); }
  });
  void reopen().catch(refuseReopen);
})();

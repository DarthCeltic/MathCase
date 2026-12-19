const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const gcd = require("../ui/prototype/gcd-certificate.js");
const equation = require("../ui/prototype/integer-equation.js");
const crt = require("../ui/prototype/two-congruence.js");
const subcheck = require("../ui/prototype/local-computation-subcheck.js");
const caseDesk = fs.readFileSync(path.join(__dirname, "..", "ui", "prototype", "index.html"), "utf8");

assert.match(caseDesk, /if\(research\)research\.hidden=false;/, "local arithmetic cases keep the disabled retrieval explanation visible");
assert.match(caseDesk, /appendCongruenceFamilyMemberCheck\(resultBox,cert\)/, "the opened congruence case renders a checked family-member example");
assert.match(caseDesk, /Related-work search is not cleared for this case; no Tavily request can be sent\./, "the congruence case has a visible item-scope denial message");

function sha256(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

function mod(value, modulus) {
  const result = value % modulus;
  return result < 0n ? result + modulus : result;
}

function lcm(a, b) {
  let x = a, y = b;
  while (y !== 0n) [x, y] = [y, x % y];
  return (a / x) * b;
}

function compareWithEnumeration(values) {
  const cert = crt.computeCertificate(values);
  const checked = crt.verifyCertificate(cert);
  assert.equal(checked.valid, true, checked.reason);
  const r1 = BigInt(values.residue1), m1 = BigInt(values.modulus1);
  const r2 = BigInt(values.residue2), m2 = BigInt(values.modulus2);
  const period = lcm(m1, m2);
  const expected = [];
  for (let x = 0n; x < period; x++) {
    if (mod(x - r1, m1) === 0n && mod(x - r2, m2) === 0n) expected.push(x);
  }
  if (expected.length === 0) {
    assert.equal(cert.outcome, "NO_COMMON_SOLUTION");
    assert.equal(cert.solution_family, null);
  } else {
    assert.equal(cert.outcome, "ALL_INTEGER_SOLUTIONS");
    assert.equal(cert.solution_family.least_nonnegative, expected[0].toString());
    assert.equal(cert.solution_family.exact_period, period.toString());
    assert.equal(BigInt(cert.solution_family.least_nonnegative) < period, true);
  }
}

async function main() {
  const equationPage = fs.readFileSync(path.join(__dirname, "..", "ui", "prototype", "integer-equation.html"), "utf8");
  const caseBoundStart = equationPage.indexOf("const parent=$('case-bound-parent-result')");
  const caseBoundEnd = equationPage.indexOf("parent.textContent='The exact derived equation", caseBoundStart);
  assert.notEqual(caseBoundStart, -1, "the bound equation page must render its derived parent relation");
  assert.notEqual(caseBoundEnd, -1, "the parent relation block must remain bounded");
  const caseBoundRelation = equationPage.slice(caseBoundStart, caseBoundEnd);
  assert.match(caseBoundRelation, /const equationMath=\$\('result-math'\)/, "derived parameters must target the visible equation result element");
  assert.match(caseBoundRelation, /equationMath\.textContent=/, "derived parameters must render into the visible equation result");
  assert.doesNotMatch(caseBoundRelation, /\bmath\.textContent=/, "the case-bound render must not reference the solve handler's local variable");
  assert.match(equationPage, /if\(certificate\.outcome==='ALL_INTEGER_SOLUTIONS'\)\$\('result-explanation'\)\.textContent='All integer solutions, for every integer j:';/, "the bound-mode subtitle must use the displayed j parameter");

  assert.deepEqual(Object.keys(crt.REFERENCE_BINDING).sort(), [
    "gcd_checker_version", "gcd_reference_binding", "integer_equation_checker_version", "integer_equation_reference_binding"
  ].sort());
  assert.equal(gcd.CHECKER_VERSION, crt.REFERENCE_BINDING.gcd_checker_version);
  assert.equal(equation.CHECKER_VERSION, crt.REFERENCE_BINDING.integer_equation_checker_version);

  const compatible = crt.computeCertificate({ residue1: "1", modulus1: "6", residue2: "4", modulus2: "9" });
  assert.equal(compatible.solution_family.least_nonnegative, "13");
  assert.equal(compatible.solution_family.exact_period, "18");
  assert.equal(crt.verifyCertificate(compatible).valid, true);
  assert.deepEqual(crt.checkFamilyMember(compatible, "-1"), {
    valid: true,
    parameter: "-1",
    value: "-5",
    checks: [
      { modulus: "6", quotient: "-1", remainder: "1", expected_remainder: "1", matches: true },
      { modulus: "9", quotient: "-1", remainder: "4", expected_remainder: "4", matches: true }
    ],
    boundary: { result_class: "LOCAL_FAMILY_MEMBER_SPOT_CHECK", proof_execution: "NOT_RUN", gate_effect: "NONE" }
  });
  assert.equal(crt.checkFamilyMember(compatible, "0").value, "13");
  assert.equal(crt.checkFamilyMember(compatible, "1").value, "31");
  assert.throws(() => crt.checkFamilyMember(compatible, "1".repeat(101)), /at most 100 digits/);
  assert.throws(() => crt.checkFamilyMember({ ...compatible, solution_family: { ...compatible.solution_family, exact_period: "36" } }, "-1"), /invalid two-congruence certificate/);

  const incompatible = crt.computeCertificate({ residue1: "1", modulus1: "6", residue2: "2", modulus2: "9" });
  assert.equal(incompatible.outcome, "NO_COMMON_SOLUTION");
  assert.deepEqual(incompatible.incompatibility_witness, { divisor: "3", remainder: "1" });
  assert.equal(crt.verifyCertificate(incompatible).valid, true);
  assert.throws(() => crt.checkFamilyMember(incompatible, "-1"), /only when the pinned congruences are compatible/);

  const negative = crt.computeCertificate({ residue1: "-1", modulus1: "4", residue2: "1", modulus2: "6" });
  assert.deepEqual(negative.normalized_residues, { residue1: "3", residue2: "1" });
  assert.deepEqual(negative.solution_family, { least_nonnegative: "7", exact_period: "12" });

  const modulusOne = crt.computeCertificate({ residue1: "-999", modulus1: "1", residue2: "5", modulus2: "7" });
  assert.deepEqual(modulusOne.solution_family, { least_nonnegative: "5", exact_period: "7" });
  const equal = crt.computeCertificate({ residue1: "-2", modulus1: "7", residue2: "5", modulus2: "7" });
  assert.deepEqual(equal.solution_family, { least_nonnegative: "5", exact_period: "7" });
  const swapped = crt.computeCertificate({ residue1: "4", modulus1: "9", residue2: "1", modulus2: "6" });
  assert.deepEqual(swapped.solution_family, { least_nonnegative: "13", exact_period: "18" });

  assert.throws(() => crt.computeCertificate({ residue1: "0", modulus1: "0", residue2: "0", modulus2: "2" }), /greater than zero/);
  assert.throws(() => crt.computeCertificate({ residue1: "1".repeat(101), modulus1: "3", residue2: "0", modulus2: "2" }), /at most 100 digits/);
  assert.throws(() => crt.computeCertificate({ residue1: "0", modulus1: "1".repeat(101), residue2: "0", modulus2: "2" }), /at most 100 digits/);

  const large = crt.computeCertificate({
    residue1: "0", modulus1: "9".repeat(100),
    residue2: "0", modulus2: "8".repeat(100)
  });
  assert.equal(crt.verifyCertificate(large).valid, true);
  assert.ok(large.solution_family.exact_period.length <= crt.MAX_PERIOD_DIGITS);

  const forgedPeriod = structuredClone(compatible);
  forgedPeriod.solution_family.exact_period = "36";
  assert.equal(crt.verifyCertificate(forgedPeriod).checks.exact_period_valid, false);
  assert.equal(crt.verifyCertificate(forgedPeriod).valid, false);
  const forgedSolution = structuredClone(compatible);
  forgedSolution.solution_family.least_nonnegative = "12";
  assert.equal(crt.verifyCertificate(forgedSolution).checks.both_congruences_valid, false);
  assert.equal(crt.verifyCertificate(forgedSolution).valid, false);
  const forgedGcd = structuredClone(compatible);
  forgedGcd.gcd_certificate.d = "1";
  assert.equal(crt.verifyCertificate(forgedGcd).valid, false);
  const misboundEquation = structuredClone(compatible);
  misboundEquation.linear_equation_certificate.inputs.c = "2";
  assert.equal(crt.verifyCertificate(misboundEquation).checks.equation_binding_valid, false);

  const record = await crt.sealRecord(crt.buildRecord({ residue1: "1", modulus1: "6", residue2: "4", modulus2: "9" }), sha256);
  const recordCheck = await crt.verifyRecord(record, sha256);
  assert.equal(recordCheck.schema_valid, true);
  assert.equal(recordCheck.certificate_valid, true);
  assert.equal(recordCheck.content_digest_valid, true);
  assert.equal(recordCheck.reference_binding_valid, true);
  assert.equal(recordCheck.local_metrics_valid, true);
  assert.equal(recordCheck.boundary_valid, true);

  const route = { case_id: "two-congruence-example", artifact_sha256: "a".repeat(64) };
  assert.deepEqual(subcheck.parseRoute("?case_id=" + route.case_id + "&artifact_sha256=" + route.artifact_sha256), route);
  assert.throws(() => subcheck.parseRoute("?case_id=" + route.case_id), /exactly one case_id and one artifact_sha256/);
  assert.throws(() => subcheck.parseRoute("?case_id=" + route.case_id + "&artifact_sha256=" + route.artifact_sha256 + "&inputs=editable"), /exactly one case_id and one artifact_sha256/);
  const parentArtifact = {
    case_id: route.case_id, artifact_sha256: route.artifact_sha256, parent_dossier_sha256: "b".repeat(64),
    result_sha256: record.content_sha256, record
  };
  const parentContext = {
    schema_version: "mathcase-local-computation-artifact-context-v1", kind: "LOCAL_ARITHMETIC_TASK",
    case_id: route.case_id, selected_artifact_sha256: route.artifact_sha256,
    dossier_sha256: "c".repeat(64), artifact_parent_dossier_sha256: parentArtifact.parent_dossier_sha256,
    artifacts: [parentArtifact]
  };
  const verifiedSubchecks = await subcheck.verifyArtifactContext(parentContext, route, { crt, gcd, equation }, bytes => Promise.resolve(sha256(bytes)));
  assert.equal(verifiedSubchecks.gcdResult.valid, true);
  assert.equal(verifiedSubchecks.equationResult.valid, true);
  await assert.rejects(subcheck.verifyArtifactContext(parentContext, {...route, case_id: "different-case"}, { crt, gcd, equation }, bytes => Promise.resolve(sha256(bytes))), /exact requested case and artifact/);
  const incompatibleRecord = await crt.sealRecord(crt.buildRecord({ residue1: "1", modulus1: "6", residue2: "2", modulus2: "9" }), bytes => Promise.resolve(sha256(bytes)));
  const incompatibleRoute = { case_id: route.case_id, artifact_sha256: "d".repeat(64) };
  const incompatibleArtifact = {...parentArtifact, artifact_sha256: incompatibleRoute.artifact_sha256, result_sha256: incompatibleRecord.content_sha256, record: incompatibleRecord};
  const incompatibleContext = {...parentContext, selected_artifact_sha256: incompatibleRoute.artifact_sha256, artifacts: [incompatibleArtifact]};
  const incompatibleSubchecks = await subcheck.verifyArtifactContext(incompatibleContext, incompatibleRoute, { crt, gcd, equation }, bytes => Promise.resolve(sha256(bytes)));
  assert.deepEqual(incompatibleSubchecks.certificate.incompatibility_witness, { divisor: "3", remainder: "1" });
  assert.equal(incompatibleSubchecks.equation.solution_family, null);
  const changedChild = structuredClone(parentContext);
  changedChild.artifacts[0].record = await crt.sealRecord({...record, certificate: {...record.certificate, linear_equation_certificate: {...record.certificate.linear_equation_certificate, inputs: {...record.certificate.linear_equation_certificate.inputs, c: "4"}}}}, bytes => Promise.resolve(sha256(bytes)));
  changedChild.artifacts[0].result_sha256 = changedChild.artifacts[0].record.content_sha256;
  await assert.rejects(subcheck.verifyArtifactContext(changedChild, route, { crt, gcd, equation }, bytes => Promise.resolve(sha256(bytes))), /parent computation record failed/);
  const tamperedRecord = structuredClone(record);
  tamperedRecord.local_metrics.derived_digits.exact_period = 1;
  assert.equal((await crt.verifyRecord(tamperedRecord, sha256)).local_metrics_valid, false);
  const tamperedDigest = structuredClone(record);
  tamperedDigest.content_sha256 = "0".repeat(64);
  assert.equal((await crt.verifyRecord(tamperedDigest, sha256)).content_digest_valid, false);

  for (let m1 = 1; m1 <= 8; m1++) {
    for (let m2 = 1; m2 <= 8; m2++) {
      for (let r1 = 0; r1 < m1; r1++) {
        for (let r2 = 0; r2 < m2; r2++) {
          compareWithEnumeration({ residue1: String(r1), modulus1: String(m1), residue2: String(r2), modulus2: String(m2) });
        }
      }
    }
  }
  process.stdout.write("PASS two-congruence solver composition, exact-period checks, tamper rejection, and exhaustive moduli 1..8 enumeration\n");
}

main().catch(error => {
  process.stderr.write(String(error && error.stack || error) + "\n");
  process.exitCode = 1;
});

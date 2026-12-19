const assert = require("node:assert/strict");
const solver = require("../ui/prototype/multi-congruence.js");

function mod(value, modulus) {
  const remainder = value % modulus;
  return remainder < 0n ? remainder + modulus : remainder;
}

function gcd(a, b) {
  while (b !== 0n) [a, b] = [b, a % b];
  return a;
}

function lcm(a, b) {
  return a / gcd(a, b) * b;
}

function compareWithEnumeration(input) {
  const certificate = solver.computeCertificate(input);
  const result = solver.verifyCertificate(certificate);
  assert.equal(result.valid, true, result.reason);
  let period = 1n;
  for (const condition of input) period = lcm(period, BigInt(condition.modulus));
  const solutions = [];
  for (let candidate = 0n; candidate < period; candidate++) {
    if (input.every(condition => mod(candidate - BigInt(condition.residue), BigInt(condition.modulus)) === 0n)) solutions.push(candidate);
  }
  if (solutions.length === 0) {
    assert.equal(certificate.outcome, "NO_COMMON_SOLUTION");
    assert.equal(certificate.solution_family, null);
  } else {
    assert.equal(certificate.outcome, "ALL_INTEGER_SOLUTIONS");
    assert.deepEqual(certificate.solution_family, { least_nonnegative: solutions[0].toString(), exact_period: period.toString() });
  }
}

const compatible = [
  { residue: "1", modulus: "4" },
  { residue: "3", modulus: "6" },
  { residue: "5", modulus: "8" }
];
const solved = solver.computeCertificate(compatible);
assert.equal(solved.outcome, "ALL_INTEGER_SOLUTIONS");
assert.deepEqual(solved.solution_family, { least_nonnegative: "21", exact_period: "24" });
assert.equal(solver.verifyCertificate(solved).valid, true);
assert.equal(solver.checkFamilyMember(solved, "-1").value, "-3");
assert.ok(solver.checkFamilyMember(solved, "-1").checks.every(item => item.matches));

const incompatibleAtSecond = solver.computeCertificate([
  { residue: "1", modulus: "4" },
  { residue: "2", modulus: "6" },
  { residue: "1", modulus: "5" }
]);
assert.equal(incompatibleAtSecond.outcome, "NO_COMMON_SOLUTION");
assert.equal(incompatibleAtSecond.failure_index, 1);
assert.deepEqual(incompatibleAtSecond.steps[0].pair_certificate.incompatibility_witness, { divisor: "2", remainder: "1" });
assert.equal(solver.verifyCertificate(incompatibleAtSecond).valid, true);

const incompatibleLater = solver.computeCertificate([
  { residue: "1", modulus: "4" },
  { residue: "3", modulus: "6" },
  { residue: "2", modulus: "8" }
]);
assert.equal(incompatibleLater.failure_index, 2);
assert.equal(solver.verifyCertificate(incompatibleLater).valid, true);

const negative = solver.computeCertificate([
  { residue: "-1", modulus: "5" },
  { residue: "2", modulus: "3" },
  { residue: "14", modulus: "15" }
]);
assert.deepEqual(negative.solution_family, { least_nonnegative: "14", exact_period: "15" });
assert.equal(solver.verifyCertificate(negative).valid, true);

const duplicate = solver.computeCertificate([
  { residue: "9", modulus: "7" },
  { residue: "2", modulus: "7" }
]);
assert.deepEqual(duplicate.solution_family, { least_nonnegative: "2", exact_period: "7" });

const maximumSystem = solver.computeCertificate([
  { residue: "0", modulus: "2" }, { residue: "0", modulus: "3" },
  { residue: "0", modulus: "5" }, { residue: "0", modulus: "7" },
  { residue: "0", modulus: "11" }, { residue: "0", modulus: "13" },
  { residue: "0", modulus: "17" }, { residue: "0", modulus: "19" }
]);
assert.deepEqual(maximumSystem.solution_family, { least_nonnegative: "0", exact_period: "9699690" });
assert.equal(solver.verifyCertificate(maximumSystem).valid, true);

const badOutput = structuredClone(solved);
badOutput.solution_family.least_nonnegative = "22";
assert.equal(solver.verifyCertificate(badOutput).valid, false);
const badBinding = structuredClone(solved);
badBinding.steps[1].pair_certificate.inputs.residue2 = "6";
assert.equal(solver.verifyCertificate(badBinding).valid, false);
const badStepIndex = structuredClone(solved);
badStepIndex.steps[0].constraint_index = 2;
assert.equal(solver.verifyCertificate(badStepIndex).valid, false);
const badFailure = structuredClone(incompatibleAtSecond);
badFailure.failure_index = 0;
assert.equal(solver.verifyCertificate(badFailure).valid, false);

assert.throws(() => solver.computeCertificate([{ residue: "0", modulus: "2" }]), /between 2 and 8/);
assert.throws(() => solver.computeCertificate(Array.from({ length: 9 }, () => ({ residue: "0", modulus: "2" }))), /between 2 and 8/);
assert.throws(() => solver.computeCertificate([{ residue: "0", modulus: "0" }, { residue: "0", modulus: "3" }]), /greater than zero/);
assert.throws(() => solver.computeCertificate([{ residue: "1".repeat(13), modulus: "2" }, { residue: "0", modulus: "3" }]), /at most 12 digits/);
assert.throws(() => solver.checkFamilyMember(incompatibleAtSecond, "0"), /only when the full congruence system is compatible/);

for (let m1 = 1; m1 <= 4; m1++) {
  for (let m2 = 1; m2 <= 4; m2++) {
    for (let m3 = 1; m3 <= 4; m3++) {
      for (let r1 = 0; r1 < m1; r1++) {
        for (let r2 = 0; r2 < m2; r2++) {
          for (let r3 = 0; r3 < m3; r3++) {
            compareWithEnumeration([
              { residue: String(r1), modulus: String(m1) },
              { residue: String(r2), modulus: String(m2) },
              { residue: String(r3), modulus: String(m3) }
            ]);
          }
        }
      }
    }
  }
}

process.stdout.write("PASS generalized multi-congruence composition, incompatibility witnesses, tamper rejection, family checks, and exhaustive 3-system enumeration for moduli 1..4\n");

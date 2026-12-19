const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const gcd = require("../ui/prototype/gcd-certificate.js");
const tool = require("../ui/prototype/integer-equation.js");

const sha256 = async bytes => crypto.createHash("sha256").update(Buffer.from(bytes)).digest("hex");

function make(a, b, c, t = "0") {
  const generated = gcd.generateCertificate({ a: String(a), b: String(b) });
  const certificate = tool.makeEquationCertificate({ a: String(a), b: String(b), c: String(c) }, generated.certificate, String(t));
  return { generated, certificate, verification: tool.verifyEquationCertificate(certificate) };
}

function assertSolved(a, b, c, t = "0") {
  const result = make(a, b, c, t);
  assert.equal(result.certificate.outcome, "ALL_INTEGER_SOLUTIONS");
  assert.equal(result.verification.valid, true, `${a}x + ${b}y = ${c} failed at t=${t}: ${result.verification.reason}`);
  const family = result.certificate.solution_family;
  assert.equal(BigInt(a) * BigInt(family.chosen.x) + BigInt(b) * BigInt(family.chosen.y), BigInt(c));
  return result;
}

async function main() {
  const ordinary = assertSolved("6", "10", "14", "-3");
  assert.deepEqual(ordinary.certificate.solution_family.primitive_steps, { x: "5", y: "-3" });
  assert.deepEqual(ordinary.certificate.solution_family.chosen, { x: "-1", y: "2" });

  assertSolved("3", "5", "-7", "4"); // coprime coefficients and negative c
  assertSolved("7", "7", "14", "3"); // equal coefficients
  assertSolved("7", "7", "0", "-2"); // zero c
  const zeroA = assertSolved("0", "5", "10", "-3");
  assert.deepEqual(zeroA.certificate.solution_family.primitive_steps, { x: "1", y: "0" });
  assertSolved("5", "0", "-10", "7");

  const impossible = make("84", "30", "-7");
  assert.equal(impossible.certificate.outcome, "NO_INTEGER_SOLUTION");
  assert.deepEqual(impossible.certificate.impossibility_witness, { divisor: "6", remainder: "5" });
  assert.equal(impossible.verification.valid, true);
  assert.equal(make("0", "5", "1").verification.valid, true);

  const bigA = "900719925474099312345678901";
  const bigB = "300239975158033104115226300";
  const bigGcd = gcd.generateCertificate({ a: bigA, b: bigB }).certificate;
  const bigC = (BigInt(bigGcd.d) * 12345678901234567890n).toString();
  const beyondFloat = assertSolved(bigA, bigB, bigC, "900719925474099312345678901");
  assert.ok(BigInt(beyondFloat.certificate.solution_family.chosen.x) * BigInt(bigA)
    + BigInt(beyondFloat.certificate.solution_family.chosen.y) * BigInt(bigB) === BigInt(bigC));

  let previous = 1n, current = 1n;
  while (current.toString().length < 99) [previous, current] = [current, previous + current];
  const highCoefficient = assertSolved(current, previous, "9".repeat(99));
  const derivedDigits = Object.values(highCoefficient.certificate.solution_family.particular)
    .map(value => value.replace(/^-/, "").length);
  assert.ok(Math.max(...derivedDigits) > tool.MAX_INPUT_DIGITS, "derived Bezout scaling needs a wider bound than the input parser");

  for (let a = 0n; a <= 18n; a++) {
    for (let b = 0n; b <= 18n; b++) {
      if (a === 0n && b === 0n) continue;
      const divisor = BigInt(gcd.generateCertificate({ a: a.toString(), b: b.toString() }).certificate.d);
      for (let c = -18n; c <= 18n; c++) {
        const result = make(a, b, c);
        assert.equal(result.verification.valid, true, `${a}x + ${b}y = ${c}: ${result.verification.reason}`);
        assert.equal(result.certificate.outcome === "ALL_INTEGER_SOLUTIONS", c % divisor === 0n);
        if (result.certificate.outcome === "ALL_INTEGER_SOLUTIONS") {
          for (let t = -3n; t <= 3n; t++) assertSolved(a, b, c, t.toString());
        }
      }
    }
  }

  const base = tool.buildRecord({ a: "6", b: "10", c: "14" }, ordinary.generated.certificate, "-3");
  const record = await tool.sealRecord(base, sha256);
  const validRecord = await tool.verifyRecord(record, sha256);
  assert.equal(record.schema_version, "mathcase-integer-equation-record-v1");
  assert.equal(validRecord.schema_valid, true);
  assert.equal(validRecord.certificate_valid, true);
  assert.equal(validRecord.content_digest_valid, true);
  assert.equal(validRecord.reference_binding_valid, true);
  assert.equal(validRecord.local_metrics_valid, true);
  assert.equal(validRecord.boundary_valid, true);

  const tamperedGcd = structuredClone(record);
  tamperedGcd.certificate.gcd_certificate.x = "0";
  assert.equal((await tool.verifyRecord(tamperedGcd, sha256)).certificate_valid, false);
  const tamperedParticular = structuredClone(record);
  tamperedParticular.certificate.solution_family.particular.x = "15";
  assert.equal((await tool.verifyRecord(tamperedParticular, sha256)).certificate_valid, false);
  const tamperedInput = structuredClone(record);
  tamperedInput.certificate.inputs.c = "15";
  assert.equal((await tool.verifyRecord(tamperedInput, sha256)).certificate_valid, false);
  const tamperedPrimitive = structuredClone(record);
  tamperedPrimitive.certificate.solution_family.primitive_steps.x = "10";
  assert.equal((await tool.verifyRecord(tamperedPrimitive, sha256)).certificate_valid, false);
  const incompleteFamily = structuredClone(ordinary.certificate);
  incompleteFamily.solution_family.primitive_steps = { x: "10", y: "-6" };
  incompleteFamily.solution_family.chosen = { x: "-16", y: "11" };
  const incompleteFamilyCheck = tool.verifyEquationCertificate(incompleteFamily);
  assert.equal(6n * -16n + 10n * 11n, 14n, "the adversarial chosen pair still satisfies the equation");
  assert.equal(incompleteFamilyCheck.valid, false);
  assert.equal(incompleteFamilyCheck.checks.chosen_pair_satisfies_equation, true);
  assert.equal(incompleteFamilyCheck.checks.chosen_pair_matches_submitted_family_parameter, true);
  assert.equal(incompleteFamilyCheck.checks.chosen_pair_matches_canonical_family_parameter, false);
  assert.equal(incompleteFamilyCheck.checks.family_steps_primitive, false);
  assert.equal(incompleteFamilyCheck.checks.all_solutions_covered, false);
  assert.match(incompleteFamilyCheck.reason, /matches the displayed family at t/);
  const tamperedChosen = structuredClone(record);
  tamperedChosen.certificate.solution_family.chosen.y = "3";
  assert.equal((await tool.verifyRecord(tamperedChosen, sha256)).certificate_valid, false);
  const tamperedWitness = structuredClone(await tool.sealRecord(tool.buildRecord({ a: "84", b: "30", c: "-7" }, gcd.generateCertificate({ a: "84", b: "30" }).certificate), sha256));
  tamperedWitness.certificate.impossibility_witness.remainder = "1";
  assert.equal((await tool.verifyRecord(tamperedWitness, sha256)).certificate_valid, false);
  const claimed = { ...record, passed: true };
  assert.equal((await tool.verifyRecord(claimed, sha256)).schema_valid, false);

  const invalidInputs = [
    [{ a: "0", b: "0", c: "0" }, /At least one input/],
    [{ a: "1", b: "2", c: "1.5" }, /signed whole integer/],
    [{ a: "1", b: "2", c: "9".repeat(101) }, /at most 100 digits/],
    [{ a: "1", b: "2", c: "0" }, /GCD certificate/]
  ];
  for (const [inputs, expected] of invalidInputs.slice(0, 3)) {
    assert.throws(() => tool.makeEquationCertificate(inputs, gcd.generateCertificate({ a: inputs.a, b: inputs.b }).certificate), expected);
  }
  assert.throws(() => tool.makeEquationCertificate({ a: "1", b: "2", c: "0" }, { d: "1", x: "0", y: "0" }), invalidInputs[3][1]);

  console.log("Integer equation certificates: solvable/impossible cases, zero/equal/coprime coefficients, negative and zero c, >100-digit derived values, primitive-family checks, reopen digest, tampering, and bounded exhaustive cases passed.");
}

main().catch(error => { console.error(error); process.exitCode = 1; });

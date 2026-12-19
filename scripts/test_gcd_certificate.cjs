const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const tool = require("../ui/prototype/gcd-certificate.js");

const sha256 = async bytes => crypto.createHash("sha256").update(Buffer.from(bytes)).digest("hex");

function ordinaryGcd(a, b) {
  while (b !== 0n) [a, b] = [b, a % b];
  return a;
}

function checkPair(a, b) {
  const generated = tool.generateCertificate({ a: String(a), b: String(b) });
  const verified = tool.verifyCertificate({ inputs: generated.inputs, certificate: generated.certificate });
  assert.equal(verified.valid, true, `generated certificate failed for ${a}, ${b}`);
  assert.equal(BigInt(generated.certificate.d), ordinaryGcd(BigInt(a), BigInt(b)));
  const trace = tool.verifyDivisionTrace(generated.inputs, generated.certificate, generated.division_trace);
  assert.equal(trace.valid, true, `generated trace failed for ${a}, ${b}`);
  return generated;
}

async function main() {
  const playbookRaw = fs.readFileSync(path.join(__dirname, "../config/taste-style-release-view.json"));
  const playbook = JSON.parse(playbookRaw.toString("utf8"));
  const reference = playbook.examples.find(example => example.id === "TS14");
  assert.equal(await sha256(playbookRaw), "74c03a17a2fb147d1e990951a101488cc1374143c4b6bb398c55e336fde9884d");
  assert.equal(playbook.record_view, "NARRATIVE_ONLY_RELEASE_VIEW");
  assert.equal(playbook.original_record_sha256, tool.REFERENCE_BINDING.source_sha256);
  const page = fs.readFileSync(path.join(__dirname, "../ui/prototype/gcd-certificate.html"), "utf8");
  assert.match(page, /original-record SHA-256 .*binding\.source_sha256/);
  assert.doesNotMatch(page, /raw SHA-256 .*binding\.source_sha256/);
  const { purpose, record_view, original_record_sha256, ...semantics } = playbook;
  assert.equal(await sha256(Buffer.from(tool.stableJson(semantics))), "cc6fad9aa1fa1293526154d3445fbdfe8d6c9c0d9bf92b4aca7fc46c4c7c1b7c");
  assert.equal(await sha256(Buffer.from(tool.stableJson(reference))), tool.REFERENCE_BINDING.example_sha256);
  for (const pinned of tool.REFERENCE_BINDING.versions) {
    const version = reference.versions.find(item => item.name === pinned.name);
    assert.ok(version, `missing pinned TS14 version ${pinned.name}`);
    assert.equal(await sha256(Buffer.from(tool.stableJson(version))), pinned.version_sha256);
    assert.equal(await sha256(Buffer.from(version.text, "utf8")), pinned.text_sha256);
  }

  const sample = checkPair(84, 30);
  assert.deepEqual(sample.certificate, { d: "6", x: "-1", y: "3" });
  assert.equal(checkPair(55, 21).certificate.d, "1");
  assert.equal(checkPair(35, 13).certificate.d, "1");
  assert.equal(checkPair(24, 24).certificate.d, "24");
  assert.equal(checkPair(0, 55).certificate.d, "55");
  assert.equal(checkPair(55, 0).certificate.d, "55");
  assert.equal(checkPair(30, 84).certificate.d, "6");
  const beyondSafeInteger = checkPair("900719925474099312345678901", "300239975158033104115226300");
  assert.ok(BigInt(beyondSafeInteger.certificate.d) > 0n);

  const independent = tool.verifyCertificate({ inputs: { a: "84", b: "30" }, certificate: { d: "6", x: "-1", y: "3" } });
  assert.equal(independent.valid, true, "certificate checker must not require a generator trace");
  assert.equal(tool.verifyCertificate({ inputs: { a: "84", b: "30" }, certificate: { d: "6", x: "0", y: "3" } }).valid, false);
  assert.equal(tool.verifyCertificate({ inputs: { a: "84", b: "30" }, certificate: { d: "2", x: "1", y: "-1" } }).valid, false);
  assert.equal(tool.verifyCertificate({ inputs: { a: "84", b: "30" }, certificate: { d: "5", x: "0", y: "1" } }).valid, false);
  const badTrace = sample.division_trace.map(row => ({ ...row }));
  badTrace[0].quotient = "1";
  assert.equal(tool.verifyDivisionTrace(sample.inputs, sample.certificate, badTrace).valid, false);
  assert.equal(tool.verifyDivisionTrace(sample.inputs, sample.certificate, null).valid, null);

  const invalidInputs = [
    [{ a: "0", b: "0" }, /At least one input/],
    [{ a: "-1", b: "3" }, /nonnegative integer/],
    [{ a: "1.5", b: "3" }, /nonnegative integer/],
    [{ a: "", b: "3" }, /nonnegative integer/],
    [{ a: "1".repeat(101), b: "3" }, /1–100/]
  ];
  for (const [input, expected] of invalidInputs) assert.throws(() => tool.generateCertificate(input), expected);

  for (let a = 0n; a <= 80n; a++) {
    for (let b = 0n; b <= 80n; b++) {
      if (a === 0n && b === 0n) continue;
      const generated = tool.generateCertificate({ a: a.toString(), b: b.toString() });
      assert.equal(BigInt(generated.certificate.d), ordinaryGcd(a, b));
      assert.equal(tool.verifyCertificate({ inputs: generated.inputs, certificate: generated.certificate }).valid, true);
    }
  }

  const recordBase = tool.buildRecord({ inputs: sample.inputs, certificate: sample.certificate }, sample.division_trace);
  const record = await tool.sealRecord(recordBase, sha256);
  const recordCheck = await tool.verifyRecord(record, sha256);
  assert.equal(record.schema_version, "mathcase-gcd-certificate-v1");
  assert.equal(recordCheck.schema_valid, true);
  assert.equal(recordCheck.certificate_valid, true);
  assert.equal(recordCheck.trace.valid, true);
  assert.equal(recordCheck.content_digest_valid, true);
  assert.equal(recordCheck.reference_binding_valid, true);
  assert.equal(recordCheck.boundary_valid, true);
  const tampered = structuredClone(record);
  tampered.certificate.x = "0";
  const tamperedCheck = await tool.verifyRecord(tampered, sha256);
  assert.equal(tamperedCheck.certificate_valid, false);
  assert.equal(tamperedCheck.content_digest_valid, false);
  const claimed = { ...record, passed: true };
  assert.equal((await tool.verifyRecord(claimed, sha256)).schema_valid, false, "an imported passed flag is outside the contract");
  assert.equal((await tool.verifyRecord(null, sha256)).schema_valid, false);

  console.log("GCD/Bézout certificate: reference pins, known cases, malformed inputs, separate checker, trace tampering, digest refusal, and 6,560 bounded pairs passed.");
}

main().catch(error => { console.error(error); process.exitCode = 1; });

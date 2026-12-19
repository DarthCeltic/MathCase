const assert = require("node:assert/strict");
const { createHash, webcrypto } = require("node:crypto");
const { verifyExport } = require("../ui/prototype/research-ledger-integrity.js");

function sha256(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

function makeEvent(record, sequence, kind, atUTC, payload, previousHash) {
  const event = {
    schema_version: record.schema_version,
    case_id: record.case_id,
    sequence,
    kind,
    at_utc: atUTC,
  };
  if (previousHash) event.previous_event_sha256 = previousHash;
  event.payload = payload;
  event.event_sha256 = "";
  const preimage = Buffer.from(JSON.stringify(event), "utf8");
  event.event_sha256 = sha256(preimage);
  return { event, preimage: preimage.toString("base64") };
}

function fixture() {
  const binding = {
    problem_id: "ledger-integrity-test",
    statement_sha256: "1".repeat(64),
    lean_statement_sha256: "2".repeat(64),
    catalog_snapshot_sha256: "3".repeat(64),
  };
  const caseInput = Buffer.from(
    `mathcase-research-case-v1\0${binding.problem_id}\0${binding.statement_sha256}\0${binding.catalog_snapshot_sha256}`,
    "utf8",
  );
  const record = {
    schema_version: "mathcase-research-evidence-v3",
    case_id: `mc-${sha256(caseInput)}`,
    binding,
    events: [],
  };
  const first = makeEvent(record, 1, "CASE_CREATED", "2026-11-14T12:00:00Z", { binding });
  const second = makeEvent(
    record,
    2,
    "M0_REVIEWED",
    "2026-11-14T12:00:01.000000001Z",
    {
      decision: "YES",
      reviewer_id: "human-reviewer",
      review_packet_sha256: "4".repeat(64),
      statement_sha256: binding.statement_sha256,
      catalog_snapshot_sha256: binding.catalog_snapshot_sha256,
    },
    first.event.event_sha256,
  );
  record.events = [first.event, second.event];
  return {
    schema_version: "mathcase-research-case-export-v1",
    action: "EXPORT",
    record,
    event_hash_preimages_base64: [first.preimage, second.preimage],
  };
}

async function main() {
  const valid = fixture();
  const result = await verifyExport(valid, webcrypto);
  assert.equal(result.eventCount, 2);
  assert.equal(result.lastEventSHA256, valid.record.events[1].event_sha256);
  assert.equal(result.record.case_id, valid.record.case_id);

  const changedField = structuredClone(valid);
  changedField.record.events[1].kind = "ATTEMPT_STARTED";
  await assert.rejects(() => verifyExport(changedField, webcrypto), /preimage does not encode/);

  const brokenLink = structuredClone(valid);
  brokenLink.record.events[1].previous_event_sha256 = "5".repeat(64);
  await assert.rejects(() => verifyExport(brokenLink, webcrypto), /does not link/);

  const changedBinding = structuredClone(valid);
  changedBinding.record.binding.statement_sha256 = "6".repeat(64);
  await assert.rejects(() => verifyExport(changedBinding, webcrypto), /case ID does not match/);

  const changedPreimage = structuredClone(valid);
  changedPreimage.event_hash_preimages_base64[1] = Buffer.from("{}", "utf8").toString("base64");
  await assert.rejects(() => verifyExport(changedPreimage, webcrypto), /hash preimage does not encode/);

  console.log("PASS: valid two-event chain verifies; changed fields, links, bindings, and preimages are rejected");
}

module.exports = { fixture };

if (require.main === module) {
  main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}

(function attachIntegrity(root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
    return;
  }
  root.MathCaseResearchLedgerIntegrity = api;
})(globalThis, function createIntegrityAPI() {
  const schemas = new Set([
    "mathcase-research-evidence-v1",
    "mathcase-research-evidence-v2",
    "mathcase-research-evidence-v3",
  ]);
  const hashPattern = /^[0-9a-f]{64}$/;
  const exportSchema = "mathcase-research-case-export-v1";
  const maxEvents = 10000;

  function requireObject(value, label) {
    if (!value || typeof value !== "object" || Array.isArray(value)) {
      throw new Error(`${label} must be an object.`);
    }
  }

  function requireHash(value, label) {
    if (typeof value !== "string" || !hashPattern.test(value)) {
      throw new Error(`${label} is not a canonical SHA-256 digest.`);
    }
  }

  function equalJSON(left, right) {
    if (left === right) return true;
    if (left === null || right === null || typeof left !== "object" || typeof right !== "object") return false;
    if (Array.isArray(left) || Array.isArray(right)) {
      return Array.isArray(left) && Array.isArray(right) &&
        left.length === right.length && left.every((item, index) => equalJSON(item, right[index]));
    }
    const leftKeys = Object.keys(left).sort();
    const rightKeys = Object.keys(right).sort();
    return leftKeys.length === rightKeys.length &&
      leftKeys.every((key, index) => key === rightKeys[index] && equalJSON(left[key], right[key]));
  }

  function decodeBase64(value, label) {
    if (typeof value !== "string" || value.length === 0 || value.length % 4 !== 0 ||
        !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(value)) {
      throw new Error(`${label} is not canonical base64.`);
    }
    let binary;
    try {
      binary = atob(value);
    } catch {
      throw new Error(`${label} is not valid base64.`);
    }
    if (btoa(binary) !== value) throw new Error(`${label} is not canonical base64.`);
    return Uint8Array.from(binary, (character) => character.charCodeAt(0));
  }

  async function sha256Hex(bytes, cryptoAPI) {
    const digest = await cryptoAPI.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
  }

  function exactKeys(value, allowed, label) {
    const keys = Object.keys(value).sort();
    const expected = [...allowed].sort();
    if (!equalJSON(keys, expected)) throw new Error(`${label} has missing or unexpected fields.`);
  }

  async function verifyExport(value, cryptoAPI = globalThis.crypto) {
    if (!cryptoAPI?.subtle || typeof atob !== "function" || typeof btoa !== "function") {
      throw new Error("This browser does not provide the cryptography needed to check the event chain. Open the page on localhost or HTTPS.");
    }
    requireObject(value, "Export");
    exactKeys(value, ["schema_version", "action", "record", "event_hash_preimages_base64"], "Export");
    if (value.schema_version !== exportSchema || value.action !== "EXPORT") {
      throw new Error("This is not a MathCase verified case export.");
    }

    const record = value.record;
    requireObject(record, "Record");
    exactKeys(record, ["schema_version", "case_id", "binding", "events"], "Record");
    if (!schemas.has(record.schema_version)) throw new Error("The record uses an unsupported evidence schema.");
    const binding = record.binding;
    requireObject(binding, "Case binding");
    if (typeof binding.problem_id !== "string" || !binding.problem_id.trim()) throw new Error("The case problem ID is missing.");
    requireHash(binding.statement_sha256, "Statement binding");
    requireHash(binding.catalog_snapshot_sha256, "Catalog binding");
    if (Object.hasOwn(binding, "lean_statement_sha256")) requireHash(binding.lean_statement_sha256, "Lean statement binding");

    const caseInput = new TextEncoder().encode(
      `mathcase-research-case-v1\u0000${binding.problem_id}\u0000${binding.statement_sha256}\u0000${binding.catalog_snapshot_sha256}`,
    );
    const expectedCaseID = `mc-${await sha256Hex(caseInput, cryptoAPI)}`;
    if (record.case_id !== expectedCaseID) {
      throw new Error(`The case ID does not match its statement and catalog bindings. Computed ${expectedCaseID}.`);
    }

    if (!Array.isArray(record.events) || record.events.length === 0 || record.events.length > maxEvents) {
      throw new Error("The exported event list is empty or exceeds the 10,000-event browser limit.");
    }
    const preimages = value.event_hash_preimages_base64;
    if (!Array.isArray(preimages) || preimages.length !== record.events.length) {
      throw new Error("The export does not provide one hash preimage for every event.");
    }

    let previousHash = "";
    let previousTime = -Infinity;
    for (const [index, event] of record.events.entries()) {
      const label = `Event ${index + 1}`;
      requireObject(event, label);
      const expectedEventKeys = ["schema_version", "case_id", "sequence", "kind", "at_utc", "payload", "event_sha256"];
      if (event.previous_event_sha256 !== undefined) expectedEventKeys.push("previous_event_sha256");
      exactKeys(event, expectedEventKeys, label);
      if (event.schema_version !== record.schema_version || event.case_id !== record.case_id ||
          !Number.isSafeInteger(event.sequence) || event.sequence !== index + 1) {
        throw new Error(`${label} has an unexpected schema, case ID, or sequence.`);
      }
      if (typeof event.kind !== "string" || !event.kind.trim() || !event.payload || typeof event.payload !== "object") {
        throw new Error(`${label} kind or payload is invalid.`);
      }
      if (event.previous_event_sha256 !== undefined) requireHash(event.previous_event_sha256, `${label} previous-event hash`);
      if ((event.previous_event_sha256 || "") !== previousHash) throw new Error(`${label} does not link to the prior event hash.`);
      requireHash(event.event_sha256, `${label} event hash`);
      if (typeof event.at_utc !== "string" ||
          !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z$/.test(event.at_utc)) {
        throw new Error(`${label} timestamp is not UTC RFC3339Nano.`);
      }
      const timestamp = Date.parse(event.at_utc);
      if (!Number.isFinite(timestamp) || timestamp < previousTime) throw new Error(`${label} timestamp is invalid or moves backward.`);
      previousTime = timestamp;

      const bytes = decodeBase64(preimages[index], `${label} hash preimage`);
      let decoded;
      try {
        decoded = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
      } catch {
        throw new Error(`${label} hash preimage is not valid UTF-8 JSON.`);
      }
      requireObject(decoded, `${label} hash preimage`);
      const expectedPreimage = {
        schema_version: event.schema_version,
        case_id: event.case_id,
        sequence: event.sequence,
        kind: event.kind,
        at_utc: event.at_utc,
      };
      if (event.previous_event_sha256 !== undefined) expectedPreimage.previous_event_sha256 = event.previous_event_sha256;
      expectedPreimage.payload = event.payload;
      expectedPreimage.event_sha256 = "";
      if (!equalJSON(decoded, expectedPreimage)) throw new Error(`${label} hash preimage does not encode the displayed event fields.`);
      if (await sha256Hex(bytes, cryptoAPI) !== event.event_sha256) throw new Error(`${label} hash does not match its preimage.`);
      previousHash = event.event_sha256;
    }

    return Object.freeze({
      record,
      eventCount: record.events.length,
      lastEventSHA256: previousHash,
      lastEventAtUTC: record.events[record.events.length - 1].at_utc,
    });
  }

  return Object.freeze({ verifyExport });
});

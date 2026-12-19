const assert = require("node:assert/strict");
const chronology = require("../ui/prototype/project-chronology.js");
const metadata = require("../config/project-chronology.json");

const opened = chronology.parseProjectChronology(metadata);
const dayMs = 24 * 60 * 60 * 1000;

assert.equal(opened.anchor, "2026-10-20T00:14:33.538Z");
assert.deepEqual(chronology.calculateProjectAge(opened.anchorMs, opened.anchorMs), {
  status: "started", projectDay: 1, elapsedDays: 0, elapsedHours: 0, elapsedMs: 0,
});
const justBeforeDayTwo = chronology.calculateProjectAge(opened.anchorMs, opened.anchorMs + dayMs - 1);
assert.equal(justBeforeDayTwo.projectDay, 1);
assert.equal(justBeforeDayTwo.elapsedDays, 0);
assert.equal(justBeforeDayTwo.elapsedHours, 23);
const exactlyDayTwo = chronology.calculateProjectAge(opened.anchorMs, opened.anchorMs + dayMs);
assert.equal(exactlyDayTwo.projectDay, 2);
assert.equal(exactlyDayTwo.elapsedDays, 1);
assert.equal(exactlyDayTwo.elapsedHours, 0);
const sundayNoon = chronology.calculateProjectAge(opened.anchorMs, opened.anchorMs + 5 * dayMs + 15 * 60 * 60 * 1000);
assert.equal(chronology.formatProjectAge(sundayNoon), "Day 6 · 5 days, 15 hours elapsed");
assert.equal(chronology.calculateProjectAge(opened.anchorMs, opened.anchorMs - 1).status, "not_started");

const localStart = chronology.formatProjectStart(opened.anchorMs, "America/New_York");
assert.match(localStart, /October 19, 2026/);
assert.match(localStart, /8:14:33 PM EDT/);
assert.equal(opened.projectTimezone, "America/New_York");
assert.equal(opened.anchorEpochSeconds, 1792455273);
assert.deepEqual(Object.keys(metadata).sort(), ["anchor_definition", "anchor_epoch_seconds", "project_start_anchor_utc", "project_timezone", "schema_version"]);
assert.throws(() => chronology.parseProjectChronology({ ...metadata, schema_version: "unsupported" }), /unsupported schema/);
assert.throws(() => chronology.parseProjectChronology({ ...metadata, extra: {} }), /unsupported fields/);
assert.throws(() => chronology.parseProjectChronology({ ...metadata, project_start_anchor_utc: "2026-02-30T00:00:00.000Z" }), /valid UTC date/);
assert.throws(() => chronology.parseProjectChronology({ ...metadata, project_start_anchor_utc: "2026-10-20T00:14:33Z" }), /ISO UTC timestamp/);
for (const anchor_epoch_seconds of [1, 1792455273.5, "1792455273", NaN]) {
  assert.throws(() => chronology.parseProjectChronology({ ...metadata, anchor_epoch_seconds }), /inconsistent epoch timestamp/);
}
for (const project_timezone of ["", null, "Unknown/Zone"]) {
  assert.throws(() => chronology.parseProjectChronology({ ...metadata, project_timezone }), /display timezone/);
}
assert.throws(() => chronology.parseProjectChronology({ ...metadata, anchor_definition: "" }), /define its start timestamp/);

process.stdout.write("project chronology v2 anchor, epoch, timezone, schema, and day-boundary checks passed\n");

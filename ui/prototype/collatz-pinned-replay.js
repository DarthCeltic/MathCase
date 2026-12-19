(function () {
  "use strict";

  const API_PATH = "/api/collatz-pinned-replay";
  const FILE_API_PATH = "/api/collatz-pinned-replay-file";
  const FILE_LABELS = {
    "README.md": "Replay summary and reproduction steps",
    "manifest.tsv": "Pinned source-module manifest",
    "run-results.tsv": "Per-module replay results",
    "shard-receipts.jsonl": "Per-shard receipts and hashes",
    "axiom-group-receipts.jsonl": "Grouped axiom-audit receipts",
    "m20-aggregate-m0-packet.md": "Human review packet for the combined statement covering 1,048,576 remainder classes",
  };

  const panel = document.getElementById("collatz-pinned-replay");
  if (!panel) return;

  const status = document.getElementById("collatz-replay-status");
  const summaryNode = document.getElementById("collatz-replay-summary");
  const scopeNode = document.getElementById("collatz-replay-scope");
  const filesNode = document.getElementById("collatz-replay-files");
  const manifestNode = document.getElementById("collatz-replay-manifest");
  const refreshButton = document.getElementById("collatz-replay-refresh");

  function formatCount(value) {
    return Number.isSafeInteger(value) ? value.toLocaleString("en-US") : "unavailable";
  }

  function humanizeFileName(filePath) {
    const basename = String(filePath).split(/[\\/]/).pop() || "evidence record";
    const knownLabel = FILE_LABELS[basename];
    if (knownLabel) return knownLabel;
    return basename
      .replace(/\.[^.]+$/, "")
      .replace(/^m\d+(?:-m\d+)?-/i, "")
      .replace(/[-_]+/g, " ")
      .replace(/\b[a-z]/g, (letter) => letter.toUpperCase()) || "Evidence record";
  }

  function humanizeStorageLocation(filePath) {
    const parts = String(filePath).replace(/\\/g, "/").split("/").filter(Boolean);
    const humanParts = parts.map((part, index) => {
      if (part === "research") return "Research archive";
      if (part === "collatz") return "Collatz";
      if (part === "pinned-replay") return "Pinned replay";
      if (/^\d{4}-\d{2}-\d{2}-m\d+-m\d+$/i.test(part)) {
        const date = part.slice(0, 10);
        const parsed = new Date(date + "T00:00:00Z");
        const readableDate = Number.isNaN(parsed.getTime())
          ? date
          : new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }).format(parsed);
        return readableDate + " saved run";
      }
      if (index === parts.length - 1) return humanizeFileName(part);
      return part.replace(/[-_]+/g, " ").replace(/\b[a-z]/g, (letter) => letter.toUpperCase());
    });
    return humanParts.join(" → ") || "MathCase research archive";
  }

  function setUnavailable(error) {
    panel.dataset.state = "unavailable";
    status.textContent = "Evidence unavailable";
    status.className = "tag blocked";
    summaryNode.textContent = String(error && error.message ? error.message : error);
    scopeNode.textContent = "No replay claim is displayed until the manifest and its inventory can be reopened.";
    filesNode.replaceChildren();
    manifestNode.textContent = "Manifest could not be verified.";
  }

  function render(payload) {
    if (!payload || payload.schema_version !== "mathcase-collatz-pinned-replay-view-v1"
      || payload.status !== "HASH_VERIFIED_READ_ONLY" || payload.gate_effect !== "NONE"
      || !/^[0-9a-f]{64}$/.test(payload.manifest_sha256 || "")) {
      throw new Error("The replay summary did not match its read-only schema or pinned manifest.");
    }

    const counts = payload.summary && payload.summary.module_counts;
    const summary = payload.summary || {};
    const total = counts && counts.total;
    const axiomCounts = summary.axiom_counts || {};
    const axiomEntries = Object.entries(axiomCounts);
    const numericTotals = [
      total, counts && counts.m15, counts && counts.m16, counts && counts.m18, counts && counts.m20,
      summary.modules_passed, summary.modules_failed, summary.axiom_groups,
      summary.axiom_queries_expected, summary.axiom_queries_reported, summary.sorry_ax_reports,
    ];
    if (!numericTotals.every(Number.isSafeInteger) || summary.modules_passed + summary.modules_failed !== total
      || summary.axiom_queries_expected !== summary.axiom_queries_reported
      || !axiomEntries.length || !axiomEntries.every(([, count]) => Number.isSafeInteger(count))) {
      throw new Error("The displayed replay totals did not pass consistency checks.");
    }

    const axiomNames = Object.keys(axiomCounts);
    const remainderGroups = [
      "32,768 possible remainders: " + formatCount(counts.m15) + " files",
      "65,536 possible remainders: " + formatCount(counts.m16) + " files",
      "262,144 possible remainders: " + formatCount(counts.m18) + " files",
      "1,048,576 possible remainders: " + formatCount(counts.m20) + " files",
    ].join("; ");
    const axiomText = axiomNames.length
      ? axiomNames.map((name) => name + " " + formatCount(axiomCounts[name])).join(", ")
      : "not recorded";
    summaryNode.textContent = formatCount(summary.modules_passed) + "/" + formatCount(total)
      + " Lean shard files compiled. Saved files by remainder-group size: " + remainderGroups + ". "
      + formatCount(summary.axiom_queries_reported) + " theorem declarations were audited in "
      + formatCount(summary.axiom_groups) + " groups; axiom reports list " + axiomText + " and "
      + formatCount(summary.sorry_ax_reports) + " sorryAx occurrences.";

    scopeNode.textContent = String(payload.claim_boundary || "Claim boundary unavailable.")
      + " The Nov. 13 replay snapshot recorded the combined-result status as ‘"
      + String(payload.composition && payload.composition.status || "status unavailable")
      + "’; that is historical snapshot metadata, not a current review or run status. No proof gate is changed.";
    status.textContent = "Manifest pinned · files checked on open";
    status.className = "tag";
    panel.dataset.state = "ready";
    manifestNode.textContent = "Manifest SHA-256: " + payload.manifest_sha256
      + " · source commit: " + String(payload.source_commit || "not recorded")
      + " · Lean " + String(payload.toolchain && payload.toolchain.lean_version || "not recorded")
      + " · Mathlib " + String(payload.toolchain && payload.toolchain.mathlib_tag || "not recorded")
      + " · recorded " + String(payload.finished_at_eastern || "time unavailable")
      + ". Opening a receipt is read-only and does not recompile its theorem.";

    filesNode.replaceChildren();
    for (const file of Array.isArray(payload.files) ? payload.files : []) {
      if (!file || typeof file.path !== "string" || !/^[0-9a-f]{64}$/.test(file.sha256 || "")) continue;
      const row = document.createElement("div");
      row.className = "collatz-replay-file";
      const label = document.createElement("p");
      const link = document.createElement("a");
      const query = new URLSearchParams({ path: file.path, sha256: file.sha256 });
      link.href = FILE_API_PATH + "?" + query.toString();
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.className = "link";
      link.textContent = humanizeFileName(file.path);
      label.appendChild(link);
      row.appendChild(label);
      const location = document.createElement("details");
      const locationSummary = document.createElement("summary");
      locationSummary.textContent = "Where this record lives";
      const path = document.createElement("p");
      path.textContent = humanizeStorageLocation(file.path);
      const fingerprint = document.createElement("p");
      fingerprint.textContent = formatCount(file.bytes) + " bytes · SHA-256 " + file.sha256;
      location.append(locationSummary, path, fingerprint);
      row.appendChild(location);
      filesNode.appendChild(row);
    }
    if (!filesNode.childElementCount) {
      filesNode.textContent = "No inventoried replay files are linked.";
    }
  }

  async function load() {
    refreshButton.disabled = true;
    status.textContent = "Checking the pinned inventory…";
    status.className = "tag proposed";
    panel.dataset.state = "loading";
    try {
      const response = await fetch(API_PATH, { cache: "no-store", credentials: "same-origin" });
      let payload = {};
      try {
        payload = await response.json();
      } catch {
        throw new Error("The local replay endpoint returned invalid JSON.");
      }
      if (!response.ok) throw new Error(payload.error || "Replay evidence is unavailable (HTTP " + response.status + ").");
      render(payload);
    } catch (error) {
      setUnavailable(error);
    } finally {
      refreshButton.disabled = false;
    }
  }

  refreshButton.addEventListener("click", () => void load());
  void load();
})();

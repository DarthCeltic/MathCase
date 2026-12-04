(function installMathCaseTrustLabels(root) {
  "use strict";

  const SEARCH_ONLY_LEAN_TAG = "lean/formal-check";

  function visibleSearchTags(tags, claimClass) {
    const values = Array.isArray(tags) ? tags.filter((tag) => typeof tag === "string" && tag) : [];
    if (claimClass === "lean_kernel_checked") return values.slice();
    return values.filter((tag) => tag !== SEARCH_ONLY_LEAN_TAG);
  }

  function formatEvidence(claimClass, checkClass, tags) {
    const claim = claimClass || "bounded_computation";
    const check = checkClass || "historical_saved_receipt";
    const searchTags = visibleSearchTags(tags, claim);
    return `Claim: ${claim}. Check: ${check}. Search tags: ${searchTags.join(", ") || "none"}.`;
  }

  root.MathCaseTrustLabels = { visibleSearchTags, formatEvidence };
})(window);

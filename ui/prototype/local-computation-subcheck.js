(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.MathCaseLocalComputationSubcheck = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const DIGEST = /^[0-9a-f]{64}$/;
  const CASE_ID = /^[a-z0-9][a-z0-9_-]{2,95}$/;

  function parseRoute(search) {
    const params = new URLSearchParams(String(search || ""));
    if (!params.has("case_id") && !params.has("artifact_sha256")) return null;
    if (params.size !== 2 || !params.has("case_id") || !params.has("artifact_sha256")) {
      throw new Error("A case-bound subcheck needs exactly one case_id and one artifact_sha256.");
    }
    const caseValues = params.getAll("case_id"), digestValues = params.getAll("artifact_sha256");
    if (caseValues.length !== 1 || digestValues.length !== 1 || !CASE_ID.test(caseValues[0]) || !DIGEST.test(digestValues[0])) {
      throw new Error("The case or saved-artifact identity is malformed.");
    }
    return { case_id: caseValues[0], artifact_sha256: digestValues[0] };
  }

  function stableJson(value) {
    if (Array.isArray(value)) return "[" + value.map(stableJson).join(",") + "]";
    if (value && typeof value === "object") {
      return "{" + Object.keys(value).sort().map(key => JSON.stringify(key) + ":" + stableJson(value[key])).join(",") + "}";
    }
    return JSON.stringify(value);
  }

  async function verifyArtifactContext(context, route, tools, digest) {
    if (!context || context.schema_version !== "mathcase-local-computation-artifact-context-v1"
      || context.kind !== "LOCAL_ARITHMETIC_TASK" || context.case_id !== route.case_id
      || context.selected_artifact_sha256 !== route.artifact_sha256 || !DIGEST.test(context.dossier_sha256 || "")
      || !DIGEST.test(context.artifact_parent_dossier_sha256 || "") || !Array.isArray(context.artifacts)
      || context.artifacts.length !== 1) {
      throw new Error("The server did not reopen the exact requested case and artifact.");
    }
    const artifact = context.artifacts[0];
    if (!artifact || artifact.case_id !== route.case_id || artifact.artifact_sha256 !== route.artifact_sha256
      || artifact.parent_dossier_sha256 !== context.artifact_parent_dossier_sha256
      || artifact.record?.content_sha256 !== artifact.result_sha256) {
      throw new Error("The saved artifact, parent dossier, and result record are not bound together.");
    }
    const parentRecord = await tools.crt.verifyRecord(artifact.record, digest);
    if (!parentRecord.schema_valid || !parentRecord.certificate_valid || !parentRecord.content_digest_valid
      || !parentRecord.reference_binding_valid || !parentRecord.local_metrics_valid || !parentRecord.boundary_valid) {
      throw new Error("The parent computation record failed its independent certificate, digest, reference, metric, or scope check.");
    }
    const certificate = artifact.record.certificate;
    const inputs = certificate.inputs;
    const gcdResult = tools.gcd.verifyCertificate({
      inputs: { a: inputs.modulus1, b: inputs.modulus2 },
      certificate: certificate.gcd_certificate
    });
    if (!gcdResult.valid) throw new Error("The embedded Bézout certificate failed the existing GCD verifier.");
    const equation = certificate.linear_equation_certificate;
    const expectedEquationInputs = {
      a: inputs.modulus1,
      b: inputs.modulus2,
      c: certificate.residue_difference
    };
    if (stableJson(equation?.inputs) !== stableJson(expectedEquationInputs)
      || stableJson(equation?.gcd_certificate) !== stableJson(gcdResult.certificate)) {
      throw new Error("The embedded integer equation is not the exact equation derived from this case.");
    }
    const equationResult = tools.equation.verifyEquationCertificate(equation);
    if (!equationResult.valid) throw new Error("The embedded equation certificate failed the existing integer-equation verifier.");
    if (certificate.outcome === "NO_COMMON_SOLUTION") {
      if (equation.outcome !== "NO_INTEGER_SOLUTION" || equation.solution_family !== null
        || stableJson(certificate.incompatibility_witness) !== stableJson(equation.impossibility_witness)) {
        throw new Error("The no-solution witness does not match the checked equation; no family can be shown.");
      }
    } else if (certificate.outcome !== "ALL_INTEGER_SOLUTIONS" || equation.outcome !== "ALL_INTEGER_SOLUTIONS") {
      throw new Error("The parent result and checked equation have incompatible outcomes.");
    }
    return { context, artifact, record: artifact.record, certificate, parentRecord, gcdResult, equation, equationResult };
  }

  async function load(search, tools, fetcher = fetch.bind(globalThis), digest) {
    const route = parseRoute(search);
    if (!route) return null;
    const query = new URLSearchParams(route);
    const response = await fetcher("/api/local-computation-artifact?" + query.toString(), { cache: "no-store", credentials: "same-origin" });
    let context;
    try { context = await response.json(); }
    catch { throw new Error("The exact computation lookup returned an unreadable response."); }
    if (!response.ok) throw new Error(context.error || "The saved case-bound artifact is unavailable.");
    return verifyArtifactContext(context, route, tools, digest);
  }

  function routeQuery(route) {
    const params = new URLSearchParams({ case_id: route.case_id, artifact_sha256: route.artifact_sha256 });
    return params.toString();
  }

  function computationHref(route) {
    return "index.html#case/" + encodeURIComponent(route.case_id) + "/understand?artifact_sha256=" + encodeURIComponent(route.artifact_sha256);
  }

  function subcheckHref(page, route) {
    return page + "?" + routeQuery(route);
  }

  function renderIdentity(document, target, loaded, backLink) {
    target.replaceChildren();
    const context = loaded.context, artifact = loaded.artifact;
    const title = context.title || context.case_id;
    const summary = document.createElement("p");
    summary.textContent = "Case: " + title + " · " + context.case_id + " · exact artifact reopened and independently checked.";
    target.appendChild(summary);
    const revision = document.createElement("p");
    const latest = Number(context.latest_case_version || context.case_version);
    revision.textContent = "Attached dossier revision " + context.case_version
      + (latest > context.case_version ? " · current dossier revision is " + latest + " · viewing the pinned older computation" : " · current saved revision");
    target.appendChild(revision);
    const details = document.createElement("details");
    const summaryNode = document.createElement("summary"); summaryNode.textContent = "Technical identity · digest types";
    const pre = document.createElement("pre"); pre.className = "code";
    pre.textContent = [
      "Case ID: " + context.case_id,
      "Attached dossier raw-file SHA-256: " + context.dossier_sha256,
      "Parent dossier raw-file SHA-256: " + context.artifact_parent_dossier_sha256,
      "M0 catalog snapshot content digest: " + context.catalog_snapshot_sha256,
      "Problem statement digest: " + context.problem_statement_sha256,
      "Artifact raw-file SHA-256: " + artifact.artifact_sha256,
      "Canonical arithmetic-record content digest: " + artifact.record.content_sha256
    ].join("\n");
    details.append(summaryNode, pre);
    target.appendChild(details);
    const back = document.createElement("p"), link = document.createElement("a");
    link.className = "link"; link.href = computationHref({ case_id: context.case_id, artifact_sha256: artifact.artifact_sha256 });
    link.textContent = "Back to this exact computation"; back.appendChild(link); target.appendChild(back);
    if (backLink) backLink.href = subcheckHref("gcd-certificate.html", { case_id: context.case_id, artifact_sha256: artifact.artifact_sha256 });
    return { case_title: title };
  }

  return { parseRoute, verifyArtifactContext, load, routeQuery, computationHref, subcheckHref, renderIdentity };
});

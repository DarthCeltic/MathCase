"""Bind independently replayed receipts to the exact obligations they checked."""
from __future__ import annotations

import hashlib

from mathcase.client import ClientRefusal, CaseLog, canonical, digest, formal_claim, snapshot


MODES = ("proposed", "tested", "finite_exhaustive", "analytical", "kernel_checked", "judge_accepted")


def make_obligation(*, identifier: str, assumptions: list[str], conclusion: str, mode: str,
                    dependencies: list[str], check_request: dict) -> dict:
    """Define a claim and its explicit formal check before attaching evidence."""
    if (not isinstance(identifier, str) or not identifier.strip() or not isinstance(conclusion, str)
            or not conclusion.strip() or mode not in MODES or not isinstance(assumptions, list)
            or not all(isinstance(x, str) and x.strip() for x in assumptions)
            or not isinstance(dependencies, list) or not all(isinstance(x, str) and x.strip() for x in dependencies)
            or len(set(dependencies)) != len(dependencies) or identifier in dependencies
            or not isinstance(check_request, dict) or set(check_request) != {"name", "arguments"}
            or not isinstance(check_request["arguments"], dict)):
        raise ClientRefusal("OBLIGATION_INVALID", "Provide a valid claim, mode and dependencies.", "obligation")
    if conclusion != formal_claim(check_request["name"], check_request["arguments"]):
        raise ClientRefusal("CLAIM_CHANGED", "Use the exact formal claim for the check.", "conclusion")
    body = {"id": identifier, "assumptions": assumptions, "conclusion": conclusion,
            "proof_mode": mode, "dependencies": dependencies, "check_request": check_request}
    return {**snapshot(body), "definition_sha256": digest(body)}


def bind_evidence(obligation: dict, log: CaseLog, *, reference: str, project: str, task: str,
                  artifact: bytes, domain_argument: dict[str, str] | None = None) -> dict:
    """Use the local replay log as authority for the evidence and artifact."""
    body = {k: v for k, v in obligation.items() if k != "definition_sha256"}
    if obligation.get("definition_sha256") != digest(body):
        raise ClientRefusal("OBLIGATION_CHANGED", "Recreate the obligation and review its evidence.", "obligation")
    mode = obligation.get("proof_mode")
    if mode not in {"tested", "finite_exhaustive"}:
        raise ClientRefusal("PROOF_MODE_UNSUPPORTED", "Attach evidence for the declared proof mode.", "proof_mode")
    record = log.verified(reference, project, task)
    capture, replay = record["capture"], record["replay"]
    if not isinstance(artifact, bytes) or capture.get("candidate_sha256") != hashlib.sha256(artifact).hexdigest():
        raise ClientRefusal("ARTIFACT_CHANGED", "Check and approve the new artifact.", "candidate_sha256")
    if (capture.get("claim") != obligation.get("conclusion")
            or canonical(capture.get("request")) != canonical(obligation.get("check_request"))
            or capture["claim"] != formal_claim(capture["request"]["name"], capture["request"]["arguments"])):
        raise ClientRefusal("CLAIM_CHANGED", "Check the exact obligation conclusion.", "conclusion")
    summary, receipt = capture["summary"], capture["receipt"]
    if replay.get("recomputed") is not True or summary.get("claim_truth") != "true":
        raise ClientRefusal("EVIDENCE_NOT_TRUE", "Obtain a recomputed true claim.", "receipt")
    if receipt.get("verdict") == "FINITE_TRUE":
        points, checked = receipt.get("domain_points"), receipt.get("points_checked")
        if type(points) is not int or points <= 0 or type(checked) is not int or checked != points:
            raise ClientRefusal("EMPTY_OR_INCOMPLETE_DOMAIN", "Check the entire nonempty declared domain.", "domain_points")
    elif mode == "finite_exhaustive":
        raise ClientRefusal("FINITE_EVIDENCE_REQUIRED", "Use a complete finite-domain receipt.", "receipt")
    if summary.get("domain_argument_required"):
        exclusions = summary.get("exclusions")
        if (not isinstance(exclusions, list) or not exclusions or not isinstance(domain_argument, dict)
                or set(domain_argument) != set(exclusions)
                or not all(isinstance(v, str) and v.strip() for v in domain_argument.values())):
            raise ClientRefusal("DOMAIN_ARGUMENT_REQUIRED", "Give an argument for each exclusion.", "domain_argument")
    return {"obligation_id": obligation["id"], "definition_sha256": obligation["definition_sha256"],
            "candidate_sha256": capture["candidate_sha256"], "reference": capture["reference"],
            "receipt_sha256": capture["receipt_sha256"], "proof_mode": mode, "scope": summary.get("scope"),
            "domain_argument": snapshot(domain_argument)}


def ready_obligations(obligations: list[dict], bindings: list[dict], artifact: bytes,
                      log: CaseLog, *, project: str, task: str) -> bool:
    """Revalidate every binding and require all dependencies, with no cycles."""
    ids = [item.get("id") for item in obligations]
    if not ids or len(set(ids)) != len(ids) or len(bindings) != len(ids):
        return False
    by_id = {item.get("obligation_id"): item for item in bindings}
    if len(by_id) != len(ids):
        return False
    done, pending = set(), list(obligations)
    while pending:
        remaining = []
        for item in pending:
            binding = by_id.get(item.get("id"), {})
            try:
                expected = bind_evidence(item, log, reference=binding.get("reference"),
                                         project=project, task=task, artifact=artifact,
                                         domain_argument=binding.get("domain_argument"))
            except (ClientRefusal, KeyError, TypeError):
                return False
            if canonical(binding) != canonical(expected):
                return False
            deps = item.get("dependencies")
            if not isinstance(deps, list) or not set(deps) <= set(ids):
                return False
            if set(deps) <= done:
                done.add(item["id"])
            else:
                remaining.append(item)
        if len(remaining) == len(pending):
            return False
        pending = remaining
    return True

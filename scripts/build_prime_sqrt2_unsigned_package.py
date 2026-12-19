#!/usr/bin/env python3
"""Build a deterministic, private, unsigned review package from frozen evidence.

The input inventory is a private review artifact outside Git. This command
rechecks every listed file before packaging it and records only evidence and
gate limitations. It never signs, publishes, or dispatches a provider call.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import zipfile


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    REPO_ROOT
    / "data"
    / "local"
    / "verification"
    / "prime-sqrt2-unsigned-review-package-r6"
)
FIXED_ZIP_TIME = (2026, 10, 30, 0, 0, 0)
FOLLOWUP_ROOT = "data/local/verification/prime-sqrt2-child-m4-r1"
FOLLOWUP_ROLE_SUFFIXES = {
    "snapshot_manifest": ("/manifests/", "mathcase-lean-snapshot-recovered-", ".json"),
    "build_receipt": ("/manifests/", "mathcase-lean-snapshot-build-recovered-", ".json"),
    "recovery_evidence": ("/manifests/", "mathcase-lean-snapshot-recovery-", ".json"),
    "failed_attempt": ("/manifests/", "mathcase-lean-snapshot-attempt-", ".json"),
    "source_manifest": ("/manifests/", "mathcase-lean-source-", ".jsonl"),
    "source_stage_receipt": ("/manifests/", "mathcase-lean-source-stage-", ".json"),
    "final_build_log": ("/logs/lean-snapshot-recovery/", "docker-build-stderr-final.log", "docker-build-stderr-final.log"),
    "image_inspection": ("/logs/lean-snapshot-recovery/", "snapshot-image-inspect.json", "snapshot-image-inspect.json"),
    "compiled_inventory": ("/logs/lean-snapshot-recovery/", "compiled-snapshot-inventory.jsonl", "compiled-snapshot-inventory.jsonl"),
    "post_build_summary": ("/logs/lean-snapshot-recovery/", "post-build-summary.json", "post-build-summary.json"),
    "pre_build_summary": ("/logs/lean-snapshot-recovery/", "pre-build-summary.json", "pre-build-summary.json"),
    "replay_receipt_1": ("/standard-child-m4-receipts/", "lean-", ".json"),
    "replay_receipt_2": ("/standard-child-m4-receipts/", "lean-", ".json"),
}
FORBIDDEN_FOLLOWUP_PATH_TOKENS = (
    "m7",
    "answer-key",
    "answer_key",
    "answerkey",
    "trial-order",
    "trial_order",
    "task-set",
    "task_set",
)
EXPECTED_CHILD_IMPORT = "MathCaseSqrtTwoInfiniteDescent"
EXPECTED_CHILD_PROOF = "by exact MathCaseInfiniteDescent.sqrt_two_irrational"
EXPECTED_PROBLEM_ID = "prime-sqrt2-positive-pair-descent"
EXPECTED_PROBLEM_STATEMENT = "There are no positive natural numbers p and q with p squared equal to 2 times q squared. Consequently, the real square root of 2 is irrational."
EXPECTED_LEAN_STATEMENT = "Irrational (Real.sqrt (2 : ℝ))"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lean_snapshot_id(source_manifest_sha256: str, build_receipt_sha256: str, image_digest: str, project_snapshot_sha256: str) -> str:
    digest = hashlib.sha256(b"mathcase-lean-snapshot-v1\0")
    for value in (source_manifest_sha256, build_receipt_sha256, image_digest, project_snapshot_sha256):
        encoded = value.encode("utf-8")
        digest.update(struct.pack(">Q", len(encoded)))
        digest.update(encoded)
    return digest.hexdigest()


def canonical_json(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def validate_replay_identity(
    replay: object,
    role_path: str,
    problem_id: str,
    statement_sha256: str,
    expected_source: str,
    snapshot_id: str,
    image_digest: str,
    project_snapshot_sha256: str,
    seen_evidence_ids: set[str],
    seen_execution_ids: set[str],
) -> dict[str, str]:
    if not isinstance(replay, dict):
        raise ValueError("child replay receipt must be a JSON object")
    execution = replay.get("sandbox_execution") or {}
    if not isinstance(execution, dict):
        raise ValueError("child replay receipt execution record must be an object")
    evidence_id = replay.get("evidence_id")
    execution_id = execution.get("container_name")
    path_id = Path(role_path).stem
    if not isinstance(evidence_id, str) or not evidence_id or not isinstance(execution_id, str) or not execution_id:
        raise ValueError("child replay receipt omits its unique evidence or execution ID")
    if evidence_id != path_id or evidence_id in seen_evidence_ids or execution_id in seen_execution_ids:
        raise ValueError("child M4 replay has a mismatched or duplicate evidence/path/execution identity")
    if replay.get("schema_version") != "mathcase-lean-verification-v3" or replay.get("status") != "TIMED_OUT" or replay.get("problem_id") != problem_id:
        raise ValueError("child replay receipt is not a timeout for the exact unsigned intake problem")
    expected_proof_sha = sha256(EXPECTED_CHILD_PROOF.encode("utf-8"))
    if replay.get("problem_statement_sha256") != statement_sha256 or replay.get("proof_sha256") != expected_proof_sha or replay.get("input_proof") != EXPECTED_CHILD_PROOF:
        raise ValueError("child replay receipt statement or proof does not match the exact candidate")
    if replay.get("generated_source") != expected_source or replay.get("generated_source_sha256") != sha256(expected_source.encode("utf-8")):
        raise ValueError("child replay receipt generated candidate source is not bound to the selected theorem")
    if replay.get("snapshot_id") != snapshot_id or replay.get("execution_image") != image_digest or replay.get("project_snapshot_sha256") != project_snapshot_sha256 or replay.get("imports") != [EXPECTED_CHILD_IMPORT]:
        raise ValueError("child replay receipt is not bound to the exact recovered snapshot and import")
    if replay.get("kernel_passed") is not False or replay.get("axioms_passed") is not False or execution.get("timed_out") is not True or execution.get("cleanup_succeeded") is not True:
        raise ValueError("child replay receipt is not an honest cleanup-confirmed timeout")
    seen_evidence_ids.add(evidence_id)
    seen_execution_ids.add(execution_id)
    return {"evidence_id": evidence_id, "execution_id": execution_id}


def check_artifact_binding(relative_path: str, actual_sha256: object, expected_path: str, expected_sha256: str, label: str) -> None:
    if relative_path != expected_path or actual_sha256 != expected_sha256:
        raise ValueError(f"child M4 {label} does not bind to its allowlisted artifact role")


def validate_candidate_problem(problem: object) -> tuple[str, str, str, str]:
    if not isinstance(problem, dict):
        raise ValueError("unsigned intake dossier has no exact child statement binding")
    problem_id, statement, lean_statement = problem.get("id"), problem.get("statement"), problem.get("lean_statement")
    if (problem_id, statement, lean_statement) != (EXPECTED_PROBLEM_ID, EXPECTED_PROBLEM_STATEMENT, EXPECTED_LEAN_STATEMENT):
        raise ValueError("unsigned intake dossier does not describe the frozen positive-pair sqrt(2) child candidate")
    statement_payload = json.dumps(
        {"problem_id": problem_id, "statement": statement, "lean_statement": lean_statement},
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return problem_id, statement, lean_statement, sha256(statement_payload)


def under_repo(path: Path) -> Path:
    resolved = path.resolve(strict=True)
    try:
        relative = resolved.relative_to(REPO_ROOT.resolve())
    except ValueError as exc:
        raise ValueError(f"inventory path escapes repository: {path}") from exc
    if not resolved.is_file():
        raise ValueError(f"inventory path is not a regular file: {path}")
    return relative


def gate_report(
    inventory: dict[str, object],
    files: list[dict[str, object]],
    child_m4_followup: dict[str, object] | None = None,
) -> dict[str, object]:
    m4_evidence = ["parent has a standard execution-bound Lean receipt", "child has a saved COMPILED_REUSE_PASS record"]
    m4_reason = "The child has no standard M4 receipt. Existing qualified import closure covers only the Nat prime import, not the child's Rat/Real/Irrational imports."
    if child_m4_followup is not None:
        m4_evidence.extend(
            [
                "expanded clean child source snapshot is hash-pinned and recovered from a wrapper timeout",
                "two isolated standard verifier replays are retained as bounded timeouts",
            ]
        )
        m4_reason = "The exact expanded child snapshot is qualified, but both actual isolated candidate replays timed out before Lean output; no standard child M4 proof pass is claimed."
    return {
        "schema_version": "mathcase-prime-sqrt2-unsigned-readiness-v1",
        "candidate": {
            "parent": "Nat.Prime.dvd_of_dvd_pow specialization: p.Prime -> p ∣ n ^ 2 -> p ∣ n",
            "child": "positive Nat p q with p^2 = 2*q^2 is impossible; concludes Irrational (Real.sqrt 2)",
            "scope": "private evidence review package; not a signed or share-authorized dossier",
        },
        "readiness": "BLOCKED",
        "provider_calls_in_this_package": 0,
        "new_provider_spend_micros": 0,
        "gates": [
            {
                "gate": "V3 statement fidelity",
                "status": "BLOCKED",
                "evidence": ["hash-pinned source binding", "parent and child Lean sources"],
                "reason": "Independent statement-fidelity review and accepted gate receipt are absent.",
            },
            {
                "gate": "V4 falsification",
                "status": "BLOCKED",
                "evidence": ["saved d=4, n=2 counterexample to the unrestricted divisor generalization"],
                "reason": "No complete, exact-candidate falsification/search receipt is present; the counterexample is a boundary illustration, not a V4 pass.",
            },
            {
                "gate": "V5 essentiality",
                "status": "BLOCKED",
                "evidence": ["child names and applies the exact parent declaration", "fair alternate-parent attempt timed out"],
                "reason": "The alternate proof attempt is inconclusive. Exact wrapper dependency is shown; semantic indispensability is not established.",
            },
            {
                "gate": "V6 provenance and leakage",
                "status": "BLOCKED",
                "evidence": ["source binding", "provider context and call records", "rights and authorization artifacts"],
                "reason": "An independently reopened leakage audit of the parent context and trusted reviewer receipts are absent.",
            },
            {
                "gate": "V7 novelty and status",
                "status": "BLOCKED",
                "evidence": ["recorded KNOWN_RESULT disposition and exact Mathlib dependency context"],
                "reason": "Treat as a known result. No independently reopened literature-search gate receipt is present; do not claim discovery.",
            },
            {
                "gate": "M4 Lean verification",
                "status": "PARTIAL",
                "evidence": m4_evidence,
                "reason": m4_reason,
            },
            {
                "gate": "M7 explanation and learner evidence",
                "status": "BLOCKED",
                "evidence": ["candidate explanation draft"],
                "reason": "Owner no-API hold is active. There are zero learner responses, no accepted role review, and no efficacy or lift result.",
            },
            {
                "gate": "M8 dossier, reopen, and signature readiness",
                "status": "BLOCKED",
                "evidence": ["unsigned M0 intake draft created and reopened from its content-addressed store"] if inventory.get("unsigned_intake_dossier_reopened") is True else [],
                "reason": "An unsigned M0 intake draft exists, but the exact-candidate dossier has no accepted gates, exposition evaluations, or complete M7 evidence. No owner signature was created.",
            },
        ],
        "inventory": {
            "review_recorded_at": inventory.get("recorded_at_utc"),
            "review_role_is_authenticated": False,
            "inventory_file_count": len(files),
            "all_inventory_hashes_rechecked": True,
            "reviewer_cross_checks": inventory.get("cross_checks", {}),
        },
        "child_m4_followup": child_m4_followup,
        "evidence_files": files,
        "limitations": [
            "The included independent review inventory is private coordination evidence and is not copied into this package.",
            "The frozen M7 calibration task set, answer keys, and trial order are omitted from the archive; the existing local bank remains separately frozen for a future authorized run.",
            "Task/source hashes establish byte integrity, not independent statement fidelity.",
            "The calibration bank is content-reviewed but has no learner observations; synthetic plumbing fixtures are not evaluation evidence.",
            "The saved child compilation reused the exact parent .olean and is not a standard child M4 receipt.",
            "The recovered expanded child snapshot preserves the original wrapper failure and later completed BuildKit log separately; two candidate replays timed out and are not proof passes.",
            "The V5 timeout is neither a successful alternate proof nor a completed nonclosing search.",
            "This package is unsigned and remains local. Release and sharing need a separate, explicit owner decision recorded outside this script.",
        ],
    }


def validate_followup_role_entries(artifacts: object) -> dict[str, dict[str, object]]:
    if not isinstance(artifacts, list) or len(artifacts) != len(FOLLOWUP_ROLE_SUFFIXES):
        raise ValueError("child M4 follow-up must contain exactly the required typed artifact roles")
    by_role: dict[str, dict[str, object]] = {}
    seen_paths: set[str] = set()
    root_prefix = FOLLOWUP_ROOT + "/"
    for entry in artifacts:
        if not isinstance(entry, dict):
            raise ValueError("child M4 follow-up artifact entry must be an object")
        role, raw_path = entry.get("role"), entry.get("path")
        if not isinstance(role, str) or role not in FOLLOWUP_ROLE_SUFFIXES or role in by_role:
            raise ValueError(f"child M4 follow-up artifact role is missing, duplicated, or unapproved: {role!r}")
        if not isinstance(raw_path, str) or not raw_path or "\\" in raw_path:
            raise ValueError(f"child M4 follow-up role {role} must use a repo-relative slash path")
        path = Path(raw_path)
        if path.is_absolute() or ".." in path.parts or not raw_path.startswith(root_prefix):
            raise ValueError(f"child M4 follow-up role {role} escapes its dedicated evidence root")
        lowered = raw_path.casefold()
        if any(token in lowered for token in FORBIDDEN_FOLLOWUP_PATH_TOKENS):
            raise ValueError(f"child M4 follow-up path is forbidden for this package: {raw_path}")
        directory, prefix, suffix = FOLLOWUP_ROLE_SUFFIXES[role]
        parent = raw_path[len(root_prefix) :].rsplit("/", 1)[0] + "/" if "/" in raw_path[len(root_prefix) :] else ""
        if role in {"final_build_log", "image_inspection", "compiled_inventory", "post_build_summary", "pre_build_summary"}:
            valid_parent = parent.startswith(directory.lstrip("/"))
        else:
            valid_parent = parent == directory.lstrip("/")
        if not valid_parent or not path.name.startswith(prefix) or not path.name.endswith(suffix):
            raise ValueError(f"child M4 follow-up path does not match role {role}: {raw_path}")
        if role.startswith("replay_receipt_"):
            if re.fullmatch(r"lean-[0-9a-f]{32}\.json", path.name) is None:
                raise ValueError(f"child M4 replay receipt path is not a Lean receipt filename: {raw_path}")
        elif role in {"final_build_log", "image_inspection", "compiled_inventory", "post_build_summary", "pre_build_summary"}:
            if parent != f"logs/lean-snapshot-recovery/{path.parent.name}/" or re.fullmatch(r"[0-9TZ.\-]+", path.parent.name) is None:
                raise ValueError(f"child M4 log role is not in a timestamped recovery run directory: {raw_path}")
        elif role == "snapshot_manifest":
            if re.fullmatch(r"mathcase-lean-snapshot-recovered-[0-9TZ.]+-[0-9TZ.]+\.json", path.name) is None:
                raise ValueError(f"child M4 snapshot manifest filename is not run-bound: {raw_path}")
        elif role == "build_receipt":
            if re.fullmatch(r"mathcase-lean-snapshot-build-recovered-[0-9TZ.]+-[0-9TZ.]+\.json", path.name) is None:
                raise ValueError(f"child M4 build receipt filename is not run-bound: {raw_path}")
        elif role == "recovery_evidence":
            if re.fullmatch(r"mathcase-lean-snapshot-recovery-[0-9TZ.]+-[0-9TZ.]+\.json", path.name) is None:
                raise ValueError(f"child M4 recovery evidence filename is not run-bound: {raw_path}")
        elif role == "failed_attempt":
            if re.fullmatch(r"mathcase-lean-snapshot-attempt-[0-9TZ.]+\.json", path.name) is None:
                raise ValueError(f"child M4 failed attempt filename is not run-bound: {raw_path}")
        elif role == "source_manifest":
            if re.fullmatch(r"mathcase-lean-source-[0-9a-f]{64}-[0-9TZ.]+\.jsonl", path.name) is None:
                raise ValueError(f"child M4 source inventory filename is not content-addressed: {raw_path}")
        elif role == "source_stage_receipt":
            if re.fullmatch(r"mathcase-lean-source-stage-[0-9TZ.]+\.json", path.name) is None:
                raise ValueError(f"child M4 source stage filename is not run-bound: {raw_path}")
        if raw_path in seen_paths:
            raise ValueError(f"duplicate child M4 follow-up artifact path: {raw_path}")
        seen_paths.add(raw_path)
        by_role[role] = entry
    if set(by_role) != set(FOLLOWUP_ROLE_SUFFIXES):
        missing = sorted(set(FOLLOWUP_ROLE_SUFFIXES) - set(by_role))
        raise ValueError(f"child M4 follow-up artifact roles are incomplete: {missing}")
    return by_role


def validate_child_m4_followup(
    supplement: dict[str, object],
    contents: dict[str, bytes],
    role_entries: dict[str, dict[str, object]],
    intake_dossier: dict[str, object],
) -> dict[str, object]:
    if not isinstance(supplement, dict):
        raise ValueError("child M4 follow-up supplement must be a JSON object")
    if supplement.get("schema_version") != "mathcase-child-m4-offline-followup-v1":
        raise ValueError("unsupported child M4 follow-up supplement schema")
    if supplement.get("provider_calls") != 0 or supplement.get("provider_spend_micros") != 0:
        raise ValueError("child M4 follow-up supplement must record zero provider calls and spend")
    replay_paths = supplement.get("replay_receipt_paths")
    if not isinstance(replay_paths, list) or len(replay_paths) != 2 or any(not isinstance(path, str) for path in replay_paths) or len(set(replay_paths)) != 2 or set(replay_paths) != {
        role_entries["replay_receipt_1"]["path"], role_entries["replay_receipt_2"]["path"]
    }:
        raise ValueError("child M4 replay path references must name the two distinct replay roles")

    role_bytes = {role: contents[str(entry["path"])] for role, entry in role_entries.items()}
    role_sha = {role: str(entry["sha256"]) for role, entry in role_entries.items()}
    role_path = {role: str(entry["path"]) for role, entry in role_entries.items()}
    for field, role in (
        ("snapshot_manifest_path", "snapshot_manifest"),
        ("build_receipt_path", "build_receipt"),
        ("recovery_evidence_path", "recovery_evidence"),
    ):
        if supplement.get(field) != role_path[role]:
            raise ValueError(f"child M4 supplement {field} does not match its typed artifact role")

    def decode(role: str) -> object:
        try:
            value = json.loads(role_bytes[role])
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError(f"child M4 role {role} is not valid JSON") from exc
        if not isinstance(value, (dict, list)):
            raise ValueError(f"child M4 role {role} must contain a JSON object or record list")
        return value

    def repo_relative_reference(raw: object, label: str) -> str:
        if not isinstance(raw, str) or not raw:
            raise ValueError(f"child M4 {label} path is missing")
        candidate = Path(raw)
        if candidate.is_absolute():
            try:
                return candidate.resolve(strict=True).relative_to(REPO_ROOT.resolve()).as_posix()
            except (OSError, ValueError) as exc:
                raise ValueError(f"child M4 {label} path escapes the repository") from exc
        return candidate.as_posix()

    def bind(role: str, raw_path: object, raw_sha: object, label: str) -> None:
        relative = repo_relative_reference(raw_path, label)
        check_artifact_binding(relative, raw_sha, role_path[role], role_sha[role], label)

    manifest = decode("snapshot_manifest")
    receipt = decode("build_receipt")
    recovery = decode("recovery_evidence")
    attempt = decode("failed_attempt")
    image_inspection = decode("image_inspection")
    source_stage = decode("source_stage_receipt")
    post_summary = decode("post_build_summary")
    pre_summary = decode("pre_build_summary")
    if not all(isinstance(value, dict) for value in (manifest, receipt, recovery, attempt, source_stage, post_summary, pre_summary)):
        raise ValueError("child M4 metadata roles must be JSON objects")
    if manifest.get("schema_version") != "mathcase-lean-snapshot-manifest-v1":
        raise ValueError("recovered child snapshot manifest has an unsupported schema")
    snapshot_id = manifest.get("snapshot_id")
    image_digest = manifest.get("image_digest")
    if not isinstance(snapshot_id, str) or not snapshot_id or not isinstance(image_digest, str) or not image_digest:
        raise ValueError("recovered child snapshot manifest has an incomplete identity")

    bind("build_receipt", manifest.get("build_receipt_path"), manifest.get("build_receipt_sha256"), "manifest build receipt")
    bind("source_manifest", manifest.get("source_manifest_path"), manifest.get("source_manifest_sha256"), "manifest source inventory")
    bind("compiled_inventory", manifest.get("inventory_path"), manifest.get("inventory_sha256"), "manifest compiled inventory")
    bind("recovery_evidence", receipt.get("recovery_evidence_path"), receipt.get("recovery_evidence_sha256"), "build receipt recovery evidence")
    bind("final_build_log", receipt.get("build_stderr_path"), receipt.get("build_stderr_sha256"), "build receipt final log")
    bind("pre_build_summary", receipt.get("pre_build_summary_path"), receipt.get("pre_build_summary_sha256"), "build receipt pre-build summary")
    bind("failed_attempt", recovery.get("attempt_path"), recovery.get("attempt_sha256"), "recovery original attempt")
    bind("final_build_log", recovery.get("build_log_path"), recovery.get("build_log_sha256"), "recovery completed log")
    bind("image_inspection", recovery.get("image_inspection_path"), recovery.get("image_inspection_sha256"), "recovery image inspection")
    bind("compiled_inventory", recovery.get("inventory_path"), recovery.get("inventory_sha256"), "recovery compiled inventory")
    bind("post_build_summary", recovery.get("post_summary_path"), recovery.get("post_summary_sha256"), "recovery post-build summary")
    bind("pre_build_summary", recovery.get("pre_build_summary_path"), recovery.get("pre_build_summary_sha256"), "recovery pre-build summary")
    expected_snapshot_id = lean_snapshot_id(
        str(manifest.get("source_manifest_sha256")),
        str(manifest.get("build_receipt_sha256")),
        str(manifest.get("image_digest")),
        str((manifest.get("project_snapshot") or {}).get("sha256")),
    )
    if snapshot_id != expected_snapshot_id:
        raise ValueError("recovered snapshot ID does not match its source, build receipt, image, and compiled root")

    project = manifest.get("project_snapshot") or {}
    source_snapshot = manifest.get("source_snapshot") or {}
    if not isinstance(project, dict) or not isinstance(source_snapshot, dict) or not isinstance(problem := (intake_dossier.get("problem") or {}), dict):
        raise ValueError("recovered snapshot or paired intake metadata has an invalid shape")
    if receipt.get("schema_version") != "mathcase-lean-snapshot-build-v2" or receipt.get("build_exit_code") != 1 or receipt.get("image_digest") != image_digest:
        raise ValueError("recovered build receipt does not preserve the failed wrapper and exact image identity")
    if receipt.get("run_id") != recovery.get("run_id") or recovery.get("run_id") != attempt.get("run_id"):
        raise ValueError("recovered build receipt, recovery evidence, and original attempt run IDs disagree")
    if receipt.get("source_manifest_sha256") != manifest.get("source_manifest_sha256") or receipt.get("source_snapshot", {}).get("sha256") != source_snapshot.get("sha256"):
        raise ValueError("recovered build receipt does not bind the manifest source identity")
    if receipt.get("recipe_sha256") != manifest.get("recipe_sha256") or receipt.get("base_image_digest") != manifest.get("base_image_digest") or receipt.get("git_tool_image_digest") != manifest.get("git_tool_image_digest"):
        raise ValueError("recovered build receipt does not bind the original image recipe")
    if receipt.get("build_target") != manifest.get("build_target") or receipt.get("toolchain") != manifest.get("toolchain"):
        raise ValueError("recovered build receipt does not bind the qualified target and toolchain")
    if receipt.get("post_build_project_snapshot", {}).get("sha256") != project.get("sha256") or recovery.get("project_snapshot_sha256") != project.get("sha256"):
        raise ValueError("recovered image snapshot digest is not bound across the receipt chain")
    if recovery.get("recipe_sha256") != manifest.get("recipe_sha256") or recovery.get("base_image_digest") != manifest.get("base_image_digest") or recovery.get("git_tool_image_digest") != manifest.get("git_tool_image_digest") or recovery.get("build_target") != manifest.get("build_target"):
        raise ValueError("recovery evidence does not bind the exact build recipe, images, and target")
    if recovery.get("image_digest") != image_digest or recovery.get("source_manifest_sha256") != manifest.get("source_manifest_sha256") or recovery.get("source_root_sha256") != source_snapshot.get("sha256"):
        raise ValueError("recovery evidence does not bind the exact snapshot image and source")
    if recovery.get("inventory_sha256") != manifest.get("inventory_sha256") or recovery.get("allowed_imports") != [EXPECTED_CHILD_IMPORT]:
        raise ValueError("recovery evidence does not bind the sealed inventory and exact child import scope")
    if recovery.get("attempt_status") != "FAILED" or recovery.get("attempt_exit_code") != 1 or attempt.get("status") != "FAILED" or attempt.get("build_exit_code") != 1:
        raise ValueError("original wrapper attempt must remain an explicit failed exit-1 outcome")
    if attempt.get("build_stderr_sha256") != recovery.get("attempt_build_log_sha256") or recovery.get("build_log_sha256") == recovery.get("attempt_build_log_sha256"):
        raise ValueError("recovery must preserve distinct wrapper-time and completed BuildKit log digests")
    if source_stage.get("source_manifest_sha256") != manifest.get("source_manifest_sha256") or (source_stage.get("source_snapshot") or {}).get("sha256") != source_snapshot.get("sha256"):
        raise ValueError("source-stage receipt does not bind the recovered source manifest")
    if attempt.get("source_manifest_sha256") != manifest.get("source_manifest_sha256") or attempt.get("source_root_sha256") != source_snapshot.get("sha256") or attempt.get("recipe_sha256") != manifest.get("recipe_sha256") or attempt.get("image_tag") != recovery.get("image_tag"):
        raise ValueError("failed wrapper attempt does not bind the recovered source, recipe, and image tag")
    if attempt.get("build_stderr_path") != recovery.get("attempt_build_log_path"):
        raise ValueError("recovery evidence does not preserve the wrapper's original log path")
    if attempt.get("source_manifest_path") != source_stage.get("source_manifest_path"):
        raise ValueError("failed wrapper attempt and source-stage receipt disagree on the source inventory path")
    if receipt.get("network_disabled") is not True or "--network=none" not in (receipt.get("build_arguments") or []):
        raise ValueError("recovered snapshot receipt does not preserve the offline build policy")

    build_log = role_bytes["final_build_log"].decode("utf-8", errors="replace")
    jobs = recovery.get("build_completed_jobs")
    if not isinstance(jobs, int) or jobs <= 0 or f"Build completed successfully ({jobs} jobs)." not in build_log:
        raise ValueError("completed build log does not substantiate its recorded target count")
    if "exporting to image" not in build_log or f"naming to docker.io/{recovery.get('image_tag')}" not in build_log:
        raise ValueError("completed build log does not substantiate the exact exported image tag")
    inspection = image_inspection
    if not isinstance(inspection, list) or len(inspection) != 1 or not isinstance(inspection[0], dict) or inspection[0].get("Id") != image_digest:
        raise ValueError("recovered image inspection does not match the manifest image digest")
    image_config = inspection[0].get("Config") or {}
    if not isinstance(image_config, dict):
        raise ValueError("recovered image inspection config must be an object")
    inspected_labels = image_config.get("Labels") or {}
    expected_labels = {
        "org.mathcase.snapshot.source-manifest-sha256": manifest.get("source_manifest_sha256"),
        "org.mathcase.snapshot.source-root-sha256": source_snapshot.get("sha256"),
        "org.mathcase.snapshot.recipe-sha256": manifest.get("recipe_sha256"),
        "org.mathcase.snapshot.base-image-id": manifest.get("base_image_digest"),
        "org.mathcase.snapshot.git-tool-image-id": manifest.get("git_tool_image_digest"),
        "org.mathcase.snapshot.build-target": manifest.get("build_target"),
    }
    recovery_labels = recovery.get("image_labels") or {}
    if not isinstance(inspected_labels, dict) or not isinstance(recovery_labels, dict):
        raise ValueError("recovered image label maps must be objects")
    for key, value in expected_labels.items():
        if inspected_labels.get(key) != value or recovery_labels.get(key) != value:
            raise ValueError(f"recovered image inspection is missing its bound label {key!r}")
    for key, value in recovery_labels.items():
        if inspected_labels.get(key) != value:
            raise ValueError(f"recovery image label {key!r} differs from the preserved image inspect")
    if len(inspected_labels) != len(recovery.get("image_labels") or {}):
        raise ValueError("recovery image label map is incomplete")

    source_lines = role_bytes["source_manifest"].decode("utf-8").splitlines()
    compiled_lines = role_bytes["compiled_inventory"].decode("utf-8").splitlines()
    if not source_lines or not compiled_lines:
        raise ValueError("recovered source or compiled inventory is empty")
    source_header = json.loads(source_lines[0])
    compiled_header = json.loads(compiled_lines[0])
    if source_header.get("root_sha256") != source_snapshot.get("sha256") or compiled_header.get("root_sha256") != project.get("sha256"):
        raise ValueError("recovered inventories do not bind their source and compiled root digests")
    if source_header.get("file_count") != source_snapshot.get("file_count") or compiled_header.get("file_count") != project.get("file_count"):
        raise ValueError("recovered inventory file counts do not match the manifest snapshots")
    if post_summary.get("schema_version") != "mathcase-lean-snapshot-inventory-v1" or (post_summary.get("project_snapshot") or {}).get("sha256") != project.get("sha256"):
        raise ValueError("post-build summary does not bind the sealed compiled project snapshot")
    if pre_summary.get("schema_version") != "mathcase-lean-snapshot-inventory-v1" or pre_summary.get("project_build_artifact_file_count") != 0 or pre_summary.get("dependency_build_artifact_file_count") != 0:
        raise ValueError("pre-build summary does not prove a clean source-only project")
    source_entries = [json.loads(line) for line in source_lines[1:]]
    compiled_entries = [json.loads(line) for line in compiled_lines[1:]]
    if any(not isinstance(entry, dict) for entry in source_entries + compiled_entries):
        raise ValueError("recovered source or compiled inventory contains a non-object entry")
    source_files = {entry.get("path"): entry for entry in source_entries}
    child_source_path = "MathCaseSqrtTwoInfiniteDescent.lean"
    child_source = source_files.get(child_source_path)
    candidate_source = source_files.get("MathCaseCandidate.lean")
    source_ids = problem.get("source_ids") or []
    source_records = [item for item in (intake_dossier.get("sources") or []) if item.get("id") in source_ids]
    expected_source_sha = (source_records[0].get("metadata") or {}).get("m0_content_sha256") if len(source_records) == 1 else None
    if not child_source or child_source.get("sha256") != expected_source_sha or not candidate_source:
        raise ValueError("recovered source inventory does not bind the exact M0 child source and parent module")
    exact_child_source = REPO_ROOT / "proofs" / "first-rung" / child_source_path
    try:
        child_source_bytes = exact_child_source.read_bytes()
    except OSError as exc:
        raise ValueError("exact M0 child source is not available to bind the replay") from exc
    if sha256(child_source_bytes) != expected_source_sha:
        raise ValueError("exact M0 child source changed since its content-addressed intake")
    child_source_text = child_source_bytes.decode("utf-8")
    child_imports = []
    for line in child_source_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("import "):
            child_imports.extend(stripped[len("import ") :].split())
    if not child_imports or "MathCaseCandidate" not in child_imports:
        raise ValueError("exact M0 child source does not retain its pinned parent-module import")
    compiled_paths = {entry.get("path") for entry in compiled_entries if entry.get("role") == "COMPILED_ARTIFACT" and str(entry.get("path", "")).endswith(".olean")}
    module_paths = manifest.get("module_search_path") or []
    if not isinstance(module_paths, list) or any(not isinstance(path, str) for path in module_paths):
        raise ValueError("recovered manifest module search paths are invalid")
    if not candidate_source.get("sha256") or "MathCaseCandidate.lean" not in source_files:
        raise ValueError("parent module source hash is missing")
    required_imports = [EXPECTED_CHILD_IMPORT, *child_imports]
    for module in required_imports:
        if module == "Lean":
            continue
        suffix = module.replace(".", "/") + ".olean"
        candidates = [
            Path(search_path.removeprefix("/mathcase/project/")).joinpath(*suffix.split("/")).as_posix()
            for search_path in module_paths
            if search_path.startswith("/mathcase/project/")
        ]
        if not any(candidate in compiled_paths for candidate in candidates):
            raise ValueError(f"required child module {module} is absent from the sealed compiled inventory")

    problem_id, statement, lean_statement, expected_statement_sha = validate_candidate_problem(problem)
    expected_source = (
        f"import {EXPECTED_CHILD_IMPORT}\n\n"
        f"theorem mathcase_candidate : ({lean_statement}) := by\n"
        "  exact MathCaseInfiniteDescent.sqrt_two_irrational\n\n"
        "#print axioms mathcase_candidate\n"
    )
    replay_paths = [role_path["replay_receipt_1"], role_path["replay_receipt_2"]]
    replay_ids: set[str] = set()
    execution_ids: set[str] = set()
    replay_outcomes = []
    for role in ("replay_receipt_1", "replay_receipt_2"):
        replay = decode(role)
        validate_replay_identity(
            replay, role_path[role], problem_id, expected_statement_sha, expected_source, snapshot_id, image_digest,
            project.get("sha256"), replay_ids, execution_ids,
        )
        replay_outcomes.append({"status": "TIMED_OUT", "snapshot_id": snapshot_id, "receipt": role_path[role]})
    return {
        "snapshot_id": snapshot_id,
        "image_digest": image_digest,
        "completed_build_jobs": jobs,
        "replay_attempt_count": len(replay_outcomes),
        "replay_outcomes": replay_outcomes,
        "all_followup_hashes_rechecked": True,
        "artifacts": [],
    }


def add_bytes(archive: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (stat.S_IFREG | 0o644) << 16
    archive.writestr(info, data)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True, help="private frozen inventory JSON outside Git")
    parser.add_argument("--intake-dossier", type=Path, help="optional unsigned M0 intake dossier JSON to include")
    parser.add_argument("--catalog-snapshot", type=Path, help="M0 snapshot paired with --intake-dossier")
    parser.add_argument("--intake-audit", type=Path, help="saved NOT_READY dossier-audit JSON for the reopened intake")
    parser.add_argument("--child-m4-followup", type=Path, help="private supplement manifest for recovered child snapshot and bounded verifier outcomes")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    try:
        inventory_bytes = args.inventory.read_bytes()
        inventory = json.loads(inventory_bytes)
        if inventory.get("schema_version") != "mathcase-private-readonly-review-inventory-v1":
            raise ValueError("unsupported private evidence inventory schema")
        if inventory.get("repository_read_only") is not True or inventory.get("new_lean_or_provider_runs") != 0:
            raise ValueError("private inventory does not satisfy the read-only/no-new-run boundary")
        checks = inventory.get("cross_checks")
        if not isinstance(checks, dict) or not checks or not all(value is True for value in checks.values()):
            raise ValueError("private inventory cross-checks are incomplete or failed")

        evidence: list[tuple[str, bytes]] = []
        records: list[dict[str, object]] = []
        entries = inventory.get("files")
        if not isinstance(entries, list) or not entries:
            raise ValueError("private inventory has no file records")
        for entry in entries:
            source = Path(entry["path"])
            relative = under_repo(source).as_posix()
            content = source.read_bytes()
            actual_hash = sha256(content)
            if actual_hash != entry.get("sha256") or len(content) != entry.get("bytes"):
                raise ValueError(f"inventory bytes/hash changed: {relative}")
            archive_path = f"evidence/{relative}"
            evidence.append((archive_path, content))
            records.append({"path": relative, "package_path": archive_path, "bytes": len(content), "sha256": actual_hash})

        dossier: dict[str, object] | None = None
        intake_paths = (args.intake_dossier, args.catalog_snapshot, args.intake_audit)
        if any(path is not None for path in intake_paths):
            if args.intake_dossier is None or args.catalog_snapshot is None or args.intake_audit is None:
                raise ValueError("--intake-dossier, --catalog-snapshot, and --intake-audit must be supplied together")
            dossier_relative = under_repo(args.intake_dossier).as_posix()
            catalog_relative = under_repo(args.catalog_snapshot).as_posix()
            audit_relative = under_repo(args.intake_audit).as_posix()
            dossier_bytes = args.intake_dossier.read_bytes()
            catalog_bytes = args.catalog_snapshot.read_bytes()
            audit_bytes = args.intake_audit.read_bytes()
            dossier = json.loads(dossier_bytes)
            catalog = json.loads(catalog_bytes)
            audit = json.loads(audit_bytes)
            if dossier.get("schema_version") != "mathcase-dossier-v2" or catalog.get("schema_version") != "mathcase-catalog-v1":
                raise ValueError("intake dossier or catalog snapshot has an unsupported schema")
            if dossier.get("catalog_snapshot_sha256") != catalog.get("content_sha256"):
                raise ValueError("intake dossier does not pin the paired M0 catalog snapshot")
            dossier_digest = sha256(dossier_bytes)
            dossier_path = Path(dossier_relative)
            case_id = dossier.get("case", {}).get("id")
            if dossier_path.stem != dossier_digest or dossier_path.parts[-4:-1] != ("content-addressed-store", "cases", case_id):
                raise ValueError("intake dossier is not reopened from its content-addressed filename")
            m0_audit = audit.get("m0_catalog_snapshot") or {}
            if audit.get("status") != "NOT_READY_FOR_DELIVERY" or m0_audit.get("status") != "VERIFIED":
                raise ValueError("intake audit must show a reopened, M0-verified but not-ready dossier")
            if m0_audit.get("canonical_snapshot_sha256") != catalog.get("content_sha256"):
                raise ValueError("intake audit does not verify the paired M0 snapshot")
            gate_records = dossier.get("verifications")
            if not isinstance(gate_records, list) or len(gate_records) != 7 or any(record.get("status") != "PENDING" for record in gate_records):
                raise ValueError("unsigned intake dossier contains a non-pending verification gate")
            if audit.get("case_id") != case_id:
                raise ValueError("intake audit case ID does not match the unsigned dossier")
            if dossier.get("expositions") not in (None, []) or dossier.get("attempts") not in (None, []):
                raise ValueError("unsigned intake dossier unexpectedly contains exposition or attempt records")
            inventory["unsigned_intake_dossier_reopened"] = True
            for relative, package_name, content in (
                (catalog_relative, f"intake/{Path(catalog_relative).name}", catalog_bytes),
                (dossier_relative, f"intake/{Path(dossier_relative).name}", dossier_bytes),
                (audit_relative, f"intake/{Path(audit_relative).name}", audit_bytes),
            ):
                evidence.append((package_name, content))
                records.append({"path": relative, "package_path": package_name, "bytes": len(content), "sha256": sha256(content)})

        child_m4_followup = None
        if args.child_m4_followup is not None:
            if dossier is None:
                raise ValueError("child M4 replay binding requires the paired unsigned intake dossier")
            supplement_bytes = args.child_m4_followup.read_bytes()
            supplement = json.loads(supplement_bytes)
            if not isinstance(supplement, dict):
                raise ValueError("child M4 follow-up supplement must be a JSON object")
            role_entries = validate_followup_role_entries(supplement.get("artifacts"))
            supplemental_records: list[dict[str, object]] = []
            supplemental_contents: dict[str, bytes] = {}
            for role, entry in role_entries.items():
                relative_path = Path(str(entry["path"]))
                source = REPO_ROOT / relative_path
                relative = under_repo(source).as_posix()
                content = source.read_bytes()
                actual_hash = sha256(content)
                if actual_hash != entry.get("sha256") or len(content) != entry.get("bytes"):
                    raise ValueError(f"child M4 follow-up artifact changed: {relative}")
                if relative in supplemental_contents:
                    raise ValueError(f"duplicate child M4 follow-up artifact: {relative}")
                supplemental_contents[relative] = content
                package_path = f"evidence/{relative}"
                evidence.append((package_path, content))
                record = {"path": relative, "package_path": package_path, "bytes": len(content), "sha256": actual_hash}
                records.append(record)
                supplemental_records.append(record)
            child_m4_followup = validate_child_m4_followup(supplement, supplemental_contents, role_entries, dossier)
            child_m4_followup["artifacts"] = supplemental_records
            evidence.append(("meta/child-m4-offline-followup-supplement.json", supplement_bytes))
            records.append({"path": "private follow-up supplement", "package_path": "meta/child-m4-offline-followup-supplement.json", "bytes": len(supplement_bytes), "sha256": sha256(supplement_bytes)})

        readiness = gate_report(inventory, records, child_m4_followup)
        readiness_bytes = canonical_json(readiness)
        readme = (
            "# Prime to sqrt(2) unsigned review package\n\n"
            "Private, local review material assembled from the frozen evidence inventory and optional unsigned M0 intake and offline M4 follow-up records. "
            "This package is unsigned and blocked for delivery. It omits the frozen M7 task bank, "
            "answer keys, and trial order.\n\n"
            "See `readiness.json` for the exact gate dispositions and `manifest.json` for each "
            "included file hash. No provider/search calls were made while assembling this package.\n"
        ).encode("utf-8")
        manifest = {
            "schema_version": "mathcase-prime-sqrt2-unsigned-package-manifest-v1",
            "package_status": "UNSIGNED_BLOCKED_LOCAL_ONLY",
            "source_inventory_sha256": sha256(inventory_bytes),
            "builder_script_sha256": sha256(Path(__file__).read_bytes()),
            "evidence_file_count": len(records),
            "files": records,
            "readiness_sha256": sha256(readiness_bytes),
            "readme_sha256": sha256(readme),
        }
        manifest_bytes = canonical_json(manifest)

        output = args.output.resolve()
        output.mkdir(parents=True, exist_ok=True)
        if not output.is_dir():
            raise ValueError("output path is not a directory")
        package_path = output / "prime-sqrt2-unsigned-review-package-r6.zip"
        temp_path = output / ".prime-sqrt2-unsigned-review-package-r6.tmp"
        with zipfile.ZipFile(temp_path, "w", allowZip64=True) as archive:
            add_bytes(archive, "README.md", readme)
            add_bytes(archive, "manifest.json", manifest_bytes)
            add_bytes(archive, "readiness.json", readiness_bytes)
            add_bytes(archive, "tool/build_prime_sqrt2_unsigned_package.py", Path(__file__).read_bytes())
            for name, content in evidence:
                add_bytes(archive, name, content)
        archive_bytes = temp_path.read_bytes()
        if package_path.exists():
            if package_path.read_bytes() != archive_bytes:
                temp_path.unlink(missing_ok=True)
                raise ValueError("existing package differs; refusing to overwrite it")
            temp_path.unlink()
        else:
            os.replace(temp_path, package_path)

        for name, data in (("manifest.json", manifest_bytes), ("readiness.json", readiness_bytes), ("README.md", readme)):
            target = output / name
            if target.exists() and target.read_bytes() != data:
                raise ValueError(f"existing package sidecar differs; refusing to overwrite {target.name}")
            if not target.exists():
                target.write_bytes(data)
        print(json.dumps({
            "status": "UNSIGNED_BLOCKED_LOCAL_ONLY",
            "package_path": str(package_path),
            "package_sha256": sha256(package_bytes := package_path.read_bytes()),
            "package_bytes": len(package_bytes),
            "evidence_file_count": len(records),
            "provider_calls": 0,
            "provider_spend_micros": 0,
            "readiness": "BLOCKED",
        }, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        print(f"package build failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

"""Shared, fail-closed M3 evidence and use-scope preflight.

The check keeps byte integrity, producer identity, authorization, quarantine,
and axis sufficiency as separate dimensions. It does not infer trust from a
matching digest and never upgrades automated method tags to independent labels.
"""

from __future__ import annotations
try:
    from project_paths import project_relative
except ModuleNotFoundError:  # imported as scripts.<module>
    from scripts.project_paths import project_relative

import hashlib
import ast
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Protocol


EVIDENCE_STATES = {
    "OBSERVED_COMPUTED",
    "AUTOMATED_CANDIDATE",
    "UNCLASSIFIED",
    "INVALID_QUARANTINED",
    "INDEPENDENTLY_REVIEWED",
}
EVIDENCE_CLASSES = {
    "PINNED_ACCEPTANCE_EXECUTION",
    "REMEASURED",
    "CANDIDATE_INFERRED",
    "INDEPENDENTLY_REVIEWED",
    "UNCLASSIFIED",
    "QUARANTINED",
}
STRUCTURAL_AXES = ("node_count", "depth", "axiom_delta")
ALL_AXES = (*STRUCTURAL_AXES, "tactic_family_change")
EVALUATION_AXIS_ALIASES = {"axiom_safety": "axiom_delta"}


class OwnerAuthorizationVerifier(Protocol):
    """Owner-controlled trust adapter. A JSON claim or digest is not a verifier."""

    def verify_owner_receipt(self, raw: bytes, *, receipt_kind: str) -> dict[str, Any] | None:
        """Authenticate raw receipt bytes and return the independently verified identity/status."""


@dataclass(frozen=True)
class VerifiedFreezeRatification:
    owner_subject: str
    package_sha256: str
    receipt_sha256: str


@dataclass(frozen=True)
class VerifiedOwnerAuthorization:
    owner_subject: str
    purpose: str
    package_sha256: str
    experiment_id: str
    run_id: str
    config_sha256: str
    partition: str
    authorized_pair_ids: tuple[str, ...]
    membership_sha256: str
    ratification_receipt_sha256: str
    authorization_receipt_sha256: str


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _read_reference_bytes(root: Path, rel: str, evidence_snapshot: Mapping[str, bytes] | None = None) -> bytes:
    relative = Path(rel)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("reference path is not a safe project-relative path")
    key = project_relative(root / relative, root)
    if evidence_snapshot is not None:
        try:
            return evidence_snapshot[key]
        except KeyError as exc:
            raise OSError("reference was not included in the immutable evidence snapshot") from exc
    return (root / key).read_bytes()


def _read_bound_reference(
    root: Path,
    ref: dict[str, Any],
    evidence_snapshot: Mapping[str, bytes] | None = None,
) -> tuple[bool, str]:
    rel = ref.get("path")
    expected = ref.get("sha256")
    if not isinstance(rel, str) or not rel or Path(rel).is_absolute() or len(str(expected)) != 64:
        return False, "MALFORMED_REFERENCE"
    try:
        raw = _read_reference_bytes(root, rel, evidence_snapshot)
    except (OSError, ValueError):
        return False, "REFERENCE_MISSING_OR_OUTSIDE_ROOT"
    if sha256(raw) != expected:
        return False, "REFERENCE_DIGEST_MISMATCH"
    if ref.get("record_kind") == "APPEND_ONLY_JSONL_EVENT":
        line_number = ref.get("line_number")
        record_sha = ref.get("record_sha256")
        expected_pair_id = ref.get("pair_id")
        if not isinstance(line_number, int) or line_number < 1 or not isinstance(record_sha, str) or len(record_sha) != 64:
            return False, "JSONL_EVENT_REFERENCE_MALFORMED"
        lines = raw.splitlines()
        if line_number > len(lines) or sha256(lines[line_number - 1]) != record_sha:
            return False, "JSONL_EVENT_RECORD_DIGEST_MISMATCH"
        try:
            event = json.loads(lines[line_number - 1].decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            return False, "JSONL_EVENT_RECORD_NOT_READABLE"
        if expected_pair_id is not None and event.get("pair_id") != expected_pair_id:
            return False, "JSONL_EVENT_PAIR_ID_MISMATCH"
    return True, "PASS"


def _producer_reference_qualifies(
    root: Path,
    producer: dict[str, Any],
    evidence_snapshot: Mapping[str, bytes] | None = None,
) -> tuple[bool, str]:
    """Reopen either a whole producer file or a proof-excluded Lean prefix.

    The latter is the typed boundary used by the M3 expression-metrics
    producer: the full generated replay template is hash-bound separately,
    while the producer digest covers only the instrumentation prefix before
    the candidate declaration section.
    """
    if producer.get("hash_scope") != "LEAN_METRICS_HELPER_PREFIX":
        return _read_bound_reference(root, producer, evidence_snapshot)
    path_text = producer.get("path")
    expected_region_sha = producer.get("sha256")
    expected_artifact_sha = producer.get("artifact_sha256")
    marker = producer.get("boundary_marker")
    declarations = producer.get("candidate_declarations")
    if (
        not isinstance(path_text, str) or not path_text
        or Path(path_text).is_absolute()
        or not isinstance(expected_region_sha, str) or len(expected_region_sha) != 64
        or not isinstance(expected_artifact_sha, str) or len(expected_artifact_sha) != 64
        or not isinstance(marker, str) or not marker
        or not isinstance(declarations, list) or len(declarations) != 2
    ):
        return False, "PRODUCER_BOUNDARY_REFERENCE_MALFORMED"
    try:
        raw = _read_reference_bytes(root, path_text, evidence_snapshot)
        # The original Lean builder read templates in text mode (universal
        # newline conversion) before hashing the helper prefix.  Reopen with
        # that same normalization while keeping the full raw-byte hash above.
        text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    except (OSError, UnicodeError, ValueError):
        return False, "PRODUCER_BOUNDARY_ARTIFACT_MISSING_OR_OUTSIDE_ROOT"
    if sha256(raw) != expected_artifact_sha:
        return False, "PRODUCER_BOUNDARY_ARTIFACT_DIGEST_MISMATCH"
    definition = producer.get("boundary_definition")
    if definition is not None:
        if not isinstance(definition, dict):
            return False, "PRODUCER_BOUNDARY_DEFINITION_MALFORMED"
        definition_ok, definition_reason = _read_bound_reference(root, definition, evidence_snapshot)
        if not definition_ok:
            return False, definition_reason
        assignment_name = definition.get("assignment")
        try:
            definition_bytes = _read_reference_bytes(root, definition["path"], evidence_snapshot)
            tree = ast.parse(definition_bytes.decode("utf-8"))
        except (OSError, UnicodeError, SyntaxError, ValueError):
            return False, "PRODUCER_BOUNDARY_DEFINITION_UNREADABLE"
        markers = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign):
                continue
            targets = {target.id for target in node.targets if isinstance(target, ast.Name)}
            if assignment_name not in targets:
                continue
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, (bytes, str)):
                value = node.value.value.decode("utf-8") if isinstance(node.value.value, bytes) else node.value.value
                markers.append(value)
        if markers != [marker]:
            return False, "PRODUCER_BOUNDARY_DEFINITION_MISMATCH"
    if text.count(marker) != 1:
        return False, "PRODUCER_BOUNDARY_MARKER_NOT_UNIQUE"
    boundary = text.index(marker)
    prefix = text[:boundary]
    suffix = text[boundary + len(marker):]
    for declaration in declarations:
        if not isinstance(declaration, str) or not declaration:
            return False, "PRODUCER_BOUNDARY_DECLARATION_MALFORMED"
        short_name = declaration.rsplit(".", 1)[-1]
        if short_name in prefix or short_name not in suffix:
            return False, "PRODUCER_BOUNDARY_INCLUDES_OR_MISSES_CANDIDATE_DECLARATION"
    if sha256(prefix.encode("utf-8")) != expected_region_sha:
        return False, "PRODUCER_BOUNDARY_REGION_DIGEST_MISMATCH"
    return True, "PROOF_EXCLUDED_PRODUCER_PREFIX_REOPENED"



def _execution_receipts_qualify(
    root: Path,
    refs: list[dict[str, Any]],
    expected_pair_id: str,
    evidence_snapshot: Mapping[str, bytes] | None = None,
) -> bool:
    if not refs:
        return False
    for ref in refs:
        ok, _ = _read_bound_reference(root, ref, evidence_snapshot)
        if not ok:
            return False
        try:
            receipt = json.loads(_read_reference_bytes(root, ref["path"], evidence_snapshot).decode("utf-8"))
        except (OSError, ValueError, UnicodeError, json.JSONDecodeError):
            return False
        if receipt.get("pair_id") != expected_pair_id:
            return False
        status_ok = receipt.get("status") in {"PASS", "EXECUTED_PASS"} or receipt.get("probe_outcome") == "EXECUTED_PASS" or (
            receipt.get("exit_code") == 0 and receipt.get("timed_out") is False
        )
        axiom_records = receipt.get("observed_theorem_axioms") or receipt.get("axiom_observations")
        axioms_present = receipt.get("axiom_audit_pass") is True or bool(axiom_records)
        if isinstance(axiom_records, dict):
            axioms_present = axioms_present and all(
                isinstance(names, list) and "sorryAx" not in names
                for names in axiom_records.values()
            )
        configuration = receipt.get("configuration", {})
        image_id = (
            receipt.get("image_id")
            or receipt.get("pinned_image_id")
            or (configuration.get("image_id") if isinstance(configuration, dict) else None)
        )
        network_mode = (
            (configuration.get("network_mode") if isinstance(configuration, dict) else None)
            or receipt.get("network_mode")
        )
        if network_mode not in {"none", "--network=none"}:
            argv = receipt.get("command_argv", [])
            if isinstance(argv, list) and "--network=none" in argv:
                network_mode = "none"
        if not status_ok or not axioms_present or image_id != "sha256:4369ceac887f69dfcc4b7247f1f70513da4dcdbb8dfb730f4fad399814b32b1d":
            return False
        if network_mode not in {"none", "--network=none"}:
            return False
    return True


def _authorization_status(
    case: dict[str, Any],
    purpose: str,
    authorization: VerifiedOwnerAuthorization | None,
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    rights = case.get("rights_use", {})
    allowed = rights.get("allowed_uses", []) if isinstance(rights, dict) else []
    if rights.get("rights_status") != "CLEARED" or "LOCAL_STORAGE" not in allowed:
        reasons.append("RIGHTS_OR_LOCAL_STORAGE_SCOPE_NOT_CLEARED")
    if purpose == "PROPOSAL_PREPARATION":
        # Local preparation is limited to the explicitly requested owner review
        # packet; this does not authorize inference or external transfer.
        if rights.get("rights_status") == "CLEARED" and "LOCAL_STORAGE" in allowed:
            reasons.append("AUTHORIZED_LOCAL_PROPOSAL_PREPARATION_ONLY")
    elif purpose == "LOCKED_TEST_SCORING":
        if not isinstance(authorization, VerifiedOwnerAuthorization):
            reasons.append("OWNER_GO_RECEIPT_REQUIRED")
        elif authorization.owner_subject != "ryan_owner":
            reasons.append("OWNER_GO_RECEIPT_NOT_VALID")
        elif authorization.purpose != "LOCKED_TEST_SCORING":
            reasons.append("OWNER_GO_PURPOSE_MISMATCH")
        elif authorization.package_sha256 != case.get("freeze_package_sha256"):
            reasons.append("OWNER_GO_PACKAGE_BINDING_MISMATCH")
        elif authorization.partition != case.get("split"):
            reasons.append("OWNER_GO_PARTITION_MISMATCH")
        elif str(case.get("pair_id", "")) not in authorization.authorized_pair_ids:
            reasons.append("OWNER_GO_MEMBERSHIP_MISMATCH")
    else:
        reasons.append("UNKNOWN_USE_PURPOSE")
    blocked = any(reason not in {"AUTHORIZED_LOCAL_PROPOSAL_PREPARATION_ONLY"} for reason in reasons)
    return not blocked, reasons


def _rights_evidence_qualifies(
    root: Path,
    case: dict[str, Any],
    evidence_snapshot: Mapping[str, bytes] | None = None,
) -> tuple[bool, str]:
    rights = case.get("rights_use", {})
    ref = rights.get("evidence_ref", {}) if isinstance(rights, dict) else {}
    ok, reason = _read_bound_reference(root, ref, evidence_snapshot) if isinstance(ref, dict) else (False, "RIGHTS_EVIDENCE_REFERENCE_MISSING")
    if not ok:
        return False, reason
    try:
        raw = _read_reference_bytes(root, ref["path"], evidence_snapshot)
        record = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, UnicodeError, json.JSONDecodeError):
        return False, "RIGHTS_EVIDENCE_NOT_READABLE_JSON"
    allowed = record.get("allowed_uses", [])
    exact_item = (
        record.get("schema_version") in {"mathcase-source-rights-evidence-v1", "mathcase-m3-source-rights-review-v1"}
        and record.get("evidence_id", record.get("rights_evidence_id")) == rights.get("rights_evidence_id")
        and record.get("source_id") == case.get("source_id")
        and record.get("item_locator", record.get("source_path")) == case.get("source_path")
        and record.get("item_sha256") == case.get("source_sha256")
        and record.get("source_revision") == case.get("source_revision")
        and record.get("license") == rights.get("license")
        and bool(record.get("license"))
        and bool(record.get("owner_approval"))
        and "LOCAL_STORAGE" in allowed
        and sha256(raw) == rights.get("rights_evidence_sha256")
    )
    return (True, "EXACT_ITEM_RIGHTS_EVIDENCE_REOPENED") if exact_item else (False, "RIGHTS_EVIDENCE_DOES_NOT_MATCH_EXACT_ITEM_OR_LOCAL_USE")


def preflight_axis(
    case: dict[str, Any],
    axis: str,
    *,
    purpose: str,
    project_root: Path,
    authorization: VerifiedOwnerAuthorization | None = None,
    evidence_snapshot: Mapping[str, bytes] | None = None,
) -> dict[str, Any]:
    """Assess one axis without collapsing independent evidence questions."""
    if axis not in (*ALL_AXES, *EVALUATION_AXIS_ALIASES):
        raise ValueError(f"unknown M3 axis: {axis}")
    pair_id = str(case.get("pair_id", "<unknown>"))
    evidence_axis = EVALUATION_AXIS_ALIASES.get(axis, axis)
    quality = case.get("axis_evidence", {}).get(evidence_axis) if isinstance(case.get("axis_evidence"), dict) else None
    reasons: list[str] = []
    state = quality.get("state") if isinstance(quality, dict) else "UNCLASSIFIED"
    evidence_class = quality.get("evidence_class") if isinstance(quality, dict) else None
    if state not in EVIDENCE_STATES:
        reasons.append("EVIDENCE_STATE_MISSING_OR_INVALID")
    if evidence_class not in EVIDENCE_CLASSES:
        reasons.append("EVIDENCE_CLASS_MISSING_OR_INVALID")
    if state == "INVALID_QUARANTINED" or case.get("measurement_vector_status", "").startswith("QUARANTINED"):
        reasons.append("QUARANTINED_EVIDENCE")
    if not isinstance(quality, dict):
        reasons.append("AXIS_EVIDENCE_RECORD_MISSING")
        quality = {}

    source_refs = quality.get("source_artifacts", [])
    receipt_refs = quality.get("execution_receipts", [])
    refs = [*source_refs, *receipt_refs] if isinstance(source_refs, list) and isinstance(receipt_refs, list) else []
    integrity_checks = [_read_bound_reference(project_root, ref, evidence_snapshot) for ref in refs if isinstance(ref, dict)]
    hash_integrity = bool(refs) and len(integrity_checks) == len(refs) and all(ok for ok, _ in integrity_checks)
    if not hash_integrity:
        reasons.append("SOURCE_OR_EXECUTION_RECEIPT_INTEGRITY_UNVERIFIED")
    else:
        reasons.append("SOURCE_AND_EXECUTION_RECEIPT_DIGESTS_MATCH")
    execution_receipts_qualify = isinstance(receipt_refs, list) and _execution_receipts_qualify(project_root, receipt_refs, pair_id, evidence_snapshot)
    if not execution_receipts_qualify:
        reasons.append("EXECUTION_RECEIPT_SEMANTICS_OR_PINNED_CONFIGURATION_UNVERIFIED")
    else:
        reasons.append("PINNED_EXECUTION_RECEIPTS_REOPENED")

    producer = quality.get("producer", {})
    producer_ok = isinstance(producer, dict) and isinstance(producer.get("path"), str) and len(str(producer.get("sha256", ""))) == 64
    if producer_ok:
        producer_ok, producer_reason = _producer_reference_qualifies(project_root, producer, evidence_snapshot)
    else:
        producer_reason = "PRODUCER_IDENTITY_MISSING"
    if not producer_ok:
        reasons.append(producer_reason)
    else:
        reasons.append("PRODUCER_BYTES_IDENTIFIED; PURPOSE_TRUST_REMAINS_SEPARATE")

    rights_integrity, rights_integrity_reason = _rights_evidence_qualifies(project_root, case, evidence_snapshot)
    if not rights_integrity:
        reasons.append(rights_integrity_reason)
    else:
        reasons.append("RIGHTS_EVIDENCE_DIGEST_MATCHES")
    rights_ok, rights_reasons = _authorization_status(case, purpose, authorization)
    rights_ok = rights_ok and rights_integrity
    reasons.extend(rights_reasons)

    if evidence_axis in STRUCTURAL_AXES:
        sufficient = state in {"OBSERVED_COMPUTED", "INDEPENDENTLY_REVIEWED"} and evidence_class in {"PINNED_ACCEPTANCE_EXECUTION", "REMEASURED"}
    elif purpose == "PROPOSAL_PREPARATION":
        sufficient = state in {"AUTOMATED_CANDIDATE", "INDEPENDENTLY_REVIEWED"} and evidence_class in {"PINNED_ACCEPTANCE_EXECUTION", "REMEASURED", "CANDIDATE_INFERRED"}
    else:
        sufficient = state == "INDEPENDENTLY_REVIEWED" and evidence_class == "PINNED_ACCEPTANCE_EXECUTION"
    if not sufficient:
        reasons.append("AXIS_VALUE_INSUFFICIENT_FOR_REQUESTED_PURPOSE")

    trust_class = producer.get("trust_class") if isinstance(producer, dict) else None
    trust_by_axis = {
        "node_count": {"PINNED_LEAN_EXECUTION", "REOPENED_ACCEPTANCE_EXECUTION"},
        "depth": {"PINNED_LEAN_EXECUTION", "REOPENED_ACCEPTANCE_EXECUTION"},
        "axiom_delta": {"PINNED_LEAN_EXECUTION", "REOPENED_ACCEPTANCE_EXECUTION"},
        "tactic_family_change": {"AUTOMATED_EXTRACTOR_CANDIDATE_ONLY", "ACCEPTANCE_EVENT_LABEL_CANDIDATE_ONLY"},
    }
    trusted_for_purpose = trust_class in trust_by_axis[evidence_axis]
    if axis == "tactic_family_change" and purpose == "LOCKED_TEST_SCORING":
        trusted_for_purpose = trust_class == "INDEPENDENT_LABEL_REVIEW"
    if not trusted_for_purpose:
        reasons.append("PRODUCER_NOT_TRUSTED_FOR_REQUESTED_AXIS_PURPOSE")
    producer_identity_ok = producer_ok and trusted_for_purpose
    eligible = bool(hash_integrity and execution_receipts_qualify and producer_identity_ok and rights_ok and sufficient and state != "INVALID_QUARANTINED")
    return {
        "pair_id": pair_id,
        "axis": axis,
        "state": state,
        "evidence_class": evidence_class,
        "purpose": purpose,
        "eligible": eligible,
        "hash_integrity": hash_integrity,
        "execution_receipts_qualify": execution_receipts_qualify,
        "producer_identity_verified": producer_identity_ok,
        "producer_trust_class": trust_class,
        "rights_evidence_integrity": rights_integrity,
        "rights_and_use_authorized": rights_ok,
        "axis_sufficient": sufficient,
        "classification_status": quality.get("classification_status"),
        "reasons": reasons,
    }


def preflight_cases(
    cases: Iterable[dict[str, Any]],
    axes: Iterable[str],
    *,
    purpose: str,
    project_root: Path,
    authorization: VerifiedOwnerAuthorization | None = None,
    evidence_snapshot: Mapping[str, bytes] | None = None,
) -> dict[str, Any]:
    records = list(cases)
    axes = list(axes)
    results = [
        preflight_axis(case, axis, purpose=purpose, project_root=project_root, authorization=authorization, evidence_snapshot=evidence_snapshot)
        for case in records for axis in axes
    ]
    by_axis = {}
    for axis in axes:
        axis_rows = [row for row in results if row["axis"] == axis]
        by_axis[axis] = {
            "inventory_n": len(records),
            "eligible_n": sum(row["eligible"] for row in axis_rows),
            "blocked_n": sum(not row["eligible"] for row in axis_rows),
            "state_counts": {state: sum(row["state"] == state for row in axis_rows) for state in sorted(EVIDENCE_STATES)},
            "eligible_pair_ids": sorted(row["pair_id"] for row in axis_rows if row["eligible"]),
            "blocked_reasons": {
                reason: sum(reason in row["reasons"] for row in axis_rows)
                for reason in sorted({reason for row in axis_rows for reason in row["reasons"] if reason != "AUTHORIZED_LOCAL_PROPOSAL_PREPARATION_ONLY"})
            },
        }
    return {
        "schema_version": "mathcase-m3-axis-eligibility-preflight-v1",
        "purpose": purpose,
        "inventory_n": len(records),
        "axes": by_axis,
        "case_axis_results": results,
        "claim_boundary": "DIGEST_INTEGRITY_DOES_NOT_ESTABLISH_REVIEWER_TRUST_OR_USE_AUTHORIZATION; AUTOMATED_METHOD_TAGS_ARE_NOT_INDEPENDENT_LABELS",
    }


def membership_digest(pair_ids: Iterable[str]) -> str:
    canonical = json.dumps(sorted(set(pair_ids)), separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return sha256(canonical)


def _parse_utc(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise ValueError(f"owner receipt is missing {field}")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"owner receipt has invalid {field}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"owner receipt {field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _verified_owner_receipt(
    path: Path,
    *,
    expected_sha256: str,
    expected_kind: str,
    expected_schema: str,
    expected_scope: dict[str, Any],
    verifier: OwnerAuthorizationVerifier | None,
) -> tuple[dict[str, Any], str]:
    if verifier is None:
        raise ValueError("trusted owner authorization verifier is not configured; refusing self-authored receipt")
    raw = path.read_bytes()
    if sha256(raw) != expected_sha256:
        raise ValueError("owner-controlled receipt digest mismatch")
    receipt = json.loads(raw.decode("utf-8"))
    if not isinstance(receipt, dict) or receipt.get("schema_version") != expected_schema:
        raise ValueError("owner-controlled receipt schema is invalid")
    if receipt.get("owner_id") != "ryan_owner" or receipt.get("revoked") is not False:
        raise ValueError("owner-controlled receipt identity or revocation state is invalid")
    for field, expected in expected_scope.items():
        actual = receipt.get(field)
        if field == "authorized_pair_ids":
            if not isinstance(actual, list) or sorted(set(actual)) != sorted(set(expected)):
                raise ValueError("owner receipt membership scope mismatch")
        elif actual != expected:
            raise ValueError(f"owner receipt scope mismatch: {field}")
    now = datetime.now(timezone.utc)
    not_before = _parse_utc(receipt.get("not_before_utc"), "not_before_utc")
    expires = _parse_utc(receipt.get("expires_at_utc"), "expires_at_utc")
    if now < not_before or now >= expires:
        raise ValueError("owner-controlled receipt is stale or not yet valid")
    verified = verifier.verify_owner_receipt(raw, receipt_kind=expected_kind)
    if (
        not isinstance(verified, dict)
        or verified.get("authenticated") is not True
        or verified.get("subject") != "ryan_owner"
        or verified.get("receipt_sha256") != sha256(raw)
        or verified.get("revoked") is not False
    ):
        raise ValueError("owner-controlled receipt is not authenticated, current, and unrevoked")
    return receipt, sha256(raw)


def load_freeze_ratification_receipt(
    path: Path,
    *,
    expected_sha256: str,
    expected_package_sha256: str,
    verifier: OwnerAuthorizationVerifier | None,
) -> VerifiedFreezeRatification:
    receipt, receipt_sha = _verified_owner_receipt(
        path,
        expected_sha256=expected_sha256,
        expected_kind="FREEZE_RATIFICATION",
        expected_schema="mathcase-m3-freeze-ratification-v1",
        expected_scope={"status": "RATIFIED", "purpose": "FREEZE_RATIFICATION", "package_sha256": expected_package_sha256},
        verifier=verifier,
    )
    return VerifiedFreezeRatification("ryan_owner", expected_package_sha256, receipt_sha)


def load_owner_go_receipt(
    path: Path,
    *,
    expected_sha256: str,
    expected_scope: dict[str, Any],
    verifier: OwnerAuthorizationVerifier | None,
    ratification: VerifiedFreezeRatification,
) -> VerifiedOwnerAuthorization:
    if ratification.owner_subject != "ryan_owner":
        raise ValueError("separate owner freeze ratification is required before scoring authorization")
    scope = {**expected_scope, "purpose": "LOCKED_TEST_SCORING", "status": "APPROVED", "ratification_receipt_sha256": ratification.receipt_sha256}
    receipt, receipt_sha = _verified_owner_receipt(
        path,
        expected_sha256=expected_sha256,
        expected_kind="LOCKED_TEST_SCORING",
        expected_schema="mathcase-m3-evaluation-authorization-v2",
        expected_scope=scope,
        verifier=verifier,
    )
    pair_ids = tuple(sorted(set(str(value) for value in receipt["authorized_pair_ids"])))
    if receipt.get("membership_sha256") != membership_digest(pair_ids):
        raise ValueError("owner receipt membership digest mismatch")
    return VerifiedOwnerAuthorization(
        owner_subject="ryan_owner",
        purpose="LOCKED_TEST_SCORING",
        package_sha256=str(receipt["package_sha256"]),
        experiment_id=str(receipt["experiment_id"]),
        run_id=str(receipt["run_id"]),
        config_sha256=str(receipt["config_sha256"]),
        partition=str(receipt["partition"]),
        authorized_pair_ids=pair_ids,
        membership_sha256=str(receipt["membership_sha256"]),
        ratification_receipt_sha256=ratification.receipt_sha256,
        authorization_receipt_sha256=receipt_sha,
    )

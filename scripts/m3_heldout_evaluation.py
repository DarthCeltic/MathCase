"""M3 held-out split and per-axis evaluator machinery.

This module does not select challenge targets, run Lean, call a provider, or
score the proposed held-out set.  It operates only on already banked pair
records. Development/calibration arithmetic accepts supplied predictions, and
locked-test arithmetic calls a scorer through the trusted, data-minimized
challenge boundary.
"""

from __future__ import annotations
try:
    from project_paths import project_relative
except ModuleNotFoundError:  # imported as scripts.<module>
    from scripts.project_paths import project_relative

from collections import defaultdict
import copy
from dataclasses import dataclass
import base64
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
from types import MappingProxyType
from typing import Any, Callable, Iterable, Mapping

from m3_evidence_eligibility import (
    ALL_AXES,
    OwnerAuthorizationVerifier,
    VerifiedOwnerAuthorization,
    load_freeze_ratification_receipt,
    load_owner_go_receipt,
    membership_digest,
    preflight_cases,
    preflight_axis,
)


AXES = ("node_count", "depth", "axiom_safety", "tactic_family_change")
PREFERENCE_AXES = ("node_count", "depth", "axiom_safety")
SPLITS = ("development", "calibration", "locked_test")
SPLIT_ALGORITHM = "sha256-group-bucket-v1"
BLIND_CASE_TOKEN_RE = re.compile(r"case_[A-Za-z0-9_-]{24,64}\Z")


class M3FreezeError(ValueError):
    """A freeze/evaluation input violates its fail-closed contract."""


@dataclass(frozen=True)
class LoadedM3FreezePackage:
    package_path: str
    package_sha256: str
    package: Mapping[str, Any]
    cases: tuple[dict[str, Any], ...]
    assigned_cases: tuple[dict[str, Any], ...]
    evidence_snapshot: Mapping[str, bytes]
    proposal_preflight: Mapping[str, Any]


@dataclass(frozen=True)
class PreparedM3ScoringChallenge:
    """Trusted-side challenge material prepared before an owner GO is issued.

    The challenge retains canonical IDs and the private orientation map for
    authorization binding and post-prediction joining. Only ``scorer_payloads``
    may cross the scorer interface.
    """

    package_sha256: str
    pair_ids: tuple[str, ...]
    blinding_map: Mapping[str, Mapping[str, str]]
    blinding_map_sha256: str
    scorer_payloads: tuple[Mapping[str, Any], ...]


def _safe_project_path(root: Path, relative: str) -> tuple[str, Path]:
    candidate = Path(relative)
    if not relative or candidate.is_absolute() or ".." in candidate.parts:
        raise M3FreezeError("package contains an unsafe project-relative path")
    try:
        key = project_relative(root / candidate, root)
    except (OSError, ValueError) as exc:
        raise M3FreezeError(f"package reference is missing or outside the project: {relative}") from exc
    return key, root / key


def _safe_project_reference_key(root: Path, relative: str) -> str:
    """Normalize a project reference without requiring its mutable source path to exist."""
    normalized = relative.replace("\\", "/") if isinstance(relative, str) else ""
    candidate = Path(normalized)
    if not normalized or candidate.is_absolute() or ".." in candidate.parts:
        raise M3FreezeError("package contains an unsafe source-snapshot reference")
    try:
        return project_relative(root / candidate, root, strict=False)
    except (OSError, ValueError) as exc:
        raise M3FreezeError("source-snapshot reference escapes the project") from exc


def _walk_artifact_references(value: Any) -> Iterable[str]:
    if isinstance(value, dict):
        path = value.get("path")
        if isinstance(path, str) and (isinstance(value.get("sha256"), str) or isinstance(value.get("artifact_sha256"), str)):
            yield path
        for child in value.values():
            yield from _walk_artifact_references(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_artifact_references(child)


def _walk_artifact_bindings(value: Any) -> Iterable[tuple[str, str]]:
    """Yield each artifact path with the digest for the bytes at that path."""
    if isinstance(value, dict):
        path = value.get("path")
        if isinstance(path, str):
            digest_key = "artifact_sha256" if value.get("hash_scope") == "LEAN_METRICS_HELPER_PREFIX" else "sha256"
            digest = value.get(digest_key)
            if isinstance(digest, str):
                yield path, digest
        for child in value.values():
            yield from _walk_artifact_bindings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_artifact_bindings(child)


def load_frozen_package(
    package_path: str | Path,
    *,
    expected_package_sha256: str | None = None,
    project_root: Path | None = None,
) -> LoadedM3FreezePackage:
    """Load the exact proposed package and manifest from one immutable byte snapshot.

    The caller never supplies case membership or split labels. All referenced
    evidence bytes are captured before preflight and reused for the full read.
    """
    root = (project_root or Path(__file__).resolve().parents[1]).resolve(strict=True)
    given = Path(package_path)
    if given.is_absolute():
        try:
            rel = project_relative(given, root)
        except (OSError, ValueError) as exc:
            raise M3FreezeError("freeze package must reside inside the project") from exc
    else:
        rel, _ = _safe_project_path(root, given.as_posix())
    package_key, package_file = _safe_project_path(root, rel)
    package_raw = package_file.read_bytes()
    package_sha = hashlib.sha256(package_raw).hexdigest()
    if expected_package_sha256 is not None and package_sha != expected_package_sha256:
        raise M3FreezeError("freeze package digest does not match requested package identity")
    try:
        package = json.loads(package_raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise M3FreezeError("freeze package is not valid UTF-8 JSON") from exc
    if package.get("schema_version") != "mathcase-m3-heldout-freeze-package-v3":
        raise M3FreezeError("unsupported M3 freeze package schema")
    if package.get("status") != "PROPOSED_NOT_RATIFIED":
        raise M3FreezeError("package status must remain proposed; ratification is a separate owner receipt")

    snapshot: dict[str, bytes] = {package_key: package_raw}
    declared_snapshots = package.get("evidence_snapshots", [])
    if not isinstance(declared_snapshots, list):
        raise M3FreezeError("package evidence_snapshots must be a list")
    snapshot_records: dict[str, tuple[str, str]] = {}
    for item in declared_snapshots:
        if not isinstance(item, dict):
            raise M3FreezeError("package evidence snapshot entry is malformed")
        reference_path = item.get("reference_path")
        snapshot_path = item.get("snapshot_path")
        expected = item.get("sha256")
        if (
            not isinstance(reference_path, str)
            or not isinstance(snapshot_path, str)
            or not isinstance(expected, str)
            or len(expected) != 64
            or any(char not in "0123456789abcdef" for char in expected.lower())
        ):
            raise M3FreezeError("package evidence snapshot entry is malformed")
        reference_key = _safe_project_reference_key(root, reference_path)
        snapshot_key, snapshot_file = _safe_project_path(root, snapshot_path)
        if reference_key == snapshot_key:
            raise M3FreezeError("evidence snapshot must not alias its source reference")
        if reference_key in snapshot_records:
            raise M3FreezeError("package has duplicate evidence snapshot references")
        raw = snapshot_file.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected:
            raise M3FreezeError("source snapshot digest mismatch")
        snapshot_records[reference_key] = (expected, snapshot_path)
        snapshot[reference_key] = raw

    def read_package_ref(path_field: str, digest_field: str) -> bytes:
        path_text = package.get(path_field)
        expected = package.get(digest_field)
        if not isinstance(path_text, str) or not isinstance(expected, str) or len(expected) != 64:
            raise M3FreezeError(f"package has no hash-bound {path_field}")
        key, artifact_file = _safe_project_path(root, path_text)
        if key not in snapshot:
            snapshot[key] = artifact_file.read_bytes()
        raw = snapshot[key]
        if hashlib.sha256(raw).hexdigest() != expected:
            raise M3FreezeError(f"package reference failed digest verification: {path_field}")
        return raw

    manifest_raw = read_package_ref("case_manifest_path", "case_manifest_sha256")
    composition_raw = read_package_ref("proposed_split_composition_path", "proposed_split_composition_sha256")
    axis_raw = read_package_ref("axis_eligibility_path", "axis_eligibility_sha256")
    leakage_raw = read_package_ref("leakage_audit_path", "leakage_audit_sha256")
    try:
        cases = [json.loads(line.decode("utf-8")) for line in manifest_raw.splitlines() if line.strip()]
        composition = json.loads(composition_raw.decode("utf-8"))
        json.loads(axis_raw.decode("utf-8"))
        recorded_leakage = json.loads(leakage_raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise M3FreezeError("freeze package manifest or control artifacts are unreadable") from exc
    if len(cases) != package.get("bank_membership_n") or len(cases) != composition.get("bank_membership_n"):
        raise M3FreezeError("freeze package membership count does not match its manifest")
    records = validate_case_collection(cases)

    if snapshot_records:
        referenced_bindings: dict[str, set[str]] = defaultdict(set)
        for artifact_path, digest in _walk_artifact_bindings(records):
            try:
                key = _safe_project_reference_key(root, artifact_path)
            except M3FreezeError:
                continue
            referenced_bindings[key].add(digest)
        for reference_key, (expected, snapshot_path) in snapshot_records.items():
            digests = referenced_bindings.get(reference_key, set())
            if not digests:
                raise M3FreezeError(f"source snapshot is not used by the frozen case records: {snapshot_path}")
            if expected not in digests:
                raise M3FreezeError(f"source snapshot digest is not bound by the frozen case records: {snapshot_path}")

    for artifact_path in _walk_artifact_references(records):
        try:
            key, artifact_file = _safe_project_path(root, artifact_path)
        except M3FreezeError:
            # A row may be deliberately excluded for missing or unsafe source
            # evidence. The shared preflight below records that disposition;
            # it must not become eligible by being present in the manifest.
            continue
        if key not in snapshot:
            snapshot[key] = artifact_file.read_bytes()

    proposal = preflight_cases(
        records,
        ALL_AXES,
        purpose="PROPOSAL_PREPARATION",
        project_root=root,
        evidence_snapshot=MappingProxyType(snapshot),
    )
    eligible_sets = [set(proposal["axes"][axis]["eligible_pair_ids"]) for axis in ALL_AXES]
    eligible_ids = set.intersection(*eligible_sets) if eligible_sets else set()
    assigned, recomputed = verify_split_membership(records, composition, eligible_ids)
    if recorded_leakage.get("status") != "PASS" or recomputed["status"] != "PASS":
        raise M3FreezeError("leakage control did not pass")
    try:
        audit_leakage(assigned)
    except M3FreezeError as exc:
        raise M3FreezeError("recomputed split has leakage") from exc
    return LoadedM3FreezePackage(
        package_path=rel,
        package_sha256=package_sha,
        package=MappingProxyType(package),
        cases=tuple(records),
        assigned_cases=tuple(assigned),
        evidence_snapshot=MappingProxyType(snapshot),
        proposal_preflight=MappingProxyType(proposal),
    )


def verify_split_membership(
    records: Iterable[dict[str, Any]],
    composition: dict[str, Any],
    eligible_ids: set[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Recompute split membership across every identity, including excluded bridge records."""
    if composition.get("selection_algorithm") != SPLIT_ALGORITHM:
        raise M3FreezeError("freeze proposal uses an unsupported split rule")
    seed = composition.get("seed")
    if not isinstance(seed, str) or not seed:
        raise M3FreezeError("freeze proposal is missing its split seed")
    all_records = validate_case_collection(records)
    assigned, recomputed = assign_splits(all_records, seed=seed, eligible_ids=eligible_ids)
    expected_splits = {row["pair_id"]: row["split"] for row in assigned}
    actual_splits = {row["pair_id"]: row.get("split") for row in all_records if row.get("split") is not None}
    if actual_splits != expected_splits:
        raise M3FreezeError("manifest split labels differ from recomputed frozen membership")
    if set(actual_splits) != eligible_ids:
        raise M3FreezeError("manifest split membership differs from freshly verified all-axis eligibility")
    if recomputed["inventory_group_component_ids"] != composition.get("inventory_group_component_ids"):
        raise M3FreezeError("recorded connected groups differ from recomputation over the full inventory")
    if recomputed["inventory_group_proposed_splits"] != composition.get("inventory_group_proposed_splits"):
        raise M3FreezeError("recorded proposed group splits differ from recomputation")
    if recomputed["split_counts"] != composition.get("split_counts"):
        raise M3FreezeError("recorded split counts differ from recomputation")
    return assigned, recomputed


def _group_hash(seed: str, group_id: str) -> int:
    digest = hashlib.sha256(f"{seed}\0{group_id}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % 100


def _case_group(case: dict[str, Any]) -> tuple[str, ...]:
    source_id = str(case.get("source_id", "")).strip()
    source_path = str(case.get("source_path", "")).strip().replace("\\", "/")
    declared = str(case.get("declared_leakage_group_id", "")).strip()
    theorem = str(case.get("theorem_key", "")).strip()
    if not source_id:
        raise M3FreezeError(f"{case.get('pair_id', '<unknown>')}: source_id is required for leakage grouping")
    if not theorem:
        raise M3FreezeError(f"{case.get('pair_id', '<unknown>')}: theorem_key is required for leakage grouping")
    # Source identity, exact source file, theorem identity, and declared
    # related-mathematics family all connect transitively. This keeps repeated
    # statements and same-file pairs together even when source_id aliases drift.
    groups = [f"source:{source_id}"]
    if source_path:
        groups.append(f"file:{source_path}")
    groups.append(f"theorem:{theorem}")
    if declared:
        groups.append(f"family:{declared}")
    return tuple(groups)


def validate_case_collection(cases: Iterable[dict[str, Any]], forbidden_ids: set[str] | None = None) -> list[dict[str, Any]]:
    records = list(cases)
    if not records:
        raise M3FreezeError("case collection is empty")
    ids = [str(case.get("pair_id", "")).strip() for case in records]
    if any(not pair_id for pair_id in ids):
        raise M3FreezeError("every case requires a pair_id")
    if len(ids) != len(set(ids)):
        raise M3FreezeError("duplicate pair_id in case collection")
    blocked = forbidden_ids or set()
    overlap = sorted(set(ids) & blocked)
    if overlap:
        raise M3FreezeError(f"evaluation firewall overlap: {overlap[0]}")
    for case in records:
        _case_group(case)
        vector = case.get("measurement_vector")
        if vector is not None:
            validate_measurement_vector(vector, str(case["pair_id"]))
    return records


def _connected_leakage_groups(cases: list[dict[str, Any]]) -> dict[str, str]:
    parent: dict[str, str] = {}

    def find(node: str) -> str:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: str, right: str) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            # Lexical root makes group identity independent of input order.
            low, high = sorted((left_root, right_root))
            parent[high] = low

    case_nodes: dict[str, tuple[str, ...]] = {}
    for case in cases:
        pair_id = str(case["pair_id"])
        nodes = _case_group(case)
        case_nodes[pair_id] = nodes
        for node in nodes:
            find(node)
        for node in nodes[1:]:
            union(nodes[0], node)
    return {pair_id: find(nodes[0]) for pair_id, nodes in case_nodes.items()}


def assign_splits(
    cases: Iterable[dict[str, Any]],
    *,
    seed: str,
    forbidden_ids: set[str] | None = None,
    eligible_ids: set[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Group the full declared inventory, then assign only eligible members."""
    if not seed or not seed.strip():
        raise M3FreezeError("split seed is required")
    records = validate_case_collection(cases, forbidden_ids)
    groups = _connected_leakage_groups(records)
    eligible = eligible_ids if eligible_ids is not None else {str(case["pair_id"]) for case in records}
    inventory_ids = {str(case["pair_id"]) for case in records}
    if not eligible.issubset(inventory_ids):
        raise M3FreezeError("eligible IDs are not a subset of the declared inventory")
    group_split: dict[str, str] = {}
    for group_id in sorted(set(groups.values())):
        bucket = _group_hash(seed, group_id)
        group_split[group_id] = "locked_test" if bucket < 20 else "calibration" if bucket < 35 else "development"
    assigned = []
    for case in records:
        pair_id = str(case["pair_id"])
        if pair_id not in eligible:
            continue
        group_id = groups[pair_id]
        assigned.append({**case, "leakage_component_id": group_id, "split": group_split[group_id]})
    audit = audit_leakage(assigned, forbidden_ids=forbidden_ids)
    audit.update({
        "algorithm": SPLIT_ALGORITHM,
        "seed": seed,
        "declared_inventory_n": len(records),
        "eligible_assignment_n": len(assigned),
        "excluded_inventory_n": len(records) - len(assigned),
        "full_inventory_group_count": len(group_split),
        "excluded_component_ids": sorted({groups[pair_id] for pair_id in inventory_ids - eligible}),
        "inventory_group_component_ids": {pair_id: groups[pair_id] for pair_id in sorted(inventory_ids)},
        "inventory_group_proposed_splits": {pair_id: group_split[groups[pair_id]] for pair_id in sorted(inventory_ids)},
        "group_count": len(group_split),
        "split_counts": {name: sum(case["split"] == name for case in assigned) for name in SPLITS},
        "split_group_counts": {name: sum(split == name for split in group_split.values()) for name in SPLITS},
    })
    return assigned, audit


def audit_leakage(cases: Iterable[dict[str, Any]], forbidden_ids: set[str] | None = None) -> dict[str, Any]:
    records = list(cases)
    blocked = forbidden_ids or set()
    ids = [str(case.get("pair_id", "")) for case in records]
    overlap = sorted(set(ids) & blocked)
    component_splits: dict[str, set[str]] = defaultdict(set)
    theorem_splits: dict[str, set[str]] = defaultdict(set)
    for case in records:
        component = str(case.get("leakage_component_id", ""))
        split = str(case.get("split", ""))
        if not component or split not in SPLITS:
            raise M3FreezeError(f"{case.get('pair_id', '<unknown>')}: missing split/group assignment")
        component_splits[component].add(split)
        theorem = str(case.get("theorem_key", "")).strip()
        if theorem:
            theorem_splits[theorem].add(split)
    split_violations = sorted(group for group, splits in component_splits.items() if len(splits) > 1)
    theorem_violations = sorted(key for key, splits in theorem_splits.items() if len(splits) > 1)
    if len(ids) != len(set(ids)):
        raise M3FreezeError("duplicate pair_id after split assignment")
    if overlap or split_violations or theorem_violations:
        raise M3FreezeError("leakage audit failed: forbidden overlap or a group/theorem crossed split boundaries")
    return {
        "status": "PASS",
        "records": len(records),
        "forbidden_overlap_count": 0,
        "cross_split_component_count": 0,
        "cross_split_theorem_count": 0,
        "grouping_policy": "connected components over source_id, exact source_path when available, theorem_key, and declared leakage_group_id; every case must provide source_id and theorem_key",
    }


def validate_measurement_vector(vector: dict[str, Any], pair_id: str = "<unknown>") -> None:
    required = {"node_count_delta", "depth_delta", "axiom_delta", "tactic_family_change"}
    if not isinstance(vector, dict) or not required.issubset(vector):
        raise M3FreezeError(f"{pair_id}: complete four-axis measurement vector required")
    for key in ("node_count_delta", "depth_delta"):
        if not isinstance(vector[key], int) or isinstance(vector[key], bool):
            raise M3FreezeError(f"{pair_id}: {key} must be an integer")
    axiom = vector["axiom_delta"]
    if not isinstance(axiom, dict) or not isinstance(axiom.get("before"), list) or not isinstance(axiom.get("after"), list):
        raise M3FreezeError(f"{pair_id}: axiom_delta requires before/after lists")
    tactics = vector["tactic_family_change"]
    if not isinstance(tactics, dict) or not isinstance(tactics.get("before"), list) or not isinstance(tactics.get("after"), list):
        raise M3FreezeError(f"{pair_id}: tactic_family_change requires before/after candidate lists")


def derive_axis_outcomes(vector: dict[str, Any], pair_id: str = "<unknown>") -> dict[str, str]:
    """Derive mechanical outcomes, never a human elegance judgment."""
    validate_measurement_vector(vector, pair_id)

    def direction(delta: int) -> str:
        return "AFTER" if delta < 0 else "BEFORE" if delta > 0 else "TIE"

    before_axioms = set(vector["axiom_delta"]["before"])
    after_axioms = set(vector["axiom_delta"]["after"])
    if before_axioms == after_axioms:
        axiom_result = "TIE"
    elif after_axioms < before_axioms:
        axiom_result = "AFTER"
    elif before_axioms < after_axioms:
        axiom_result = "BEFORE"
    else:
        axiom_result = "INCOMPARABLE"
    tactics = vector["tactic_family_change"]
    complete = (
        tactics.get("classification_status") not in {"ONE_OR_MORE_SIDES_UNCLASSIFIED", "UNCLASSIFIED"}
        and bool(tactics["before"])
        and bool(tactics["after"])
    )
    before_tactics = set(tactics["before"])
    after_tactics = set(tactics["after"])
    return {
        "node_count": direction(vector["node_count_delta"]),
        "depth": direction(vector["depth_delta"]),
        "axiom_safety": axiom_result,
        "tactic_family_change": ("UNCHANGED" if before_tactics == after_tactics else "CHANGED") if complete else "UNCLASSIFIED",
    }


def canonical_config_sha256(config: dict[str, Any]) -> str:
    if not isinstance(config, dict) or not config:
        raise M3FreezeError("a complete evaluation configuration is required")
    raw = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_blinding_map(pair_ids: Iterable[str], *, seed: str) -> dict[str, dict[str, str]]:
    """Build a reproducible blinding map for fixtures and offline contract tests.

    This deterministic helper accepts a caller-controlled seed and must not be
    used by a production scorer path. Production challenges use
    ``prepare_blinded_challenge`` which creates fresh entropy internally.
    """
    if not isinstance(seed, str) or len(seed.encode("utf-8")) < 32:
        raise M3FreezeError("a blinding secret of at least 32 bytes is required")
    ids = list(pair_ids)
    if not ids or len(ids) != len(set(ids)):
        raise M3FreezeError("blinding requires a nonempty set of unique pair IDs")
    mapping: dict[str, dict[str, str]] = {}
    seen_tokens: set[str] = set()
    secret = seed.encode("utf-8")
    for pair_id in sorted(ids):
        pair_bytes = pair_id.encode("utf-8")
        bit = hashlib.sha256(b"mathcase-m3-orientation-v1\0" + secret + b"\0" + pair_bytes).digest()[0] & 1
        token_digest = hmac.new(secret, b"mathcase-m3-case-token-v1\0" + pair_bytes, hashlib.sha256).digest()[:18]
        case_token = "case_" + base64.urlsafe_b64encode(token_digest).decode("ascii").rstrip("=")
        if case_token in seen_tokens or case_token == pair_id:
            raise M3FreezeError("opaque case-token collision or canonical-ID collision")
        seen_tokens.add(case_token)
        orientation = {"A": "BEFORE", "B": "AFTER"} if bit == 0 else {"A": "AFTER", "B": "BEFORE"}
        mapping[pair_id] = {"case_token": case_token, **orientation}
    return mapping


def prepare_blinded_challenge(
    package_sha256: str,
    locked_cases: Iterable[dict[str, Any]],
    pair_materials: Mapping[str, Mapping[str, Any]],
) -> PreparedM3ScoringChallenge:
    """Create a fresh challenge while keeping IDs and orientations trusted-side.

    ``pair_materials`` is keyed by canonical pair ID and contains only the two
    public materials to compare. This function is part of the trusted evaluator
    boundary. A scorer receives a deep-copied list of records containing exactly
    ``case_token``, ``A``, and ``B``; it is never passed canonical IDs, vectors,
    split metadata, or the private map.
    """
    if not isinstance(package_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", package_sha256):
        raise M3FreezeError("challenge requires a valid frozen package SHA-256")
    cases = list(locked_cases)
    pair_ids = tuple(sorted(str(case.get("pair_id", "")).strip() for case in cases))
    if not pair_ids or any(not pair_id for pair_id in pair_ids) or len(pair_ids) != len(set(pair_ids)):
        raise M3FreezeError("challenge requires a nonempty set of unique canonical pair IDs")
    if set(pair_materials) != set(pair_ids):
        raise M3FreezeError("challenge materials must bind each pair ID exactly once")

    private_map: dict[str, dict[str, str]] = {}
    seen_tokens: set[str] = set()
    views: list[dict[str, Any]] = []
    for pair_id in pair_ids:
        material = pair_materials[pair_id]
        if not isinstance(material, Mapping) or set(material) != {"before", "after"}:
            raise M3FreezeError(f"{pair_id}: challenge material must contain before and after only")
        token = "case_" + secrets.token_urlsafe(32)
        while token in seen_tokens or token == pair_id:
            token = "case_" + secrets.token_urlsafe(32)
        seen_tokens.add(token)
        before_on_a = bool(secrets.randbits(1))
        orientation = {"A": "BEFORE", "B": "AFTER"} if before_on_a else {"A": "AFTER", "B": "BEFORE"}
        private_map[pair_id] = {"case_token": token, **orientation}
        payload_by_side = {"BEFORE": material["before"], "AFTER": material["after"]}
        views.append({
            "case_token": token,
            "A": copy.deepcopy(payload_by_side[orientation["A"]]),
            "B": copy.deepcopy(payload_by_side[orientation["B"]]),
        })

    map_sha = canonical_config_sha256(private_map)
    # Freeze the private structures against accidental mutation by the later
    # scorer adapter. Public payloads are copied again immediately before use.
    frozen_map = MappingProxyType({
        pair_id: MappingProxyType(dict(entry)) for pair_id, entry in private_map.items()
    })
    frozen_views = tuple(MappingProxyType(view) for view in views)
    return PreparedM3ScoringChallenge(
        package_sha256=package_sha256,
        pair_ids=pair_ids,
        blinding_map=frozen_map,
        blinding_map_sha256=map_sha,
        scorer_payloads=frozen_views,
    )


def _validated_blinding_entry(pair_id: str, entry: dict[str, str]) -> tuple[str, dict[str, str]]:
    if not isinstance(entry, dict) or set(entry) != {"case_token", "A", "B"}:
        raise M3FreezeError(f"{pair_id}: private blinding entry must contain one opaque token and A/B orientations")
    case_token = entry.get("case_token")
    orientation = {key: entry[key] for key in ("A", "B")}
    if not isinstance(case_token, str) or not BLIND_CASE_TOKEN_RE.fullmatch(case_token) or case_token == pair_id:
        raise M3FreezeError(f"{pair_id}: invalid opaque case token")
    if set(orientation.values()) != {"BEFORE", "AFTER"}:
        raise M3FreezeError(f"{pair_id}: blinding orientation must be a one-to-one A/B mapping")
    return case_token, orientation


def make_blinded_pair_view(
    case_token: str,
    before_payload: Any,
    after_payload: Any,
    orientation: dict[str, str],
) -> dict[str, Any]:
    """Return an opaque run token and A/B materials, never the canonical pair ID."""
    if not isinstance(case_token, str) or not BLIND_CASE_TOKEN_RE.fullmatch(case_token):
        raise M3FreezeError("a run-scoped opaque case token is required")
    if set(orientation) != {"A", "B"} or set(orientation.values()) != {"BEFORE", "AFTER"}:
        raise M3FreezeError("blinding orientation must be a one-to-one A/B mapping")
    payloads = {"BEFORE": before_payload, "AFTER": after_payload}
    return {"case_token": case_token, "A": payloads[orientation["A"]], "B": payloads[orientation["B"]]}


def fit_majority_baselines(training_cases: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Fit one majority direction per mechanical axis on dev/calibration only."""
    records = list(training_cases)
    if any(case.get("split") == "locked_test" for case in records):
        raise M3FreezeError("majority baseline fit refuses locked-test records")
    if any(case.get("split") not in {"development", "calibration"} for case in records):
        raise M3FreezeError("majority baseline fit accepts development/calibration records only")
    result: dict[str, Any] = {}
    for axis in PREFERENCE_AXES:
        counts = {"BEFORE": 0, "AFTER": 0}
        ties = 0
        incomparable = 0
        for case in records:
            vector_value = case.get("measurement_vector")
            if vector_value is None:
                continue
            outcome = derive_axis_outcomes(vector_value, str(case["pair_id"]))[axis]
            if outcome in counts:
                counts[outcome] += 1
            elif outcome == "TIE":
                ties += 1
            elif outcome == "INCOMPARABLE":
                incomparable += 1
        # The tie rule is fixed before locked outcomes are inspected.
        majority = "AFTER" if counts["AFTER"] >= counts["BEFORE"] else "BEFORE"
        result[axis] = {
            "majority_direction": majority,
            "fit_counts": counts,
            "fit_cases_n": sum(counts.values()),
            "ties_omitted_from_fit_n": ties,
            "incomparable_omitted_from_fit_n": incomparable,
            "fit_splits": ["development", "calibration"],
            "tie_rule": "AFTER",
        }
    return result


def _score_blinded_predictions(
    evaluation_cases: list[dict[str, Any]],
    model_predictions: dict[str, dict[str, str]],
    blinding_map: dict[str, dict[str, str]],
    majority_baselines: dict[str, Any],
    *,
    eligible_pair_ids_by_axis: dict[str, set[str]],
) -> dict[str, Any]:
    expected_ids = {str(case["pair_id"]) for case in evaluation_cases}
    if set(blinding_map) != expected_ids:
        raise M3FreezeError("blinding map membership must match the evaluated split exactly")
    token_to_pair: dict[str, str] = {}
    orientation_by_pair: dict[str, dict[str, str]] = {}
    for pair_id, entry in blinding_map.items():
        case_token, orientation = _validated_blinding_entry(str(pair_id), entry)
        if case_token in token_to_pair:
            raise M3FreezeError("private blinding map contains duplicate case tokens")
        token_to_pair[case_token] = str(pair_id)
        orientation_by_pair[str(pair_id)] = orientation
    if not set(model_predictions).issubset(token_to_pair):
        raise M3FreezeError("predictions include case tokens outside the authorized locked-test subset")
    for case_token, axis_map in model_predictions.items():
        if not isinstance(axis_map, dict) or any(axis not in PREFERENCE_AXES for axis in axis_map):
            raise M3FreezeError(f"{case_token}: predictions contain an unknown axis")
        if any(value not in {"A", "B"} for value in axis_map.values()):
            raise M3FreezeError(f"{case_token}: blinded predictions must choose A or B")
    results: dict[str, Any] = {}
    for axis in PREFERENCE_AXES:
        scored_n = 0
        correct_n = 0
        after_correct_n = 0
        majority_correct_n = 0
        ties = 0
        incomparable = 0
        missing = 0
        excluded = 0
        for case in evaluation_cases:
            pair_id = str(case["pair_id"])
            if pair_id not in eligible_pair_ids_by_axis[axis]:
                excluded += 1
                continue
            outcome = derive_axis_outcomes(case["measurement_vector"], pair_id)[axis]
            if outcome == "TIE":
                ties += 1
                continue
            if outcome == "INCOMPARABLE":
                incomparable += 1
                continue
            case_token = blinding_map[pair_id]["case_token"]
            inverse = {direction: blind_side for blind_side, direction in orientation_by_pair[pair_id].items()}
            if set(inverse) != {"BEFORE", "AFTER"}:
                raise M3FreezeError(f"{pair_id}: invalid private blinding map")
            truth_side = inverse[outcome]
            scored_n += 1
            prediction = model_predictions.get(case_token, {}).get(axis)
            if prediction is None:
                missing += 1
            elif prediction == truth_side:
                correct_n += 1
            if inverse["AFTER"] == truth_side:
                after_correct_n += 1
            if inverse[majority_baselines[axis]["majority_direction"]] == truth_side:
                majority_correct_n += 1
        results[axis] = {
            "scored_n": scored_n,
            "model_correct_n": correct_n,
            "model_accuracy": correct_n / scored_n if scored_n else None,
            "always_after_correct_n": after_correct_n,
            "always_after_accuracy": after_correct_n / scored_n if scored_n else None,
            "dev_cal_majority_direction": majority_baselines[axis]["majority_direction"],
            "dev_cal_majority_correct_n": majority_correct_n,
            "dev_cal_majority_accuracy": majority_correct_n / scored_n if scored_n else None,
            "chance_accuracy": 0.5 if scored_n else None,
            "ties_excluded_n": ties,
            "incomparable_excluded_n": incomparable,
            "missing_model_predictions_n": missing,
            "eligibility_excluded_n": excluded,
            "missing_predictions_count_as_wrong": True,
        }
    return {
        "axes": results,
        "aggregate_score": None,
        "claim_boundary": "per-axis mechanical outcomes only; method tags remain descriptive and no human preference is inferred",
    }


def evaluate_frozen_locked_test(
    package_path: str | Path,
    scorer: Callable[[list[dict[str, Any]]], Mapping[str, Mapping[str, str]]],
    *,
    package_sha256: str,
    ratification_receipt_path: str | Path,
    ratification_receipt_sha256: str,
    scoring_authorization_path: str | Path,
    scoring_authorization_sha256: str,
    experiment_id: str,
    run_id: str,
    evaluation_config: dict[str, Any],
    requested_pair_ids: Iterable[str],
    challenge: PreparedM3ScoringChallenge,
    owner_verifier: OwnerAuthorizationVerifier | None,
    project_root: Path | None = None,
) -> dict[str, Any]:
    """Trusted locked-test boundary: present A/B only, then join predictions.

    The callback receives a fresh JSON-like list with only an opaque token and
    A/B materials per case. Canonical IDs, vectors, split labels, and the private
    orientation map never cross this callback argument. The trusted evaluator
    joins returned token-keyed predictions to canonical records afterwards.

    This is an interface boundary for a trusted scorer adapter. It is not an OS
    sandbox against arbitrary hostile Python callbacks, which could introspect
    process state or read unrelated files; production remote/model transport
    must send only the callback payload over its own isolated request boundary.
    """
    root = (project_root or Path(__file__).resolve().parents[1]).resolve(strict=True)
    loaded = load_frozen_package(package_path, expected_package_sha256=package_sha256, project_root=root)
    ratification = load_freeze_ratification_receipt(
        Path(ratification_receipt_path),
        expected_sha256=ratification_receipt_sha256,
        expected_package_sha256=loaded.package_sha256,
        verifier=owner_verifier,
    )
    config_sha = canonical_config_sha256(evaluation_config)
    locked_ids = {str(case["pair_id"]) for case in loaded.assigned_cases if case.get("split") == "locked_test"}
    requested_ids = sorted(set(str(value) for value in requested_pair_ids))
    if not requested_ids or not set(requested_ids).issubset(locked_ids):
        raise M3FreezeError("requested measurement membership is not a nonempty subset of frozen locked-test IDs")
    if not isinstance(challenge, PreparedM3ScoringChallenge):
        raise M3FreezeError("locked scoring requires a trusted prepared challenge")
    if not callable(scorer):
        raise M3FreezeError("locked scoring requires a scorer callback")
    if challenge.package_sha256 != loaded.package_sha256 or challenge.pair_ids != tuple(requested_ids):
        raise M3FreezeError("prepared challenge does not match the frozen package and requested membership")
    if set(challenge.blinding_map) != set(requested_ids):
        raise M3FreezeError("prepared private map must bind each authorized ID exactly once")
    token_values = [_validated_blinding_entry(pair_id, dict(challenge.blinding_map[pair_id]))[0] for pair_id in requested_ids]
    if len(token_values) != len(set(token_values)):
        raise M3FreezeError("prepared private map contains duplicate case tokens")
    blinding_sha = challenge.blinding_map_sha256
    scope = {
        "package_sha256": loaded.package_sha256,
        "experiment_id": experiment_id,
        "run_id": run_id,
        "config_sha256": config_sha,
        "partition": "locked_test",
        "authorized_pair_ids": requested_ids,
        "membership_sha256": membership_digest(requested_ids),
        "blinding_map_sha256": blinding_sha,
    }
    authorization = load_owner_go_receipt(
        Path(scoring_authorization_path),
        expected_sha256=scoring_authorization_sha256,
        expected_scope=scope,
        verifier=owner_verifier,
        ratification=ratification,
    )
    if authorization.experiment_id != experiment_id or authorization.run_id != run_id or authorization.config_sha256 != config_sha:
        raise M3FreezeError("verified owner authorization does not match the requested experiment/run/config")

    # Fit the majority baseline before touching held-out outcomes.
    development_calibration = [
        case for case in loaded.assigned_cases if case.get("split") in {"development", "calibration"}
    ]
    baseline_fit = fit_majority_baselines(development_calibration)
    locked_cases = [
        {**case, "freeze_package_sha256": loaded.package_sha256}
        for case in loaded.assigned_cases
        if case.get("split") == "locked_test" and str(case["pair_id"]) in set(requested_ids)
    ]
    preflight = preflight_cases(
        locked_cases,
        PREFERENCE_AXES,
        purpose="LOCKED_TEST_SCORING",
        project_root=root,
        authorization=authorization,
        evidence_snapshot=loaded.evidence_snapshot,
    )
    eligible = {
        axis: set(preflight["axes"][axis]["eligible_pair_ids"])
        for axis in PREFERENCE_AXES
    }
    scorer_payloads = [copy.deepcopy(dict(view)) for view in challenge.scorer_payloads]
    predictions = scorer(scorer_payloads)
    if not isinstance(predictions, Mapping):
        raise M3FreezeError("scorer must return a token-keyed prediction mapping")
    try:
        normalized_predictions = {
            str(token): dict(axis_predictions)
            for token, axis_predictions in predictions.items()
            if isinstance(axis_predictions, Mapping)
        }
    except (TypeError, ValueError) as exc:
        raise M3FreezeError("scorer returned a malformed prediction mapping") from exc
    if len(normalized_predictions) != len(predictions):
        raise M3FreezeError("scorer returned a malformed axis prediction record")
    scored = _score_blinded_predictions(
        locked_cases,
        normalized_predictions,
        {pair_id: dict(entry) for pair_id, entry in challenge.blinding_map.items()},
        baseline_fit,
        eligible_pair_ids_by_axis=eligible,
    )
    return {
        "schema_version": "mathcase-m3-per-axis-evaluation-v3",
        "package_sha256": loaded.package_sha256,
        "experiment_id": experiment_id,
        "run_id": run_id,
        "config_sha256": config_sha,
        "partition": "locked_test",
        "authorized_membership_n": len(requested_ids),
        "authorized_pair_ids": requested_ids,
        "membership_sha256": membership_digest(requested_ids),
        "ratification_receipt_sha256": ratification.receipt_sha256,
        "scoring_authorization_receipt_sha256": authorization.authorization_receipt_sha256,
        "evidence_eligibility": preflight,
        "majority_baseline_fit": baseline_fit,
        "blinding_map_sha256": blinding_sha,
        "owner_run_evidence": {"private_blinding_map": {pair_id: dict(entry) for pair_id, entry in challenge.blinding_map.items()}},
        **scored,
    }


def evaluate_per_axis(
    cases: Iterable[dict[str, Any]],
    predictions: dict[str, dict[str, str]],
    *,
    authorization_receipt_path: str | None = None,
    authorization_receipt_sha256: str | None = None,
    expected_package_sha256: str | None = None,
    project_root: Path | None = None,
) -> dict[str, Any]:
    """Evaluate development/calibration inputs; locked scoring requires a package."""
    records = validate_case_collection(cases)
    if any(case.get("split") == "locked_test" for case in records):
        raise M3FreezeError("locked-test scoring must use evaluate_frozen_locked_test and a verified freeze package")
    root = project_root or Path(__file__).resolve().parents[1]
    eligibility = preflight_cases(records, PREFERENCE_AXES, purpose="PROPOSAL_PREPARATION", project_root=root)
    result_by_key = {(row["pair_id"], row["axis"]): row for row in eligibility["case_axis_results"]}
    results: dict[str, Any] = {}
    for axis in PREFERENCE_AXES:
        scored = []
        ties = 0
        incomparable = 0
        missing_predictions = 0
        blocked = 0
        for case in records:
            pair_id = str(case["pair_id"])
            check = result_by_key[(pair_id, axis)]
            if not check["eligible"]:
                blocked += 1
                continue
            vector = case.get("measurement_vector")
            if vector is None:
                blocked += 1
                continue
            outcome = derive_axis_outcomes(vector, pair_id)[axis]
            if outcome == "TIE":
                ties += 1
                continue
            if outcome == "INCOMPARABLE":
                incomparable += 1
                continue
            prediction = predictions.get(pair_id, {}).get(axis)
            if prediction is None:
                missing_predictions += 1
                continue
            if prediction not in ("BEFORE", "AFTER"):
                raise M3FreezeError(f"{pair_id}: invalid prediction for {axis}: {prediction}")
            scored.append(prediction == outcome)
        n = len(scored)
        accuracy = sum(scored) / n if n else None
        results[axis] = {
            "inventory_n": len(records),
            "eligible_evidence_n": eligibility["axes"][axis]["eligible_n"],
            "scored_n": n,
            "correct_n": sum(scored),
            "accuracy": accuracy,
            "chance_accuracy": 0.5 if n else None,
            "accuracy_minus_chance": accuracy - 0.5 if n else None,
            "ties_excluded_n": ties,
            "incomparable_excluded_n": incomparable,
            "missing_predictions_n": missing_predictions,
            "eligibility_excluded_n": blocked,
            "eligibility_blocked_reasons": eligibility["axes"][axis]["blocked_reasons"],
        }
    tactic_preflight = preflight_cases(records, ("tactic_family_change",), purpose="PROPOSAL_PREPARATION", project_root=root)
    tactic_rows = {(row["pair_id"], row["axis"]): row for row in tactic_preflight["case_axis_results"]}
    descriptive = []
    for case in records:
        check = tactic_rows[(str(case["pair_id"]), "tactic_family_change")]
        if check["eligible"] and case.get("measurement_vector") is not None:
            descriptive.append(derive_axis_outcomes(case["measurement_vector"], str(case["pair_id"]))["tactic_family_change"])
    results["tactic_family_change"] = {
        "inventory_n": len(records),
        "eligible_candidate_classification_n": tactic_preflight["axes"]["tactic_family_change"]["eligible_n"],
        "independently_reviewed_n": sum(
            case.get("axis_evidence", {}).get("tactic_family_change", {}).get("state") == "INDEPENDENTLY_REVIEWED"
            for case in records
        ),
        "descriptive_n": len(descriptive),
        "changed_n": descriptive.count("CHANGED"),
        "unchanged_n": descriptive.count("UNCHANGED"),
        "unclassified_n": sum(derive_axis_outcomes(case["measurement_vector"], str(case["pair_id"]))["tactic_family_change"] == "UNCLASSIFIED" for case in records if case.get("measurement_vector") is not None),
        "directional_score": None,
        "reason": "automated method extraction is candidate-grade; independent method understanding remains held",
    }
    return {
        "schema_version": "mathcase-m3-per-axis-evaluation-v2",
        "cases_supplied_n": len(records),
        "evidence_eligibility": eligibility,
        "axes": results,
        "aggregate_score": None,
        "claim_boundary": "mechanical simplification-direction agreement only; automated method candidates are not independent ground truth",
    }


def audit_banked_vectors(cases: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Validate available banked vectors without generating scores."""
    records = validate_case_collection(cases)
    complete = [case for case in records if case.get("measurement_vector") is not None]
    missing = [case for case in records if case.get("measurement_vector") is None]
    per_axis_complete = {
        axis: sorted(str(case["pair_id"]) for case in records
                     if case.get("axis_evidence", {}).get(axis, {}).get("state") in {"OBSERVED_COMPUTED", "AUTOMATED_CANDIDATE", "INDEPENDENTLY_REVIEWED"})
        for axis in ALL_AXES
    }
    structural_complete_ids = set.intersection(*(set(per_axis_complete[axis]) for axis in ("node_count", "depth", "axiom_delta"))) if records else set()
    all_axis_complete_ids = set.intersection(*(set(per_axis_complete[axis]) for axis in ALL_AXES)) if records else set()
    return {
        "status": "PASS_CONTRACT_AUDIT_NO_SCORING",
        "banked_cases_n": len(records),
        "structural_vector_complete_n": len(structural_complete_ids),
        "complete_four_axis_vectors_n": len(all_axis_complete_ids),
        "measurement_vector_record_n": len(complete),
        "missing_or_quarantined_vector_n": len(missing),
        "complete_case_ids": sorted(structural_complete_ids),
        "complete_by_axis_case_ids": per_axis_complete,
        "missing_case_ids": sorted(str(case["pair_id"]) for case in missing),
        "per_axis_state_counts": {
            axis: {state: sum(case.get("axis_evidence", {}).get(axis, {}).get("state") == state for case in records)
                   for state in ("OBSERVED_COMPUTED", "AUTOMATED_CANDIDATE", "UNCLASSIFIED", "INVALID_QUARANTINED", "INDEPENDENTLY_REVIEWED")}
            for axis in ALL_AXES
        },
        "scoring_invocations": 0,
    }


def scope_of_validation() -> str:
    return """## SCOPE OF VALIDATION

**This package validates:** the M3 pair-bank membership and leakage-group split procedure; producer-bound availability and completeness of each mechanical simplification vector; and per-axis evaluator arithmetic when it is later supplied predictions on an authorized split. The current preparation validates data contracts only and emits no scorer result. A future, separately authorized retrieval comparison may validate the retrieval-versus-no-retrieval effect under equal budgets.

**This package does not validate:** human taste or elegance, proof-solving capability, the Functorial Router, forecast calibration, the categorization thesis, novelty, or any claim about an unseen mathematical discovery. No held-out measurement has run. Mechanical simplification outcomes are not human preference labels.
"""

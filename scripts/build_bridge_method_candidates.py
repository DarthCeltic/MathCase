#!/usr/bin/env python3
"""Build receipt-bound MathCase bridge and method candidate overlays for taxonomy R8."""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_R8 = ROOT / "data/local/staging/full-envelope-taxonomy-r8-20261021"
DEFAULT_OUTPUT = ROOT / "data/local/staging/full-envelope-taxonomy-r9-r6-20261021"
R9_REVISION = "full-envelope-taxonomy-r9-r6-20261021"
RULES_PATH = ROOT / "schemas/flywheel/mathcase-bridge-candidate-rules-v1.json"
ITEM_SCHEMA_PATH = ROOT / "schemas/flywheel/problem-taxonomy-record-v2.schema.json"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def jsonl_bytes(rows: list[dict[str, Any]]) -> bytes:
    return b"".join(canonical_bytes(row) + b"\n" for row in rows)


def read_bytes(path: Path, description: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise ValueError(f"cannot read {description}: {path}: {exc}") from exc


def read_json(path: Path, description: str) -> tuple[dict[str, Any], bytes]:
    raw = read_bytes(path, description)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid {description}: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{description} must be a JSON object: {path}")
    return data, raw


def read_jsonl(path: Path, description: str) -> tuple[list[tuple[int, dict[str, Any], bytes]], bytes]:
    raw = read_bytes(path, description)
    result: list[tuple[int, dict[str, Any], bytes]] = []
    for line_number, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"invalid {description} at line {line_number}: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"{description} line {line_number} is not an object")
        result.append((line_number, value, line))
    return result, raw


def domain_family(domain: str) -> str:
    if domain.startswith("ALGEBRA_") or domain == "REPRESENTATION_THEORY":
        return "ALGEBRA"
    if domain.startswith("GEOMETRY_"):
        return "GEOMETRY"
    if domain.startswith("TOPOLOGY_"):
        return "TOPOLOGY"
    mapping = {
        "CALCULUS": "ANALYSIS", "REAL_ANALYSIS": "ANALYSIS", "COMPLEX_ANALYSIS": "ANALYSIS",
        "MEASURE_THEORY": "ANALYSIS", "FUNCTIONAL_ANALYSIS": "ANALYSIS",
        "NUMBER_THEORY": "NUMBER_THEORY", "COMBINATORICS": "COMBINATORICS",
        "GRAPH_THEORY": "GRAPH", "DISCRETE_MATHEMATICS": "DISCRETE",
        "PROBABILITY": "PROBABILITY", "STATISTICS": "STATISTICS", "LOGIC": "LOGIC",
        "FOUNDATIONS": "FOUNDATIONS", "SET_THEORY": "SET_THEORY", "MODEL_THEORY": "LOGIC",
        "COMPUTABILITY": "COMPUTABILITY", "PROOF_ASSISTANT_INFRASTRUCTURE": "FORMALIZATION",
        "DIFFERENTIAL_EQUATIONS": "DIFFERENTIAL_EQUATIONS", "NUMERICAL_ANALYSIS": "COMPUTATIONAL",
        "COMPUTATIONAL_MATHEMATICS": "COMPUTATIONAL", "CATEGORY_THEORY": "CATEGORY",
        "DYNAMICAL_SYSTEMS": "DYNAMICAL", "INFORMATION_THEORY": "INFORMATION",
        "CONTROL_THEORY": "APPLIED", "OPTIMIZATION": "APPLIED", "APPLIED_MATHEMATICS": "APPLIED",
        "CONDENSED_MATHEMATICS": "CONDENSED", "ORDER_THEORY": "ORDER", "LATTICE_THEORY": "ORDER",
        "OTHER": "OTHER", "UNKNOWN": "UNKNOWN",
    }
    return mapping.get(domain, domain)


def pair_key(domains: tuple[str, str] | list[str]) -> tuple[str, str]:
    if len(domains) != 2 or domains[0] == domains[1]:
        raise ValueError("a bridge pair must contain two distinct domain IDs")
    return tuple(sorted(domains))  # type: ignore[return-value]


def pair_rule_key(domains: tuple[str, str] | list[str]) -> tuple[str, str]:
    return tuple(sorted(domain_family(domain) for domain in domains))  # type: ignore[return-value]


def candidate_rules_for_pair(domains: tuple[str, str] | list[str], catalog: dict[str, Any], catalog_sha: str) -> list[dict[str, Any]]:
    family_pair = pair_rule_key(domains)
    if "UNKNOWN" in family_pair or "OTHER" in family_pair:
        return []
    for rule in catalog.get("rules", []):
        if tuple(sorted(rule.get("domain_families", []))) != family_pair:
            continue
        rule_sha = sha256(canonical_bytes(rule))
        return [
            {
                "candidate_id": "bridge-" + sha256(("\0".join(domains) + "\0" + rule["rule_id"] + "\0" + name).encode("utf-8"))[:20],
                "name": name,
                "rule_id": rule["rule_id"],
                "basis_kind": rule["basis_kind"],
                "basis_note": rule["basis_note"],
                "basis_catalog_path": RULES_PATH.relative_to(ROOT).as_posix(),
                "basis_catalog_sha256": catalog_sha,
                "basis_rule_sha256": rule_sha,
                "candidate_grade": "UNREVIEWED",
                "item_specific_support": False,
            }
            for name in rule.get("candidate_bridges", [])
        ]
    return []


def r8_domain_ids(record: dict[str, Any]) -> list[str]:
    axes = record.get("axes", {})
    domain_set = axes.get("domain_set", {})
    if domain_set.get("status") == "UNASSESSED":
        return []
    values = [domain_set.get("primary_candidate")]
    values.extend(domain_set.get("secondary_candidates", []))
    return sorted({value for value in values if isinstance(value, str) and value})


def item_pair_rows(records: list[dict[str, Any]], seeded_intersections: dict[tuple[str, str], dict[str, Any]], catalog: dict[str, Any], catalog_sha: str) -> list[dict[str, Any]]:
    result = []
    for record in records:
        domains = r8_domain_ids(record)
        pairs = []
        for pair in itertools.combinations(domains, 2):
            key = pair_key(pair)
            cell = seeded_intersections.get(key)
            if cell is None:
                raise ValueError(f"source record pair absent from R8 seeded intersections: {key} ({record.get('record_id')})")
            candidates = candidate_rules_for_pair(key, catalog, catalog_sha)
            pairs.append({
                "domain_pair": list(key),
                "candidate_bridges": candidates,
                "item_specific_evidence_ids": [],
                "solves_on_domain": None,
                "returns_via": None,
                "resolution_status": "NO_ITEM_SPECIFIC_SUPPORT",
                "seeded_intersection_state": cell["state"],
            })
        result.append({
            "schema_version": "mathcase-bridge-candidate-item-v1",
            "record_id": record["record_id"],
            "pool": record["item"]["pool"],
            "item_id": record["item"]["item_id"],
            "statement_sha256": record["item"].get("statement_sha256"),
            "domain_ids": domains,
            "domain_pair_candidates": pairs,
            "candidate_grade": "UNREVIEWED",
        })
    return result


def event_identity_matches(event: dict[str, Any], row: dict[str, Any], leaf_counts: Counter[tuple[str, str, str]]) -> bool:
    q = str(event.get("queue_identity") or "").removeprefix("_root_").strip(".")
    if not q:
        return False
    theorem = str(row.get("theorem_name") or "").removeprefix("_root_").strip(".")
    qualified = str(row.get("qualified_name_estimate") or "").removeprefix("_root_").strip(".")
    if "." in q:
        if q not in {theorem, qualified}:
            return False
    else:
        leaves = {value.split(".")[-1] for value in (theorem, qualified) if value}
        if q not in leaves:
            return False
        key = (str(row.get("source_id")), str(row.get("source_path")), q)
        if leaf_counts[key] != 1:
            return False
    for field in ("source_id", "source_path", "source_sha256", "source_revision"):
        value = event.get(field)
        if value is not None and value != row.get(field):
            return False
    return True


def worklist_leaf_counts(rows: list[dict[str, Any]]) -> Counter[tuple[str, str, str]]:
    counts: Counter[tuple[str, str, str]] = Counter()
    for row in rows:
        names = {row.get("theorem_name", ""), row.get("qualified_name_estimate", "")}
        leaves = {str(name).removeprefix("_root_").strip(".").split(".")[-1] for name in names if name}
        for name in leaves:
            counts[(str(row.get("source_id")), str(row.get("source_path")), name)] += 1
    return counts


def evidence_path(value: str, receipt_parent: Path | None = None) -> Path | None:
    raw = Path(value)
    candidates = [raw] if raw.is_absolute() else []
    if not raw.is_absolute():
        candidates.extend([ROOT / raw, ROOT / "data/local/staging/mathlib-proof-pairs" / raw])
        if receipt_parent:
            candidates.extend([receipt_parent / raw, receipt_parent / raw.name, receipt_parent.parent / raw])
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate.resolve()
    return None


def validate_run_receipt(event: dict[str, Any], expected_row: dict[str, Any] | None) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str | None]:
    path_value = event.get("direct_probe_receipt_path") or event.get("run_receipt_path")
    expected_sha = event.get("direct_probe_receipt_sha256") or event.get("run_receipt_sha256")
    if not isinstance(path_value, str) or not isinstance(expected_sha, str):
        return None, None, "RECEIPT_LINK_MISSING"
    path = evidence_path(path_value)
    if path is None:
        return None, None, "RECEIPT_FILE_MISSING"
    raw = path.read_bytes()
    actual_sha = sha256(raw)
    if actual_sha != expected_sha:
        return None, None, "RECEIPT_HASH_MISMATCH"
    try:
        receipt = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, None, "RECEIPT_JSON_INVALID"
    if not isinstance(receipt, dict):
        return None, None, "RECEIPT_NOT_OBJECT"
    rank = event.get("rank")
    if rank is not None and receipt.get("rank") != rank:
        return None, None, "RECEIPT_RANK_MISMATCH"
    expected_fields = expected_row or event
    for field in ("source_path", "source_sha256", "source_revision"):
        expected = expected_fields.get(field)
        actual = receipt.get(field)
        if expected is not None and actual != expected:
            return None, None, f"RECEIPT_{field.upper()}_MISMATCH"
    replay_value = receipt.get("replay_source_path") or receipt.get("replay_path")
    replay = evidence_path(str(replay_value), path.parent) if replay_value else None
    if replay is None:
        return None, None, "REPLAY_SOURCE_MISSING"
    replay_raw = replay.read_bytes()
    replay_sha = sha256(replay_raw)
    expected_replay_sha = receipt.get("replay_source_sha256")
    if not isinstance(expected_replay_sha, str) or replay_sha != expected_replay_sha:
        return None, None, "REPLAY_SOURCE_HASH_MISSING_OR_MISMATCH"
    if not receipt.get("started_at_utc") or not receipt.get("finished_at_utc") or receipt.get("exit_code") is None:
        return None, None, "RECEIPT_NOT_EXECUTION_BOUND"
    return ({"path": path, "sha256": actual_sha, "receipt": receipt}, {"path": replay, "sha256": replay_sha, "bytes": replay_raw}, None)


TACTIC_PATTERNS = [
    ("SIMPA_ONLY", re.compile(r"\bsimpa\s+only\b")),
    ("SIMP_ONLY", re.compile(r"\bsimp\s+only\b")),
    ("SIMP_ALL", re.compile(r"\bsimp_all\b")),
    ("SIMPA", re.compile(r"\bsimpa\b")),
    ("DSIMP", re.compile(r"\bdsimp\b")),
    ("SIMP", re.compile(r"\bsimp\b")),
    ("OMEGA", re.compile(r"\bomega\b")), ("RING_NF", re.compile(r"\bring_nf\b")),
    ("RING", re.compile(r"\bring\b")), ("NORM_NUM", re.compile(r"\bnorm_num\b")),
    ("LINARITH", re.compile(r"\blinarith\b")), ("NLINARITH", re.compile(r"\bnlinarith\b")),
    ("POSITIVITY", re.compile(r"\bpositivity\b")), ("AESOP", re.compile(r"\baesop\b")),
    ("GRIND", re.compile(r"\bgrind\b")), ("DECIDE", re.compile(r"\bdecide\b")),
    ("REFLEXIVITY", re.compile(r"\brfl\b|\bEq\.refl\b")),
    ("EXTENSIONALITY", re.compile(r"\bfunext\b|\bext\b")),
    ("INDUCTION", re.compile(r"\binduction\b")), ("CASE_ANALYSIS", re.compile(r"\bcases\b|\brcases\b|\bobtain\b")),
    ("REWRITE", re.compile(r"\brw\b|\brewrite\b")), ("UNFOLD", re.compile(r"\bunfold\b")),
    ("INTRODUCTION", re.compile(r"\bintro(?:s)?\b")),
    ("APPLY", re.compile(r"\bapply\b")), ("EXACT", re.compile(r"\bexact\b")),
    ("REFINE", re.compile(r"\brefine\b")), ("CONSTRUCTOR", re.compile(r"\bconstructor\b")),
    ("ASSUMPTION", re.compile(r"\bassumption\b")), ("TRIVIAL", re.compile(r"\btrivial\b")),
    ("TAUTOLOGY", re.compile(r"\btauto\b")),
]


def strip_lean_comments(text: str) -> str:
    text = re.sub(r"/-(?:.|\n)*?-/", " ", text)
    return re.sub(r"--[^\n]*", " ", text)


def extract_method_families(proof: str) -> list[str]:
    clean = strip_lean_comments(proof).strip()
    if not clean:
        return []
    families = {family for family, pattern in TACTIC_PATTERNS if pattern.search(clean)}
    if "SIMPA_ONLY" in families:
        families.discard("SIMPA")
    if "SIMP_ONLY" in families:
        families.discard("SIMP")
    if "by" not in clean.splitlines()[0].strip().split()[:1] and not families:
        if re.match(r"^(?:fun|λ)\b", clean) or "funext" in clean:
            families.add("FUNCTIONAL_TERM")
        if "⟨" in clean or "Exists.intro" in clean or "And.intro" in clean:
            families.add("WITNESS_CONSTRUCTION")
        if "inferInstance" in clean:
            families.add("TYPECLASS_SYNTHESIS")
        if re.match(r"^@?[A-Za-z_][A-Za-z0-9_'.]*(?:\.[A-Za-z_][A-Za-z0-9_']*)+\b", clean):
            families.add("LIBRARY_LEMMA")
    return sorted(families)


def declaration_proof(text: str, role: str) -> tuple[str, str] | None:
    pattern = re.compile(r"(?m)^\s*(?:theorem|lemma)\s+([A-Za-z0-9_'.]+(?:Before|After))\b")
    for match in pattern.finditer(text):
        name = match.group(1)
        if not name.endswith(role):
            continue
        end = text.find("#print axioms", match.end())
        if end < 0:
            continue
        block = text[match.start():end]
        marker = block.find(":=")
        if marker < 0:
            continue
        return name, block[marker + 2:].strip()
    return None


def normalized_tags(value: Any) -> list[str]:
    if isinstance(value, str):
        values = [value]
    elif isinstance(value, list):
        values = [item for item in value if isinstance(item, str)]
    else:
        return []
    tags: list[str] = []
    for raw in values:
        token = raw.strip().upper().replace(" ", "_")
        if token in {"", "NOT_ATTEMPTED", "UNASSESSED"}:
            continue
        tags.extend(part for part in re.split(r"[+/,]", token) if part)
    return sorted(set(tags))


def method_fields(event: dict[str, Any]) -> list[tuple[str, str, str | None]]:
    result = []
    for field, role in (("method_family_tag", "REGISTRY_METHOD"), ("method_family_tags", "REGISTRY_METHOD"),
                        ("method_family_before", "BEFORE_METHOD"), ("method_family_after", "AFTER_METHOD")):
        raw = event.get(field)
        values = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
        labels = event.get("method_family_labels_before" if role == "BEFORE_METHOD" else "method_family_labels_after") if role in {"BEFORE_METHOD", "AFTER_METHOD"} else None
        for index, value in enumerate(values):
            label = labels[index] if isinstance(labels, list) and index < len(labels) and isinstance(labels[index], str) else None
            result.extend((tag, role, label) for tag in normalized_tags(value))
    return result


def observation_id(record_id: str | None, scope: str, role: str, family: str, evidence_hash: str, sub_hash: str | None = None) -> str:
    payload = "\0".join([record_id or "registry-only", scope, role, family, evidence_hash, sub_hash or ""])
    return "method-" + sha256(payload.encode("utf-8"))[:24]


def method_observation(record_id: str | None, item_id: str, pool: str, rank: int | None, family: str, role: str,
                       source_kind: str, evidence: dict[str, Any], label: str | None = None,
                       candidate_grade: str = "UNREVIEWED_RECEIPT_DERIVED_CANDIDATE") -> dict[str, Any]:
    evidence_hash = str(evidence.get("registry_event_sha256") or evidence.get("run_receipt_sha256") or evidence.get("source_proof_sha256") or "")
    sub_hash = str(evidence.get("replay_source_sha256") or evidence.get("source_proof_sha256") or "") or None
    row = {
        "schema_version": "mathcase-method-family-evidence-v1",
        "observation_id": observation_id(record_id, pool, role, family, evidence_hash, sub_hash),
        "record_id": record_id,
        "pool": pool,
        "item_id": item_id,
        "queue_rank": rank,
        "method_family": family,
        "role": role,
        "source_kind": source_kind,
        "candidate_grade": candidate_grade,
        "label_text": label,
        "evidence": evidence,
    }
    return row


def add_replay_observations(observations: list[dict[str, Any]], record_id: str | None, item_id: str, pool: str,
                            rank: int | None, receipt_info: dict[str, Any], replay_info: dict[str, Any],
                            registry_path: str, registry_sha: str, registry_line: int | None,
                            registry_event_sha: str | None) -> None:
    text = replay_info["bytes"].decode("utf-8", errors="strict")
    for role in ("Before", "After"):
        proof = declaration_proof(text, role)
        if proof is None:
            continue
        name, proof_text = proof
        families = extract_method_families(proof_text)
        for family in families:
            evidence = {
                "run_receipt_path": receipt_info["path"].relative_to(ROOT).as_posix(),
                "run_receipt_sha256": receipt_info["sha256"],
                "replay_source_path": replay_info["path"].relative_to(ROOT).as_posix(),
                "replay_source_sha256": replay_info["sha256"],
                "replay_declaration": name,
                "registry_path": registry_path,
                "registry_sha256": registry_sha,
                "registry_line": registry_line,
                "registry_event_sha256": registry_event_sha,
            }
            observations.append(method_observation(record_id, item_id, pool, rank, family,
                f"REPLAY_{role.upper()}_PROOF", "RECEIPT_BOUND_REPLAY_SOURCE", evidence))


def is_receipt_derived_method_observation(observation: dict[str, Any]) -> bool:
    return (observation.get("source_kind") == "RECEIPT_BOUND_REPLAY_SOURCE"
            and observation.get("candidate_grade") == "UNREVIEWED_RECEIPT_DERIVED_CANDIDATE")


def populate_methods(records: list[dict[str, Any]], worklist: dict[str, Any], worklist_sha: str,
                     registry_events: list[tuple[int, dict[str, Any], bytes]], registry_path: Path,
                     registry_sha: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    candidates = {row["rank"]: row for row in worklist.get("candidates", [])}
    item_by_rank = {record["item"]["source_metadata"]["queue_rank"]: record
                    for record in records if record["item"]["pool"] == "M3_QUEUE"}
    if len(candidates) != 164 or set(item_by_rank) != set(candidates):
        raise ValueError("R8 taxonomy and pinned M3 worklist do not contain the same 164 queue identities")
    leaf_counts = worklist_leaf_counts(list(candidates.values()))

    observations: list[dict[str, Any]] = []
    rejections: list[dict[str, Any]] = []
    receipt_cache: dict[str, tuple[dict[str, Any] | None, dict[str, Any] | None, str | None]] = {}
    method_event_count = 0
    not_attempted_events = 0
    matched_events = 0
    for line_number, event, raw_line in registry_events:
        rank = event.get("rank")
        if not isinstance(rank, int):
            continue
        tags = method_fields(event)
        direct_ref = bool(event.get("direct_probe_receipt_path") or event.get("run_receipt_path"))
        if rank in candidates:
            row = candidates[rank]
            if not event_identity_matches(event, row, leaf_counts):
                if tags or direct_ref:
                    rejections.append({"rank": rank, "queue_identity": event.get("queue_identity"), "event_type": event.get("event_type"), "line": line_number, "event_sha256": sha256(raw_line), "reason": "QUEUE_IDENTITY_OR_SOURCE_BINDING_MISMATCH"})
                continue
            matched_events += 1
            record = item_by_rank[rank]
            rec_id = record["record_id"]
            event_sha = sha256(raw_line)
            receipt_info = replay_info = None
            receipt_error = None
            if direct_ref:
                cache_key = str(event.get("direct_probe_receipt_sha256") or event.get("run_receipt_sha256") or "")
                if cache_key not in receipt_cache:
                    receipt_cache[cache_key] = validate_run_receipt(event, row)
                receipt_info, replay_info, receipt_error = receipt_cache[cache_key]
                if receipt_error:
                    rejections.append({"rank": rank, "queue_identity": event.get("queue_identity"), "event_type": event.get("event_type"), "line": line_number, "event_sha256": event_sha, "reason": receipt_error})
                elif receipt_info and replay_info:
                    add_replay_observations(observations, rec_id, record["item"]["item_id"], "M3_QUEUE", rank,
                        receipt_info, replay_info, registry_path.relative_to(ROOT).as_posix(), registry_sha,
                        line_number, event_sha)
            if tags and not (receipt_info and not receipt_error):
                rejections.append({"rank": rank, "queue_identity": event.get("queue_identity"), "event_type": event.get("event_type"), "line": line_number, "event_sha256": event_sha,
                    "reason": receipt_error or "METHOD_TAG_WITHOUT_VALID_RUN_RECEIPT"})
            elif tags and receipt_info:
                for family, role, label in tags:
                    evidence = {"registry_path": registry_path.relative_to(ROOT).as_posix(), "registry_sha256": registry_sha,
                                "registry_line": line_number, "registry_event_sha256": event_sha,
                                "run_receipt_path": receipt_info["path"].relative_to(ROOT).as_posix(), "run_receipt_sha256": receipt_info["sha256"],
                                "worklist_sha256": worklist_sha,
                                "note": "Run-linked registry annotation; it is preserved separately and does not populate the receipt-parsed method axis."}
                    observations.append(method_observation(rec_id, record["item"]["item_id"], "M3_QUEUE", rank, family, role,
                        "RUN_LINKED_REGISTRY_LABEL", evidence, label, "UNREVIEWED_RUN_LINKED_REGISTRY_LABEL"))
            if any(field in event for field in ("method_family_tag", "method_family_tags", "method_family_before", "method_family_after")) and not tags:
                not_attempted_events += 1
            if tags and receipt_info and not receipt_error:
                method_event_count += 1
        elif rank > 164 and (tags or direct_ref):
            # Preserve explicit MathCase registry evidence outside the pinned 164-item queue, but never mix it into that queue.
            event_sha = sha256(raw_line)
            receipt_info, replay_info, error = validate_run_receipt(event, None) if direct_ref else (None, None, "RECEIPT_LINK_MISSING")
            if error:
                rejections.append({"rank": rank, "queue_identity": event.get("queue_identity"), "event_type": event.get("event_type"), "line": line_number, "event_sha256": event_sha, "reason": "REGISTRY_ONLY_" + error})
                continue
            item_id = str(event.get("queue_identity") or f"rank-{rank}")
            for family, role, label in tags:
                if not receipt_info:
                    continue
                evidence = {"registry_path": registry_path.relative_to(ROOT).as_posix(), "registry_sha256": registry_sha,
                            "registry_line": line_number, "registry_event_sha256": event_sha,
                            "run_receipt_path": receipt_info["path"].relative_to(ROOT).as_posix(), "run_receipt_sha256": receipt_info["sha256"],
                            "scope": "OUTSIDE_PINNED_164_IDENTITY_SET"}
                observations.append(method_observation(None, item_id, "M3_REGISTRY_ONLY", rank, family, role,
                    "RUN_LINKED_REGISTRY_LABEL", evidence, label, "UNREVIEWED_RUN_LINKED_REGISTRY_LABEL"))
            if receipt_info and replay_info:
                add_replay_observations(observations, None, item_id, "M3_REGISTRY_ONLY", rank,
                    receipt_info, replay_info, registry_path.relative_to(ROOT).as_posix(), registry_sha,
                    line_number, event_sha)

    by_record: dict[str, set[str]] = defaultdict(set)
    observation_ids: dict[str, list[str]] = defaultdict(list)
    for observation in observations:
        rec_id = observation.get("record_id")
        if rec_id and is_receipt_derived_method_observation(observation):
            by_record[rec_id].add(observation["method_family"])
            observation_ids[rec_id].append(observation["observation_id"])
    output_records = copy.deepcopy(records)
    for record in output_records:
        if record["item"]["pool"] != "M3_QUEUE":
            continue
        families = sorted(by_record.get(record["record_id"], set()))
        axis = record["axes"]["method_family"]
        if families:
            axis["candidates"] = families
            axis["status"] = "OBSERVED_CANDIDATE"
            axis["evidence_ids"] = sorted(set(observation_ids[record["record_id"]]))
    queue_rows = []
    for record in output_records:
        if record["item"]["pool"] != "M3_QUEUE":
            continue
        axis = record["axes"]["method_family"]
        queue_rows.append({
            "schema_version": "mathcase-method-family-item-v1",
            "record_id": record["record_id"], "item_id": record["item"]["item_id"],
            "queue_rank": record["item"]["source_metadata"]["queue_rank"],
            "candidate_families": axis["candidates"], "evidence_ids": axis["evidence_ids"],
            "status": axis["status"], "candidate_grade": "UNREVIEWED",
        })
    family_counts = Counter(family for families in by_record.values() for family in families)
    summary = {
        "queue_identities": len(queue_rows),
        "queue_identities_with_method_candidates": sum(bool(row["candidate_families"]) for row in queue_rows),
        "queue_identities_unassessed": sum(not row["candidate_families"] for row in queue_rows),
        "receipt_derived_queue_identity_count": len({o["record_id"] for o in observations if o["record_id"] and is_receipt_derived_method_observation(o)}),
        "receipt_bound_replay_receipt_count": len({o["evidence"].get("run_receipt_sha256") for o in observations if o["evidence"].get("run_receipt_sha256")}),
        "run_linked_registry_label_observations": sum(o["source_kind"] == "RUN_LINKED_REGISTRY_LABEL" for o in observations),
        "registry_method_event_count": method_event_count,
        "registry_not_attempted_event_count": not_attempted_events,
        "registry_identity_or_receipt_rejections": len(rejections),
        "registry_only_observation_count": sum(o["pool"] == "M3_REGISTRY_ONLY" for o in observations),
        "method_family_counts_by_identity": dict(sorted(family_counts.items())),
    }
    return output_records, observations, {"summary": summary, "queue_rows": queue_rows, "rejections": rejections}


def build(r8_dir: Path, output_dir: Path) -> dict[str, Any]:
    if output_dir.exists():
        raise ValueError(f"refusing to overwrite existing R9 output: {output_dir}")
    report, report_raw = read_json(r8_dir / "coverage-report.json", "R8 coverage report")
    receipt, receipt_raw = read_json(r8_dir / "run-receipt.json", "R8 run receipt")
    r8_items_path = r8_dir / "items.jsonl"
    raw_items = read_bytes(r8_items_path, "R8 taxonomy records")
    expected_items_sha = report.get("records", {}).get("items_sha256")
    if sha256(raw_items) != expected_items_sha or sha256(raw_items) != receipt.get("outputs", {}).get("items.jsonl"):
        raise ValueError("R8 item bytes do not match both the report and run receipt")
    records = [json.loads(line.decode("utf-8")) for line in raw_items.splitlines() if line.strip()]
    if len(records) != report.get("records", {}).get("total"):
        raise ValueError("R8 item count does not match its report")
    rules, rules_raw = read_json(RULES_PATH, "bridge candidate rule catalog")
    rules_sha = sha256(rules_raw)
    vocabulary, _ = read_json(ROOT / "schemas/flywheel/mathcase-domain-taxonomy-v2.json", "domain taxonomy")
    known_domains = set(vocabulary.get("domain_ids", []))
    if any(domain not in known_domains for record in records for domain in r8_domain_ids(record)):
        raise ValueError("R8 record contains a domain outside the pinned taxonomy")

    r8_intersections = report.get("coverage_by_intersection", {}).get("pairwise_domain_intersections", [])
    seeded = {pair_key(row["domains"]): row for row in r8_intersections if row.get("state") == "SEEDED"}
    if len(seeded) != report.get("coverage_by_intersection", {}).get("pairwise_cell_state_counts", {}).get("SEEDED"):
        raise ValueError("R8 seeded-intersection count is inconsistent")
    pair_rows = item_pair_rows(records, seeded, rules, rules_sha)
    pair_counts: Counter[tuple[str, str]] = Counter()
    pair_pools: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    for record, overlay in zip(records, pair_rows, strict=True):
        for pair in overlay["domain_pair_candidates"]:
            key = pair_key(pair["domain_pair"])
            pair_counts[key] += 1
            pair_pools[key][record["item"]["pool"]] += 1
    if set(pair_counts) != set(seeded):
        missing = sorted(set(seeded) - set(pair_counts))
        extra = sorted(set(pair_counts) - set(seeded))
        raise ValueError(f"R8 seeded pairs and source records disagree: missing={missing[:3]} extra={extra[:3]}")

    pair_intersection_rows = []
    bridge_names_by_rule = Counter()
    cells_with_candidates = 0
    candidate_count = 0
    for key, cell in sorted(seeded.items()):
        candidates = candidate_rules_for_pair(key, rules, rules_sha)
        cells_with_candidates += bool(candidates)
        candidate_count += len(candidates)
        for candidate in candidates:
            bridge_names_by_rule[candidate["name"]] += 1
        pair_intersection_rows.append({
            "schema_version": "mathcase-bridge-candidate-intersection-v1",
            "domain_pair": list(key), "state": "SEEDED",
            "item_count": pair_counts[key], "counts_by_pool": dict(sorted(pair_pools[key].items())),
            "candidate_bridges": candidates,
            "candidate_grade": "UNREVIEWED",
            "item_specific_resolution": {"solves_on_domain_nonnull": 0, "returns_via_nonnull": 0,
                "solves_on_domain_null_records": pair_counts[key], "returns_via_null_records": pair_counts[key]},
            "unresolved_reason": None if candidates else ("UNKNOWN_OR_OTHER_DOMAIN" if "UNKNOWN" in pair_rule_key(key) or "OTHER" in pair_rule_key(key) else "NO_VERSIONED_PATTERN_FOR_FAMILY_PAIR"),
            "evidence": {"r8_report_path": (r8_dir / "coverage-report.json").relative_to(ROOT).as_posix(),
                "r8_report_sha256": sha256(report_raw), "r8_items_path": r8_items_path.relative_to(ROOT).as_posix(),
                "r8_items_sha256": sha256(raw_items), "rule_catalog_path": RULES_PATH.relative_to(ROOT).as_posix(),
                "rule_catalog_sha256": rules_sha},
        })

    r8_receipt_inputs = receipt.get("inputs", {}).get("m3", {})
    worklist_path = ROOT / r8_receipt_inputs.get("worklist_path", "")
    registry_path = ROOT / r8_receipt_inputs.get("registry_path", "")
    worklist, worklist_raw = read_json(worklist_path, "pinned M3 worklist")
    if sha256(worklist_raw) != r8_receipt_inputs.get("worklist_sha256"):
        raise ValueError("pinned M3 worklist hash differs from R8")
    registry_events, registry_raw = read_jsonl(registry_path, "append-only M3 pair registry")
    if sha256(registry_raw) != r8_receipt_inputs.get("registry_sha256"):
        raise ValueError("append-only M3 registry hash differs from R8")
    enriched_records, method_observations, method_result = populate_methods(records, worklist,
        sha256(worklist_raw), registry_events, registry_path, sha256(registry_raw))
    # The method overlay is restricted to exact MathCase M3 records; all external/reference pools retain their R8 UNASSESSED status.
    schema, schema_raw = read_json(ITEM_SCHEMA_PATH, "taxonomy item schema")
    population_schema, population_schema_raw = read_json(ROOT / "schemas/flywheel/bridge-method-population-v1.schema.json", "bridge/method population schema")
    try:
        import jsonschema
        item_validator = jsonschema.Draft202012Validator(schema)
        population_validator = jsonschema.Draft202012Validator(population_schema)
        item_validator.check_schema(schema)
        population_validator.check_schema(population_schema)
        for item in enriched_records:
            item_validator.validate(item)
        for item in pair_rows:
            population_validator.validate(item)
    except ImportError as exc:
        raise ValueError("project schema validation requires jsonschema") from exc

    pool_counts = Counter(record["item"]["pool"] for record in enriched_records)
    method_by_pool = {}
    for pool in sorted(pool_counts):
        selected = [row for row in enriched_records if row["item"]["pool"] == pool]
        method_by_pool[pool] = {"records": len(selected),
            "records_with_candidates": sum(bool(row["axes"]["method_family"]["candidates"]) for row in selected),
            "records_unassessed": sum(row["axes"]["method_family"]["status"] == "UNASSESSED" for row in selected)}

    item_pair_count = sum(len(row["domain_pair_candidates"]) for row in pair_rows)
    proposed_item_pairs = sum(bool(pair["candidate_bridges"]) for row in pair_rows for pair in row["domain_pair_candidates"])
    bridge_report = {
        "seeded_intersection_cells": len(pair_intersection_rows),
        "cells_with_bridge_candidates": cells_with_candidates,
        "cells_without_bridge_candidates": len(pair_intersection_rows) - cells_with_candidates,
        "candidate_patterns_total": candidate_count,
        "candidate_names_by_frequency": dict(sorted(bridge_names_by_rule.items())),
        "candidate_patterns_per_intersection": {"min": min((len(row["candidate_bridges"]) for row in pair_intersection_rows), default=0),
            "max": max((len(row["candidate_bridges"]) for row in pair_intersection_rows), default=0),
            "distribution": dict(sorted(Counter(len(row["candidate_bridges"]) for row in pair_intersection_rows).items()))},
        "item_domain_pair_links": item_pair_count,
        "item_domain_pair_links_with_candidate": proposed_item_pairs,
        "item_domain_pair_links_without_candidate": item_pair_count - proposed_item_pairs,
        "solves_on_domain_nonnull": 0,
        "returns_via_nonnull": 0,
        "solves_on_domain_null_count": item_pair_count,
        "returns_via_null_count": item_pair_count,
        "boundary": "Pair tags generate unreviewed translation hypotheses. No item-level proof/solution record supports a solved-on side or return map in R8, so both remain null.",
    }
    method_report = {**method_result["summary"], "by_pool": method_by_pool,
        "observations": len(method_observations),
        "receipt_derived_method_observations": sum(is_receipt_derived_method_observation(o) for o in method_observations),
        "candidate_grade_only": True,
        "method_axis_basis": "Tactic-family extraction from exact replay source bytes reopened through a valid MathCase run receipt.",
        "rejections_by_reason": dict(sorted(Counter(row["reason"] for row in method_result["rejections"]).items())),
        "external_and_reference_items_changed": 0,
        "external_and_reference_method_families_remain_unassessed": sum(
            stats["records_unassessed"] for pool, stats in method_by_pool.items() if pool != "M3_QUEUE"),
        "rejections_path": "method-rejections.jsonl"}

    r8_prongs = report.get("coverage_by_prong", [])
    prong_delta = []
    method_candidates = method_report["queue_identities_with_method_candidates"]
    for row in r8_prongs:
        prong = row["prong"]
        enabled = method_candidates if prong in {"SOLVING", "POSING_TASTE"} else 0
        bridge_enabled = proposed_item_pairs if prong == "SYNTHESIS" else 0
        prong_delta.append({"prong": prong,
            "surface_cells_before": row.get("cells"), "surface_cells_after": row.get("cells"), "surface_cell_delta": 0,
            "new_method_candidate_items": enabled, "new_bridge_candidate_item_pairs": bridge_enabled,
            "new_accepted_outcomes": 0,
            "state": "MOVED_WITH_CANDIDATE_DATA" if enabled or bridge_enabled else "UNCHANGED",
            "note": "Candidate metadata does not pass a gate or establish capability."})
    r8_register_path = r8_dir / "surface-coverage-register.json"
    r8_register, r8_register_raw = read_json(r8_register_path, "R8 surface coverage register")
    r8_domain_coverage = report.get("coverage_by_domain", {})
    domain_delta = {
        "by_domain": {domain: {"before": count, "after": count, "delta": 0}
                      for domain, count in sorted(r8_domain_coverage.get("by_domain", {}).items())},
        "by_pool_and_domain": {
            pool: {domain: {"before": count, "after": count, "delta": 0}
                   for domain, count in sorted(counts.items())}
            for pool, counts in sorted(r8_domain_coverage.get("by_pool_and_domain", {}).items())
        },
        "changed": False,
    }
    bridge_intersections_bytes = jsonl_bytes(pair_intersection_rows)
    r9_register = copy.deepcopy(r8_register)
    r9_register["enrichment_revision"] = R9_REVISION
    r9_register["enrichment_basis"] = {"r8_register_sha256": sha256(r8_register_raw),
        "r8_items_sha256": sha256(raw_items), "bridge_rule_catalog_sha256": rules_sha,
        "m3_worklist_sha256": sha256(worklist_raw), "m3_registry_sha256": sha256(registry_raw)}
    r9_register["candidate_axis_population"] = {"bridge": bridge_report, "method_family": method_report}
    r9_register["coverage_delta_r9"] = {"by_domain": domain_delta,
        "by_intersection": {"before_seeded_cells": len(seeded), "candidate_cells": cells_with_candidates,
            "unresolved_cells": len(seeded) - cells_with_candidates, "pairwise_cell_state_delta": 0,
            "per_cell_rows_path": "bridge-intersections.jsonl", "per_cell_rows_sha256": sha256(bridge_intersections_bytes)},
        "by_axis": {"method_family_before": 0, "method_family_after": method_candidates,
            "bridge_item_level_named_candidates_before": report.get("bridge_readiness", {}).get("named_bridge_candidates_unreviewed", 0),
            "bridge_intersection_cells_after_with_candidates": cells_with_candidates,
            "bridge_count_scope_note": "R8 before is an item-level lexical candidate count; R9 after is seeded intersection cells with pair-level priors. These scopes are not directly comparable.",
            "factor_profile_delta": 0, "structure_family_delta": 0, "tier_delta": 0},
        "by_prong": prong_delta}

    output_dir.mkdir(parents=True, exist_ok=False)
    outputs: dict[str, bytes] = {
        "items.jsonl": jsonl_bytes(enriched_records),
        "bridge-candidates.jsonl": jsonl_bytes(pair_rows),
        "bridge-intersections.jsonl": bridge_intersections_bytes,
        "method-observations.jsonl": jsonl_bytes(method_observations),
        "method-items.jsonl": jsonl_bytes(method_result["queue_rows"]),
        "method-rejections.jsonl": jsonl_bytes(method_result["rejections"]),
        "surface-coverage-register.json": canonical_bytes(r9_register) + b"\n",
    }
    try:
        for name in ("bridge-intersections.jsonl", "method-observations.jsonl", "method-items.jsonl", "method-rejections.jsonl"):
            for line in outputs[name].splitlines():
                if line:
                    population_validator.validate(json.loads(line.decode("utf-8")))
    except Exception as exc:
        raise ValueError(f"population sidecar schema validation failed: {exc}") from exc
    report_out = {
        "schema_version": "mathcase-full-envelope-bridge-method-report-v1",
        "status": "ANALYSIS_CANDIDATES_ONLY",
        "base_revision": "full-envelope-taxonomy-r8-20261021",
        "population_revision": R9_REVISION,
        "records": {"total": len(enriched_records), "by_pool": dict(sorted(pool_counts.items())), "items_sha256": sha256(outputs["items.jsonl"])},
        "bridge_population": bridge_report,
        "method_population": method_report,
        "coverage_delta": {"by_domain": domain_delta, "by_intersection": r9_register["coverage_delta_r9"]["by_intersection"],
            "by_axis": r9_register["coverage_delta_r9"]["by_axis"], "by_prong": prong_delta},
        "prong_coverage_delta": prong_delta,
        "sources": {"r8_report_sha256": sha256(report_raw), "r8_receipt_sha256": sha256(receipt_raw),
            "r8_register_sha256": sha256(r8_register_raw), "r8_items_sha256": sha256(raw_items),
            "bridge_rule_catalog_path": RULES_PATH.relative_to(ROOT).as_posix(), "bridge_rule_catalog_sha256": rules_sha,
            "taxonomy_schema_path": ITEM_SCHEMA_PATH.relative_to(ROOT).as_posix(), "taxonomy_schema_sha256": sha256(schema_raw),
            "population_schema_path": "schemas/flywheel/bridge-method-population-v1.schema.json", "population_schema_sha256": sha256(population_schema_raw),
            "m3_worklist_path": worklist_path.relative_to(ROOT).as_posix(), "m3_worklist_sha256": sha256(worklist_raw),
            "m3_registry_path": registry_path.relative_to(ROOT).as_posix(), "m3_registry_sha256": sha256(registry_raw)},
        "execution_boundary": {"proof_attempts": 0, "provider_calls": 0, "network_calls": 0, "training_or_tuning": False,
            "target_selection": False, "rights_state_changed": False, "locked_wave2_contents_opened": False,
            "freeze_or_signer_action": False, "commit_or_push": False, "full_suite_run": False},
        "limitations": ["Domain pair patterns are priors only and remain unreviewed.",
            "solves_on_domain and returns_via remain null because no item-level record supports either field.",
            "The method axis is populated only from tactic-family extraction over exact replay source bytes reopened through a valid run receipt. Run-linked registry method labels are preserved separately and do not populate that axis.",
            "Registry method tags without a valid run receipt are refused; source-proof text from a non-execution disposition is not used as a method observation.",
            "External JSP, Formal Conjectures, Wave-2, Bootstrap, and quarantined pair-measurement records remain method-unassessed.",
            "Queue identity mismatches and registry method tags without valid run receipts are preserved as refusal records; none are joined into method candidates.",
            "No Mathlib history was fetched; the shallow-history blocker remains an owner-call item."],
    }
    outputs["coverage-report.json"] = canonical_bytes(report_out) + b"\n"
    for name, data in outputs.items():
        (output_dir / name).write_bytes(data)
    receipt_out = {
        "schema_version": "mathcase-full-envelope-bridge-method-receipt-v1",
        "builder": {"path": Path(__file__).resolve().relative_to(ROOT).as_posix(), "sha256": sha256(read_bytes(Path(__file__).resolve(), "builder source")),
            "interpreter": sys.executable, "python_version": sys.version},
        "inputs": {"r8_report": sha256(report_raw), "r8_receipt": sha256(receipt_raw), "r8_items": sha256(raw_items),
            "r8_surface_register": sha256(r8_register_raw), "rules": rules_sha, "m3_worklist": sha256(worklist_raw), "m3_registry": sha256(registry_raw)},
        "outputs": {name: sha256(data) for name, data in outputs.items()},
        "counts": {"r8_records": len(records), "seeded_intersections": len(seeded), "bridge_cells_with_candidates": cells_with_candidates,
            "method_observations": len(method_observations), "queue_identities_with_methods": method_candidates,
            "receipt_bound_replays": method_report["receipt_bound_replay_receipt_count"], "rejections": len(method_result["rejections"])},
        "execution_boundary": report_out["execution_boundary"],
    }
    receipt_bytes = canonical_bytes(receipt_out) + b"\n"
    (output_dir / "run-receipt.json").write_bytes(receipt_bytes)
    return {"report": report_out, "receipt": receipt_out, "receipt_sha256": sha256(receipt_bytes), "output_dir": output_dir}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r8-dir", type=Path, default=DEFAULT_R8)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        result = build(args.r8_dir.resolve(), args.output_dir.resolve())
    except Exception as exc:  # noqa: BLE001
        print(f"bridge/method population refused: {exc}", file=sys.stderr)
        return 2
    summary = {"status": result["report"]["status"], "output_dir": str(result["output_dir"]),
        "records": result["report"]["records"]["total"],
        "seeded_intersections": result["report"]["bridge_population"]["seeded_intersection_cells"],
        "bridge_cells_with_candidates": result["report"]["bridge_population"]["cells_with_bridge_candidates"],
        "method_tagged_queue_items": result["report"]["method_population"]["queue_identities_with_method_candidates"],
        "receipt_sha256": result["receipt_sha256"]}
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

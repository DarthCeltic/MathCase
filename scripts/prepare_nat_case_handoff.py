#!/usr/bin/env python3
"""Persist the existing Nat.add_assoc preview draft as a candidate-only case artifact."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_REL = Path("data/local/staging/nat-add-assoc-case-handoff-r1")
STORE_REL = Path("data/local/dossier-store")
RECORD_NAME = "handoff-record-r2.json"

sys.path.insert(0, str(ROOT / "scripts"))
from serve_ui_preview import (  # noqa: E402
    REVIEW_AUDIT_PATH,
    REVIEW_AUDIT_SHA256,
    UI_ROUTE,
    _TargetTextParser,
    _current_case_context,
    _digest_bytes,
    _is_safe_regular_file,
)


def canonical_json(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def write_new_or_same(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if not path.is_file() or path.read_bytes() != content:
            raise ValueError(f"refusing to replace a different existing artifact: {path}")
        return
    temporary = path.with_name(path.name + ".tmp")
    if temporary.exists():
        raise ValueError(f"temporary output already exists: {temporary}")
    try:
        with temporary.open("xb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def digest_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    source_path = ROOT / UI_ROUTE
    if not _is_safe_regular_file(source_path):
        raise ValueError("current preview source is unavailable or unsafe")
    source_bytes = source_path.read_bytes()
    source_text = source_bytes.decode("utf-8")
    parser = _TargetTextParser("draft-explanation")
    parser.feed(source_text)
    if parser.matches != 1:
        raise ValueError("existing explanation is missing or ambiguous")

    # Reopen the established M4/M6 chain before extracting any UI text.
    context = _current_case_context(ROOT, "nat-add-assoc")
    if context["expositor"].get("text") != "".join(parser.text):
        raise ValueError("current preview text differs from the reopened review context")
    audit_path = ROOT.joinpath(*REVIEW_AUDIT_PATH.split("/"))
    audit_bytes = audit_path.read_bytes()
    if _digest_bytes(audit_bytes) != REVIEW_AUDIT_SHA256:
        raise ValueError("pinned M4/M6 audit changed during extraction")
    audit = json.loads(audit_bytes)
    m4 = audit["m4"]
    m6 = audit["m6"]
    problem = audit["problem"]
    run = context["selected_run"]
    metrics = context["metrics"]
    m4_receipt = json.loads((ROOT / run["receipt_path"]).read_text(encoding="utf-8"))
    text = "".join(parser.text)
    if not text.strip():
        raise ValueError("existing explanation draft is empty")

    output_dir = ROOT / OUTPUT_REL
    source_sha = hashlib.sha256(source_bytes).hexdigest()
    source_snapshot_rel = OUTPUT_REL / f"source-ui-{source_sha}.html"
    write_new_or_same(ROOT / source_snapshot_rel, source_bytes)

    artifact = {
        "schema_version": "mathcase-candidate-exposition-v1",
        "status": "CANDIDATE_ONLY_NOT_ACCEPTED_M7",
        "origin": "EXISTING_PREVIEW_TEXT_EXTRACTED_LOCALLY",
        "author_run_status": "NOT_LINKED",
        "author_identity_status": "UNVERIFIED",
        "source_artifact_path": source_snapshot_rel.as_posix(),
        "source_artifact_sha256": source_sha,
        "case_id": "nat-add-assoc",
        "problem_id": problem["id"],
        "problem_statement_sha256": problem["statement_sha256"],
        "run_id": run["run_id"],
        "proof_sha256": run["proof_sha256"],
        "generated_source_sha256": m4["generated_source_sha256"],
        "m4_receipt_path": run["receipt_path"],
        "m4_receipt_sha256": run["receipt_sha256"],
        "m6_metrics_receipt_path": metrics["receipt_path"],
        "m6_metrics_receipt_sha256": metrics["receipt_sha256"],
        "m6_run_receipt_path": metrics["run_receipt_path"],
        "m6_run_receipt_sha256": metrics["run_receipt_sha256"],
        "text": text,
        "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }
    artifact_bytes = canonical_json(artifact)
    artifact_sha = hashlib.sha256(artifact_bytes).hexdigest()
    # The address is over serialized bytes, not a digest of a reconstructed object.
    artifact_rel = OUTPUT_REL / "candidate-exposition" / f"{artifact_sha}.json"
    write_new_or_same(ROOT / artifact_rel, artifact_bytes)

    recorded_at = run["recorded_at_utc"]
    case_id = "nat-add-assoc"
    statement = problem["informal_statement"]
    lean_statement = problem["lean_statement"]
    statement_sha = problem["statement_sha256"]
    m4_evidence_id = m4_receipt["evidence_id"]
    dossier = {
        "schema_version": "mathcase-dossier-v2",
        "claim_class": "BOOTSTRAP/CALIBRATION",
        "claim_class_note": "Known result; plumbing proof only; not a discovery-class dossier.",
        "case": {
            "id": case_id,
            "question": statement,
            "status": "ACTIVE",
            "phase": "AUDITING",
            "created_at": recorded_at,
            "updated_at": recorded_at,
            "version": 1,
        },
        "problem": {
            "id": problem["id"],
            "title": problem["title"],
            "statement": statement,
            "lean_statement": lean_statement,
            "source_ids": ["lean4-init-nat-basic"],
        },
        "claims": [{
            "id": "claim-nat-add-assoc",
            "case_id": case_id,
            "text": statement,
            "importance": "P1",
            "status": "UNRESOLVED",
            "assessment": {"confidence": 0.5, "rationale": "M4 execution exists; statement fidelity and the remaining gates are not closed."},
            "evidence_ids": [m4_evidence_id],
            "created_at": recorded_at,
            "updated_at": recorded_at,
        }],
        "sources": [{
            "id": "lean4-init-nat-basic",
            "case_id": case_id,
            "url": f"https://github.com/leanprover/lean4/blob/{context['original_source']['revision']}/src/Init/Data/Nat/Basic.lean",
            "title": "Lean core Nat.Basic source at the pinned toolchain revision",
            "source_type": "PRIMARY",
            "primary": True,
            "fetch_status": "OK",
            "audit_status": "UNAUDITED",
            "metadata": {
                "local_artifact_path": context["original_source"]["local_artifact_path"],
                "source_file_sha256": context["original_source"]["source_sha256"],
                "declaration_name": context["original_source"]["declaration_name"],
                "statement_comparison": "TEXT_MATCH_ONLY; SEMANTIC_REVIEW_NOT_PERFORMED",
            },
        }],
        "evidence": [{
            "id": m4_evidence_id,
            "case_id": case_id,
            "claim_id": "claim-nat-add-assoc",
            "source_id": "lean4-init-nat-basic",
            "summary": "Pinned local Lean receipt records kernel acceptance and the configured axiom-policy check for the exact statement and proof; this does not establish V3-V7 or exposition quality.",
            "stance": "SUPPORTS",
            "strength": 1.0,
            "independence": 0.0,
            "audit_status": "UNAUDITED",
            "added_by_run_id": run["run_id"],
            "created_at": recorded_at,
        }],
        "attempts": [],
        "argument": {"claim_id": "", "core_insight": "", "text": "", "evidence_ids": [], "created_at": recorded_at},
        "verifications": [],
        "m4_receipt": {"evidence_id": m4_evidence_id, "receipt_sha256": run["receipt_sha256"]},
        "candidate_exposition": {
            "schema_version": "mathcase-candidate-exposition-ref-v1",
            "status": "CANDIDATE_ONLY_NOT_ACCEPTED_M7",
            "relative_path": artifact_rel.as_posix(),
            "artifact_sha256": artifact_sha,
            "case_id": case_id,
            "problem_id": problem["id"],
            "problem_statement_sha256": statement_sha,
            "run_id": run["run_id"],
            "proof_sha256": run["proof_sha256"],
            "generated_source_sha256": m4["generated_source_sha256"],
            "m4_receipt_sha256": run["receipt_sha256"],
            "m6_metrics_receipt_sha256": metrics["receipt_sha256"],
            "m6_run_receipt_sha256": metrics["run_receipt_sha256"],
        },
        "expositions": [],
        "exposition_evaluations": [],
        "verdict": {
            "status": "UNRESOLVED",
            "summary": "Known-result calibration case. M4 V1/V2 evidence is preserved; V3-V7 and independent M7 evaluation remain incomplete.",
            "evidence_ids": [m4_evidence_id],
            "recorded_at": recorded_at,
        },
    }
    for gate, status, summary in (
        ("V1", "PASSED", "Exact M4 Lean receipt reports kernel acceptance for the pinned statement and proof."),
        ("V2", "PASSED", "Exact M4 Lean receipt reports the configured axiom-policy check; observed axioms remain in the receipt."),
        ("V3", "BLOCKED", "Statement fidelity is not passed: only text correspondence is recorded; independent back-translation and semantic review are absent."),
        ("V4", "BLOCKED", "A typed, receipt-backed falsification review is absent."),
        ("V5", "BLOCKED", "A typed essentiality review is absent; the existing M6 score consumer correctly refuses without it."),
        ("V6", "BLOCKED", "A complete provenance, rights, and leakage review is absent."),
        ("V7", "BLOCKED", "A reviewed literature and status assessment is absent."),
    ):
        record = {
            "gate": gate,
            "status": status,
            "summary": summary,
            "problem_id": problem["id"],
            "problem_statement_sha256": statement_sha,
            "recorded_at": recorded_at,
        }
        if gate in {"V1", "V2"}:
            record.update({
                "evidence_ids": [m4_evidence_id],
                "proof_sha256": run["proof_sha256"],
                "lean_toolchain": run["lean_version"].split(",")[0].replace("Lean (version ", "leanprover/lean4:v"),
                "expected_lean_toolchain": "leanprover/lean4:v4.33.1",
            })
        dossier["verifications"].append(record)

    dossier_input_rel = output_dir / "dossier-input-r2.json"
    dossier_input_bytes = canonical_json(dossier)
    write_new_or_same(ROOT / dossier_input_rel, dossier_input_bytes)
    store_root = ROOT / STORE_REL
    store = subprocess.run(
        ["go", "run", "./cmd/mathcase", "dossier-store", "--dossier", str(ROOT / dossier_input_rel), "--store-root", str(store_root)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    if store.returncode != 0:
        raise RuntimeError(f"dossier-store failed ({store.returncode}): {store.stderr.strip()}")
    store_receipt = json.loads(store.stdout)
    dossier_rel = STORE_REL / Path(store_receipt["relative_path"])
    dossier_path = ROOT / dossier_rel
    if not _is_safe_regular_file(dossier_path) or digest_file(dossier_path) != store_receipt["content_sha256"]:
        raise ValueError("stored dossier did not reopen at its content-addressed path")

    handoff_record = {
        "schema_version": "mathcase-nat-case-handoff-v1",
        "status": "INCOMPLETE_UNSIGNED",
        "case_id": case_id,
        "problem_id": problem["id"],
        "dossier": {
            "path": dossier_rel.as_posix(),
            "sha256": store_receipt["content_sha256"],
            "size": store_receipt["size"],
            "schema_version": "mathcase-dossier-v2",
        },
        "candidate_exposition": {"path": artifact_rel.as_posix(), "sha256": artifact_sha},
        "source_html_snapshot": {"path": source_snapshot_rel.as_posix(), "sha256": source_sha},
        "m4_receipt": {"path": run["receipt_path"], "sha256": run["receipt_sha256"]},
        "m6_metrics_receipt": {"path": metrics["receipt_path"], "sha256": metrics["receipt_sha256"]},
        "m6_run_receipt": {"path": metrics["run_receipt_path"], "sha256": metrics["run_receipt_sha256"]},
        "recorded_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "limitations": [
            "The existing explanation text was extracted from the local preview; its author run and author identity are not linked.",
            "The draft is untiered and is not accepted M7 exposition.",
            "The dossier is unsigned, incomplete, and NOT_READY for delivery.",
        ],
    }
    record_rel = output_dir / RECORD_NAME
    record_bytes = canonical_json(handoff_record)
    write_new_or_same(ROOT / record_rel, record_bytes)
    run_receipt = {
        "schema_version": "mathcase-nat-case-handoff-run-v1",
        "status": "PERSISTED_AND_REOPENED",
        "record_path": record_rel.as_posix(),
        "record_sha256": hashlib.sha256(record_bytes).hexdigest(),
        "source_html_sha256": source_sha,
        "candidate_exposition_path": artifact_rel.as_posix(),
        "candidate_exposition_sha256": artifact_sha,
        "dossier_input_path": dossier_input_rel.as_posix(),
        "dossier_store_path": dossier_rel.as_posix(),
        "dossier_sha256": store_receipt["content_sha256"],
        "m4_receipt_sha256": run["receipt_sha256"],
        "m6_metrics_receipt_sha256": metrics["receipt_sha256"],
        "m6_run_receipt_sha256": metrics["run_receipt_sha256"],
        "action_scope": "LOCAL_PERSISTENCE_ONLY_NO_PROVIDER_CALL_NO_PROOF_RUN_NO_GATE_PASS",
    }
    receipt_rel = output_dir / "run-receipt-r2.json"
    write_new_or_same(ROOT / receipt_rel, canonical_json(run_receipt))
    print(json.dumps({"record": record_rel.as_posix(), "record_sha256": run_receipt["record_sha256"], "receipt": receipt_rel.as_posix(), "status": run_receipt["status"]}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # user-facing controlled preparation failure
        print(f"prepare_nat_case_handoff: {exc}", file=sys.stderr)
        raise SystemExit(1)

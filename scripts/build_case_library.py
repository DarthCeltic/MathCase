#!/usr/bin/env python3
"""Build or verify two immutable, source-backed saved mathematics examples."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = "ui/prototype/data/case-library"
SCOPE = "SAVED_EXAMPLES_NOT_TRAINING_OR_EVALUATION"
CASE_IDS = frozenset({"bootstrap-dossier-0000", "nat-add-assoc"})
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
DIRECTIVE = re.compile(
    rb"\b[A-Z][a-z]{1,24}\s+(?i:said|says|directed|instructed|asked|approved)\b|"
    rb"(?i:\b(?:owner|user|agent|assistant)\s+(?:said|says|directed|instructed|asked|approved)\b|"
    rb"\b(?:AI|coding)[ -](?:agent|assistant)[ -](?:handoff|instruction)\b)"
)
EXCLUDED_PATHS = ("/mathlib-proof-pairs/", "tutte", "owner-authorization", "owner-clearance", "cost-ledger", "provider-call-")


def canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def checked_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or "\\" in relative or ":" in relative or "\0" in relative:
        raise ValueError("sample artifact path is unsafe")
    parts = relative.split("/")
    if PurePosixPath(relative).is_absolute() or any(part in {"", ".", ".."} for part in parts):
        raise ValueError("sample artifact path is unsafe")
    path = root.joinpath(*parts)
    cursor = path
    while cursor != root:
        if cursor.is_symlink():
            raise ValueError("sample artifact crosses a symbolic link")
        cursor = cursor.parent
    if not path.is_file():
        raise ValueError("sample artifact is not a file")
    return path


def no_directive(raw: bytes) -> None:
    if DIRECTIVE.search(raw):
        raise ValueError("sample artifact contains development-directive text")


def checked_bytes(path: Path, expected: str) -> bytes:
    raw = path.read_bytes()
    if not isinstance(expected, str) or not DIGEST.fullmatch(expected) or sha(raw) != expected:
        raise ValueError("sample artifact digest does not match")
    no_directive(raw)
    return raw


def check_proof(receipt: dict[str, object], selected: dict[str, object], statement: str) -> None:
    if (
        receipt.get("schema_version") != "mathcase-lean-verification-v3"
        or receipt.get("status") != "PASSED"
        or receipt.get("kernel_passed") is not True
        or receipt.get("axioms_passed") is not True
        or receipt.get("output_truncated") is not False
        or receipt.get("exit_code") != 0
        or receipt.get("compiled_artifact_status") != "CAPTURED"
    ):
        raise ValueError("saved proof has no complete passing kernel/axiom artifact receipt")
    if selected.get("statement_sha256") != receipt.get("problem_statement_sha256"):
        raise ValueError("saved proof statement identity differs from its raw receipt")
    for field in ("proof_sha256", "observed_axioms", "status", "kernel_passed", "axioms_passed"):
        if selected.get(field) != receipt.get(field):
            raise ValueError("saved proof view differs from its raw receipt")
    proof = receipt.get("input_proof")
    source = receipt.get("generated_source")
    if not isinstance(proof, str) or proof != selected.get("proof") or sha(proof.encode("utf-8")) != receipt.get("proof_sha256"):
        raise ValueError("saved proof bytes differ from their digest")
    if not isinstance(source, str) or sha(source.encode("utf-8")) != receipt.get("generated_source_sha256"):
        raise ValueError("saved generated source differs from its digest")
    if source.count(f"theorem mathcase_candidate : ({statement}) := ") != 1:
        raise ValueError("saved generated source does not contain the displayed statement")
    try:
        compiled = base64.b64decode(receipt["compiled_artifact_base64"], validate=True)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("saved compiled artifact is invalid") from exc
    if len(compiled) != receipt.get("compiled_artifact_size_bytes") or sha(compiled) != receipt.get("compiled_artifact_sha256"):
        raise ValueError("saved compiled artifact differs from its digest")
    no_directive(source.encode("utf-8"))
    no_directive(compiled)


def _source_reader(source: Path):
    manifest_raw = checked_path(source, "manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    unsigned = dict(manifest)
    unsigned.pop("package_sha256", None)
    if sha(canonical(unsigned)) != manifest.get("package_sha256"):
        raise ValueError("source package manifest digest does not match")
    prefix = PurePosixPath(manifest["library"]["path"]).parent

    def read(reference: dict[str, object]) -> bytes:
        try:
            local = PurePosixPath(reference["path"]).relative_to(prefix).as_posix()
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("source package reference escapes its root") from exc
        return checked_bytes(checked_path(source, local), reference["sha256"])

    evidence = {entry["original_path"]: entry for entry in manifest["evidence"]}
    return manifest, evidence, read


def collect(source: Path) -> tuple[dict[str, object], dict[str, dict[str, object]], dict[str, bytes]]:
    manifest, source_evidence, read = _source_reader(source)
    evidence: dict[str, bytes] = {}
    contexts: dict[str, dict[str, object]] = {}
    records = []
    scope = {"mode": SCOPE, "included_case_ids": sorted(CASE_IDS), "included_proof_pair_records": 0,
             "training_use": "NOT_TRAINING_DATA", "evaluation_use": "NOT_EVALUATION_DATA", "gate_effect": "NONE",
             "note": "Two saved source-backed examples of known mathematics; recorded proof checks and artifacts are available for inspection."}
    for case_id in sorted(CASE_IDS):
        # The old context is only a selection source, never a shipped artifact.
        reference = manifest["items"][case_id]
        prefix = PurePosixPath(manifest["library"]["path"]).parent
        local = PurePosixPath(reference["path"]).relative_to(prefix).as_posix()
        raw = checked_path(source, local).read_bytes()
        if sha(raw) != reference["sha256"]:
            raise ValueError("source item digest does not match")
        item = json.loads(raw)
        selected = item["selected_run"]
        original = item["original_source"]
        sources = []
        requested = [(selected["receipt_path"], selected["receipt_sha256"]),
                     (original["local_artifact_path"], original["source_sha256"]),
                     (original["local_license_path"], original["license_sha256"]),
                     (original["acquisition_receipt_path"], original["acquisition_receipt_sha256"])]
        for relative, digest in requested:
            if any(marker in relative.lower() for marker in EXCLUDED_PATHS):
                raise ValueError("non-mathematical bank material is excluded from samples")
            entry = source_evidence[relative]
            if entry["sha256"] != digest:
                raise ValueError("source item and evidence map disagree")
            retained = read({"path": entry["package_path"], "sha256": digest})
            evidence[relative] = retained
            sources.append({"path": relative, "sha256": digest})
        check_proof(json.loads(evidence[selected["receipt_path"]]), selected, item["lean_statement"])
        context = {key: item[key] for key in ("schema_version", "case_id", "problem_id", "title", "informal_statement", "lean_statement", "original_source", "selected_run")}
        context.update({"record_type": "executable_case", "claim_class": "SAVED_KNOWN_RESULT", "delivery_ready": False,
                        "domain_assessment": "UNASSESSED", "scope": {"mode": SCOPE, "gate_effect": "NONE"},
                        "statement_sha256": selected["statement_sha256"], "runs": [selected], "sources": sources})
        no_directive(canonical(context))
        contexts[case_id] = context
        records.append({"item_id": case_id, "case_id": case_id, "problem_id": item["problem_id"],
                        "record_type": "executable_case", "task_type": "SAVED_KNOWN_RESULT", "title": item["title"],
                        "state": selected["status"], "selected_run_id": selected["run_id"], "run_count": 1,
                        "delivery_ready": False, "domain_tags": [], "domain_assessment": "UNASSESSED", "domain_basis": None,
                        "detail_sources": sources})
    library = {"schema_version": "mathcase-case-library-v1", "generated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
               "records": records, "scope": scope, "case_warnings": [], "detail_warnings": [],
               "pair_bank": {"state": "NOT_INCLUDED_IN_SAMPLE_LIBRARY", "reconciled_pairs": 0, "checkpoint": 0, "accepted_delta_events": 0},
               "domain_note": "Mathematical domain labels are unassessed."}
    return library, contexts, evidence


def verify(root: Path = ROOT) -> dict[str, object]:
    package = root / PACKAGE_DIR
    manifest_raw = checked_path(package, "manifest.json").read_bytes()
    no_directive(manifest_raw)
    manifest = json.loads(manifest_raw)
    unsigned = dict(manifest)
    unsigned.pop("package_sha256", None)
    if (manifest.get("schema_version") != "mathcase-portable-case-library-v1" or sha(canonical(unsigned)) != manifest.get("package_sha256")
            or manifest.get("status") != SCOPE or manifest.get("scope", {}).get("mode") != SCOPE):
        raise ValueError("sample manifest digest or scope does not match")
    def read(reference):
        relative = PurePosixPath(reference["path"]).relative_to(PACKAGE_DIR).as_posix()
        return checked_bytes(checked_path(package, relative), reference["sha256"])
    library = json.loads(read(manifest["library"]))
    if (library.get("schema_version") != "mathcase-case-library-v1" or set(manifest["items"]) != CASE_IDS
            or {row["item_id"] for row in library["records"]} != CASE_IDS or library["scope"]["mode"] != SCOPE):
        raise ValueError("sample library does not contain exactly two saved cases")
    retained = {}
    for entry in manifest["evidence"]:
        path = entry["original_path"]
        if path in retained or any(marker in path.lower() for marker in EXCLUDED_PATHS):
            raise ValueError("sample evidence is duplicated or outside the mathematical scope")
        raw = read({"path": entry["package_path"], "sha256": entry["sha256"]})
        if len(raw) != entry["bytes"]:
            raise ValueError("sample evidence size differs")
        retained[path] = raw
    reachable = set()
    for case_id, reference in manifest["items"].items():
        item = json.loads(read(reference))
        if item["case_id"] != case_id or item["scope"]["mode"] != SCOPE or any(key in item for key in ("gates", "m0_catalog", "review_packet", "review_bindings", "expositor", "dossier")):
            raise ValueError("sample context contains non-mathematical workflow state")
        for ref in item["sources"]:
            if sha(retained[ref["path"]]) != ref["sha256"]:
                raise ValueError("sample source binding differs")
            reachable.add(ref["path"])
        check_proof(json.loads(retained[item["selected_run"]["receipt_path"]]), item["selected_run"], item["lean_statement"])
    if reachable != set(retained):
        raise ValueError("sample package contains unreachable evidence")
    return {"status": "VERIFIED_IMMUTABLE_SAVED_EXAMPLES", "path": PACKAGE_DIR, "package_sha256": manifest["package_sha256"],
            "case_count": len(CASE_IDS), "evidence_file_count": len(retained), "evidence_bytes": sum(map(len, retained.values()))}


def build(source: Path, root: Path = ROOT) -> dict[str, object]:
    destination = root / PACKAGE_DIR
    if destination.exists():
        return verify(root)
    library, contexts, evidence = collect(source)
    library_raw = canonical(library) + b"\n"
    item_raw = {key: canonical(value) + b"\n" for key, value in contexts.items()}
    manifest = {"schema_version": "mathcase-portable-case-library-v1", "status": SCOPE, "scope": library["scope"],
                "library": {"path": f"{PACKAGE_DIR}/library.json", "sha256": sha(library_raw)},
                "items": {key: {"path": f"{PACKAGE_DIR}/items/{sha(key.encode())}.json", "sha256": sha(raw)} for key, raw in item_raw.items()},
                "evidence": [{"original_path": path, "package_path": f"{PACKAGE_DIR}/evidence/{path}", "sha256": sha(raw), "bytes": len(raw)} for path, raw in sorted(evidence.items())]}
    manifest["package_sha256"] = sha(canonical(manifest))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".case-library-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "case-library"
        stage.mkdir()
        (stage / "library.json").write_bytes(library_raw)
        for key, raw in item_raw.items():
            path = stage / "items" / f"{sha(key.encode())}.json"
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(raw)
        for path, raw in evidence.items():
            target = stage / "evidence" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        (stage / "manifest.json").write_bytes(canonical(manifest) + b"\n")
        os.rename(stage, destination)
    return verify(root)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-package", type=Path, help="existing immutable source package; unnecessary when verifying an installed sample library")
    args = parser.parse_args()
    if (ROOT / PACKAGE_DIR).exists():
        result = verify()
    elif args.source_package is None:
        parser.error("--source-package is required to create the saved sample library")
    else:
        result = build(args.source_package.resolve())
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()

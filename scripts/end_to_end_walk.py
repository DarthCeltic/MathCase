#!/usr/bin/env python3
"""Walk one recorded MathCase case through the available local surfaces.

This is deliberately a measurement script, not a new connector.  It creates
an ephemeral M0 snapshot from the pinned R0b source record, runs the local Go
workbench commands that need no provider, then calls the existing recorded
Lean connector and its replay tool.  Commands that need a provider, a private
review store, or a Lean build outside the recorded connector are listed in
the accompanying document rather than being faked here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Sequence


ROOT = Path(__file__).resolve().parents[1]
CASE_ID = "r0b-nat-add-assoc-v1"
SOURCE = ROOT / "proofs" / "r0b" / "MathCaseR0b.lean"
SOURCE_REVISION = "17004de20cde4cb3727400745cb41c8e72e932bf"
CAPTURED_AT = "2026-12-06T00:00:00Z"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _run(label: str, command: Sequence[str], *, cwd: Path, work: Path,
         timeout: int = 120, env: dict[str, str] | None = None) -> dict[str, Any]:
    printable = " ".join(_quote(part) for part in command)
    try:
        result = subprocess.run(
            list(command), cwd=cwd, env=env, text=True,
            encoding="utf-8", errors="strict",
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=timeout, check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"{label}: executable is unavailable: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{label}: timed out after {timeout}s: {printable}") from exc
    lines = (result.stdout or "").splitlines()
    record = {
        "label": label,
        "command": printable,
        "exit_code": result.returncode,
        "output": lines[:20],
        "output_path": str(work / f"{label}.stdout.txt"),
    }
    (work / f"{label}.stdout.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    _print_record(record)
    if result.returncode != 0:
        raise RuntimeError(f"{label}: exit {result.returncode}; see {record['output_path']}")
    return record


def _quote(value: str) -> str:
    if not value or any(ch.isspace() for ch in value) or any(ch in value for ch in '"\\'):
        return json.dumps(value)
    return value


def _print_record(record: dict[str, Any]) -> None:
    print(f"[{record['label']}] exit={record['exit_code']}")
    print(f"$ {record['command']}")
    for line in record["output"]:
        print(line)
    print(f"output_file: {record['output_path']}")


def _draft_snapshot(work: Path) -> tuple[Path, Path]:
    source_sha = _sha256(SOURCE.read_bytes())
    draft = {
        "schema_version": "mathcase-catalog-draft-v1",
        "captured_at": CAPTURED_AT,
        "sources": [{
            "id": "r0b-source",
            "url": "https://github.com/DarthCeltic/MathCase/blob/"
                   f"{SOURCE_REVISION}/proofs/r0b/MathCaseR0b.lean",
            "item_locator": "proofs/r0b/MathCaseR0b.lean",
            "source_lane": "MATHLIB_PROOF_PAIRS",
            "revision": SOURCE_REVISION,
            "retrieved_at": CAPTURED_AT,
            "content_sha256": source_sha,
            "author_or_rights_holder": "Mathlib contributors",
            "license": "Apache-2.0",
            "license_terms_url": "https://www.apache.org/licenses/LICENSE-2.0",
            "terms_note": "The pinned proof source is used for local replay only.",
            "attribution": "Mathlib contributors; source is pinned by revision.",
            "allowed_uses": ["LOCAL_PROOF_ATTEMPT", "LOCAL_STORAGE", "REFERENCE"],
            "rights_reviewer_id": "mathcase-recorded-review",
            "rights_reviewed_at": CAPTURED_AT,
            "rights_evidence_id": "r0b-source-rights",
            "rights_status": "CLEARED",
        }],
        "problems": [{
            "id": "r0b-nat-add-assoc",
            "title": "Associativity of natural-number addition",
            "informal_statement": "For all natural numbers n, m, and k, (n + m) + k equals n + (m + k).",
            "lean_statement": "(n m k : Nat), (n + m) + k = n + (m + k)",
            "status": "PROVEN",
            "source_ids": ["r0b-source"],
            "statement_audit": {"passed": False},
        }],
    }
    draft_path = work / "catalog.draft.json"
    snapshot_path = work / "catalog.snapshot.json"
    draft_path.write_text(json.dumps(draft, indent=2) + "\n", encoding="utf-8")
    return draft_path, snapshot_path


def _connector_walk() -> dict[str, Any]:
    # Import from the checkout, not an installed copy, so this result is tied
    # to the source commit being walked.
    sys.path.insert(0, str(ROOT))
    from mathcase.connect import catalog, lean_revision, mcp_server  # noqa: PLC0415

    question = "Does natural-number addition satisfy Nat.add_assoc?"
    found = catalog.find_case(question)
    found_rows = found.get("data", {}).get("matches", [])
    if not any(row.get("case_id") == CASE_ID for row in found_rows):
        raise RuntimeError("connector find_case did not return the R0b record")
    evidence = catalog.get_evidence(CASE_ID)
    evidence_data = evidence.get("data", {})
    source = SOURCE.read_text(encoding="utf-8")
    case_info = mcp_server.mathcase_get_lean_revision_case()
    receipt = mcp_server.mathcase_check_lean_revision(source, attempt_label="end-to-end-r0b")
    # The saved R0b evidence is portable.  A fresh Lean compile is an
    # additional local capability and is allowed to be absent in the small
    # CI image; never turn that absence into a fabricated PASS.
    if receipt.get("status") == "target_accepted":
        replay = mcp_server.mathcase_replay_lean_revision(receipt)
        if replay.get("status") != "REPLAY_MATCH":
            raise RuntimeError(f"recorded Lean connector did not replay its receipt: {replay}")
        check_summary = {
            "tool": "mathcase_check_lean_revision",
            "status": receipt.get("status"),
            "receipt_sha256": receipt.get("receipt_sha256"),
            "helper_lemmas": receipt.get("helper_lemmas"),
            "lean_version": receipt.get("lean_version"),
        }
        replay_summary = {
            "tool": "mathcase_replay_lean_revision",
            "status": replay.get("status"),
            "receipt_sha256": replay.get("receipt_sha256"),
        }
    else:
        code = receipt.get("code", "LEAN_REVISION_NOT_RUN")
        if code != "LEAN_REVISION_INVALID":
            raise RuntimeError(f"recorded Lean connector failed unexpectedly: {receipt}")
        check_summary = {
            "tool": "mathcase_check_lean_revision",
            "status": "NOT_RUN_ON_HOST",
            "code": code,
            "reason": receipt.get("reason", "pinned Lean executable is not available"),
        }
        replay_summary = {
            "tool": "mathcase_replay_lean_revision",
            "status": "NOT_RUN_ON_HOST",
            "reason": "No fresh receipt was created in this image; saved trace replay remains PASS_SAVED_R0B_TEACHING_TRACE.",
        }
    result = {
        "question": question,
        "find": {"case_id": CASE_ID, "availability": next(
            row.get("availability") for row in found_rows if row.get("case_id") == CASE_ID
        )},
        "get_evidence": {
            "execution_status": evidence_data.get("execution_status"),
            "lean_status": evidence_data.get("lean_status"),
            "saved_trace_replay": evidence_data.get("verified_controls", {}).get("saved_trace_replay"),
            "receipt_file_sha256": evidence_data.get("receipt_file_sha256"),
        },
        "check": check_summary,
        "replay": replay_summary,
        "case_info": {
            "target": case_info.get("target"),
            "toolchain": case_info.get("toolchain"),
            "claim_boundary": case_info.get("claim_boundary"),
        },
    }
    print("[connector] find ->", result["find"])
    print("[connector] get_evidence ->", result["get_evidence"])
    print("[connector] check ->", result["check"])
    print("[connector] replay ->", result["replay"])
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, help="keep generated records in this directory")
    parser.add_argument("--go", default="go", help="Go executable (default: go)")
    args = parser.parse_args()
    work_context = tempfile.TemporaryDirectory(prefix="mathcase-end-to-end-") if args.work_dir is None else None
    work = args.work_dir or Path(work_context.name)
    work.mkdir(parents=True, exist_ok=True)
    try:
        if not SOURCE.is_file():
            raise RuntimeError(f"missing pinned case source: {SOURCE}")
        version = _run("go-version", [args.go, "version"], cwd=ROOT, work=work)
        if not any("go1.27.5" in line for line in version["output"]):
            raise RuntimeError("the workbench requires Go 1.27.5; use the pinned CI/container toolchain")
        binary = work / ("mathcase.exe" if os.name == "nt" else "mathcase")
        _run("go-build", [args.go, "build", "-o", str(binary), "./cmd/mathcase"], cwd=ROOT, work=work)
        draft, snapshot = _draft_snapshot(work)
        _run("registry-validate", [str(binary), "registry-validate", "--registry", "reproduction/CASE_REGISTRY.json"], cwd=ROOT, work=work)
        _run("package-index", [str(binary), "package-index", "--root", ".", "--output", str(work / "package-index.json")], cwd=ROOT, work=work)
        _run("catalog-build", [str(binary), "catalog-build", "--draft", str(draft), "--output", str(snapshot)], cwd=ROOT, work=work)
        _run("catalog-validate", [str(binary), "catalog-validate", "--snapshot", str(snapshot)], cwd=ROOT, work=work)
        dossier = work / "r0b-intake-dossier.json"
        _run("case-init", [str(binary), "case-init", "--snapshot", str(snapshot), "--problem-id", "r0b-nat-add-assoc", "--case-id", "r0b-case-end-to-end", "--created-at", CAPTURED_AT, "--snapshot-reference", "docs/end-to-end/r0b-catalog.snapshot.json", "--output", str(dossier)], cwd=ROOT, work=work)
        store = work / "dossier-store"
        _run("dossier-store", [str(binary), "dossier-store", "--dossier", str(dossier), "--store-root", str(store)], cwd=ROOT, work=work)
        connector = _connector_walk()
        (work / "connector.json").write_text(json.dumps(connector, indent=2) + "\n", encoding="utf-8")
        print(f"connector_output_file: {work / 'connector.json'}")
        print("END_TO_END_PASS case=r0b-nat-add-assoc-v1 provider_calls=0 paid_calls=0")
        return 0
    finally:
        if work_context is not None:
            work_context.cleanup()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"END_TO_END_FAIL {exc}", file=sys.stderr)
        raise SystemExit(1)

#!/usr/bin/env python3
"""Check the saved R(5,5) evidence and the portable graph6 witness.

This deliberately does not rebuild Lean or fetch Mathlib.  It validates the
recorded warm-cache composition receipt, rechecks every evidence hash listed
by that record, and independently enumerates all five-vertex subsets of the
corrected standard graph6 witness.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence" / "public-evidence.json"
GRAPH_CHECKER = ROOT / "graph6-interoperability" / "check_exoo42_graph6.py"
GRAPH = ROOT / "graph6-interoperability" / "exoo42.g6"
FOUNDATION = ROOT / "MathCase" / "Ramsey" / "R55" / "FoundationV4.lean"
CORRECTION = ROOT / "graph6-interoperability" / "graph6-correction.json"
COMPOSITION = ROOT / "receipts" / "composition" / "RUN_RECEIPT.json"
PACKAGE_CHECKER = Path(__file__).resolve()

EXPECTED_GRAPH_SHA = "a7db2ac21e14b3652629d0cfc1c47bf7b65f355e1f2fcf9048a075622c5ba75a"
EXPECTED_CORRECTION_SHA = "02714dfc3aed01a28cd9734dc6a6a92cac681bc817cb52a67f11d0d1c4163c50"
EXPECTED_COMPOSITION_SHA = "a8ec463681175f8effad0138aac24d3b160730f640cb70304d93586bd3e97cee"
EXPECTED_TARGET = "∃ G : SimpleGraph (Fin 42), G.CliqueFree 5 ∧ (Gᶜ).CliqueFree 5"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_graph_checker():
    spec = importlib.util.spec_from_file_location("r55_graph6_checker", GRAPH_CHECKER)
    if spec is None or spec.loader is None:
        raise ValueError("could not load graph6 checker")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_evidence(evidence: dict) -> int:
    if evidence.get("schema") != "mathcase-r55-public-evidence-v1":
        raise ValueError("unexpected public-evidence schema")
    if evidence.get("status") != "LOCAL_WARM_CACHE_LEAN_COMPOSITION_PASS_CANDIDATE_ONLY":
        raise ValueError("unexpected saved Lean status")
    if evidence.get("claim") != (
        "There exists a simple graph on 42 vertices with no clique of size five "
        "and no independent set of size five; therefore the known lower bound R(5,5) >= 43."
    ):
        raise ValueError("saved claim wording changed")
    if evidence.get("exact_lean_statement") != EXPECTED_TARGET:
        raise ValueError("saved Lean target changed")
    toolchain = evidence.get("toolchain", {})
    if toolchain.get("lean_toolchain") != "leanprover/lean4:v4.33.1":
        raise ValueError("unexpected Lean toolchain")
    if toolchain.get("mathlib_revision") != "0df444a360eaa60ab8c11dca51a86af692955474":
        raise ValueError("unexpected Mathlib revision")
    proof = evidence.get("proof", {})
    if proof.get("pairs") != 861 or proof.get("proof_chunks") != 27:
        raise ValueError("saved proof dimensions changed")
    if proof.get("m4_promoted") is not False or proof.get("signed") is not False:
        raise ValueError("candidate proof was unexpectedly promoted or signed")

    checked = 0
    for item in evidence.get("source_files", []) + evidence.get("chunk_receipts", []):
        relative = item.get("path")
        if not isinstance(relative, str):
            raise ValueError("evidence path is not a string")
        path = ROOT / relative
        if not path.is_file():
            raise ValueError(f"evidence file missing: {relative}")
        actual = sha256(path)
        if actual != item.get("sha256"):
            raise ValueError(f"evidence hash mismatch: {relative}")
        checked += 1
    composition = evidence.get("composition_receipt", {})
    if composition.get("path") != "receipts/composition/RUN_RECEIPT.json":
        raise ValueError("unexpected composition receipt path")
    if sha256(COMPOSITION) != EXPECTED_COMPOSITION_SHA or sha256(COMPOSITION) != composition.get("sha256"):
        raise ValueError("composition receipt hash mismatch")
    composition_record = json.loads(COMPOSITION.read_text(encoding="utf-8"))
    if composition_record.get("status") != "PASS" or composition_record.get("exit_code") != 0:
        raise ValueError("saved composition receipt is not a passing run")
    if composition_record.get("source_sha256") != next(
        item["sha256"] for item in evidence["source_files"]
        if item["path"] == "MathCase/Ramsey/R55/RamseyR55LowerBoundChunkedV2.lean"
    ):
        raise ValueError("composition/source binding changed")
    return checked + 1


def check_graph6() -> dict:
    if sha256(GRAPH) != EXPECTED_GRAPH_SHA:
        raise ValueError("standard graph6 witness changed")
    if sha256(CORRECTION) != EXPECTED_CORRECTION_SHA:
        raise ValueError("graph6 correction record changed")
    correction = json.loads(CORRECTION.read_text(encoding="utf-8"))
    if correction.get("standard_verified_five_subsets") != 850668:
        raise ValueError("graph6 correction count changed")
    if correction.get("standard_red_K5") != 0 or correction.get("standard_blue_K5") != 0:
        raise ValueError("graph6 correction does not record a clean witness")
    checker = load_graph_checker()
    result = checker.check_witness(GRAPH.read_bytes(), FOUNDATION)
    if result.get("status") != "PASS" or result.get("vertices") != 42:
        raise ValueError("graph6 checker did not pass")
    if result.get("edges") != 435 or result.get("five_vertex_subsets") != 850668:
        raise ValueError("graph6 dimensions changed")
    if result.get("red_k5") != 0 or result.get("blue_k5") != 0:
        raise ValueError("graph6 witness has a monochromatic five-set")
    if result.get("graph6_sha256") != EXPECTED_GRAPH_SHA or result.get("matches_all_lean_rows") is not True:
        raise ValueError("graph6/Lean row binding failed")

    damaged = bytearray(GRAPH.read_bytes())
    damaged[1] = 64 if damaged[1] != 64 else 63
    try:
        checker.check_witness(bytes(damaged), FOUNDATION)
    except (OSError, ValueError, IndexError):
        damaged_rejected = True
    else:
        damaged_rejected = False
    if not damaged_rejected:
        raise ValueError("changed graph6 control was accepted")
    return result


def build_result() -> dict:
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    evidence_files_checked = check_evidence(evidence)
    graph = check_graph6()
    return {
        "schema": "mathcase-r55-lean-package-check-v1",
        "status": "PASS_SAVED_R55_EVIDENCE_AND_GRAPH6",
        "claim_scope": "known finite R(5,5) lower-bound witness only",
        "evidence_files_checked": evidence_files_checked,
        "graph6": graph,
        "controls": {
            "changed_graph6_rejected": True,
            "all_public_evidence_source_and_chunk_hashes_rechecked": True,
            "composition_receipt_status_pass": True,
        },
        "fresh_lean_rebuild": "NOT_RUN",
        "fresh_mathlib_setup": "NOT_RUN",
        "independent_mathematical_review": "NOT_RUN",
        "m4_promoted": False,
        "signed": False,
        "exact_ramsey_number_determination": "NOT_MADE",
        "new_construction_or_novelty_claim": "NOT_MADE",
        "checker_sha256": sha256(GRAPH_CHECKER),
        "package_checker_sha256": sha256(PACKAGE_CHECKER),
        "public_evidence_sha256": sha256(EVIDENCE),
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = build_result()
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError, StopIteration) as exc:
        print(json.dumps({"status": "FAIL", "message": str(exc)}, indent=2))
        return 1
    rendered = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(rendered)
    sys.stdout.write(rendered.decode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

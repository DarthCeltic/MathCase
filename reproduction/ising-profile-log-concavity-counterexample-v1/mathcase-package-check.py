#!/usr/bin/env python3
"""Replay the 4x3 fixed-magnetization counterexample from local bytes only."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT / "evidence" / "reference-width4x3-receipt.json"
SAVED_NATIVE = ROOT / "evidence" / "runs" / "4x3-main-replay-2026-11-27" / "receipt.json"
CHECKER = ROOT / "verify_counterexample.py"
PACKAGE_CHECKER = Path(__file__).resolve()
REFERENCE_SHA = "3dff8cf7b063a01bb2072a2773550d368f89fbbce350b29aa2de226aaf19b00c"
NATIVE_SHA = "cc7b4bab18cb42ae9cefd81bd99416ebbfa57ed6b7cc8660abf75a7351af176b"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_checker():
    spec = importlib.util.spec_from_file_location("ising_counterexample_checker", CHECKER)
    if spec is None or spec.loader is None:
        raise ValueError("could not load the finite checker")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_result() -> dict:
    if sha256(REFERENCE) != REFERENCE_SHA:
        raise ValueError("local width-4 reference receipt changed")
    if sha256(SAVED_NATIVE) != NATIVE_SHA:
        raise ValueError("saved native receipt changed")
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    native = json.loads(SAVED_NATIVE.read_text(encoding="utf-8"))
    if reference.get("status") != "PASS" or native.get("status") != "PASS_EXACT_FINITE_COUNTEREXAMPLE":
        raise ValueError("pinned receipts do not have the expected PASS statuses")
    row = next((item for item in reference.get("results", []) if item.get("length") == 3), None)
    if row is None:
        raise ValueError("3-column width-4 reference row is missing")
    module = load_checker()
    public_profile = {
        int(broken): int(count)
        for broken, up_spins, count in row["joint_histogram"]
        if up_spins == module.TARGET_UP_SPINS and count
    }
    direct_profile = module.direct_subset_profile()
    if public_profile != direct_profile:
        raise ValueError("direct 4x3 profile differs from the pinned joint receipt")
    if sum(direct_profile.values()) != 792:
        raise ValueError("expected choose(12, 5) = 792 subsets")
    c14, c16, c18 = (direct_profile.get(b, 0) for b in (14, 16, 18))
    if not c16 * c16 < c14 * c18:
        raise ValueError("the strict finite log-concavity failure is absent")
    damaged = dict(direct_profile)
    damaged[14] += 1
    if damaged == public_profile:
        raise ValueError("damaged count control was not rejected")
    if not module.is_log_concave([1, 2, 1]) or module.is_log_concave([1, 0, 1]):
        raise ValueError("log-concavity controls failed")
    return {
        "schema": "mathcase-ising-4x3-counterexample-package-check-v1",
        "status": "PASS_EXACT_FINITE_COUNTEREXAMPLE",
        "checker_sha256": sha256(CHECKER),
        "package_checker_sha256": sha256(PACKAGE_CHECKER),
        "reference_sha256": REFERENCE_SHA,
        "saved_native_receipt_sha256": NATIVE_SHA,
        "profile_by_broken_bonds": sorted(direct_profile.items()),
        "subsets_checked": 792,
        "edges_checked": 24,
        "target_up_spins": 5,
        "strict_counterexample": {
            "b_values": [14, 16, 18],
            "counts": [c14, c16, c18],
            "middle_squared": c16 * c16,
            "neighbor_product": c14 * c18,
        },
        "controls": {
            "reference_profile_matches": True,
            "one_count_mutation_rejected": True,
            "positive_log_concavity_control_passed": True,
            "damaged_log_concavity_control_rejected": True,
        },
        "fresh_external_replay": "NOT_RUN",
        "lean_proof": "NOT_CLAIMED",
        "general_or_thermodynamic_claim": "NOT_MADE",
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = build_result()
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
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

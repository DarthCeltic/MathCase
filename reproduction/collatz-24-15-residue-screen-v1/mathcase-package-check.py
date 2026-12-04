"""Replay the saved 24/15 screen with its independent verifier."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sums() -> None:
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            raise SystemExit("invalid SHA256SUMS.txt line")
        expected, name = parts
        path = ROOT / name
        if not path.is_file() or digest(path) != expected:
            raise SystemExit(f"SHA256SUMS mismatch for {name}")


def verify_receipt() -> dict:
    receipt = json.loads((ROOT / "run-receipt.json").read_text(encoding="utf-8"))
    result = receipt.get("result", {})
    required = {
        "status": "PASS",
        "eligible_residue_classes": 15505590,
        "total_residue_classes": 16777216,
        "methods": "Python low/high 12-bit split and direct C++17 residue scan",
        "all_16_binomial_counts_match": True,
        "method_outputs_agree": True,
        "all_fixed_word_slopes_positive": True,
        "all_per_h_minimum_margins_positive": True,
        "zero_margin_control_rejected": True,
        "wrong_residue_control_rejected": True,
    }
    for key, value in required.items():
        if result.get(key) != value:
            raise SystemExit(f"run receipt field {key!r} does not match the saved result")
    if receipt.get("existing_statement_status") != "Exploratory; M0 not reviewed":
        raise SystemExit("exploratory statement boundary changed")
    sources = receipt.get("local_run", {}).get("source_sha256", {})
    for name in ("enumerate_split.py", "enumerate_direct.cpp", "verify_screen.py", "reproduce.py"):
        if sources.get(name) != digest(ROOT / name):
            raise SystemExit(f"run receipt source hash mismatch for {name}")
    return receipt


def replay_saved_verification() -> None:
    saved = (ROOT / "verification.json").read_bytes()
    with tempfile.TemporaryDirectory(prefix="mathcase-24-15-screen-") as temporary:
        scratch = Path(temporary)
        for name in ("python-result.json", "cpp-result.json", "verify_screen.py"):
            shutil.copyfile(ROOT / name, scratch / name)
        generated = []
        for optimized in (False, True):
            flags = ["-I", "-B"] + (["-O"] if optimized else [])
            completed = subprocess.run(
                [sys.executable, *flags, "verify_screen.py"],
                cwd=scratch,
                capture_output=True,
                timeout=120,
            )
            if completed.returncode != 0:
                raise SystemExit(
                    f"verify_screen.py {'optimized' if optimized else 'normal'} failed: "
                    f"{completed.stderr.decode('utf-8', 'replace')}"
                )
            generated.append((scratch / "verification.json").read_bytes())
        if generated[0] != generated[1] or generated[0] != saved:
            raise SystemExit("normal/optimized/saved verification bytes differ")


def main() -> int:
    verify_sums()
    receipt = verify_receipt()
    replay_saved_verification()
    print(
        json.dumps(
            {
                "schema": "mathcase-collatz-24-15-screen-package-check-v1",
                "status": "PASS_SAVED_CROSS_METHOD_SCREEN",
                "eligible_residue_classes": receipt["result"]["eligible_residue_classes"],
                "normal_optimized_saved_verification": "BYTE_IDENTICAL",
                "full_2_pow_24_producer_rerun": "NOT_RUN",
                "lean_replay": "NOT_RUN",
                "m0_review": "NOT_REVIEWED",
                "global_collatz_claim": "NOT_MADE",
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

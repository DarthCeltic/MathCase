"""Replay the saved coefficient-cutoff evidence without rewriting it."""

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


def check_sums() -> None:
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            raise SystemExit("invalid SHA256SUMS.txt line")
        expected, name = parts
        path = ROOT / name
        if not path.is_file() or digest(path) != expected:
            raise SystemExit(f"SHA256SUMS mismatch for {name}")


def check_saved_records() -> tuple[dict, dict]:
    receipt = json.loads((ROOT / "evidence/replay-receipt.json").read_text(encoding="utf-8"))
    verification = json.loads((ROOT / "evidence/verification.json").read_text(encoding="utf-8"))
    if receipt.get("schema") != "mathcase-collatz-coefficient-cutoff-replay-v1":
        raise SystemExit("saved replay schema mismatch")
    if receipt.get("status") != "PASS":
        raise SystemExit("saved replay status mismatch")
    if verification.get("schema") != "mathcase-collatz-coefficient-cutoff-verification-v1":
        raise SystemExit("saved verification schema mismatch")
    if verification.get("status") != "PASS":
        raise SystemExit("saved verification status mismatch")
    if verification.get("receipt_sha256") != digest(ROOT / "evidence/replay-receipt.json"):
        raise SystemExit("saved verification does not bind replay receipt")
    if receipt.get("lean_version_sha256") != digest(ROOT / "evidence/lean-version.txt"):
        raise SystemExit("saved Lean version digest mismatch")
    if receipt.get("lean_executable_sha256") != "af49bacfabaa1fea71332ca0feae0fa1a60912219d5902291adc79f905bffb8d":
        raise SystemExit("unexpected Lean executable digest")
    if receipt.get("no_external_model_or_provider_calls") is not True:
        raise SystemExit("provider-use boundary changed")
    if receipt.get("files", {}).get("wrong_cutoff_control", {}).get("expected_rejection") is not True:
        raise SystemExit("false-cutoff control is not recorded as rejected")
    return receipt, verification


def replay_arithmetic_table() -> None:
    saved = (ROOT / "evidence/python-independent-check.json").read_bytes()
    generated = []
    for optimized in (False, True):
        with tempfile.TemporaryDirectory(prefix="mathcase-coefficient-cutoff-") as temporary:
            scratch = Path(temporary)
            shutil.copytree(ROOT, scratch / "package")
            package = scratch / "package"
            flags = ["-I", "-B"] + (["-O"] if optimized else [])
            completed = subprocess.run(
                [sys.executable, *flags, "verify_cutoffs.py"],
                cwd=package,
                capture_output=True,
                timeout=30,
            )
            if completed.returncode != 0:
                raise SystemExit(
                    f"verify_cutoffs.py {'optimized' if optimized else 'normal'} failed: "
                    f"{completed.stderr.decode('utf-8', 'replace')}"
                )
            generated.append((package / "evidence/python-independent-check.json").read_bytes())
    if generated[0] != generated[1] or generated[0] != saved:
        raise SystemExit("normal/optimized/saved arithmetic evidence differs")


def main() -> int:
    check_sums()
    receipt, verification = check_saved_records()
    replay_arithmetic_table()
    print(
        json.dumps(
            {
                "schema": "mathcase-collatz-coefficient-cutoff-package-check-v1",
                "status": "PASS_SAVED_COEFFICIENT_CUTOFF",
                "parameter_rows": 8,
                "saved_lean_receipt": "PASS",
                "normal_optimized_arithmetic": "BYTE_IDENTICAL",
                "fresh_lean_compile": "NOT_RUN",
                "false_cutoff_678": "REJECTED_IN_SAVED_LEAN_RUN",
                "m0_review": "NOT_REVIEWED",
                "global_collatz_claim": "NOT_MADE",
                "receipt_sha256": digest(ROOT / "evidence/replay-receipt.json"),
                "verification_sha256": digest(ROOT / "evidence/verification.json"),
                "verification_checks": len(verification.get("checks", [])),
                "lean_version": receipt["files"]["lean_version"]["text"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

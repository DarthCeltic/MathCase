"""Replay the saved J=26 actual-state Collatz bridge in a scratch directory."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RECEIPT = ROOT / "receipt.json"
VERIFICATION = ROOT / "verification.json"
VERIFICATION_O = ROOT / "verification-o.json"
EXPECTED_RECEIPT_SHA = "c6882ebe7fa65c6bafb9e315d9dc4b1582a5cc8953f0a791381d89fbe6dbdfe9"
EXPECTED_VERIFICATION_SHA = "cc124a48f6d0f9d7532f93228958bd0c0f1dd307ea699120333296c71167f7f5"
EXPECTED_STATES = 1 << 26


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_sums() -> None:
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = line.split(maxsplit=1)
        path = ROOT / name
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f"SHA256SUMS mismatch for {name}")


def load_saved() -> tuple[dict, bytes]:
    receipt_raw = RECEIPT.read_bytes()
    if hashlib.sha256(receipt_raw).hexdigest() != EXPECTED_RECEIPT_SHA:
        raise ValueError("saved receipt hash changed")
    receipt = json.loads(receipt_raw)
    row = receipt.get("rows", [None])[0]
    if (
        receipt.get("schema") != "mathcase-collatz-parity-bridge-j26-v1"
        or receipt.get("status") != "PASS_FINITE_ACTUAL_STATE_BRIDGE"
        or receipt.get("max_steps") != 26
        or receipt.get("states_checked") != EXPECTED_STATES
        or not isinstance(row, dict)
        or row.get("states_checked") != EXPECTED_STATES
        or row.get("bridge_checks") != EXPECTED_STATES
        or row.get("scaled_upper_checks") != EXPECTED_STATES
        or row.get("distinct_parity_words") != EXPECTED_STATES
    ):
        raise ValueError("saved J=26 receipt scope mismatch")
    saved = VERIFICATION.read_bytes()
    optimized = VERIFICATION_O.read_bytes()
    if saved != optimized or sha256(VERIFICATION) != EXPECTED_VERIFICATION_SHA:
        raise ValueError("saved normal/optimized verification bytes differ or changed")
    verification = json.loads(saved)
    if (
        verification.get("status") != "PASS_INDEPENDENT_ACTUAL_STATE_RECOMPUTATION"
        or verification.get("max_steps") != 26
        or verification.get("states_recomputed") != EXPECTED_STATES
        or verification.get("receipt_sha256") != EXPECTED_RECEIPT_SHA
        or verification.get("damaged_histogram_control") != "REJECTED"
    ):
        raise ValueError("saved verifier record scope mismatch")
    return receipt, saved


def replay_saved_verification(saved: bytes) -> None:
    generated: list[bytes] = []
    for optimized in (False, True):
        with tempfile.TemporaryDirectory(prefix="mathcase-collatz-j26-") as temporary:
            scratch = Path(temporary)
            shutil.copyfile(RECEIPT, scratch / "receipt.json")
            shutil.copyfile(ROOT / "verify_bridge_j26.py", scratch / "verify_bridge_j26.py")
            command = [
                sys.executable,
                "-I",
                "-B",
                *(["-O"] if optimized else []),
                "verify_bridge_j26.py",
                "receipt.json",
                "--output",
                "verification.json",
            ]
            completed = subprocess.run(
                command,
                cwd=scratch,
                capture_output=True,
                timeout=900,
            )
            if completed.returncode != 0:
                raise ValueError(
                    f"J=26 verifier {'optimized' if optimized else 'normal'} failed: "
                    f"{completed.stderr.decode('utf-8', 'replace')}"
                )
            actual = (scratch / "verification.json").read_bytes()
            if actual != saved:
                raise ValueError("generated verification differs from saved bytes")
            generated.append(actual)
    if generated[0] != generated[1]:
        raise ValueError("normal and optimized verification differ")


def main() -> int:
    check_sums()
    receipt, saved = load_saved()
    replay_saved_verification(saved)
    print(
        json.dumps(
            {
                "schema": "mathcase-collatz-parity-bridge-j26-package-check-v1",
                "status": "PASS_SAVED_ACTUAL_STATE_BRIDGE",
                "max_steps": receipt["max_steps"],
                "states_recomputed": EXPECTED_STATES,
                "normal_optimized_saved_verification": "BYTE_IDENTICAL",
                "producer_regeneration": "NOT_RUN",
                "lean_replay": "NOT_RUN",
                "global_collatz_claim": "NOT_MADE",
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

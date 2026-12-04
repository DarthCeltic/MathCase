"""Replay the saved 128-row Collatz envelope frontier without overwriting it."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_sums() -> None:
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = line.split(maxsplit=1)
        path = ROOT / name
        if not path.is_file() or sha256(path) != expected:
            raise SystemExit(f"SHA256SUMS mismatch for {name}")


def check_saved_receipt() -> dict:
    receipt = json.loads((ROOT / "receipt.json").read_text(encoding="utf-8"))
    if receipt.get("schema") != "mathcase-collatz-envelope-frontier-v1":
        raise SystemExit("receipt schema mismatch")
    if receipt.get("status") != "PASS_EXACT_FINITE_FRONTIER":
        raise SystemExit("receipt status mismatch")
    if receipt.get("max_steps") != 128 or len(receipt.get("rows", [])) != 128:
        raise SystemExit("saved frontier is not the 128-row record")
    if receipt.get("damaged_count_control") != "REJECTED":
        raise SystemExit("saved count-control status mismatch")
    if receipt.get("damaged_boundary_control") != "REJECTED":
        raise SystemExit("saved boundary-control status mismatch")
    return receipt


def replay_saved_verification() -> dict:
    saved = (ROOT / "verification.json").read_bytes()
    outputs = []
    for optimized in (False, True):
        with tempfile.TemporaryDirectory(prefix="mathcase-envelope-frontier-") as temporary:
            scratch = Path(temporary)
            shutil.copyfile(ROOT / "receipt.json", scratch / "receipt.json")
            shutil.copyfile(ROOT / "verify_frontier.py", scratch / "verify_frontier.py")
            flags = ["-I", "-B"] + (["-O"] if optimized else [])
            completed = subprocess.run(
                [sys.executable, *flags, "verify_frontier.py", "receipt.json", "--output", "verification.json"],
                cwd=scratch,
                capture_output=True,
                timeout=120,
            )
            if completed.returncode != 0:
                raise SystemExit(
                    f"verify_frontier.py {'optimized' if optimized else 'normal'} failed: "
                    f"{completed.stderr.decode('utf-8', 'replace')}"
                )
            generated = (scratch / "verification.json").read_bytes()
            if generated != saved:
                raise SystemExit("generated verification differs from saved verification")
            outputs.append(generated)
    if outputs[0] != outputs[1]:
        raise SystemExit("normal and optimized verification differ")
    return json.loads(saved)


def main() -> int:
    check_sums()
    receipt = check_saved_receipt()
    verification = replay_saved_verification()
    print(
        json.dumps(
            {
                "schema": "mathcase-collatz-envelope-frontier-package-check-v1",
                "status": "PASS_SAVED_FRONTIER_REPLAY",
                "max_steps": receipt["max_steps"],
                "rows_recomputed": verification["rows_recomputed"],
                "threshold_boundaries_rechecked": verification["threshold_boundaries_rechecked"],
                "normal_optimized_saved_verification": "BYTE_IDENTICAL",
                "producer_regeneration": "NOT_RUN",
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

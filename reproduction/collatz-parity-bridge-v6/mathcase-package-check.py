"""Replay the saved J=25 actual-state Collatz bridge without overwriting it."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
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
    if receipt.get("schema") != "mathcase-collatz-parity-bridge-v6":
        raise SystemExit("receipt schema mismatch")
    if receipt.get("status") != "PASS_FINITE_ACTUAL_STATE_BRIDGE":
        raise SystemExit("receipt status mismatch")
    if receipt.get("max_steps") != 25 or len(receipt.get("rows", [])) != 25:
        raise SystemExit("saved bridge is not the J=25 record")
    if sum(row.get("states_checked", 0) for row in receipt["rows"]) != 67108862:
        raise SystemExit("saved state count mismatch")
    return receipt


def replay_saved_verification() -> dict:
    saved = (ROOT / "verification.json").read_bytes()
    saved_optimized = (ROOT / "verification-o.json").read_bytes()
    if saved != saved_optimized:
        raise SystemExit("saved normal/optimized verification differs")
    def run_one(optimized: bool) -> bytes:
        with tempfile.TemporaryDirectory(prefix="mathcase-parity-bridge-") as temporary:
            scratch = Path(temporary)
            shutil.copyfile(ROOT / "receipt.json", scratch / "receipt.json")
            shutil.copyfile(ROOT / "verify_bridge.py", scratch / "verify_bridge.py")
            flags = ["-I", "-B"] + (["-O"] if optimized else [])
            completed = subprocess.run(
                [sys.executable, *flags, "verify_bridge.py", "receipt.json", "--output", "verification.json"],
                cwd=scratch,
                capture_output=True,
                timeout=900,
            )
            if completed.returncode != 0:
                raise SystemExit(
                    f"verify_bridge.py {'optimized' if optimized else 'normal'} failed: "
                    f"{completed.stderr.decode('utf-8', 'replace')}"
                )
            generated = (scratch / "verification.json").read_bytes()
            if generated != saved:
                raise SystemExit("generated verification differs from saved verification")
            return generated

    with ThreadPoolExecutor(max_workers=2) as executor:
        outputs = list(executor.map(run_one, (False, True)))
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
                "schema": "mathcase-collatz-parity-bridge-package-check-v1",
                "status": "PASS_SAVED_ACTUAL_STATE_BRIDGE",
                "max_steps": receipt["max_steps"],
                "rows_recomputed": verification["rows_recomputed"],
                "states_recomputed": verification["states_recomputed"],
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

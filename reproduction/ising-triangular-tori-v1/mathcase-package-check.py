"""Run both finite triangular-torus verifiers in normal and optimized Python."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def run(script: str, receipt: str, optimized: bool) -> tuple[dict, str]:
    flags = ["-I", "-B"]
    if optimized:
        flags.append("-O")
    command = [sys.executable, *flags, script, "--verify", receipt]
    completed = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        timeout=240,
    )
    if completed.returncode != 0:
        raise SystemExit(
            f"{script} {'optimized' if optimized else 'normal'} exited "
            f"{completed.returncode}: {completed.stderr.decode('utf-8', 'replace')}"
        )
    if completed.stderr:
        raise SystemExit(f"{script} wrote stderr: {completed.stderr!r}")
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{script} did not emit JSON: {exc}") from exc
    return result, hashlib.sha256(completed.stdout).hexdigest()


def main() -> int:
    runs = {}
    for script, receipt, name in (
        ("compression.py", "compressed-template-receipt.json", "compression"),
        ("transfer.py", "finite-transfer-receipt.json", "transfer"),
    ):
        normal, normal_sha = run(script, receipt, optimized=False)
        optimized, optimized_sha = run(script, receipt, optimized=True)
        if normal != optimized:
            raise SystemExit(f"normal/optimized result differs for {name}")
        runs[name] = {
            "status": normal.get("status"),
            "normal_stdout_sha256": normal_sha,
            "optimized_stdout_sha256": optimized_sha,
        }
    print(json.dumps({"schema": "mathcase-triangular-tori-package-check-v1", "status": "PASS", "runs": runs}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

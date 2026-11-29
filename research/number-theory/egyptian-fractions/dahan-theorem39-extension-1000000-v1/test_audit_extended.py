"""Focused controls for the finite Dahan replay audit."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
GENERATOR = ROOT / "check_theorem39_extended.py"
AUDITOR = ROOT / "audit_extended.py"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="dahan-audit-") as directory:
        output = Path(directory) / "small.json"
        generated = run(str(GENERATOR), "--count", "10", "--pair-bound", "40",
                        "--output", str(output))
        require(generated.returncode == 0, f"generator failed: {generated.stderr}")

        valid = run(str(AUDITOR), str(output))
        require(valid.returncode == 0, f"valid audit failed: {valid.stderr}")
        require(json.loads(valid.stdout)["observed_records"] == 10,
                "valid audit did not report ten observed records")

        truncated_path = Path(directory) / "truncated.json"
        truncated = json.loads(output.read_text(encoding="utf-8"))
        truncated["records"] = truncated["records"][:9]
        truncated_path.write_text(json.dumps(truncated), encoding="utf-8")
        rejected = run(str(AUDITOR), str(truncated_path))
        require(rejected.returncode != 0, "truncated result was accepted")
        require("record count" in rejected.stderr,
                "truncated result failed without the expected record-count diagnostic")

    print("PASS: valid small control accepted; truncated-result control rejected")


if __name__ == "__main__":
    main()

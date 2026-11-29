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


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="dahan-audit-") as directory:
        output = Path(directory) / "small.json"
        generated = run(str(GENERATOR), "--count", "10", "--pair-bound", "40",
                        "--output", str(output))
        assert generated.returncode == 0, generated.stderr

        valid = run(str(AUDITOR), str(output))
        assert valid.returncode == 0, valid.stderr
        assert json.loads(valid.stdout)["observed_records"] == 10

        truncated_path = Path(directory) / "truncated.json"
        truncated = json.loads(output.read_text(encoding="utf-8"))
        truncated["records"] = truncated["records"][:9]
        truncated_path.write_text(json.dumps(truncated), encoding="utf-8")
        rejected = run(str(AUDITOR), str(truncated_path))
        assert rejected.returncode != 0
        assert "record count" in rejected.stderr

    print("PASS: valid small control accepted; truncated-result control rejected")


if __name__ == "__main__":
    main()

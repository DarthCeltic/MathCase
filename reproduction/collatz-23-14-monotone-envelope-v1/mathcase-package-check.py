"""Run the three saved 23/14 arithmetic controls without touching receipts."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
CHECKS = (
    ("check_basis.py", "basis.json"),
    ("check_small.py", "small.json"),
    ("check_small_crosscheck.py", "crosscheck.json"),
)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="mathcase-23-14-") as scratch:
        scratch_path = Path(scratch)
        for script, output_name in CHECKS:
            output = scratch_path / output_name
            run = subprocess.run(
                [sys.executable, "-I", "-B", script, "--output", str(output)],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            if run.returncode != 0:
                sys.stderr.write(f"{script} exited {run.returncode}\n{run.stdout}{run.stderr}")
                return 1
            try:
                record = json.loads(output.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                print(f"{script} did not produce JSON: {exc}", file=sys.stderr)
                return 1
            if record.get("status") != ("PASS_ARITHMETIC_COMPRESSION_CHECK" if script == "check_basis.py" else "PASS"):
                print(f"{script} returned a non-passing record", file=sys.stderr)
                return 1
            if record.get("failures") or record.get("mismatches"):
                print(f"{script} returned failures or mismatches", file=sys.stderr)
                return 1
    print("PASS_COLLATZ_23_14_MONOTONE_ENVELOPE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

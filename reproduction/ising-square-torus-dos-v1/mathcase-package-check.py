"""Replay the saved square-torus DOS and ground-state verification records."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
HISTORICAL_RECEIPT_SHA256 = "d6ec2e1ce1cf8e5561caee82c7b38c3a65171c777d05f66ed10b40d0544aa45d"


def run(script: str, args: list[str], output: Path, optimized: bool) -> dict:
    flags = ["-I", "-B"]
    if optimized:
        flags.append("-O")
    completed = subprocess.run(
        [sys.executable, *flags, script, *args, "--output", str(output)],
        cwd=ROOT,
        capture_output=True,
        timeout=180,
    )
    if completed.returncode != 0:
        raise SystemExit(
            f"{script} {'optimized' if optimized else 'normal'} exited "
            f"{completed.returncode}: {completed.stderr.decode('utf-8', 'replace')}"
        )
    return json.loads(output.read_text(encoding="utf-8"))


def main() -> int:
    density = ROOT / "evidence" / "density-of-states.json"
    current = ROOT / "evidence" / "verification-current.json"
    historical = json.loads((ROOT / "evidence" / "verification.json").read_text(encoding="utf-8"))
    density_sha = hashlib.sha256(density.read_bytes()).hexdigest()
    if historical.get("receipt_sha256") != HISTORICAL_RECEIPT_SHA256:
        raise SystemExit("historical verification record changed unexpectedly")
    if current.exists() is False:
        raise SystemExit("current verification record is missing")
    current_record = json.loads(current.read_text(encoding="utf-8"))
    if current_record.get("receipt_sha256") != density_sha:
        raise SystemExit("current verification record is not bound to the density receipt")
    if density_sha == HISTORICAL_RECEIPT_SHA256:
        raise SystemExit("historical/current receipt distinction disappeared")
    checks = (
        ("verify_case.py", ["--receipt", "evidence/density-of-states.json"], "verification-current.json"),
        ("verify_odd_ground_formula.py", [], "odd-ground-formula.json"),
        ("verify_rectangular_ground_states.py", [], "rectangle-ground-states.json"),
        ("verify_wide_rectangles.py", [], "wide-rectangle-ground-states.json"),
    )
    statuses = []
    with tempfile.TemporaryDirectory(prefix="mathcase-square-dos-") as temporary:
        temp = Path(temporary)
        for script, args, saved_name in checks:
            normal = run(script, args, temp / f"normal-{saved_name}", optimized=False)
            optimized = run(script, args, temp / f"optimized-{saved_name}", optimized=True)
            saved = json.loads((ROOT / "evidence" / saved_name).read_text(encoding="utf-8"))
            if normal != optimized or normal != saved:
                raise SystemExit(f"normal/optimized/saved mismatch for {script}")
            statuses.append({"script": script, "status": normal.get("schema", "PASS")})
    print(json.dumps({
        "schema": "mathcase-square-torus-dos-package-check-v1",
        "status": "PASS",
        "density_receipt_sha256": density_sha,
        "historical_verification_receipt_sha256": HISTORICAL_RECEIPT_SHA256,
        "historical_record_preserved": True,
        "checks": statuses,
        "fresh_cpp_enumeration": "NOT_RUN",
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

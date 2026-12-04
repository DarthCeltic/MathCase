"""Run the local example, manifest/tests, and pinned upstream source audit."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def run(args: list[str]) -> tuple[bytes, bytes]:
    completed = subprocess.run(
        [sys.executable, "-I", "-B", *args],
        cwd=ROOT,
        capture_output=True,
        timeout=120,
    )
    if completed.returncode != 0:
        raise SystemExit(
            f"{' '.join(args)} exited {completed.returncode}: "
            f"{completed.stderr.decode('utf-8', 'replace')}"
        )
    return completed.stdout, completed.stderr


def run_tests(optimized: bool) -> None:
    flags = ["-I", "-B"]
    if optimized:
        flags.append("-O")
    completed = subprocess.run(
        [sys.executable, *flags, "-m", "unittest", "-v"],
        cwd=ROOT,
        capture_output=True,
        timeout=120,
    )
    if completed.returncode != 0 or b"OK" not in completed.stderr:
        raise SystemExit(
            f"offline tests {'optimized' if optimized else 'normal'} failed: "
            f"{completed.stderr.decode('utf-8', 'replace')}"
        )


def run_manifest_check(optimized: bool) -> None:
    flags = ["-I", "-B"]
    if optimized:
        flags.append("-O")
    completed = subprocess.run(
        [sys.executable, *flags, "verify_manifest.py"],
        cwd=ROOT,
        capture_output=True,
        timeout=120,
    )
    if completed.returncode != 0 or b"PASS:" not in completed.stdout:
        raise SystemExit(
            f"manifest check {'optimized' if optimized else 'normal'} failed: "
            f"{completed.stderr.decode('utf-8', 'replace')}"
        )


def audit(optimized: bool, receipt: Path) -> dict:
    flags = ["-I", "-B"]
    if optimized:
        flags.append("-O")
    completed = subprocess.run(
        [sys.executable, *flags, "audit_sources.py", "--receipt", str(receipt)],
        cwd=ROOT,
        capture_output=True,
        timeout=120,
    )
    if completed.returncode != 0:
        raise SystemExit(
            f"audit_sources.py {'optimized' if optimized else 'normal'} exited "
            f"{completed.returncode}: {completed.stderr.decode('utf-8', 'replace')}"
        )
    result = json.loads(receipt.read_text(encoding="utf-8"))
    if result.get("status") != "PASS_SOURCE_AUDIT_AND_EXAMPLE":
        raise SystemExit(f"unexpected source-audit status: {result.get('status')!r}")
    return result


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="mathcase-vp-vnp-") as temporary:
        temp = Path(temporary)
        example_stdout, _ = run(["example_check.py"])
        example = json.loads(example_stdout)
        if example.get("permanent") != 2 or example.get("determinant") != 0 or not example.get("wrong_answer_1_rejected"):
            raise SystemExit("worked example control failed")
        run_tests(False)
        run_tests(True)
        run_manifest_check(False)
        run_manifest_check(True)
        normal = audit(False, temp / "source-audit-normal.json")
        optimized = audit(True, temp / "source-audit-optimized.json")
        for key in ("commit", "source_message", "source_sha256", "example", "lean", "comparator", "nanoda", "axiom_audit"):
            if normal.get(key) != optimized.get(key):
                raise SystemExit(f"normal/optimized audit differs at {key}")
    print(json.dumps({
        "schema": "mathcase-vp-vnp-package-check-v1",
        "status": "PASS",
        "source_commit": normal["commit"],
        "source_files": len(normal["source_sha256"]),
        "example": {"permanent": 2, "determinant": 0, "wrong_answer_1_rejected": True},
        "lean": "NOT_RUN",
        "provider_spend_usd": 0,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

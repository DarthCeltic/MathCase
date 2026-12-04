"""Verify the saved Dahan launcher/audit record without rerunning its producer."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    receipt_path = ROOT / "receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    sums = (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    expected = {}
    for line in sums:
        parts = line.split()
        if len(parts) != 2 or not HEX64.fullmatch(parts[0]):
            raise SystemExit("invalid SHA256SUMS line")
        expected[parts[1]] = parts[0]
    for name in ("README.md", "receipt.json"):
        if expected.get(name) != digest(ROOT / name):
            raise SystemExit(f"SHA256SUMS mismatch for {name}")

    required = {
        "schema": "mathcase-dahan-theorem39-launcher-verification-v1",
        "status": "PASS_LAUNCHER_AND_AUDIT",
        "case_id": "dahan-theorem39-500000",
        "launcher_commit": "10edc3e8ab7a8eafa369d805aed83162df699fd3",
        "generation_exit": 0,
        "audit_exit": 0,
        "count": 500000,
        "successes": 500000,
        "failures": 0,
        "audit_status": "PASS",
        "external_calls": 0,
        "estimated_spend_usd": 0,
    }
    for key, value in required.items():
        if receipt.get(key) != value:
            raise SystemExit(f"receipt field {key!r} does not match the pinned launch")
    for key in (
        "generated_result_embedded_sha256",
        "final_result_file_sha256",
        "audit_log_sha256",
    ):
        value = receipt.get(key)
        if not isinstance(value, str) or not HEX64.fullmatch(value):
            raise SystemExit(f"receipt field {key!r} is not a SHA-256 digest")
    if receipt.get("scope_limit") != (
        "Finite arithmetic replay only; no asymptotic, full-conjecture, "
        "novelty, or priority claim."
    ):
        raise SystemExit("receipt scope boundary changed")
    print(
        json.dumps(
            {
                "schema": "mathcase-dahan-theorem39-launcher-package-check-v1",
                "status": "PASS_SAVED_LAUNCHER_RECORD",
                "case_id": receipt["case_id"],
                "count": receipt["count"],
                "generation_and_audit": "PASS",
                "producer_rerun": "NOT_RUN",
                "external_calls": receipt["external_calls"],
                "estimated_spend_usd": receipt["estimated_spend_usd"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

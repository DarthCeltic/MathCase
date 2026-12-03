"""Capture normal and optimized k=6 operator-certificate outputs."""

from pathlib import Path
import hashlib
import json
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
PRODUCER = ROOT / "prove_cycle_chain_k6_operators.py"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(flags):
    completed = subprocess.run(
        [sys.executable, *flags, str(PRODUCER)],
        cwd=ROOT,
        capture_output=True,
    )
    if completed.returncode != 0:
        raise SystemExit(
            f"producer failed flags={flags!r} exit={completed.returncode} "
            f"stderr={completed.stderr!r}"
        )
    if completed.stderr:
        raise SystemExit(f"producer wrote stderr flags={flags!r}: {completed.stderr!r}")
    normalized = completed.stdout.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    json.loads(normalized)
    return normalized


def main():
    normal = run(["-B"])
    optimized = run(["-B", "-O"])
    if normal != optimized:
        raise SystemExit("normal and optimized producer outputs differ")
    (ROOT / "receipt.json").write_bytes(normal)
    (ROOT / "receipt-optimized.json").write_bytes(optimized)
    summary = {
        "schema": "mathcase-cycle-chain-k6-replay-v1",
        "status": "PASS_BYTE_IDENTICAL",
        "producer_sha256": digest(PRODUCER.read_bytes()),
        "normal_sha256": digest(normal),
        "optimized_sha256": digest(optimized),
        "normal_bytes": len(normal),
        "optimized_bytes": len(optimized),
    }
    (ROOT / "replay-summary.json").write_bytes((json.dumps(summary, indent=2) + "\n").encode("utf-8"))
    print(json.dumps(summary, separators=(",", ":")))


if __name__ == "__main__":
    main()

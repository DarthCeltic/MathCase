"""Fail-closed verifier for the CAP=30 proof-candidate receipt."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import audit_cap30_complete as audit


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", type=Path, required=True)
    args = parser.parse_args()
    expected = (json.dumps(audit.build_result(), indent=2, sort_keys=True) + "\n").encode("utf-8")
    try:
        actual = args.verify.read_bytes().replace(b"\r\n", b"\n")
    except OSError as error:
        raise SystemExit(f"VERIFY_FAILED: {error}")
    if actual != expected:
        raise SystemExit(
            f"VERIFY_FAILED: receipt mismatch expected={hashlib.sha256(expected).hexdigest()} "
            f"actual={hashlib.sha256(actual).hexdigest()}"
        )
    print("PASS_CAP30_RECEIPT", args.verify.name, hashlib.sha256(actual).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

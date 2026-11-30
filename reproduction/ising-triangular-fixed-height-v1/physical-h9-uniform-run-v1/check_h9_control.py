"""Fail-closed checker for the completed h=9 C=20 control row."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

EXPECTED = {"h": 9, "C": 20, "B40": 18720, "B42": 331920, "B44": 4168440}


def verify(path: Path) -> dict:
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if rows != [EXPECTED]:
        raise ValueError(f"unexpected rows: {rows!r}")
    margin = EXPECTED["B40"] * EXPECTED["B44"] - EXPECTED["B42"] ** 2
    return {
        "schema": "mathcase.ising.h9.control.v1",
        "status": "PASS_EXACT_FINITE_CONTROL",
        "row": EXPECTED,
        "margin": margin,
        "rows_sha256": hashlib.sha256(raw).hexdigest(),
        "scope": "one physical h=9 half-filled triangular torus at C=20; cuts 40,42,44",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("rows", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        receipt = verify(args.rows)
        if args.verify is not None:
            saved = json.loads(args.verify.read_bytes())
            if saved != receipt:
                raise ValueError("saved receipt differs from exact recomputation")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 1
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

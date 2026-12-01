#!/usr/bin/env python3
"""Fail-closed verifier for the small H_2396 arithmetic gate."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fail(message):
    raise SystemExit("VERIFY_FAILED: " + message)


def main():
    path = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else HERE / "result.json"
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"load: {exc}")
    checks = {
        "schema": "mathcase-hadamard-2396-legendre-gate-v1",
        "status": "LEGENDRE_1197_EVEN_MULTIPLIER_ARITHMETIC_GATE_PASS",
        "order": 2396,
        "factorization": "2396=4*599; 1197=9*7*19",
        "prime": 599,
        "prime_mod_4": 3,
        "tested_equation": "x^2+y^2=599",
    }
    for k, v in checks.items():
        if d.get(k) != v:
            fail(k)
    if d.get("integer_solutions") != []:
        fail("integer solutions")
    if d.get("scope", "").startswith("Arithmetic premise only;") is False:
        fail("scope")
    print("VERIFIED_2396_LEGENDRE_ARITHMETIC_GATE")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Dependency-free exact sign audit for the released CAP30 formulas."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


FORMULAS = {
    "B26": (160, 576),
    "B28": (4, 576, 504),
    "B30": (32, 2188, -3928),
}


def b26(c: int) -> int:
    return 160 * c * c + 576 * c


def b28(c: int) -> int:
    return 4 * c**3 + 576 * c**2 + 504 * c


def b30(c: int, damage: bool = False) -> int:
    c2 = 2189 if damage else 2188
    return 32 * c**3 + c2 * c**2 - 3928 * c


def margin(c: int, damage: bool = False) -> int:
    return b26(c) * b30(c, damage) - b28(c) ** 2


def q(c: int) -> int:
    # Exact expansion: D28(C) = -16*C^2*q(C).
    return c**4 - 32 * c**3 - 2044 * c**2 - 3200 * c + 157284


def q_prime(c: int) -> int:
    return 4 * c**3 - 96 * c**2 - 4088 * c - 3200


def q_second(c: int) -> int:
    return 12 * c**2 - 192 * c - 4088


def write_exclusive(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, indent=2, sort_keys=True)
        handle.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--damage", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    expected_boundaries = {"C64": 2040266752, "C66": -56961425664}
    actual = {
        "schema": "mathcase-ising-d28-sign-audit-v1",
        "scope": "algebra-only consequence of the released CAP30 formulas; no board enumeration",
        "damaged": args.damage,
        "formula_coefficients": FORMULAS,
        "finite_even_10_64": {str(c): margin(c, args.damage) for c in range(10, 65, 2)},
        "boundary": {"C64": margin(64, args.damage), "C66": margin(66, args.damage)},
        "q_values": {"q66": q(66), "q_prime_66": q_prime(66), "q_second_66": q_second(66)},
    }
    if args.damage:
        detected = actual["boundary"] != expected_boundaries
        actual["status"] = "REJECTED_DAMAGED_FORMULA" if detected else "DAMAGE_NOT_DETECTED"
        print(json.dumps(actual, indent=2, sort_keys=True))
        if args.output:
            write_exclusive(args.output, actual)
        return 1 if detected else 2

    finite_ok = all(actual["finite_even_10_64"][str(c)] > 0 for c in range(10, 65, 2))
    factor_ok = all(margin(c) == -16 * c * c * q(c) for c in range(10, 67, 2))
    tail_ok = q(66) > 0 and q_prime(66) > 0 and q_second(66) > 0
    boundaries_ok = actual["boundary"] == expected_boundaries
    actual["status"] = "PASS_EXACT_D28_SIGN" if finite_ok and factor_ok and tail_ok and boundaries_ok else "FAIL"
    actual["proof_checks"] = {
        "finite_even_10_64_positive": finite_ok,
        "q_factor_identity": factor_ok,
        "tail_monotone_from_66": tail_ok,
        "published_boundaries": boundaries_ok,
    }
    print(json.dumps(actual, indent=2, sort_keys=True))
    if args.output:
        write_exclusive(args.output, actual)
    return 0 if actual["status"] == "PASS_EXACT_D28_SIGN" and all(actual["proof_checks"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

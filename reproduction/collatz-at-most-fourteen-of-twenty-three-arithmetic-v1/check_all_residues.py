#!/usr/bin/env python3
"""Vectorized exact control over every residue modulo 2^23."""
from __future__ import annotations

import json
import math

import numpy as np


MODULUS = 1 << 23
STEPS = 23
CUTOFF = 14
MULTIPLIERS = (0, 1, 2)
SAFE_LIMIT = 1 << 62


def _check_range(values: np.ndarray, label: str) -> int:
    maximum = int(values.max())
    if maximum >= SAFE_LIMIT:
        raise OverflowError(f"{label} exceeded signed safety bound: {maximum}")
    return maximum


def accelerated_profile(starts: np.ndarray) -> tuple[np.ndarray, int]:
    accelerated = starts.copy()
    odd_count = np.zeros(MODULUS, dtype=np.int16)
    maximum = _check_range(accelerated, "accelerated input")
    for _ in range(STEPS):
        odd = (accelerated & 1) == 1
        odd_count += odd
        accelerated = np.where(odd, (3 * accelerated + 1) // 2, accelerated // 2)
        maximum = max(maximum, _check_range(accelerated, "accelerated state"))
    return odd_count, maximum


def ordinary_failures(starts: np.ndarray, odd_count: np.ndarray) -> tuple[np.ndarray, int]:
    qualifying = odd_count <= CUTOFF
    ordinary = starts.copy()
    endpoint = np.zeros(MODULUS, dtype=np.int64)
    maximum = _check_range(ordinary, "ordinary input")
    for step in range(STEPS + CUTOFF + 1):
        if step >= STEPS:
            select = qualifying & (odd_count == step - STEPS)
            endpoint[select] = ordinary[select]
        if step < STEPS + CUTOFF:
            odd = (ordinary & 1) == 1
            ordinary = np.where(odd, 3 * ordinary + 1, ordinary // 2)
            maximum = max(maximum, _check_range(ordinary, "ordinary state"))
    return np.flatnonzero(qualifying & (endpoint >= starts)), maximum


def main() -> None:
    residues = np.arange(MODULUS, dtype=np.int64)
    base = residues.copy()
    base[:3] += MODULUS

    odd_count, first_max_accelerated = accelerated_profile(base)
    qualifying_count = int((odd_count <= CUTOFF).sum())
    expected_count = sum(math.comb(STEPS, h) for h in range(CUTOFF + 1))
    if qualifying_count != expected_count:
        raise SystemExit("binomial residue count mismatch")

    shifted_parity_matches = []
    max_accelerated_values = [first_max_accelerated]
    for multiplier in (1, 2):
        shifted_count, maximum = accelerated_profile(base + multiplier * MODULUS)
        shifted_parity_matches.append(bool(np.array_equal(odd_count, shifted_count)))
        max_accelerated_values.append(maximum)
    if not all(shifted_parity_matches):
        raise SystemExit("parity-word mismatch after a modulus shift")

    all_failures = []
    max_ordinary_values = []
    for multiplier in MULTIPLIERS:
        failures, maximum = ordinary_failures(base + multiplier * MODULUS, odd_count)
        all_failures.append(failures)
        max_ordinary_values.append(maximum)
    if any(len(failures) for failures in all_failures):
        failures = next(failures for failures in all_failures if len(failures))
        raise SystemExit(json.dumps({
            "status": "FAIL_COUNTEREXAMPLE",
            "failure_residue_indices": [int(i) for i in failures[:5]],
        }, sort_keys=True))

    print(json.dumps({
        "status": "PASS_ALL_RESIDUES_VECTOR_CONTROL",
        "modulus": MODULUS,
        "qualifying_residues": qualifying_count,
        "expected_binomial_count": expected_count,
        "counterexamples": [],
        "checked_progression_multipliers": list(MULTIPLIERS),
        "shifted_parity_matches": shifted_parity_matches,
        "max_accelerated_values": max_accelerated_values,
        "max_ordinary_values": max_ordinary_values,
        "scope": "Finite exact vector control over three representatives of every residue modulo 2^23; no Lean theorem or convergence claim.",
    }, sort_keys=True))


if __name__ == "__main__":
    main()

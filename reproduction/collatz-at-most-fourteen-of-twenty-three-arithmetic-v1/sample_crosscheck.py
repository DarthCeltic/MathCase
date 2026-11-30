"""Scalar cross-check on deterministic representatives of the 14-of-23 scan."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


MODULUS = 1 << 23
STEPS = 23
CUTOFF = 14


def accelerated_step(n: int) -> int:
    return (3 * n + 1) // 2 if n & 1 else n // 2


def ordinary_step(n: int) -> int:
    return 3 * n + 1 if n & 1 else n // 2


def word(n: int) -> tuple[int, ...]:
    bits = []
    for _ in range(STEPS):
        bits.append(n & 1)
        n = accelerated_step(n)
    return tuple(bits)


def endpoint(n: int, steps: int) -> int:
    for _ in range(steps):
        n = ordinary_step(n)
    return n


def main() -> None:
    residues = {0, 1, 2, MODULUS - 1, MODULUS // 2}
    residues.update(range(0, MODULUS, 997))
    residues.update((MODULUS - 1 - i) % MODULUS for i in range(0, 5000, 997))
    ordered = sorted(residues)
    checked = qualifying = 0
    failures = []
    shifted_mismatches = 0
    for index, r in enumerate(ordered):
        base = (r + MODULUS) if r < 3 else r
        starts = [base + multiplier * MODULUS for multiplier in (0, 1, 2)]
        words = [word(n) for n in starts]
        if not (words[0] == words[1] == words[2]):
            shifted_mismatches += 1
        for n, bits in zip(starts, words):
            h = sum(bits)
            checked += 1
            if h <= CUTOFF:
                qualifying += 1
                end = endpoint(n, STEPS + h)
                if end >= n:
                    failures.append({"n": n, "h": h, "endpoint": end})
    if shifted_mismatches or failures:
        raise SystemExit(json.dumps({"shifted_mismatches": shifted_mismatches, "failures": failures[:5]}))
    print(json.dumps({
        "status": "PASS_SCALAR_SAMPLE_CROSSCHECK",
        "sampled_residues": len(residues),
        "checked_representatives": checked,
        "qualifying_representatives": qualifying,
        "shifted_parity_mismatches": shifted_mismatches,
        "endpoint_failures": failures,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }, sort_keys=True))


if __name__ == "__main__":
    main()

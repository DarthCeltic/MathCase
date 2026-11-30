#!/usr/bin/env python3
"""Independent fail-closed verifier for the bounded Beatty-family screen."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

N = 3704
PERIODS = (3, 5, 7, 11, 13, 17, 19, 23)


def color_word(p: int, q: int, s: int, t: int) -> bytes:
    values = []
    for x in range(N):
        left = (x + s) // p
        right = (x + t) // q
        values.append((left + right) & 1)
    return bytes(values)


def has_seven_ap(word: bytes) -> tuple[int, int, int] | None:
    max_d = (N - 1) // 6
    for d in range(1, max_d + 1):
        limit = N - 6 * d
        for a in range(limit):
            value = word[a]
            same = True
            for j in range(1, 7):
                if word[a + j * d] != value:
                    same = False
                    break
            if same:
                return a, d, value
    return None


def expected_counts() -> tuple[int, int, list[dict[str, int]]]:
    total = 0
    words: set[bytes] = set()
    examples: list[dict[str, int]] = []
    for p in PERIODS:
        for q in PERIODS:
            for s in range(p):
                for t in range(q):
                    total += 1
                    word = color_word(p, q, s, t)
                    words.add(word)
                    conflict = has_seven_ap(word)
                    if conflict is None:
                        raise ValueError(f"unrejected candidate p={p},q={q},s={s},t={t}")
                    if len(examples) < 12:
                        a, d, color = conflict
                        examples.append({"a": a, "d": d, "color": color, "p": p, "q": q, "s": s, "t": t})
    return total, len(words), examples


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path, default=Path("result.json"), nargs="?")
    args = parser.parse_args()
    source_sha = hashlib.sha256(Path("search.py").read_bytes()).hexdigest()
    saved = json.loads(args.receipt.read_text(encoding="utf-8"))
    if saved.get("source_sha256") != source_sha:
        print("FAIL source hash")
        return 1
    total, distinct, examples = expected_counts()
    expected = {
        "status": "PASS_EXHAUSTED_NO_WITNESS",
        "N": N,
        "periods": list(PERIODS),
        "parameter_scope": "all ordered (p,q) in the listed periods and all phases 0<=s<p, 0<=t<q",
        "candidate_tuples_checked": total,
        "distinct_colorings_checked": distinct,
        "first_conflicts": examples,
        "witness": None,
        "scope": "Finite construction-family screen only; no W(2,7) upper bound or impossibility claim.",
    }
    def matches(candidate: dict) -> bool:
        return all(candidate.get(key) == value for key, value in expected.items())

    for key, value in expected.items():
        if saved.get(key) != value:
            print(f"FAIL {key}: expected {value!r}, got {saved.get(key)!r}")
            return 1
    damaged = dict(saved)
    damaged["distinct_colorings_checked"] = distinct + 1
    if matches(damaged):
        print("FAIL damaged input accepted")
        return 1
    print(json.dumps({"status": "PASS_INDEPENDENT_EXACT_SCREEN", "candidates": total, "distinct": distinct, "damaged_control": "REJECTED"}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


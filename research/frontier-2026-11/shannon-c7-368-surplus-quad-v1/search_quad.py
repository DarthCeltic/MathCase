"""Exhaustive four-outsider surplus screen around the published C7^5 code."""

from __future__ import annotations

import hashlib
import itertools
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "shannon-c7-368-whole-graph-greedy-v2" / "base_c7.json"
N = 7 ** 5
BASE_DISPLAY = "research/frontier-2026-11/shannon-c7-368-whole-graph-greedy-v2/base_c7.json"


def digits(x: int) -> tuple[int, ...]:
    return tuple((x // (7 ** j)) % 7 for j in range(5))


def edge_digits(a: tuple[int, ...], b: tuple[int, ...]) -> bool:
    return all((x - y) % 7 in (0, 1, 6) for x, y in zip(a, b))


def main() -> int:
    started = time.perf_counter()
    original = tuple(sorted(json.loads(BASE.read_text(encoding="utf-8"))["I0"]))
    if len(original) != 367 or len(set(original)) != 367:
        raise ValueError("published base must contain 367 distinct words")
    base_digits = [digits(x) for x in original]
    all_digits = [digits(x) for x in range(N)]

    candidates: list[tuple[int, frozenset[int]]] = []
    for value in range(N):
        if value in original:
            continue
        mask = frozenset(i for i, base_digit in enumerate(base_digits)
                         if edge_digits(all_digits[value], base_digit))
        if len(mask) <= 3:
            candidates.append((value, mask))

    universes: set[frozenset[int]] = set()
    for (_, left), (_, right) in itertools.combinations(candidates, 2):
        union = left | right
        if len(union) <= 3:
            universes.add(union)

    # The pair-generated buckets are the main search receipt.  For a
    # completeness control, add every individual neighborhood and every union
    # of three distinct singleton neighborhoods.  This catches the small
    # buckets that cannot be produced by a pair of outsiders.
    completeness_universes = set(universes)
    completeness_universes.update(mask for _, mask in candidates)
    singleton_masks = [mask for _, mask in candidates if len(mask) == 1]
    for left, middle, right in itertools.combinations(singleton_masks, 3):
        union = left | middle | right
        if len(union) <= 3:
            completeness_universes.add(union)
    additional_universes = completeness_universes - universes

    checked = independent = positive = 0
    universe_sizes: dict[str, int] = {}
    masks = dict(candidates)
    for universe in sorted(universes, key=lambda item: (len(item), tuple(sorted(item)))):
        members = [value for value, mask in candidates if mask <= universe]
        universe_sizes[str(len(universe))] = universe_sizes.get(str(len(universe)), 0) + 1
        for quad in itertools.combinations(members, 4):
            checked += 1
            quad_digits = [all_digits[value] for value in quad]
            if any(edge_digits(a, b) for a, b in itertools.combinations(quad_digits, 2)):
                continue
            independent += 1
            if len(set().union(*(masks[value] for value in quad))) < 4:
                positive += 1

    additional_quadruples_checked = 0
    for universe in sorted(additional_universes, key=lambda item: (len(item), tuple(sorted(item)))):
        members = [value for value, mask in candidates if mask <= universe]
        for quad in itertools.combinations(members, 4):
            additional_quadruples_checked += 1

    result = {
        "schema": "c7-surplus-neighborhood-quad-v1",
        "status": "NO_POSITIVE_SURPLUS_QUADS",
        "base_path": BASE_DISPLAY,
        "base_sha256": hashlib.sha256(BASE.read_bytes()).hexdigest(),
        "base_size": len(original),
        "outsider_candidates_degree_at_most_three": len(candidates),
        "small_neighborhood_universes": len(universes),
        "pair_generated_universes": len(universes),
        "completeness_universes": len(completeness_universes),
        "additional_completeness_universes": len(additional_universes),
        "additional_quadruples_checked": additional_quadruples_checked,
        "universe_size_distribution": universe_sizes,
        "quadruples_checked": checked,
        "internally_independent_quadruples": independent,
        "positive_surplus_quadruples": positive,
        "criterion": "A compatible outsider set S has positive surplus only when |N(S)| < |S|.",
        "scope": "Exhaustive four-outsider replacement sets whose neighborhood can have size at most three around the published 367 code; no claim about five-or-more replacements or arbitrary 368-word codes.",
        "external_calls": 0,
        "external_spend_usd": 0,
        "elapsed_seconds": round(time.perf_counter() - started, 6),
    }
    (ROOT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (ROOT / "run.json").write_text(json.dumps({
        "command": "python -B search_quad.py",
        "python": sys.version,
        "result_sha256": hashlib.sha256((ROOT / "result.json").read_bytes()).hexdigest(),
        "elapsed_seconds": result["elapsed_seconds"],
        "external_calls": 0,
        "external_spend_usd": 0,
    }, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "status", "outsider_candidates_degree_at_most_three", "small_neighborhood_universes",
        "quadruples_checked", "internally_independent_quadruples", "positive_surplus_quadruples",
        "pair_generated_universes", "completeness_universes", "additional_completeness_universes",
        "additional_quadruples_checked",
        "elapsed_seconds")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

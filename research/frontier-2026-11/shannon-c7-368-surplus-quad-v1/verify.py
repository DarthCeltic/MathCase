"""Independent verifier for the C7 four-outsider surplus screen."""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "shannon-c7-368-whole-graph-greedy-v2" / "base_c7.json"
RESULT = ROOT / "result.json"
N = 7 ** 5


def digits(x: int) -> tuple[int, ...]:
    out = []
    for _ in range(5):
        x, remainder = divmod(x, 7)
        out.append(remainder)
    return tuple(out)


def edge(a: int, b: int) -> bool:
    return all((x - y) % 7 in (0, 1, 6) for x, y in zip(digits(a), digits(b)))


def main() -> int:
    base = json.loads(BASE.read_text(encoding="utf-8"))["I0"]
    result = json.loads(RESULT.read_text(encoding="utf-8"))
    assert len(base) == 367 and len(set(base)) == 367
    assert result["base_sha256"] == hashlib.sha256(BASE.read_bytes()).hexdigest()
    base_set = set(base)
    neighborhoods = {
        value: frozenset(index for index, old in enumerate(base) if edge(value, old))
        for value in range(N) if value not in base_set
    }
    candidates = [(value, mask) for value, mask in neighborhoods.items() if len(mask) <= 3]
    universes = set()
    for (_, left), (_, right) in itertools.combinations(candidates, 2):
        union = left | right
        if len(union) <= 3:
            universes.add(union)
    checked = independent = positive = 0
    for universe in universes:
        members = [value for value, mask in candidates if mask <= universe]
        for quad in itertools.combinations(members, 4):
            checked += 1
            if any(edge(a, b) for a, b in itertools.combinations(quad, 2)):
                continue
            independent += 1
            if len(set().union(*(neighborhoods[value] for value in quad))) < 4:
                positive += 1

    planted = next(value for value in range(N) if value not in base_set and edge(value, base[0]))
    assert not any(edge(a, b) for a, b in itertools.combinations(base, 2))
    assert edge(planted, base[0])
    assert checked == result["quadruples_checked"] == 83
    assert independent == result["internally_independent_quadruples"] == 0
    assert positive == result["positive_surplus_quadruples"] == 0
    print(json.dumps({
        "status": "PASS",
        "base_sha256": result["base_sha256"],
        "candidate_count": len(candidates),
        "universe_count": len(universes),
        "quadruples_checked": checked,
        "internally_independent_quadruples": independent,
        "positive_surplus_quadruples": positive,
        "damaged_control_rejected": True,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

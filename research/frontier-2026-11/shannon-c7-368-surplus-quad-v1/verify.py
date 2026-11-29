"""Independent verifier for the C7 four-outsider surplus screen."""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "shannon-c7-368-whole-graph-greedy-v2" / "base_c7.json"
RESULT = ROOT / "result.json"
RUN = ROOT / "run.json"
MANIFEST = ROOT / "SHA256SUMS"
N = 7 ** 5


def digits(x: int) -> tuple[int, ...]:
    out = []
    for _ in range(5):
        x, remainder = divmod(x, 7)
        out.append(remainder)
    return tuple(out)


def edge(a: int, b: int) -> bool:
    return all((x - y) % 7 in (0, 1, 6) for x, y in zip(digits(a), digits(b)))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition: bool, message: str) -> None:
    """Fail closed even when Python is invoked with -O."""
    if not condition:
        raise RuntimeError(message)


def check_bindings() -> None:
    """Refuse a checkout whose receipts no longer bind the checked bytes."""
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, relative = line.split("  ", 1)
        path = ROOT / relative
        require(path.is_file(), f"manifest member missing: {relative}")
        require(sha256(path) == expected, f"manifest hash mismatch: {relative}")
    run = json.loads(RUN.read_text(encoding="utf-8"))
    require(run.get("result_sha256") == sha256(RESULT), "run/result hash binding mismatch")


def main() -> int:
    check_bindings()
    base = json.loads(BASE.read_text(encoding="utf-8"))["I0"]
    result = json.loads(RESULT.read_text(encoding="utf-8"))
    require(len(base) == 367 and len(set(base)) == 367, "published base must contain 367 distinct words")
    require(result["base_sha256"] == hashlib.sha256(BASE.read_bytes()).hexdigest(), "base hash mismatch")
    base_set = set(base)
    neighborhoods = {
        value: frozenset(index for index, old in enumerate(base) if edge(value, old))
        for value in range(N) if value not in base_set
    }
    candidates = [(value, mask) for value, mask in neighborhoods.items() if len(mask) <= 3]
    pair_universes = set()
    for (_, left), (_, right) in itertools.combinations(candidates, 2):
        union = left | right
        if len(union) <= 3:
            pair_universes.add(union)
    completeness_universes = set(pair_universes)
    completeness_universes.update(mask for _, mask in candidates)
    singleton_masks = [mask for _, mask in candidates if len(mask) == 1]
    for left, middle, right in itertools.combinations(singleton_masks, 3):
        union = left | middle | right
        if len(union) <= 3:
            completeness_universes.add(union)
    additional_universes = completeness_universes - pair_universes

    def scan(universes):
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
        return checked, independent, positive

    checked, independent, positive = scan(pair_universes)
    additional_checked, additional_independent, additional_positive = scan(additional_universes)

    planted = next(value for value in range(N) if value not in base_set and edge(value, base[0]))
    require(not any(edge(a, b) for a, b in itertools.combinations(base, 2)), "published base is not independent")
    require(edge(planted, base[0]), "damaged outsider control was not adjacent")
    require(len(pair_universes) == result["pair_generated_universes"] == 2715, "pair-bucket count mismatch")
    require(len(completeness_universes) == result["completeness_universes"] == 4104, "completeness bucket count mismatch")
    require(len(additional_universes) == result["additional_completeness_universes"] == 1389, "additional bucket count mismatch")
    require(additional_checked == result["additional_quadruples_checked"] == 0, "extra buckets contain a quadruple")
    require(additional_independent == additional_positive == 0, "extra bucket control found a positive set")
    require(checked == result["quadruples_checked"] == 83, "quadruple count mismatch")
    require(independent == result["internally_independent_quadruples"] == 0, "independent quadruple found")
    require(positive == result["positive_surplus_quadruples"] == 0, "positive surplus found")
    print(json.dumps({
        "status": "PASS",
        "base_sha256": result["base_sha256"],
        "candidate_count": len(candidates),
        "pair_generated_universes": len(pair_universes),
        "completeness_universes": len(completeness_universes),
        "additional_completeness_universes": len(additional_universes),
        "additional_quadruples_checked": additional_checked,
        "quadruples_checked": checked,
        "internally_independent_quadruples": independent,
        "positive_surplus_quadruples": positive,
        "damaged_control_rejected": True,
    }, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc)}, indent=2))
        raise SystemExit(1)

"""Bind the all-root C++ result to two nonoverlapping sets of completed Python roots."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

BASE_SHA = "2395d9ce16e068010a5f2a57f3fbfec5a607fa9272b02afd6c9e4a95fc70016b"
DEGREES = [8, 254, 1505, 3039]
ROOTS = set(range(367))
FIELDS = ("connected_unions", "degree_four_unions", "pools_of_at_least_eight")


def fail(message):
    raise ValueError(message)


def nonnegative(value):
    return type(value) is int and value >= 0


def validate(base, physical, initial, closure):
    inputs = {path.name: sha256(path.read_bytes()).hexdigest()
              for path in (base, physical, initial, closure)}
    if inputs[base.name] != BASE_SHA:
        fail("base digest mismatch")
    base_size = len(json.loads(base.read_bytes())["I0"])
    if base_size != 367:
        fail("base size differs")

    parsed = [json.loads(line) for line in physical.read_bytes().splitlines()]
    if len(parsed) != 369:
        fail("expected the header, 367 root rows, and the final total")
    header, *rows, summary = parsed
    if (header.get("eligible_by_degree") != DEGREES or
            header.get("requested_prefix") != 367 or
            header.get("positive_control") is not True or
            summary.get("status") != "EXHAUSTED_ALL_ROOTS_NO_GAIN"):
        fail("C++ scope or positive-control mismatch")
    raw = {}
    for root, row in enumerate(rows):
        values = [row.get(name) for name in FIELDS]
        if (row.get("root") != root or not all(map(nonnegative, values))
                or not values[2] <= values[1] <= values[0]):
            fail(f"invalid C++ root row {root}")
        raw[root] = values[:2]

    totals = {name: sum(row[name] for row in rows) for name in FIELDS}
    if summary != {"status": "EXHAUSTED_ALL_ROOTS_NO_GAIN", "roots": 367, **totals}:
        fail("C++ aggregate differs from the 367 rows")

    def load_python(path):
        d = json.loads(path.read_bytes())
        if (d.get("source_sha256") != BASE_SHA or d.get("candidate") is not None or
                (d.get("mask_cap"), d.get("union_cap"), d.get("target"),
                 d.get("required_selected_degree")) != (4, 7, 8, 4)):
            fail("Python search scope mismatch")
        if d.get("eligible_masks_by_size") != dict(zip(map(str, range(1, 5)), DEGREES)):
            fail("distinct outsider degree counts differ")
        planned = d["roots_requested"]
        actual = {int(key): row for key, row in d["root_status"].items()}
        if len(planned) != len(actual) or set(planned) != set(actual) or not set(planned) <= ROOTS:
            fail("Python root list is incomplete or inconsistent")
        counters = Counter(row["status"] for row in actual.values())
        if set(counters) - {"EXHAUSTED", "TIMEOUT"}:
            fail("unexpected Python root status")
        finished = {root: row for root, row in actual.items() if row["status"] == "EXHAUSTED"}
        unfinished = set(actual) - set(finished)
        return finished, unfinished

    first, pending = load_python(initial)
    second, still_pending = load_python(closure)
    if set(first) | pending != ROOTS or set(second) != pending or still_pending:
        fail("completed Python roots do not cover the exact four timeouts")
    for root, row in {**first, **second}.items():
        if [row.get("unions"), row.get("degree4_unions")] != raw[root] or row.get("pools") != raw[root][1]:
            fail(f"C++ and Python disagree at root {root}")

    return {
        "status": "PASS_EXACT_FOUR_CONFLICT_ROOT_COMPARISON",
        "scope": "Pinned 367-word seed, seven connected removals, eight compatible additions with at least one degree-four outsider and no outsider above degree four.",
        "input_sha256": inputs,
        "first_python_roots": len(first),
        "continued_python_roots": sorted(second),
        "compared_roots": len(raw),
        "eligible_by_degree": DEGREES,
        **totals,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("physical", type=Path)
    parser.add_argument("initial", type=Path)
    parser.add_argument("closure", type=Path)
    args = parser.parse_args()
    try:
        result = validate(args.base, args.physical, args.initial, args.closure)
    except (OSError, TypeError, KeyError, ValueError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")
    sys.stdout.buffer.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()

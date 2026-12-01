"""Bounded rooted C7 search with seven deleted words and degree-four additions.

This is intentionally a different class from the exhausted mask<=3 search:
the selected eight outsiders must include at least one outsider whose exact
base conflict mask has size four.  The union of the selected masks is rooted
at its smallest deleted-word index and has size seven.  A timeout is retained
as UNKNOWN rather than interpreted as an exclusion.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import time
from collections import defaultdict
from pathlib import Path

SOURCE_SHA = "2395d9ce16e068010a5f2a57f3fbfec5a607fa9272b02afd6c9e4a95fc70016b"
SIDE = 7
PLACE = tuple(SIDE ** j for j in range(5))
MASK_CAP = 4
UNION_CAP = 7
TARGET = 8
REQUIRE_DEGREE = 4


def positions(mask: int):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def min_position(mask: int) -> int:
    return (mask & -mask).bit_length() - 1


def coords(word: int):
    return tuple((word // p) % SIDE for p in PLACE)


def conflict(a, b) -> bool:
    return a != b and all((x - y) % SIDE in (0, 1, SIDE - 1) for x, y in zip(a, b))


def load(source: Path):
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("published source digest mismatch")
    base = json.loads(raw)["I0"]
    old = sorted(base)
    if len(old) != 367 or len(set(old)) != 367:
        raise ValueError("expected 367 distinct words")
    old_coords = [coords(w) for w in old]
    if any(conflict(old_coords[i], old_coords[j]) for i, j in itertools.combinations(range(len(old)), 2)):
        raise ValueError("published base contains a conflict")
    word_masks = {}
    base_set = set(old)
    for word, d in enumerate(old_coords):
        for shifts in itertools.product((-1, 0, 1), repeat=5):
            if not any(shifts):
                continue
            outsider = sum(((v + s) % SIDE) * p for v, s, p in zip(d, shifts, PLACE))
            if outsider in base_set:
                raise ValueError("base neighbor collision")
            outsider_coords = coords(outsider)
            mask = 0
            for j, old_d in enumerate(old_coords):
                if conflict(outsider_coords, old_d):
                    mask |= 1 << j
            if mask:
                word_masks[outsider] = mask
    groups = defaultdict(list)
    sizes = defaultdict(int)
    for outsider, mask in word_masks.items():
        sizes[mask.bit_count()] += 1
        if mask.bit_count() <= MASK_CAP:
            groups[mask].append(outsider)
    normalized = {mask: tuple(sorted(set(words))) for mask, words in groups.items()}
    outsiders = {word for words in normalized.values() for word in words}
    return old, normalized, dict(sorted(sizes.items())), outsiders


def root_unions(groups, root: int):
    incident = defaultdict(list)
    for mask in groups:
        for bit in positions(mask):
            incident[bit].append(mask)
    starts = [mask for mask in groups if min_position(mask) == root]
    seen = set(starts)
    pending = list(starts)
    while pending:
        current = pending.pop()
        if current.bit_count() == UNION_CAP:
            yield current
            continue
        for bit in positions(current):
            for edge in incident[bit]:
                joined = current | edge
                if joined == current or joined.bit_count() > UNION_CAP:
                    continue
                if min_position(joined) != root or joined in seen:
                    continue
                seen.add(joined)
                pending.append(joined)


def has_degree4_submask(union: int, groups) -> bool:
    sub = union
    while sub:
        if sub.bit_count() == REQUIRE_DEGREE and sub in groups:
            return True
        sub = (sub - 1) & union
    return False


def pool_for(union: int, groups):
    pool = []
    sub = union
    while sub:
        words = groups.get(sub)
        if words:
            pool.extend((word, sub.bit_count()) for word in words)
        sub = (sub - 1) & union
    return sorted(set(pool))


def find_eight(pool):
    chosen = []
    coords_pool = [(word, degree, coords(word)) for word, degree in pool]

    def dfs(start: int, has_degree4: bool):
        need = TARGET - len(chosen)
        if need == 0:
            return tuple(chosen) if has_degree4 else None
        if len(coords_pool) - start < need:
            return None
        for i in range(start, len(coords_pool) - need + 1):
            word, degree, d = coords_pool[i]
            if all(not conflict(d, prior[2]) for prior in chosen):
                chosen.append((word, degree, d))
                hit = dfs(i + 1, has_degree4 or degree == REQUIRE_DEGREE)
                if hit is not None:
                    return hit
                chosen.pop()
        return None

    return dfs(0, False)


def direct_check(old, hit, removed):
    added = [word for word, _, _ in hit]
    final = sorted((set(old) - set(removed)) | set(added))
    if len(final) < 368 or len(set(final)) != len(final):
        return False
    final_coords = [coords(w) for w in final]
    return not any(conflict(final_coords[i], final_coords[j])
                   for i, j in itertools.combinations(range(len(final_coords)), 2))


def recompute_totals(state):
    rows = state.get("root_status", {}).values()
    state["total_unions"] = sum(int(row.get("unions", 0)) for row in rows)
    state["total_pools"] = sum(int(row.get("pools", 0)) for row in state.get("root_status", {}).values())
    state["degree4_unions"] = sum(int(row.get("degree4_unions", 0)) for row in state.get("root_status", {}).values())


def run(source: Path, checkpoint: Path, seconds_per_root: float, roots):
    old, groups, sizes, outsiders = load(source)
    if roots is None:
        roots = list(range(367))
    if checkpoint.exists():
        state = json.loads(checkpoint.read_text(encoding="utf-8"))
    else:
        state = {"schema": "mathcase-c7-rooted-four-conflict-v1", "source_sha256": SOURCE_SHA,
                 "mask_cap": MASK_CAP, "union_cap": UNION_CAP, "target": TARGET,
                 "required_selected_degree": REQUIRE_DEGREE, "root_status": {},
                 "candidate": None, "total_unions": 0, "total_pools": 0,
                 "degree4_unions": 0, "roots_requested": list(roots), "started_at": time.time()}
    if state.get("schema") != "mathcase-c7-rooted-four-conflict-v1" or state.get("source_sha256") != SOURCE_SHA:
        raise ValueError("checkpoint schema/source mismatch")
    if state.get("roots_requested") != list(roots):
        raise ValueError("checkpoint root plan mismatch")
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    for root in roots:
        key = str(root)
        if state["root_status"].get(key, {}).get("status") == "EXHAUSTED":
            continue
        begin = time.perf_counter()
        unions = pools = degree4_unions = 0
        status = "EXHAUSTED"
        for union in root_unions(groups, root):
            unions += 1
            if time.perf_counter() - begin >= seconds_per_root:
                status = "TIMEOUT"
                break
            if not has_degree4_submask(union, groups):
                continue
            degree4_unions += 1
            pool = pool_for(union, groups)
            pools += 1
            if len(pool) < TARGET:
                continue
            hit = find_eight(pool)
            if hit is not None:
                removed = [old[i] for i in positions(union)]
                if not direct_check(old, hit, removed):
                    raise AssertionError("candidate failed direct full-code check")
                state["candidate"] = {"removed_old_words": removed,
                                       "added_outsiders": [word for word, _, _ in hit],
                                       "selected_degrees": [degree for _, degree, _ in hit],
                                       "full_code_size": len(old) - len(removed) + len(hit)}
                state["status"] = "VERIFIED_GAIN"
                status = "VERIFIED_GAIN"
                break
            if time.perf_counter() - begin >= seconds_per_root:
                status = "TIMEOUT"
                break
        state["root_status"][key] = {"status": status, "unions": unions, "degree4_unions": degree4_unions,
                                      "pools": pools, "elapsed_seconds": round(time.perf_counter() - begin, 6)}
        recompute_totals(state)
        checkpoint.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if status == "VERIFIED_GAIN":
            return state
    state["status"] = "EXHAUSTED_NO_DEGREE4_GAIN" if all(
        state["root_status"].get(str(r), {}).get("status") == "EXHAUSTED" for r in roots
    ) else "PARTIAL_UNKNOWN"
    state["eligible_outsiders"] = len(outsiders)
    state["eligible_masks_by_size"] = {str(k): v for k, v in sorted(sizes.items()) if k <= MASK_CAP}
    recompute_totals(state)
    checkpoint.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--checkpoint", type=Path, required=True)
    ap.add_argument("--seconds-per-root", type=float, default=30.0)
    ap.add_argument("--root", type=int, action="append", dest="roots")
    args = ap.parse_args()
    if args.roots is not None and any(not 0 <= r < 367 for r in args.roots):
        ap.error("roots must be 0..366")
    result = run(args.source, args.checkpoint, args.seconds_per_root, args.roots)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())

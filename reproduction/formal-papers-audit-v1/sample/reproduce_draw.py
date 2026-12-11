#!/usr/bin/env python3
"""Rebuild the sampling frame and both random draws, and compare them with the frozen sample files.

usage: python -I -B reproduction/formal-papers-audit-v1/sample/reproduce_draw.py

Steps (each prints one line; the exit status is 1 on any difference):
  1. apply key_rule.py to note_signals.jsonl: 674 of 2007 rows are tier "key";
  2. pool = the key rows whose id is not in top40_ids.txt, sorted: 634 ids, equal to pool_ids.txt, with the
     SHA-256 recorded in first-draw-40.json (computed over the ids joined by LF, without a final LF);
  3. first draw: random.Random(seed).sample(pool, 40) equals the 40 ids frozen in first-draw-40.json;
  4. second draw: rest = sorted(pool minus the first draw), 594 ids, with the SHA-256 recorded in second-draw-60.json;
     random.Random(seed).sample(rest, 60) equals the 60 ids frozen in second-draw-60.json; the two draws share no id.

The frame is a keyword selection of formal-papers notes made by us, so every rate computed from the draws is a rate
among notes the rule selects. Standard library only. random.Random.sample is stable across Python 3.11 and later.
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import key_rule  # noqa: E402

failed = 0


def check(ok: bool, text: str) -> None:
    global failed
    print(("ok   " if ok else "FAIL ") + text)
    if not ok:
        failed += 1


def digest(ids: list[str]) -> str:
    return hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()


def main() -> int:
    rows = key_rule.load(HERE / "note_signals.jsonl")
    keyed = [r["id"] for r in rows if key_rule.tier(r["key_signals"]) == "key"]
    check(len(rows) == 2007 and len(keyed) == 674 and all(key_rule.tier(r["key_signals"]) == r["tier"] for r in rows),
          f"the keyword rule selects {len(keyed)} of {len(rows)} notes and agrees with the recorded tier of every row")
    top = (HERE / "top40_ids.txt").read_text(encoding="utf-8").split()
    first = json.loads((HERE / "first-draw-40.json").read_text(encoding="utf-8"))
    second = json.loads((HERE / "second-draw-60.json").read_text(encoding="utf-8"))
    pool = sorted(i for i in keyed if i not in set(top))
    check(len(top) == 40 and len(pool) == 634, f"pool: {len(pool)} ids ({len(keyed)} selected minus the earlier list of {len(top)})")
    check(pool == (HERE / "pool_ids.txt").read_text(encoding="utf-8").split(), "pool equals pool_ids.txt")
    check(digest(pool) == first["pool_ids_sha256"], "pool SHA-256 equals the one recorded in first-draw-40.json")
    draw1 = random.Random(first["seed"]).sample(pool, first["selected_count"])
    check(draw1 == first["selected_ids"], f"first draw: seed {first['seed']}, {len(draw1)} ids equal the frozen list")
    rest = sorted(set(pool) - set(draw1))
    check(len(rest) == second["rest_size"] and digest(rest) == second["rest_ids_sha256"],
          f"remaining ids: {len(rest)}, SHA-256 equals the one recorded in second-draw-60.json")
    draw2 = random.Random(second["seed"]).sample(rest, second["selected_count"])
    check(draw2 == second["selected_ids"], f"second draw: seed {second['seed']}, {len(draw2)} ids equal the frozen list")
    check(not set(draw1) & set(draw2), "the two draws share no id")
    print("reproduce_draw: " + ("all checks pass" if not failed else f"{failed} check(s) failed"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

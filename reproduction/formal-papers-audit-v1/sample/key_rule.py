"""The keyword rule that selects the sampling frame, as code.

The sampling frame is ours. It is the set of formal-papers notes that a keyword classification of the
note text puts in tier "key". The classification has two stages:

The 2,007 flagged notes are the recorded output of an earlier keyword pass over the notes; that pass's script and the corpus snapshot it read were not kept.

  1. note text -> a list of signals per paper (false_as_stated, heading, irreparable, key_or_main_claim,
     yaml_divergences, case2, under_standing_hyps) plus four yes/no match fields. This stage was run by an
     earlier script whose source was not kept. Its output is recorded in note_signals.jsonl; this folder
     does not re-derive it from the notes.
  2. signals -> tier: this file. A paper is "key" when at least one of STRONG appears among its signals,
     otherwise "local". The signal under_standing_hyps alone never makes a paper "key".

The match fields alone do not decide the tier: 6 of the 9 combinations of their values occur in both tiers
(1,577 of the 2,007 rows, including all 1,333 "local" rows). The first stage (note text to signals) was run by a script that was not kept; its output is recorded in note_signals.jsonl and the second stage reproduces the 674 from it. A later re-implementation of the first step from the current READMEs, with wording rules fitted to the recorded output, marks 667 of the 674 as key and 24 others; three of the 674 notes are no longer in the repositories. Stage 2 reproduces the recorded tier of all 2,007 rows with no exception, and gives 674
"key" rows. Every rate in this folder is a rate among notes this rule selects, not among all notes.

Run `python -I -B key_rule.py` to check the 2,007 rows. Standard library only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

STRONG = ("false_as_stated", "heading", "irreparable", "key_or_main_claim", "yaml_divergences", "case2")


def tier(key_signals) -> str:
    return "key" if any(s in STRONG for s in key_signals) else "local"


def load(path: Path | None = None) -> list[dict]:
    path = path or Path(__file__).resolve().parent / "note_signals.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    rows = load()
    wrong = [r["id"] for r in rows if tier(r["key_signals"]) != r["tier"]]
    key = sum(1 for r in rows if tier(r["key_signals"]) == "key")
    print(f"rows {len(rows)}; tier key {key}; tier local {len(rows) - key}; rows where the rule differs from the record {len(wrong)}")
    if wrong or len(rows) != 2007 or key != 674:
        print("MISMATCH")
        return 1
    print("the rule reproduces 674 of 2007")
    return 0


if __name__ == "__main__":
    sys.exit(main())

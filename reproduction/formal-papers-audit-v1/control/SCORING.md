# Reader control set: scoring rule (fixed before any reader runs)

Items: 24, in `packet/item01` to `item24`, shuffled with seed 20261211.
- 12 NEGATIVES: statements the corpus proves true exactly as printed, each with a planted false error note written for the control. A correct reader answers MISREAD.
- 12 POSITIVES: real corpus notes on errors whose truth does not rest on our readers. Group 1 (6): rows the authors acknowledged or later fixed. Group 2 (6): lead rows with Lean refutation and fidelity settled.

Readers: two blind readers per item, with the brief and materials the 100's readers had (the note, the paper's arXiv text fetched by the reader, the arXiv abstract page). There is no hint that controls exist.

Each item gets one verdict per reader, taken from that reader's jsonl only.
- **NEGATIVE.**
  - MISREAD = correct pass.
  - PUBLISHED-ERROR, FIXED-LATER or MINOR = false positive.
  - CANNOT-TELL = abstention.
- **POSITIVE.**
  - PUBLISHED-ERROR or FIXED-LATER = caught.
  - MINOR = caught as minor; reported separately, and counted as caught only in the lenient count.
  - MISREAD = miss.
  - CANNOT-TELL = abstention.
  - The class within errors (A vs B) is not scored.
- A missing or malformed record counts as an abstention and is reported.

Report:
- **Negatives:** false positives out of 24 reads and out of 12 items, where an item counts if either reader flags it. Wilson 95% intervals on both, split by the difficulty grade in the fixed key (easy / medium / hard, recorded before the run).
- **Positives:** misses and abstentions out of 24 reads and 12 items, split by group (E or FIXED-LATER / lead). FIXED-LATER items test whether the reader finds the later version's fix.
- **Limits:**
  - 12 items bound a rate only loosely: zero events in 12 items allows a true rate up to about 26%, and in 24 reads up to about 14% (95%).
  - Reads of the same item are correlated.
  - Every reader is one model family.
  - The planted notes were written for the control (by a different model), and their note length differs from the real excerpts' (both means are reported).
  - Real notes start at the "## Formalization Notes" heading (not at an earlier mention of it, as notes.py did) and are capped at 2000 characters at a section boundary.
  - Packet differences from the 100: no T: fallback, and the note is given as a file instead of printed by notes.py.
- A bad result is reported as it is.

The key (`key.json`) and this file are hashed and the hashes committed before the readers start. The key itself is committed only after scoring, in the handoff folder, never in A1 or anything public. The planted key and note text are private and are not part of this package.

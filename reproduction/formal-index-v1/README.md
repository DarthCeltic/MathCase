# Formal index K1 fixture

This directory contains the eight-record offline fixture for the pinned
MathCase formal index. It is a test fixture, not a copy of the private dataset.
The source pin and the four complete-file SHA-256 values live in
`mathcase.connect.research_evidence`. The six `formal-papers:` records are
upstream metadata from Google DeepMind's Formal Papers corpus and keep
`replayed_by_mathcase: false`: MathCase did not compile upstream work. The two
`mathcase:` records preserve their existing MathCase inventory metadata,
including their own replay flags.

The opt-in fetch command is:

```text
python -I -B scripts/build_case_registry.py --fetch-formal-index <destination>
```

It downloads all four pinned files, verifies every digest, and writes nothing
to the destination if the dataset is private, unavailable, or mismatched. The
offline test suite reads only `k1-fixture.jsonl` and never accesses the network.

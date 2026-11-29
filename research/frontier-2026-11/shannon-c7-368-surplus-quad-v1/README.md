# C7 368-word surplus screen: four outsiders

This is a finite structural check around the published 367-word independent
set in `C_7^5`. For an outsider set `S`, let `N(S)` be the old words adjacent
to at least one outsider. Replacing `N(S)` by an internally independent `S`
could improve the code only when `|S| > |N(S)|`.

The search receipt generated 2,715 small neighborhood universes from outsider
pairs and checked all 83 four-outsider sets contained in those universes. The
read-only verifier is the primary replay: it adds every individual neighborhood
and every union of three distinct singleton neighborhoods, for 4,104 buckets
total. The 1,389 additional buckets contain no four-outsider set, so the
checked total remains 83. None was internally independent, so there were zero
positive-surplus quadruples. The verifier also recomputed the result and
rejected a planted adjacent outsider.

```powershell
python -B verify.py
python -B search_quad.py
```

The base is the hash-pinned public 367-word construction in
`../shannon-c7-368-whole-graph-greedy-v2/base_c7.json` (SHA-256
`2395d9ce16e068010a5f2a57f3fbfec5a607fa9272b02afd6c9e4a95fc70016b`).

This does not rule out five-or-more outsider replacements, unrelated 368-word
constructions, or any global upper bound. The known C7 interval is unchanged.
It is a bounded negative result, not an impossibility proof.

## Recorded result

- 1,767 outsiders of degree at most three
- 2,715 pair-generated neighborhood universes
- 4,104 completeness-control universes in the read-only verifier
- 1,389 additional universes, containing 0 four-outsider sets
- 83 quadruples checked
- 0 internally independent quadruples
- 0 positive-surplus quadruples
- external calls: 0; external spend: $0

`result.json`, `run.json`, and `SHA256SUMS` bind the run and source bytes.

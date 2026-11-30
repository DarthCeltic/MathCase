# Frontier math questions, with checkable limits

These are active research tracks with runnable checks and a plain account of what each check does. The included computation and Lean checks are evidence for the bounded claims below; none settles the named open problem. The visitor page is [MathCase Frontier](https://darthceltic.github.io/mathcase/frontier.html).

Run `python scripts/run_frontier_case.py list` from the repository root. Then run one ID, for example `python scripts/run_frontier_case.py vdw-2-7`. Each run creates a new output folder and preserves its logs and a small hash-bound `run.json`; it never overwrites an earlier run. `ws-5` downloads two pinned public witness files on first use, verifies their hashes, and keeps the downloaded inputs in the run folder. No model or provider is called. A runner exit code of zero means every listed command exited successfully; for the C7 searches, `run.json` also repeats the underlying `mathematical_status`. In particular, a bounded search may finish with `UNKNOWN` and is not reported as a mathematical pass.

## The six main tracks

| Case | What the current evidence says | What it does not say | Next measurable target |
|---|---|---|---|
| `vdw-2-7` | A checked two-coloring of 3,703 positions has no one-color seven-term arithmetic progression, so the known lower bound is `W(2,7) ≥ 3,704`. A separate certificate rules out one translated quadratic-residue construction family at length 3,704, covering 617 translations and 644,907,008 assignments. A second [two-scale block/Beatty-family screen](van-der-waerden/w2-7-block-beatty-v1/README.md) exhausts 9,604 ordered period/phase tuples and finds no witness. | These certificates cover only their named construction families. They do not rule out every coloring at length 3,704 or prove an upper bound. | Check a genuinely different construction family or a general, independently verified length-3,704 refutation. |
| `ws-5` | Two published five-color weak-Schur witnesses on `[1,207]` are checked; Rowley’s construction supplies the established 207 lower bound. Starting from either witness, every color for 208 was searched through 18 old-color changes. A separate one-error candidate on `[1,208]` has no repair within three changes: all 4,064,044 eligible edits were checked. A multiplicative-coset screen covers 30 primes and 17,500 translations. A block-crossover pilot mixed the two 207 seeds: 39 of 50 starts and 46,766 repair moves ended at the cap with a one-conflict candidate. A separate no-prefix CSP search reached 200,000 nodes on each seed and remained `UNKNOWN_NODE_LIMIT`. A [standalone checker](../../reproduction/weak-schur-5-candidate-checker-v1/README.md) lets you test a proposed five-coloring of 1 through 208. [Read the case note](weak-schur-5/WEAK_SCHUR.md), the [coset-family screen](weak-schur-5-coset-translation-screen/README.md), the [block-crossover result](weak-schur-5/block-crossover-2026-11-28/README.md), and the [unrestricted search receipt](weak-schur-5/unrestricted-csp-2026-11-29/README.md). | These checks cover two known witness neighborhoods, one saved near-miss neighborhood, the stated coset and crossover families, and one bounded unrestricted search. They do not prove 208 impossible; `WS(5)` remains open. | Search outside the tested families or prove a bound covering every five-coloring. |
| `ramsey-3-3-3-3` | A four-color graph on 50 vertices has no monochromatic triangle, giving the known lower bound `R(3,3,3,3) ≥ 51`. Every attachment to this particular graph was checked; a separate search finds any extension from this base needs at least three old-edge changes. | It does not rule out another 50-vertex graph or prove an upper bound. | Search for a distinct 50-vertex seed or certify a broader family of starting graphs. |
| `vdw-5-3` | A checked five-coloring of 170 positions gives `W(5,3) ≥ 171`. The unrestricted 171-position SAT encoding has 855 variables and 38,006 clauses. Its 20-second probe ended `UNKNOWN_WALL_LIMIT`; the W(2,3)=9 control is verified. | There is no verdict for the unrestricted 171-position problem. No exact value is claimed. | Obtain a checked SAT result for all 171-position colorings or find a valid coloring at 171. |
| `egyptian-28k-21` | Lean 4.33.1 checks an exact three-unit-fraction identity for every `n = 28k+21`, and a separate identity for every positive multiple of seven. | These cover two infinite families only, not every integer `n ≥ 2`; the full Erdős–Straus conjecture remains open. | Compare the identity carefully with prior literature, then formalize a genuinely broader family if one is found. |
| `ramsey-6-6` | The known Paley graph on 101 vertices has no monochromatic six-clique, giving `R(6,6) ≥ 102`. The certificates rule out adding a vertex while keeping that graph unchanged. Bounded recoloring checks say at least 16 old edges must change, with none of the 33 tested structured variants surviving. | This does not rule out a different 102-vertex coloring, establish a global upper bound, or show that 16 changes suffice. | Find a materially different 102-vertex seed and check every six-vertex subset, or formalize a broader obstruction. |

## Additional bounded research result

The [C7 five-symbol greedy pilot](shannon-c7-368-whole-graph-greedy-v2/README.md)
searched the full 16,807-word space from an empty set for 180 seconds. The
latest replay completed 12,549 trials and found a valid best set of 253 words, while the
published 367-word control passed the independent checker and a planted
conflict was rejected. The result is `NO_368_FOUND_UNKNOWN`: it is a bounded
search miss, not an impossibility proof and not a change to the known
`367 ≤ α(C7^5) ≤ 401` interval.

A distinct [ejection-chain pilot](../frontier/c7-five-symbol-ejection-v1/README.md)
started from the published 367-word code, completed 451 coordinated moves in
180 seconds, and again reached 367. Its independent checker passed 67,161
pairs and rejected a planted duplicate. This second miss is also `UNKNOWN`.

The [surplus-neighborhood pilot](../frontier/c7-five-symbol-surplus-v1/README.md)
tested the criterion `|S| > |N(S)|` over 12 starts and 14,400 evaluations. Its
best observed surplus was `-1`; its direct checker passed the seed and rejected
a planted duplicate. This is a bounded criterion check, not an exhaustive
obstruction.

A fourth [equal-size-seed persistence pilot](shannon-c7-368-equal-seed-persist-v1/README.md)
ran the earlier changed ejection method for 180 seconds, with six starts and
419 moves. The newer [multi-ejection persistence run](shannon-c7-368-persistence-v3/README.md)
started from the published code plus eight independently checked one-swap
variants, completed 83 starts and 9,941 moves, and retained no new distinct
367-sized seed. It still found no 368 code. Both are `UNKNOWN` search results,
not impossibility proofs.

The latest [exact-neighborhood continuation](shannon-c7-368-multiseed-neighborhood-v1/README.md)
starts from the same nine audited 367-word seeds but computes exact outsider
conflict neighborhoods before each exchange. With a 45-second cap it built
seven seed masks, completed 84 starts and 161,280 candidate evaluations, and
again stayed at 367. Its direct checker passes all 67,161 candidate and
baseline pairs and rejects a planted conflict. It is also registered as
`c7-multiseed-neighborhood` in the public launcher.

The [four-outsider surplus screen](shannon-c7-368-surplus-quad-v1/README.md)
extends the same replacement criterion without claiming a global result. It
checks all 83 four-outsider sets whose neighborhood can be at most three old
words around the published base; none is internally independent, so no
positive surplus appears in that finite slice. Five-or-more replacements and
unrelated 368-word constructions remain open.

## How to reproduce

The standard-library Python checks need Python 3.10 or later. The Erdős–Straus route also needs Lean 4.33.1; it recompiles the two small `Init`-level sources in a temporary directory and checks the declared axioms and a deliberately wrong denominator control. It does not build Mathlib. The weak-Schur route downloads only the two immutable, hash-pinned source witnesses on first run; the exact upstream attribution and hashes are in `weak-schur-5/verify_weak_schur.py`.

The public launcher exposes these twelve focused research routes. A focused regression test checks case registration and dry-run behavior without launching any calculations:

```text
python -m unittest discover -s tests -p "test_run_frontier_case.py"
python scripts/run_frontier_case.py list
python scripts/run_frontier_case.py vdw-2-7
python scripts/run_frontier_case.py vdw-2-7-block-beatty
python scripts/run_frontier_case.py ws-5
python scripts/run_frontier_case.py ramsey-3-3-3-3
python scripts/run_frontier_case.py vdw-5-3
python scripts/run_frontier_case.py egyptian-28k-21
python scripts/run_frontier_case.py ramsey-6-6
python scripts/run_frontier_case.py c7-greedy
python scripts/run_frontier_case.py c7-ejection
python scripts/run_frontier_case.py c7-surplus
python scripts/run_frontier_case.py c7-equal-seed-persist
python scripts/run_frontier_case.py c7-multiseed-neighborhood
```

Use `--dry-run` to inspect a route without running it. The hard 20-second W(5,3) SAT probe is preserved as `van-der-waerden/w5-3-upper/probe-20s.json`; the public runner checks the witness and positive control but does not repeat that probe automatically.

## Attribution and status

- The van der Waerden witness sources credit John R. Rabung and Marijn J. H. Heule; the original sources and hashes are recorded beside the witnesses. No upstream issue number, assignment, or endorsement is claimed in this package; no issue was contacted.
- Weak-Schur witness attribution remains with Fred Rowley and Rebecca Vicenzi and coauthors. The latest public paper reports a distinct 207-element construction: [arXiv:2611.22032](https://arxiv.org/abs/2611.22032).
- The four-color construction credits Fan Chung and Robertson. The four-color interval currently reported in the literature is `[51,60]`; see Tatarević's [version 2 preprint](https://arxiv.org/abs/2610.36648v2). MathCase checks the lower witness and selected fixed-base changes, not the upper-bound proof.
- The Egyptian-fraction folder cites Elsholtz and Tao for background. Its identities are presented as known-style algebraic constructions, with no priority claim.

`SHA256SUMS` binds the public files in this folder except the checksum file itself. Historical local runs and raw private coordination material are not included.

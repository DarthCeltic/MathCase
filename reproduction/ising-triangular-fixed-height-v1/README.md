# Boundary-count log-concavity on fixed-height triangular tori

**Ryan (DarthCeltic) · MathCase · review draft**

Mark half the vertices on a wrapped triangular strip. Count the
configurations at each boundary length. The [written argument](PROOF.md)
proposes an explicit sufficient circumference at every fixed height of at
least three rows. At cuts $4h+4,4h+6,4h+8$, the middle count eventually
falls below the geometric mean of the two outer counts. The first two
counts grow linearly in the circumference. The third has a quadratic
contribution from configurations with three uniform runs.

Two physical transfer implementations agree at six rows and 12 or 14
columns. The product of the outer counts minus the square of the middle
count changes sign between these two boards.

| Board | Cut 28 | Cut 30 | Cut 32 | Margin |
| --- | ---: | ---: | ---: | ---: |
| 6×12 | 3,024 | 17,856 | 104,256 | −3,566,592 |
| 6×14 | 3,528 | 20,832 | 123,648 | +2,257,920 |
| 6×16 | 4,032 | 23,808 | 143,616 | +12,238,848 |

The 6×16 row is a direct transfer holdout for the formula.

## Replay and receipts

Run from this directory with Python 3.10 or later.

    python -I -B replay.py

This runs the saved checks in both normal and optimized Python, checks the
archived transfer rows, and rejects a receipt whose middle count was
changed by one. For the main finite values alone, run
`python -I -B check_fixed_height.py --verify receipt.json`.

| Evidence | Receipt |
| --- | --- |
| Clean replay with commands, exit codes, and output hashes | [Replay report](replay-verification.json) |
| Exact finite counts at heights three through six | [Normal receipt](receipt.json) · [Optimized receipt](optimized-replay.json) |
| Direct enumeration of all 48,620 assignments at 3×6 | [Direct subset control](direct-subset-control.json) |
| Physical transfer grouped by number of uniform runs | [Uniform-run census](run-class-receipt.json) |
| Two counts of the middle-bin coefficient at heights three through eight | [Coefficient receipt](middle-coefficient-receipt.json) · [Derivation](MIDDLE-COEFFICIENT.md) |
| Independent interval/census coefficient cross-check at heights nine through twelve | [Extension checker](check_middle_extension.py) · [Receipt](middle-extension-receipt.json) · [Damaged control](middle-extension-damaged.json) |
| Formula-derived first positive-margin thresholds at heights three through twelve | [Threshold checker](check_thresholds.py) · [Receipt](threshold-receipt.json) · [Verification](threshold-verification.json) · [Damaged control](threshold-damaged.json) |
| Physical seven-row crossover check at every even `C=16..62` | [Source and verifier](physical-h7-threshold-v1/README.md) · [Receipt](physical-h7-threshold-v1/physical-receipt.json) · [Manifest](physical-h7-threshold-v1/SHA256SUMS) |
| Physical eight-row threshold holdout at `C=18,242,244` | [Source and verifier](physical-h8-threshold-v1/README.md) · [Receipt](physical-h8-threshold-v1/physical-receipt.json) · [Manifest](physical-h8-threshold-v1/SHA256SUMS) |
| Independent nine-row compressed sweep at every even `C=20..550` | [Source and verifier](physical-h9-uniform-run-v1/README.md) · [Sweep receipt](physical-h9-uniform-run-v1/height-nine-sweep.json) · [Manifest](physical-h9-uniform-run-v1/SHA256SUMS) |
| Narrower-width uniform-column review candidate (`C >= h+3`) | [Start here](uniform-presence-width-review-v1/START-HERE.md) · [Review](uniform-presence-width-review-v1/REVIEW.md) · [Manifest](uniform-presence-width-review-v1/SHA256SUMS) |
| Independent implementation at heights three through six | [Producer](independent-transfer/scan_fixed_height.py) · [Three rows](independent-transfer/h3.json) · [Four rows](independent-transfer/h4.json) · [Five rows](independent-transfer/h5.json) |
| Six-row transfer receipts and comparison | [6–8 columns](independent-transfer/h6-small.json) · [10–12 columns](independent-transfer/h6-large.json) · [14–16 columns](independent-transfer/h6-14-16.json) · [Cross-check](six-row-crosscheck.json) |
| Deliberately altered count | [Damaged input](damaged-receipt.json) · [Rejection in both modes](replay-verification.json) |
| Author-side proof challenge | [Review report](author-review/REDTEAM-20261130.md) · [Review receipt](author-review/redteam-receipt.json) · [Exact reviewed draft](author-review/reviewed-proof.md) |
| Seven-row transfer attempt | [Exit record](author-review/seven-row-attempt.json) |
| Package integrity | [SHA-256 manifest](SHA256SUMS) |

To recompute the six-row holdout with the second transfer implementation,
run `python -I -B independent-transfer/scan_fixed_height.py --h 6 --widths 14 16`.
The elapsed times in those raw replays vary by machine.

The extension checker is a separate finite calculation. Run
`python -I -B check_middle_extension.py --verify middle-extension-receipt.json`
from this directory. It compares
the interval formula with the compressed two-run census for heights 9, 10,
11, and 12. The same command with `middle-extension-damaged.json` must fail;
this does not replace the proof draft or constitute independent human proof
or priority review.

## Formula-derived circumference thresholds

Using the count formulas in the proof draft, the first even circumference
within the draft's stated range `C >= 2*h+2` with a positive margin is:

| Height `h` | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First `C` | 8 | 10 | 12 | 14 | 62 | 244 | 550 | 1204 | 2190 | 3898 |

These are exact integer consequences of the three count formulas. The h=7
crossing is additionally checked by an independently written C++ transfer for
every even `C=16..62`. The h=8 crossing is physically checked only at the
small control `C=18` and the predicted pair `C=242,244`; h=9 now also has a
separate compressed exact sweep through `C=550`, while h=10--12 remain
formula-derived only. These finite checks do not settle smaller circumferences,
other bins, independent proof review, or historical priority. The physical
checks are [replayed here](physical-h7-threshold-v1/README.md) and [here](physical-h8-threshold-v1/README.md).
Run `python -I -B check_thresholds.py --verify threshold-receipt.json`;
the same command with `threshold-damaged.json` must fail.

The nine-row subpackage adds a separate compressed exact count for every even
`C=20..550`, plus a physical `C=20` control and the captured full-column
120-second timeout before `C=548` and `C=550`. It does not turn the timeout
into mathematical evidence, and it does not replace the proof or independent
human review.

## Mathematical review

An author-side review checked the diagonal path, the uniform-column
bound, the count of configurations with three uniform runs, and the
explicit cutoff. It found no gap in the reviewed argument. The release
draft spells out the template definitions, path indices, and labeling
bijection. [Review report and input hash](author-review/REDTEAM-20261130.md)

The calculation receipts cover named finite boards. The graph model,
uniform-column bound, and census of two- and three-run configurations
are the ingredients for the quantifier over all heights in the written
argument. The draft and the author-side checks are open for independent
proof and priority review. A gap, counterexample, or earlier equivalent
result is welcome. [Review thread](https://github.com/DarthCeltic/MathCase/issues/68)

Hwang and coauthors previously used microcanonical transfer to compute
joint energy and magnetization counts on periodic triangular lattices. The
2007 JSTAT paper and related 2008 work are methodological antecedents; the
underlying historical rows were not obtained for a byte-level comparison.
The present note studies the fixed-height family and its log-concavity
inequality. See the [provenance and related-work note](LITERATURE.md).

[Cite this note](CITATION.cff) · [Earlier three- and four-row case](../ising-triangular-tori-v1/README.md)

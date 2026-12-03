# MathCase datasets

Download the saved inputs and outputs, then follow the linked replay guide. Each guide gives the claim, the checker, and the expected result. Large archives are available as tagged release downloads with SHA-256 digests. Smaller tables and receipts can be read directly in GitHub.

## Egyptian fractions

| Dataset | Data and replay |
| --- | --- |
| Dahan’s Theorem 3.9, 1,000,000 prime witnesses through 141,724,897 | [Download the original JSON and run the exact-sieve audit](https://github.com/DarthCeltic/MathCase/releases/tag/dahan-theorem39-million-v1) · [Case](research/number-theory/egyptian-fractions/dahan-theorem39-extension-1000000-v1/README.md) |
| Dahan’s Theorem 3.9, saved 300,000- and 500,000-row runs | [Download all three originals, including the separately recorded launcher run](https://github.com/DarthCeltic/MathCase/releases/tag/dahan-theorem39-retained-runs-v1) · [Archive manifest and replay results](https://github.com/DarthCeltic/MathCase/releases/download/dahan-theorem39-retained-runs-v1/replay-manifest.json) |
| Smaller Dahan witness tables and control runs | [1,000](research/number-theory/egyptian-fractions/dahan-theorem39-replay-v1/README.md) · [5,000](research/number-theory/egyptian-fractions/dahan-theorem39-extension-5000-v1/README.md) · [10,000](research/number-theory/egyptian-fractions/dahan-theorem39-extension-10000-v1/README.md) · [20,000](research/number-theory/egyptian-fractions/dahan-theorem39-extension-20000-v1/README.md) · [50,000](research/number-theory/egyptian-fractions/dahan-theorem39-extension-50000-v1/README.md) · [100,000](research/number-theory/egyptian-fractions/dahan-theorem39-extension-100000-v1/README.md) · [200,000](research/number-theory/egyptian-fractions/dahan-theorem39-extension-200000-v1/README.md) · [Theorem 3.4 control](research/number-theory/egyptian-fractions/dahan-theorem34-control-5000-v1/README.md) · [Capped misses](research/number-theory/egyptian-fractions/dahan-theorem34-miss-resolution-v1/README.md) |
| Bounded witness campaign, 100 ranges and 831,860 checked identities | [Range files and aggregate replay](research/number-theory/egyptian-fractions/README.md#recheck-from-a-fresh-checkout) |
| Prime denominator checks | [Prime-envelope fixtures and replay](research/number-theory/egyptian-fractions/prime-envelope-v1/README.md) · [Least-largest-denominator table](research/number-theory/egyptian-fractions/least-largest-denominator-v1/README.md) · [Centered window](research/number-theory/egyptian-fractions/centered-window-v1/README.md) |

## Collatz

| Dataset | Data and replay |
| --- | --- |
| M31 selection behind the 860 checked progression families | [Read the 3,860-row table](reproduction/collatz-m31-lift-v1/selection/candidate-membership.tsv) · [Original inputs and full membership replay](https://github.com/DarthCeltic/MathCase/releases/tag/collatz-m31-selection-data-v1) · [Proof package](reproduction/collatz-m31-lift-v1/README.md) |
| Frozen exploratory sample of 4,096 residual classes | [Saved sample in the pinned public snapshot](https://github.com/DarthCeltic/MathCase/tree/1dceaa672aece3d4bac910d0075a4a44252051ef/research/collatz/structure-sample/m31-unresolved-odd-v1) · [Review request](https://github.com/DarthCeltic/MathCase/issues/1) |
| M15–M20 affine families, receipts, and source inputs | [Saved evidence](reproduction/m15-m20-r2/) · [Public source replay](reproduction/m20-public-source-replay-v1/) · [M20 affine bridge](reproduction/collatz-m20-twelve-of-twenty-bridge-v1/README.md) |
| Bounded first-drop and exact residue counts | [Parity-envelope proofs and controls](reproduction/collatz-parity-envelopes-2026-11-v1/README.md) · [Parity-window tables](reproduction/collatz-window-atlas-v1/README.md) · [Frontier thresholds through 128](reproduction/collatz-envelope-frontier-v2/README.md) · [Finite parity bridge through J = 27](reproduction/collatz-parity-bridge-j27-v1/README.md) |
| Library transfer pilot | [Paired tasks, split, and recorded results](research/collatz-library-transfer-pilot-v1/README.md) |

## Ising and finite combinatorics

Six-mark data include [251 archived cubic graphs](reproduction/ising-cubic-k6-n28-census-v1/README.md), [chains of cycles](reproduction/ising-cycle-chain-k6-v1/README.md), and [375 periodic rectangles](research/frontier/ising-six-up-width-scan-v1/README.md). The [four-conflict C7 search](research/frontier/c7-rooted-four-conflict-v1/README.md) includes all 367 root records, the base code and the independent checker.

| Dataset | Data and replay |
| --- | --- |
| Ising square-torus boundary counts | [Joint-density tables](reproduction/ising-square-torus-dos-v1/README.md) · [Fixed-density paper and exact checks](reproduction/ising-fixed-density-log-concavity-v1/README.md) · [Fixed-cardinality formulas](reproduction/ising-fixed-cardinality-log-concavity-v1/README.md) · [Rectangular transfer tables](reproduction/ising-fixed-density-rectangles-v1/README.md) · [Comparison with the published square-grid tables](reproduction/ising-square-grid-data-comparison-v1/README.md) |
| Induced-edge counts in Klas Markström’s cubic graph archive | [3,117 graph rows, derived CSV, source hashes, and replay](reproduction/ising-first-cycle-cubic-archive-v1/README.md) · [Four- and five-vertex screen](reproduction/ising-first-cycle-cubic-archive-v1/four-five/README.md) |
| Ising triangular-torus controls and classification | [Fixed-height inputs and replay](reproduction/ising-triangular-fixed-height-v1/README.md) · [4×5 histogram](https://darthceltic.github.io/mathcase/ising-triangular-4x5/receipt.json) · [C66 witness](reproduction/ising-triangular-c66-boundary-v1/README.md) · [D28 cap-30 sweep](reproduction/ising-triangular-d28-cap30-v1/README.md) |
| Ramsey, van der Waerden, and Weak Schur witnesses and searches | [Paley 101-vertex graph](reproduction/ramsey-r66-paley101-v1/graph-certificate.json) · [Graph verifier](reproduction/ramsey-r66-paley101-v1/README.md) · [Frontier inputs, search records, and checkers](research/frontier-2026-11/README.md) |
| Shannon C7, kissing configurations, and Hadamard arithmetic | [C7 data and bounded search replay](research/frontier-2026-11/shannon-c7-368-whole-graph-greedy-v2/README.md) · [D5 vectors](reproduction/kissing-5d-d5-local-max-v1/README.md) · [Antipodal certificate](reproduction/kissing-5d-antipodal-lp-v1/README.md) · [Order-2396 arithmetic gate](reproduction/hadamard-2396-legendre-gate-v1/README.md) |

## Browse and cite

The [full case catalog](reproduction/CASE_CATALOG.md) also covers geometry, topology, and the remaining replays. The [question catalog JSON](research/public-question-catalog-v1/catalog.json) and [knowledge graph JSON](research/knowledge-graph-v1/knowledge-graph.json) are machine-readable. The [Git file index](https://api.github.com/repos/DarthCeltic/MathCase/git/trees/main?recursive=1) lists the source and data paths in the current public tree.

Some exhaustive checks, such as the J = 27 Collatz bridge, record aggregate tables. Their guides give the inputs and commands to recompute those totals. The [public snapshot scope](PUBLIC_SNAPSHOT_SCOPE.md) documents the provenance and redistribution boundaries of source material.

When sharing a result, cite its paper or case and record the release tag or commit and the relevant file SHA-256. The [MathCase citation](CITATION.cff) credits Ryan J. Gurganious. To report an independent replay, include the command, platform, and result or first failing step.

For each new released computation, put the saved mathematical inputs and outputs at a stable commit or release tag and link the verifier, result scope, and file digests from its case guide.

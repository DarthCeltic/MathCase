# The first cycles and induced-edge counts in regular graphs

Ryan (DarthCeltic) · MathCase · Research note prepared with AI assistance

Two cubic graphs from Klas Markström’s archive have the same order, degree, and girth. Their three-vertex counts give opposite answers to one log-concavity test. Each count records how many three-vertex subsets induce exactly one, two, or three edges.

| One-based row in the order-26 file | Triangles | Counts for one, two, and three edges | Middle-bin test |
| ---: | ---: | --- | --- |
| 18 | 4 | 792, 66, 4 | Holds by 1,188 |
| 3 | 5 | 795, 63, 5 | Fails by 6 |

For the four-triangle row, the square of the middle count exceeds the product of its neighbors by 1,188. For the five-triangle row, the product exceeds the square by 6. The exact formula gives 26 as the last possible even order for failure at this bin with exactly five triangles. [Original graph6 file](http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/cubic_no4_8_n26.g6)

The [written derivation](PROOF.md) gives the difference between the first potentially cycle-sensitive induced-edge polynomials for two simple regular graphs of equal order and girth at least the marked-set size. It also gives a sufficient condition for cubic graphs of girth at least four. With four marked vertices, twelve or more four-cycles force strict failure at the three-induced-edge bin, with all three counts positive. The first-cycle identity follows directly from classical partial-forest counts. The source comparison cites Sachs’s 1964 theorem and 1965 table alongside Kirkpatrick–Corneil’s 1981 recurrence. Publication priority for the sharp log-concavity consequence remains open. [Two-page note](short-cycle-ising-note.pdf) · [Sources](SOURCES.md)

A direct count proves that twelve four-cycles suffice in the **four-vertex
slice**, and a connected 64-vertex graph with eleven four-cycles shows that the
cutoff is sharp. The exact margin proves 64 is the first possible passing order
at eleven cycles. [Four-cycle proof, checkable example, and relation to the
1981 paper](FOUR-CYCLE-CUTOFF.md)

The derived [six-mark order-28 census](../ising-cubic-k6-n28-census-v1/README.md) applies the
same induced-edge convention to all 251 rows of the cited order-28 archive.
It finds 32 positive cut-6 margins, each with all three bins positive. The
table is derived evidence only; the upstream graph6 bytes remain at the
original host and the source terms and priority question remain open.

The same finite witness has a compact exact (k=24) cut replay:
[K24-CUT-REPLAY.md](K24-CUT-REPLAY.md).  A separate 64-vertex construction
passes every marked-set slice in an exact all-slices replay:
[ALL-SLICES-REPLAY.md](ALL-SLICES-REPLAY.md).  These are finite checks, not
claims about all graphs or all orders.

The four-vertex formulas also audit cleanly for general triangle-free regular
degree, with thresholds (q=12) at (d=3), (q=61) at (d=4), and the
additional values in [GENERAL-DEGREE-FOUR-CYCLE.md](GENERAL-DEGREE-FOUR-CYCLE.md).

## Replay

From this directory with Python 3.10 or later:

~~~text
python -I -B replay.py
~~~

The full replay retrieves the four original graph6 files from the [source archive](SOURCES.md), checks their SHA-256 hashes, and compares fresh enumeration against [the saved receipt](receipt.json). It checks 3,117 rows across orders 24, 26, 28, and 30, with 12,416,512 three-vertex subsets and 998 strict failures in the three positive bins. The [graph-by-graph CSV](archive-histograms.csv) gives the derived data. The source archive serves these files over HTTP and the replay accepts only the pinned bytes.

With the files already downloaded, use `python -I -B replay.py --archive-dir PATH_TO_GRAPH6_FILES`. For offline synthetic controls, run `python -I -B verify.py --expect receipt.json`.

[Separate regular-graph controls](controls/README.md) · [Four- and five-vertex archive screen](four-five/README.md) · [Checksums](SHA256SUMS)

For the compact new checks, run `python -I -B k24_cut_replay.py`,
`python -I -B general_degree_audit.py`, and `python -I -B check_all_slices.py`.
Each has a saved receipt and an altered-input or tampered-expectation control;
see the linked notes for the exact scope.

For an independent replay report, include the command, platform, Python version, and the result or first failing step.

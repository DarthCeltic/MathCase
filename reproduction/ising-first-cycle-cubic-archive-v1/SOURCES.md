# Sources, data and replays

The graph archive and the square-grid Ising tables are maintained or coauthored by Klas Markström and collaborators. Original archive files remain available from their hosts. This packet contains MathCase's written derivation, generated controls, and derived count receipts.

## Inputs for the first-cycle result

| Archive order | Rows | Original graph6 file |
| ---: | ---: | --- |
| 24 | 4 | [cubic_no4_8_n24.g6](http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/cubic_no4_8_n24.g6) |
| 26 | 23 | [cubic_no4_8_n26.g6](http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/cubic_no4_8_n26.g6) |
| 28 | 251 | [cubic_no4_8_n28.g6](http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/cubic_no4_8_n28.g6) |
| 30 | 2,839 | [cubic_no4_8_n30.g6](http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/cubic_no4_8_n30.g6) |

The [cubic archive page](http://abel.math.umu.se/~klasm/Data/cubicavoid.html) describes the construction and scope. The checker decodes the [graph6 format](https://users.cecs.anu.edu.au/~bdm/data/formats.txt), validates cubic degree and the absence of 4- and 8-cycles, and compares the three-mark histogram with an independent triangle-based formula. The reviewed archive landing page gives no general redistribution license. Download the graph6 inputs from the original links into one directory and pass that folder to the checker.

~~~text
python -I -B verify.py --expect receipt.json
python -I -B verify.py --archive-dir PATH_TO_GRAPH6_FILES --expect receipt.json
~~~

The first command replays synthetic graph comparisons without internet access. The second recomputes the archived rows and checks the source hashes. Use Python 3.10 or later. Run either with -O after -B to exercise the optimized interpreter. The finite checks and the written proof are independently inspectable.

## Related literature

| Source | Connection |
| --- | --- |
| Daniel Andrén and Klas Markström, *The bivariate Ising polynomial of a graph* (2009) | Defines the energy–magnetization polynomial, treats its graph invariants, and makes the regular-graph relation to induced-edge counts. The first-cycle equation in this packet is expressed in that convention. [Paper](https://doi.org/10.1016/j.dam.2009.02.021) |
| D. G. Kirkpatrick and D. G. Corneil, *Forest embeddings in regular graphs of large girth* (1981) | Classical precedent for forest-embedding counts determined by the order and degree of a regular host with sufficiently large girth. The proof here supplies the specific range used in the first-cycle identity. [Paper](https://doi.org/10.1016/0095-8956(81)90090-3) |
| László Lovász, *Large Networks and Graph Limits*, §5.2 | The standard partition identity relating homomorphism counts and injective counts is the counting step used in the proof. [Author's manuscript](https://lovasz.web.elte.hu/bookxx/hombook-almost.final.pdf#page=72) |
| Roland Häggkvist, Anders Rosengren, Daniel Andrén, Petras Kundrotas, Per Håkan Lundow and Klas Markström, *Computation of the Ising partition function for two-dimensional square grids* (2004) | The authors' exact periodic square-grid archive sums over all magnetizations. MathCase matched the complete 4×4 energy marginal and thirteen bins on 8×8. The archive permits noncommercial use with citations to the paper and its data page. [Paper](https://doi.org/10.1103/PhysRevE.69.046104) · [Tables and reuse note](http://abel.math.umu.se/~klasm/Data/ising/) |
| Chi-Ok Hwang, Seung-Yeon Kim, Daeseung Kang and Jin Min Kim, *Ising antiferromagnets in a nonzero uniform magnetic field* (2007) | Prior exact joint energy–magnetization enumeration on small square and triangular systems. [Paper](https://doi.org/10.1088/1742-5468/2007/05/L05001) |
| Tomer Kotek, *Complexity of Ising Polynomials* (2012) | Related polynomial representations and complexity context. [Paper](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/0ED488BE8169B8E619C553264401E1BF/S0963548312000259a.pdf) |

A targeted source review found these methods and related graph invariants. An equivalent earlier statement or direct implication of the first-cycle identity or its log-concavity consequence is still a question for specialist review.

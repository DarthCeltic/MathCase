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
| Horst Sachs, *Abzählung von Wäldern eines gegebenen Typs in regulären und biregulären Graphen*, I (1964) and II (1965) | Part I, Satz 2, p. 77 proves partial forest count invariance under the strict girth-versus-diameter-sum bound. Part II, p. 22 tabulates the underlying small cubic forest counts, including those used for the four- and five-vertex cases here. [Part I](https://publi.math.unideb.hu/paper/2923) · [Part II](https://publi.math.unideb.hu/paper/2949) |
| D. G. Kirkpatrick and D. G. Corneil, *Forest embeddings in regular graphs of large girth* (1981) | Theorem 6.3, p. 57 gives a partial embedding recurrence with the exact girth range needed. The degree factor on p. 49 and the two-tree embedding factor on p. 59 recover the four required forest counts. [Paper](https://doi.org/10.1016/0095-8956(81)90090-3) · [Checked comparison](FOUR-CYCLE-CUTOFF.md) |
| Nicholas C. Wormald, *The asymptotic distribution of short cycles in random regular graphs* (1981) | For fixed degree, the counts of finitely many short cycle lengths have an asymptotically independent Poisson law. This is used only for the asymptotic existence context in GENERAL-DEGREE-FOUR-CYCLE.md, not as a finite computation. [Paper](https://doi.org/10.1016/S0095-8956(81)80022-6) |
| Nicholas C. Wormald, *The asymptotic connectivity of labelled regular graphs* (1981) | A fixed-degree random regular graph is connected with probability tending to one; combined with the short-cycle law this supplies the stated asymptotic sharpness context. [Paper](https://doi.org/10.1016/S0095-8956(81)80021-4) |
| László Lovász, *Large Networks and Graph Limits*, §5.2 | The standard partition identity relating homomorphism counts and injective counts is the counting step used in the proof. [Author's manuscript](https://lovasz.web.elte.hu/bookxx/hombook-almost.final.pdf#page=72) |
| Roland Häggkvist, Anders Rosengren, Daniel Andrén, Petras Kundrotas, Per Håkan Lundow and Klas Markström, *Computation of the Ising partition function for two-dimensional square grids* (2004) | The authors' exact periodic square-grid archive sums over all magnetizations. MathCase matched the complete 4×4 energy marginal and thirteen bins on 8×8. The archive permits noncommercial use with citations to the paper and its data page. [Paper](https://doi.org/10.1103/PhysRevE.69.046104) · [Tables and reuse note](http://abel.math.umu.se/~klasm/Data/ising/) |
| Chi-Ok Hwang, Seung-Yeon Kim, Daeseung Kang and Jin Min Kim, *Ising antiferromagnets in a nonzero uniform magnetic field* (2007) | Prior exact joint energy–magnetization enumeration on small square and triangular systems. [Paper](https://doi.org/10.1088/1742-5468/2007/05/L05001) |
| Tomer Kotek, *Complexity of Ising Polynomials* (2012) | Related polynomial representations and complexity context. [Paper](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/0ED488BE8169B8E619C553264401E1BF/S0963548312000259a.pdf) |

The full 1981 paper and both Sachs papers supply the underlying forest counts. The first-cycle identity and the sufficient inequality follow from these inputs by a chosen-edge expansion and algebra. The references reviewed here leave the publication history of the sharp cutoff and the minimum-order passing example open. [Exact four-cycle argument](FOUR-CYCLE-CUTOFF.md)

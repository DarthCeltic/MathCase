# MathCase source inventory (public review, 1 December 2026)

This is a reproducible, primary-source-oriented sweep for the public research
atlas.  It is not a claim that a finite search has found literally every paper
ever written.  Each entry records why it matters, what MathCase actually uses,
and whether the source itself is redistributed.  MathCase links to papers and
replays; it does not copy third-party tables or code unless the terms permit it.

## Statistical mechanics and Ising enumeration

| Source | What it establishes | MathCase overlap | Rights/handling |
|---|---|---|---|
| [Hwang--Kim--Kang--Kim (2007)](https://doi.org/10.1088/1742-5468/2007/05/L05001) | Periodic square-lattice joint energy/magnetization enumeration and finite-field analysis | Historical fixed-magnetization coefficients; MathCase re-enumerates selected slices | Link and citation; no copied raw rows |
| [Hwang et al. (2008), public PDF](https://clabs.gist.ac.kr/~chwang/Papers/JKPS_CHwang2008.pdf) | Triangular-lattice transfer calculations and finite thermodynamic quantities | Context for triangular transfer checks and exact finite tables | Public source link; source terms are not a blanket redistribution license |
| [Hwang--Kim (arXiv:0910.3255)](https://arxiv.org/abs/0910.3255) | Exact microcanonical transfer through 9 by 9 and larger Wang--Landau estimates | Confirms the exact/approximate boundary used in MathCase's triangular comparisons | arXiv link; no mirrored archive |
| [Meissner et al. (2023)](https://doi.org/10.1007/s10955-023-03161-z) | Square-lattice fixed-magnetization expansion and coefficient identities | Direct antecedent for the eleven wide-board rows; MathCase's narrow wraps are separate | DOI and attribution; no source bundle copied |
| [Carlson (2002)](https://doi.org/10.1016/S0012-365X(01)00432-0) | Edge-isoperimetry on discrete tori | Context for finite boundary-count examples | DOI and citation |
| [Stodolsky--Wosiek (1994)](https://doi.org/10.1016/0550-3213(94)90014-0) | Exact finite density-of-states methods and phase-transition diagnostics on lattices up to 13 by 13 | Supports the application claim that exact DOS tables are finite-size regression fixtures | DOI and citation |
| [Exact finite-size scaling transfer calculations](https://doi.org/10.1103/PhysRevB.41.11466) | Transfer-matrix DOS calculations on finite 2-D Ising systems | Independent application precedent for exact finite-lattice checks | DOI and citation |
| [Parallel exact DOS for spin-crossover nanomaterials (2026)](https://doi.org/10.3390/a19020111) | Dynamic programming for exact density of states in an Ising-like spin-crossover model | Concrete materials-science route for reusing exact finite-state regression and transfer checks | Open-access article; cite and link, do not mirror source files |

## Graph polynomials, cycles, and induced-edge statistics

| Source | What it establishes | MathCase overlap | Rights/handling |
|---|---|---|---|
| [Kirkpatrick--Corneil (1981)](https://doi.org/10.1016/0095-8956(81)90090-3) | Forest embeddings in regular graphs of large girth | Explains why low-cardinality induced-edge rows agree before the first cycle | DOI and citation |
| [McKay--Wormald--Wysocka (2004)](https://users.monash.edu.au/~nwormald/papers/girth.pdf) | Short-cycle statistics in random regular graphs | Context for finite short-cycle controls; not used as a proof of MathCase's witness | Public PDF link; no copied data |
| [Wormald (1981) joint short-cycle law](https://doi.org/10.1016/S0095-8956(81)80022-6) | Joint limiting counts of short cycles in random regular graphs | Supports the sharpness discussion for fixed square counts | DOI and citation |
| [Wormald (1981) connectivity](https://doi.org/10.1016/S0095-8956(81)80021-4) | Connectivity of random regular graphs in the relevant regime | Context only; MathCase's witness connectivity is checked directly | DOI and citation |
| [Trinks (2012)](https://www.combinatorics.org/ojs/index.php/eljc/article/download/v19i1p50/pdf) | Covered-components/edge-elimination polynomial framework | Related polynomial language, not an antecedent of MathCase's fixed-cardinality identity | Public PDF link; no copied text/data |

## Number theory and finite benchmarks

| Source | What it establishes | MathCase overlap | Rights/handling |
|---|---|---|---|
| [Terras (1976)](https://www.impan.pl/en/publishing-house/journals-and-series/acta-arithmetica/all/30/3/101028/a-stopping-time-problem-on-the-positive-integers) | Classical Collatz stopping-time framework | Context for bounded first-drop Lean statements | Journal link and citation |
| [Tao (2019)](https://terrytao.wordpress.com/2019/09/10/almost-all-collatz-orbits-attain-almost-bounded-values/) | Almost-all boundedness result | Context only; no global convergence claim in MathCase | Public note link and citation |
| [Heule--Kullmann--Marek (2018)](https://arxiv.org/abs/1711.08076) | Solved and verified Schur number five | Benchmark for finite coloring evidence and certificate replay | arXiv link and citation |
| [Davis Hadamard order-2396 record](https://itsdavis.com/solved-conjectures/results/hadamard-2396/proof/) | Restricted multiplier obstruction and proof record | MathCase checks a restricted gate only; it does not assert global nonexistence/existence | Link and scope-limited citation |

## Reproducibility, formal proof, and agent interfaces

| Source | What it establishes | MathCase overlap | Rights/handling |
|---|---|---|---|
| [Sandve et al. (2013)](https://doi.org/10.1371/journal.pcbi.1003285) | Practical rules for reproducible computational research | Source/receipt/negative-control discipline | DOI and citation |
| [Wilkinson et al. (2016) FAIR](https://doi.org/10.1038/sdata.2016.18) | Findable, accessible, interoperable, reusable data principles | Public manifests, stable links, and explicit missing-data status | DOI and citation |
| [Ammanamanchi--Bhat--Biderman (2026)](https://proceedings.mlr.press/v306/ammanamanchi26a.html) | Formal benchmark defects and the gap between kernel acceptance and faithful statements | Justifies theorem-target review and semantic negative controls | PMLR link and citation |
| [FormalProofBench (2026)](https://arxiv.org/abs/2603.26996) | Evaluation of formally verified graduate-level proof generation | A nearby benchmark for the formal-replay layer, not a MathCase result | arXiv link and citation |
| [Model Context Protocol server-tools specification](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) | Normative tool discovery/call boundary for model-connected tools | MathCase's bounded fraction and midpoint tools, schemas, receipts, and failure modes | Official specification link |
| [aiXiv publication guide](https://aixiv.online/guide) | Paper, public repository, disclosure, license, and replay requirements | Current MathCase paper/repository publication route | Official guide link |

## Adjacent AI-mathematics and adversarial-review work

These are methodological neighbors, not claims about MathCase's mathematical
results.  They reinforce the need to distinguish formal acceptance from a
faithful statement and to report human review honestly.

| Source | Relevant lesson | MathCase use |
|---|---|---|
| [FormalProofBench (Ravi et al., 2026)](https://arxiv.org/abs/2603.26996) | Formal proof generation should be measured with explicit tool-use, failure, cost, and latency records | Supports the atlas evidence classes and replay metadata |
| [QED open-source proof system (An et al., 2026)](https://arxiv.org/abs/2604.24021) | Research-level AI proving has failure modes including citation hallucination, problem modification, and single-model bottlenecks | Motivates source-first review and independent controls |
| [Towards Autonomous Mathematics Research (Feng et al., 2026)](https://arxiv.org/abs/2602.10177) | Discovery pipelines need a generator/verifier/reviser split and explicit novelty levels | Closest process comparison; MathCase is narrower and evidence-first |
| [Measuring Progress in Reasoning Toward Mathematical Discovery (Wang et al., 2026)](https://arxiv.org/abs/2603.15617) | Automatically verifiable open-problem benchmarks make candidate answers cheap to check | Supports the public-collaborator and outside-replay workflow |
| [Adversarial Theorem Development (Atri, 2026)](https://zenodo.org/records/21906799) | Structured attacks can find statement and proof weaknesses before publication | Matches MathCase's altered-input and specialist-review queue |

## Practical conclusion

The literature supports several real uses for MathCase artifacts: exact finite
statistical-mechanics regression tests, graph-generator/motif diagnostics,
formal-proof build and statement audits, and certificate filters for hard
finite searches.  The sources do **not** turn the atlas into a universal solver,
nor do they establish priority for every finite pattern.  Those limitations are
part of the public result.

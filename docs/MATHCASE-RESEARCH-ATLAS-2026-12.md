# MathCase research atlas (public snapshot)

This page is the public index for the research-atlas paper and its
reproduction material.  It is intentionally narrower than the private
workbench: it contains only source, receipts, explanations, and data whose
provenance and redistribution status were reviewed for this public snapshot.

For an adopter-facing matrix of concrete uses, acceptance tests, and open
operational gaps, see [MathCase applications](MATHCASE-APPLICATIONS-2026-12.md).

**Snapshot.** The index is anchored to MathCase commit
[`88349f2`](https://github.com/DarthCeltic/MathCase/tree/88349f2), which includes
the public atlas and paper itself.
The repository contains 79 versioned directories under `reproduction/`,
covering Collatz, Ising and statistical mechanics, finite graph/coloring
problems, Egyptian fractions, geometry, topology, spherical/Hadamard gates,
and source-audit examples.  The directory count is an inventory count, not a
count of theorems or independent mathematical discoveries.

## What is actually public

- The [reproduction index](../reproduction/README.md), [case catalog](../reproduction/CASE_CATALOG.md), and [research results and limits](MATH_RESULTS.md) give commands, receipts, source hashes, and claim boundaries.
- The [fixed-density Ising paper](../reproduction/ising-fixed-density-log-concavity-v1/README.md) is already a citable aiXiv paper: [aiXiv:2611.03408](https://aixiv.online/abs/2611.03408).  It is a theorem about fixed-cardinality boundary counts on even square tori, not a thermodynamic-limit theorem.
- The [four-cycle graph package](../reproduction/ising-first-cycle-cubic-archive-v1/README.md) contains the public elementary four-vertex slice proof, the 64-vertex all-slices witness, a 1,268-vertex degree-4 sharpness construction, exact replays, and deliberate damaged-input controls.
- The [million-row Dahan replay](../research/number-theory/egyptian-fractions/dahan-theorem39-extension-1000000-v1/README.md) has a compact hash-bound receipt in Git and a public compressed archive in the [release asset](https://github.com/DarthCeltic/MathCase/releases/tag/dahan-theorem39-million-v1).  It is a finite replay of a published criterion, not an Erdős--Straus proof.
- The [MCP fraction bundle](../docs/mathcase-mcp-fractions.md) and [midpoint boundary checks](../docs/mathcase-mcp-midpoint.md) expose exact, model-neutral checks through local and registry-distributed tools.  The protocol layer is an engineering artifact, not a mathematical theorem.
- The generic catalog also exposes three deliberately bounded connector-only
  examples: exact fair-binomial probability, rational polynomial derivative,
  and a two-body orbital escape-speed-squared relation. Their receipts and
  changed-input controls are public in the source path; they are not general
  probability, calculus, or physical-world prediction engines.

The public edition does **not** publish private coordination, workstation paths,
credentials, uncleared corpora, private full-row archives, or source whose
redistribution terms were not established.  “Everything public” therefore
means every public-safe claim and replay is indexed; it does not mean exposing
private data or third-party material without permission.

## Evidence classes

| Class | What a reader can verify | What it does not establish |
|---|---|---|
| Kernel/formal replay | A pinned Lean source, theorem target, axiom report, and receipt | That the English summary faithfully states the theorem without human review |
| Exact finite computation | Exhaustive enumeration or exact transfer on named finite inputs | An asymptotic, thermodynamic, or universal result |
| Independent recomputation | A second implementation, transfer method, or arithmetic checker agrees | Priority or independence from the original author unless a stranger runs it |
| Source/archival replay | A published criterion, table, or source identity is reproduced | Authorship of the antecedent result or a new theorem |
| Bounded search | A specified search space, cap, and outcome such as `UNKNOWN` or `NO_WITNESS` | Impossibility outside the searched class |
| Product/protocol check | A board, CLI, notebook, MCP tool, or receipt round-trip works | Mathematical correctness beyond the checked input and schema |

Every package is expected to include a negative control when one is meaningful:
an altered count, missing edge, malformed receipt, wrong theorem target, or
unsupported input must fail closed.

## Representative results and real-world use

### Statistical physics and finite-size diagnostics

The Ising packages count joint energy/magnetization states on periodic square
and triangular lattices by transfer matrices and independent enumeration.  The
published fixed-density result shows a uniform half-filled failure of a
boundary-count log-concavity pattern on even square tori with both periods at
least six; the finite transfer packages give small, inspectable benchmark
instances.  Practical uses are regression tests for transfer codes, exact
density-of-states tables for finite-size studies, and adversarial examples for
claims about log-concavity.  The correct comparison is to the published
fixed-magnetization density-of-states literature, not to a claim about the
infinite-volume pressure.

### Formal-methods and theorem-engineering benchmarks

The Collatz entries provide bounded, parity-conditioned first-drop theorems,
source-bound arithmetic controls, and public-clone replay recipes.  The
geometry, Ramsey, and homology entries give smaller examples with exact
targets and independently checkable receipts.  These are useful benchmarks
for proof-assistant build reproducibility, axiom-surface auditing, and
human-readable statement review.  They do not solve Collatz, determine a
Ramsey number, or replace independent mathematical review.

### Graph and network diagnostics

The four-cycle and induced-edge packages turn fixed-cardinality edge histograms
into small graph diagnostics.  The first four-vertex coefficients depend on
short-cycle counts in regular triangle-free graphs; this is useful for testing
motif counters, graph generators, and local-structure-sensitive sampling.
The public 64-vertex witness and the degree-4 sharpness example are finite
certificates, not a general graph-polynomial classification.

### Number theory and design gates

The Dahan and Egyptian-fraction packages are exact finite audits of published
criteria.  The spherical and Hadamard packages replay restricted LP or
multiplier gates: they are useful as certificate and construction filters, but
they do not prove the unrestricted five-dimensional kissing number or the
existence of a Hadamard matrix of order 2396.

### Evidence plumbing for AI-assisted science

Hash-bound receipts, public source pins, independent controls, and the MCP
tools provide a portable trail from a natural-language question to a runnable
check.  This is the practical contribution that can be reused in computational
science, education, and agent-assisted engineering: a model may suggest a
claim, but the public artifact records exactly what code, inputs, theorem
target, and failure controls were accepted.

## Prior-art map

The atlas is built on established methods rather than claiming to invent
transfer matrices, Ising density-of-states enumeration, high-girth graph
embedding counts, parity-vector analysis, or reproducible-computation
practice.  The companion paper cites the following primary or canonical
sources:

- Hwang, Kim, Kang, and Kim (2007) and Hwang et al. (2008) for exact and
  approximate joint energy--magnetization counts on periodic square and
  triangular lattices.
- Meissner et al. (2023) for fixed-magnetization square-lattice expansions and
  periodic coefficients.
- Carlson (2002) for edge-isoperimetry on discrete tori.
- Kirkpatrick--Corneil (1981) for forest embeddings in regular graphs of large
  girth, and McKay--Wormald--Wysocka (2004) / Wormald (1981) for short-cycle
  statistics in regular graphs.
- Terras (1976) and Tao (2019) for the stopping-time/parity and almost-all
  Collatz context.
- Heule et al. (2018) for the solved Schur-number-five benchmark.
- Sandve et al. (2013) and Wilkinson et al. (2016) for reproducible
  computational research and FAIR stewardship.
- The official [Model Context Protocol specification](https://modelcontextprotocol.io/specification/2025-06-18/)
  for the tool/resource boundary used by the evidence connector.

The paper records where MathCase agrees with these sources, where it merely
replays a known result, and where a finite calculation remains a candidate
contribution awaiting specialist priority review.

## Reproduction entry point

From a fresh checkout of the pinned commit, start with:

```text
python scripts/run_public_case.py list
python -B scripts/run_public_case.py ising-fixed-density-python
python -B scripts/run_public_case.py geometry-midpoint-general
python -B scripts/run_public_case.py dahan-theorem39-1000000
```

The last command is a finite million-row audit and may be resource-intensive;
the package README describes the compact-receipt route and the public release
asset.  For a compact review, use the [independent-review checklist](../reproduction/INDEPENDENT_REVIEW_CHECKLIST.md).

## Publication status

The fixed-density Ising result is already published as aiXiv:2611.03408.  This
atlas paper is the companion methods/reproducibility note, now public as
[aiXiv:2612.00663](https://aixiv.online/abs/2612.00663), not a replacement for
the focused mathematical paper.  Its aiXiv check is still running; independent
human reports and priority review remain open, and each result retains the
status printed in its package README.

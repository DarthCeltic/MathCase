# MathCase applications: what is usable now

This memo turns the public evidence atlas into practical, bounded workflows.
It distinguishes an artifact that can be reused today from a deployment claim
that would still require an operator, an independent run, and measurements.

| Track | Real-world use | Ready public artifact | Acceptance test before claiming deployment |
|---|---|---|---|
| Ising / statistical physics | Regression fixtures for transfer matrices, finite-size density-of-states tables, and adversarial tests of log-concavity assumptions | Fixed-density aiXiv paper, square/triangular transfer packages, exact negative controls | Reproduce one table on a clean machine, compare a second implementation, and record runtime/memory on the target lattice |
| Graphs / network science | Motif and short-cycle diagnostics for graph generators and regular-network samplers | Four-cycle formulas, connected 64-vertex all-slices witness, degree-4 sharpness witness, exact histograms | Run the histogram and a tampered-count control on the target graph library; compare against a known graph statistic |
| Formal methods / theorem engineering | Build regression, theorem-target review, axiom-surface audits, and benchmark quality checks | Lean parity-envelope packages, public-clone replay recipes, axiom reports, and failed setup records | Fresh checkout, pinned Lean toolchain, exact target readback, no-sorry/axiom report, and an informal statement review |
| Number theory / certificate filtering | Cheap exact filters before expensive searches for Egyptian fractions, coloring, Hadamard, or spherical-design constructions | Dahan million-row receipt, Schur/Weak-Schur finite screens, D5/antipodal/Hadamard restricted gates | Verify source and input hashes, rerun authentic and altered evidence, and label any miss `UNKNOWN` rather than impossible |
| AI-assisted math | A model-neutral route from a plain-language question to a bounded interpretation, Lean candidate, receipt, and human-readable board | MathCase MCP fraction/midpoint tools, the no-credit plain-text pipeline, CLI/notebook wrappers, registry bundle, and public schemas | Exercise stdio/HTTP or selected client, confirm the pipeline never calls a provider, add a result and a debug issue, validate malformed and oversized inputs, and inspect the receipt independent of model prose |
| Education / review | Teach the difference between a theorem, a finite computation, a source replay, and a failed control | Case Desk, public catalog, worked examples, and independent-review checklist | A learner or reviewer completes one command without a walkthrough and can state the exact scope and limitation |

## What an adopter can do this week

1. Pick one public case whose input is small enough for the adopter's machine.
2. Run the documented command from a clean checkout, saving stdout, stderr,
   exit code, source revision, and receipt digest.
3. Change one input or receipt field and confirm the checker fails closed.
4. Compare the result with the package's stated theorem or published source;
   do not infer a broader theorem from a passing finite row.
5. Report platform, command, exit code, and receipt on the public collaboration
   issue.  A named independent run is more informative than another owner-local
   replay.

## Operational gaps still open

The atlas has not measured production latency, memory, user error rates, or
scientific decision impact in a laboratory or classroom.  Public MCP packaging
and registry metadata are available, but an external HTTPS deployment and a
third-party operational study remain separate gates.  Those are honest next
steps, not reasons to relabel finite mathematics as a deployed product.

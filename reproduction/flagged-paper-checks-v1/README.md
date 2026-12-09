# Flagged-paper checks

Five short, independent checks of statements that DeepMind's Formal Papers corpus flagged in arXiv papers. Each script restates the paper's claim, runs one explicit computation with exact arithmetic, and exits with status 0 when the computation gives the result described in the script's header, and with status 1 on any mismatch.

Each check uses only the Python standard library and no network, and takes under a few seconds. From the repository root:

| Paper (arXiv id, version read) | Statement checked | Command |
| --- | --- | --- |
| 2107.07912v1, Theorem 1 | Two F4-linear [8,4] codes equivalent by a symbolwise map, with no semilinear equivalence. | `python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2107_07912_ball_dixon.py` |
| 2205.13752v1, Lemma 2 | A connected Lyndon-word representable graph has two adjacent vertices whose degree sum is N. | `python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2205_13752_lyndon.py` |
| 2212.08288v1, Proposition 3.1 | An inequality on a 3×3 example, alpha = 1/16, beta = 64. | `python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2212_08288_ppt.py` |
| 2302.09660v1, Section 2 | A 2-symplectic structure on T*sl(2,R) in the paper's sense. | `python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2302_09660_ksymplectic.py` |
| 2304.04001v1, Theorem 10(b) | p-adic convergence of the iteration of a Möbius map. | `python -I -B reproduction/flagged-paper-checks-v1/check_arxiv_2304_04001_padic.py` |

Each header names the paper, the version read and the statement checked, and carries the provenance line: found by DeepMind's Formal Papers corpus; confirmed here by an independent check. The scripts were written from the papers' definitions and the corpus's description of its witness; no code from the corpus is used or run.

## What a pass does and does not show

A pass shows that the stated computation, on the stated instance, gives the result the header describes. It reads one arXiv version of each paper. It does not read any journal version, later arXiv version or erratum, and it says nothing about the paper's other results or whether the authors have since corrected the statement. It is not a formal proof.

`receipt.json` records each script's exit status, verdict line and the SHA-256 of its standard output (line endings normalized to `
`). `tests/test_flagged_paper_checks.py` reruns every script against it, checks the exit status and verdict line, and checks that changing a figure in a script makes it exit with status 1.

# M20 public source replay

This package is a documented, hash-bound replay of the historical M20 Lean
source build and its 23 axiom-query groups. It is not a live MathCase checker
and it does not claim a general Collatz theorem.

Start with [`ORIGINAL_REPLAY.md`](ORIGINAL_REPLAY.md). It contains the pinned
source and Mathlib revisions, the clean-clone commands, the smoke and full
replay options, the required 363-module/4,262-query checks, and the preserved
Windows, Linux-container, timeout, and recovery evidence. Use a fresh scratch
output directory for every run and retain partial failures.

The package status is **documented** in the generated [case registry](../CASE_REGISTRY.json).
The saved public-clone replay is historical reference evidence; independent
review remains open. The replay requires Lean 4.33.1, Lake, several gigabytes
of scratch space, and no MathCase provider key or paid service.

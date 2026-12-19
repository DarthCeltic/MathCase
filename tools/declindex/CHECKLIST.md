# Dump checklist

Every dump is loaded with `load-dump` and then checked before anyone uses its numbers.
`python -m declindex check <db> --repo R --prefix TOP [--edges FILE] [--axcheck-output F] [--overlay F] [--source-root DIR]`
runs everything below that can be automatic. Each item reports PASS, FAIL, NOT RUN (an input was not given) or N/A (a kernel-only
check on an index with no kernel rows). The command exits 1 on any FAIL. NOT RUN is never a pass: do the step by hand and say so.

A static index (fidelity `static`) is a name match in source text. Items a and d need kernel rows; the rest also run on a static index.

## a. Completeness (automatic)
- The declaration count in the dump footer equals the rows loaded (the loader already refuses a mismatch; the check recounts from the index).
- Every theorem has a value (`has_value`). A theorem without one means proof bodies were not loaded; references and axioms are then under-reported.
- Zero kind disagreements of the severe kind (kernel says axiom or has no value, source says theorem or def). Any lesser one is listed with its note and must be explained in the report.

## b. Edges resolve across modules (automatic, needs `--prefix`)
- Every edge target that belongs to the repository exists as a node. "Belongs" = the name sits under the repository's top-level name, or is a private name of one of its modules. Count of dangling in-repository targets must be zero.
- Every module import of a repository module points at a module that is in the index. (A static index that left a file out, such as a local patch file, will fail here by design; say so in the report.)
- A per-use native axiom (`<decl>._native.native_decide.ax_N`) is a constant of the repository and has its own row in a real dump; a missing row shows up here.

## c. Required edges (automatic with `--edges FILE`)
`FILE` is JSON: `{"namespace": "A.B.", "edges": [{"source": "x.y", "targets": ["z"]}]}`. Names are written relative to the namespace (which may be empty). Each listed source must be present in the index and must reference every listed target. Use it for the handful of cross-module references a dump has to contain if it is complete; a missing edge means the dump is wrong. NOT RUN without the option.

## d. Axiom footprints (kernel rows only)
- The 20-declaration comparison with `#print axioms` (`axcheck-probe` writes the Lean file; run it in the same toolchain; `check --axcheck-output` reads the result). The sample includes inductive types (one mutual block, two plain). NOT RUN until the Lean output exists; at least 20 declarations must be compared and every axiom list must match.
- The exact list of distinct axioms in the repository with the number of declarations that use each (auxiliary constants folded into their parent).
- Explicit rows, each listing the declarations that depend on it: `sorryAx`, `Lean.ofReduceBool`, `Lean.trustCompiler`, every name with a `_native` component, and every axiom outside `propext`, `Classical.choice`, `Quot.sound`.

## e. Status overlay (automatic with `--overlay`)
- `refuted` is a status with the refuting theorem as its source (`load-overlay`), so a refuted statement never shows as `open`. The refuting declaration must exist and be a theorem.
- The check fails if any statement named as refuted in the overlay is not `refuted` in the index.
- The overlay is a small hand-kept JSONL (see `load-overlay`); it names each refuted statement and the theorem that refutes it. A refuted general definition is not the same as a refuted instance of it: record only what the refuting theorem states.
- Report which refuted statements were on the open list before the overlay (`load-overlay` prints them as `replaced_open_status`).

## f. Module system (automatic with `--source-root` and kernel rows)
- In a module-system build, all source files start with `module` and use `@[expose] public section`. Imports are `public import`; a plain private `import X` fails the check. `import all X` is a deliberate form that reads private bodies; it is allowed and listed.
- Per module: whether proof bodies loaded. The index records `is_module` from the dump and the number of theorems with a value per module. The check fails if any module yields theorems without values.

## What the checklist does not show
It does not re-check any proof (loading an `.olean` never does) and does not prove the dumper correct; item d is the independent check of the axiom lists.

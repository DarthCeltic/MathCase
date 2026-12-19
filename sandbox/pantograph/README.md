# Isolated Pantograph runtime

This image extends the existing Mathlib snapshot with Python and the existing Apache-2.0 PyPantograph package. The Lean/Mathlib snapshot remains the base; this does not replace the separately pinned Lean proof verifier.

The Dockerfile pins the base snapshot tag, records its expected local image ID in the build receipt, and checks out PyPantograph commit `f8aee320ee5550ea2677e414534618a61e7e1497`. The upstream parent commit points at Pantograph submodule commit `842c0fe6`, which pins Lean 4.29.1 and is incompatible with this project's Lean 4.33.1. The build therefore uses the already-present, clean upstream Pantograph commit `92d4818a4b343d7be293731e03359a19e8082626`, whose toolchain matches the pinned project. Both Apache-2.0 license texts and both exact source commits are retained in the image. This compatibility override is explicit and separately recorded; it does not change the upstream PyPantograph parent source.

Before building, verify the base tag still resolves to the expected image ID from the matching M4 cache/snapshot record. Build network is used only to install the pinned build dependencies and fetch the exact Pantograph and Lake dependency commits. Solver execution must use the resulting immutable image ID with `--pull=never`, `--network=none`, read-only mounts/root, bounded CPU/memory/processes, and a disposable writable `/tmp`. Never pass a mutable tag as the runtime identity.

The runtime reports Python/Pantograph/Lean/Lake identities in the process trace. This image alone does not qualify a solver run or a proof: MathCase's pinned Lean kernel verifier and axiom audit remain the acceptance boundary.

# Isolated Lean runtime

This image supplies the project's pinned Lean 4.33.1 toolchain and Git executable to Docker-backed local verification and clean Mathlib snapshot builds. The Dockerfile pins the Ubuntu base by digest and verifies the official Lean release archive by SHA-256. The source release is [Lean 4.33.1](https://github.com/leanprover/lean4/releases/tag/v4.33.1).

Build the image from the MathCase repository root:

```powershell
docker build --tag mathcase/lean-sandbox:4.33.1 --file sandbox/lean/Dockerfile .
docker image inspect mathcase/lean-sandbox:4.33.1 --format '{{.Id}}'
$env:MATHCASE_LEAN_SANDBOX_IMAGE = docker image inspect mathcase/lean-sandbox:4.33.1 --format '{{.Id}}'
```

Set `MATHCASE_LEAN_SANDBOX_IMAGE` to the returned immutable image ID before running MathCase. The verifier has no host-Lean fallback and fails closed if Docker or this image ID is unavailable. The runtime uses `--pull=never`, no network, a read-only root filesystem, read-only project/source mounts, bounded writable scratch space, dropped capabilities, UID 65532, no-new-privileges, 2 CPUs, 4 GiB memory, 128 processes, and the caller's wall-clock timeout. The image ID and isolation profile are recorded in verification receipts. Do not use a mutable image tag as the execution identity.

The image contains Lean core only. Lake package sources must already be present in the selected project snapshot; the isolated proof process does not download dependencies. The current R0b project has no Lake packages and imports Lean core only.

For a Lake project, MathCase snapshots every regular project file, including Lean sources and compiled artifacts, before launching the sandbox. The project snapshot and dependency package sources stay read-only. A per-run 512 MiB `.lake` tmpfs is seeded from the snapshot for disposable Lake state; generated source is placed inside the snapshot, and the resulting compiled artifact is captured through a separate bounded output mount. The verifier records the complete snapshot inventory and content digest in the receipt.

## Local validation — 2026-10-20

The Windows host built and ran image `sha256:4369ceac887f69dfcc4b7247f1f70513da4dcdbb8dfb730f4fad399814b32b1d`. Under the restrictions above, `lean --version` reported Lean 4.33.1 and `MathCaseR0b.lean` printed that `mathcaseNatAddAssoc` does not depend on any axioms. **Historical suite result:** the full Go suite passed with that image ID configured on an earlier source snapshot; subsequent source changes supersede it, and it does not qualify the current tree until the next permitted full run is recorded in the missing-pieces register. This remains a local runtime smoke, not a separate R0b gate receipt.

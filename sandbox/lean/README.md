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

## Execution modes and what a verdict may depend on

The Go verifier has one mode. Every step (the version check, the two builds of the trusted audit modules, the candidate compile, the kernel recheck and the audit) is its own `docker run` container with no network, a read-only root, dropped capabilities and a process limit. There is no host fallback; without Docker and the pinned image the verifier refuses. Untrusted proofs run only in that no-network container.

The Python Pantograph search has a second route, the default host trace `HOST_PROCESS_UNISOLATED`, for a person's own local runs. It is not a verdict path: a candidate it finds counts only after the container steps above compile and audit it.

A verdict depends only on what the isolated audit reads after every compile-step process is gone:

- Each step's container has its own PID namespace and cgroup. After every step the verifier asks the engine whether that container still exists, removes it by force if it does, and requires it to be absent. A container that cannot be shown to be gone ends the request with `COMPILE_PROCESSES_REMAIN`; an answer that cannot be obtained counts as that, not as absence. A step that confirmed this records `container_gone_confirmed`.
- The audit runs in a fresh container that mounts only the bound artifacts, read-only. It never mounts a compile step's output directory and reads none of that step's stdout, stderr or files; the candidate artifact is captured into memory once, after the step's container is gone, and written back as the audit's input. Before the kernel recheck the mounted files must equal those bytes, or the request ends with `AUDIT_INPUT_NOT_RE_DERIVED`.
- After the audit the same files must still equal those bytes, or the request ends with `ARTIFACT_CHANGED_DURING_AUDIT` and no verdict is used.

The controls are in `internal/solver/lean_containment_test.go`. The ones that use a stand-in container engine run with `go test`. The ones that use a real container (a detached child that writes an accept marker after its step ends, the same child after `setsid`, a child that keeps rewriting the output, and a container that outlives its step) run when `MATHCASE_CONTAINMENT_IMAGE` names a local image that has `sh` and `setsid`; the sandbox image above qualifies. Without it they are skipped. The comment-only target controls are in `lean_bound_audit_test.go` and run when `MATHCASE_TEST_LOCAL_LEAN` names the pinned Lean executable.

## Local validation — 2026-10-20

The Windows host built and ran image `sha256:4369ceac887f69dfcc4b7247f1f70513da4dcdbb8dfb730f4fad399814b32b1d`. Under the restrictions above, `lean --version` reported Lean 4.33.1 and `MathCaseR0b.lean` printed that `mathcaseNatAddAssoc` does not depend on any axioms. **Historical suite result:** the full Go suite passed with that image ID configured on an earlier source snapshot; subsequent source changes supersede it, and it does not qualify the current tree until the next permitted full run is recorded in the missing-pieces register. This remains a local runtime smoke, not a separate R0b gate receipt.

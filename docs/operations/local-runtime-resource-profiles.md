# Local MathCase runtime resource profiles

MathCase keeps the Lean proof checker and Pantograph search in separate Docker resource profiles. The defaults remain conservative:

| Workload | Default CPU limit | Default memory limit |
| --- | ---: | ---: |
| Lean verification and snapshot checks | 4 | 8g |
| Pantograph search and replay | 2 | 4g |

Set these environment variables before starting a local MathCase process to override a profile:

```powershell
$env:MATHCASE_LEAN_CONTAINER_CPUS = '6'
$env:MATHCASE_LEAN_CONTAINER_MEMORY = '8g'
$env:MATHCASE_LEAN_IMPORT_TIMEOUT_SECONDS = '180'
$env:MATHCASE_PANTOGRAPH_CONTAINER_CPUS = '3'
$env:MATHCASE_PANTOGRAPH_CONTAINER_MEMORY = '6g'
```

Each resource setting is independent. The standard Mathlib import-only producer defaults to a 60-second limit; `MATHCASE_LEAN_IMPORT_TIMEOUT_SECONDS` accepts a bounded 60–600 seconds and is recorded in the environment hash and receipt. The recovered child import remains fixed at 600 seconds. The currently verified Docker Engine has 10 CPUs and 11.69 GiB of memory. To leave headroom for Docker Desktop and Windows, CPU limits accept decimal values from `0.01` through `8`, and memory limits accept Docker sizes from `1g` through `8g` using `b`, `k`/`kb`, `m`/`mb`, `g`/`gb`, or `t`/`tb`. Invalid or oversized settings fail before Docker starts. Recheck the Engine allocation before raising these hard ceilings on a different machine; a GPU upgrade does not increase Lean's CPU or system-memory budget.

Unset a variable to return that setting to its default:

```powershell
Remove-Item Env:MATHCASE_LEAN_CONTAINER_CPUS -ErrorAction SilentlyContinue
Remove-Item Env:MATHCASE_LEAN_CONTAINER_MEMORY -ErrorAction SilentlyContinue
Remove-Item Env:MATHCASE_LEAN_IMPORT_TIMEOUT_SECONDS -ErrorAction SilentlyContinue
Remove-Item Env:MATHCASE_PANTOGRAPH_CONTAINER_CPUS -ErrorAction SilentlyContinue
Remove-Item Env:MATHCASE_PANTOGRAPH_CONTAINER_MEMORY -ErrorAction SilentlyContinue
```

The Lean settings apply to direct verification, snapshot checks, the warm language-server container, and its one-shot import-only producer. The exact CPU and memory values are included in the warm environment identity and import receipt binding, so a profile change creates a distinct preparation. The Python warm worker and Go receipt consumer share the same native-header, output, and filesystem bounds; a packet outside those bounds is refused.

The warm worker's bind-mounted state defaults to `data/local/state/lean-runtime-warm`. Set `MATHCASE_LEAN_WARM_STATE_ROOT` to an absolute local path on both the warm-worker and MathCase verifier processes when `data/local` is redirected through a junction or slow disk. The Go verifier uses that same root to reopen the producer receipt and its header/dependency files; `ImportPreparationReceiptPath` must point to the packet beneath it. This moves only mutable worker state and the import packet. The sealed Lean snapshot and its imported library stay at their configured paths, and each Docker source path remains in the receipt.

Lean receipts derive their human-readable resource summary from the exact captured Docker arguments. The proof kernel is CPU work; these settings do not expose the GPU to Lean. Pantograph search uses its own adjustable profile.

Proof containers remain per-attempt containers with `--rm`, a pinned image, no network, read-only root and candidate input, dropped capabilities, and bounded writable output. The image and Docker Engine stay available locally, but the current verifier does not reuse a live proof container between attempts. A persistent worker would need a separate, tested isolation and receipt design before it could replace this boundary.

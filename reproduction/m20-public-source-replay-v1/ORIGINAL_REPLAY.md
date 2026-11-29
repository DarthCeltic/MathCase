# Build the original M20 Collatz proof from public sources

This replay compiles the original 363 historical Lean source files and runs their 23 axiom-query groups. The input manifests fix every source SHA-256. The 32-step statement concerns 2,652 listed progressions. The related small symbolic proof has its own runner and different source files.

## Requirements

Install Git, Python 3.11 or later, and the official Lean 4.33.1 toolchain with Lake. With elan installed, use `elan toolchain install leanprover/lean4:v4.33.1`. Choose a scratch folder on a drive with space for the public Git checkouts, the Mathlib dependency cache, and several GB of generated proof files. The Linux-container full replay in [the r2 evidence folder](runs/2026-11-26-full-r2/README.md) took 3 hours, 42 minutes, and 30.318 seconds on one CPU with network disabled. A separate native Windows full replay from the same pinned public sources took 3 hours, 51 minutes, and 54.679 seconds; its replay was not recorded as OS-level network-isolated. See [the native Windows evidence](runs/2026-11-26-native-windows-r1/README.md). Both used an explicit 1,800-second per-module limit; the runner default remains 600 seconds. Actual duration depends on the machine.

```console
cd reproduction/m20-public-source-replay-v1
python bootstrap_original.py ./m20-workspace
python replay_original.py ./m20-workspace ./m20-smoke --smoke
python replay_original.py ./m20-workspace ./m20-full --timeout 1800
```

Bootstrap downloads MathCase from public commit 17174a4a6311eb2e32556d9e4fb38255290a36be and Mathlib from 0df444a360eaa60ab8c11dca51a86af692955474. It checks out the eight official dependency revisions listed in that Mathlib manifest and downloads the public cache for Mathlib.Data.Nat.Prime.Basic, the only external module imported by the 229 shard sources. The optional repeatable `--also-cache Mathlib.Module` flag can prepare dependencies for a different proof in the same scratch space. A successful bootstrap writes `bootstrap-receipt.json`, including the bootstrap script, dependency lock, tool versions, executable hashes, and cache command log hashes. Run the replay with the same Python and Lake executables.

The compiler reads the public source files in the historical order and writes fresh OLEAN files in a new output directory. Each Lean process has one worker and a default ten-minute wall-clock limit per module. The only MathCase compiled artifacts on its import path are generated in that run. Use a fresh output folder for each replay so that an unsuccessful run remains inspectable. Existing unrelated workloads and Git checkouts are unnecessary.

## Fresh-clone recipe

For a clean public-source check, use a new checkout with no credentials and a
new output directory. The replay runner itself then pins the source and
dependency revisions shown above:

```console
git clone --filter=blob:none https://github.com/DarthCeltic/MathCase.git mathcase-replay
cd mathcase-replay
git checkout --detach 695a55835dacc02e5bd6960862c16c849f16ca86
cd reproduction/m20-public-source-replay-v1
python bootstrap_original.py ./m20-workspace
python replay_original.py ./m20-workspace ./m20-full --timeout 1800
```

The outer checkout above is the wrapper revision: it contains the replay
scripts. The bootstrap then creates a separate sparse source checkout at the
exact historical MathCase input commit
`17174a4a6311eb2e32556d9e4fb38255290a36be` and pins Mathlib independently.
The wrapper hashes at the checkout above are the hashes recorded by the clean
replay receipt; later wrapper-preserving commits may be used only after
checking those hashes.

Treat the run as a PASS only when `status.json` says `PASS`, all 363 modules,
23 audit groups, and 4,262 queries are complete, the axiom output contains no
`sorryAx` or `native_decide`, and the recorded source and executable hashes
match the receipt. The path-free [2026-11-28 clean public-clone receipt](runs/2026-11-28-clean-stranger-r1/README.md)
is a reference result from one host, not independent peer review. Preserve a
partial output directory and report its failure rather than replacing it with
a later success.

### Continuing a hash-bound 362-module timeout

If a full run has already completed exactly the first 362 compile stages and
then timed out before the final theorem, `resume_original.py` can continue
that one recorded run without rebuilding its prefix. It first checks the
prior status, stage order, source hashes, OLEAN hashes, runner hash, and
toolchain pins. It requires a new empty output directory and writes a new
continuation receipt. The helper fails closed on a changed, reordered, or
partial prefix; it does not accept a mere directory name as evidence.

```console
python resume_original.py ./m20-workspace ./m20-continuation \
  --resume-from ./m20-full-timeout --lake lake --timeout 1800
```

Use this only when the prior `status.json` is the documented 362-compile
timeout and its hashes pass validation. The continuation still has to compile
the final theorem, run all 23 audit groups, and reach 363 compiles, 4,262
queries, and `PASS`. The focused tests are in
`test_resume_original.py`; they include both rejection controls and a mocked
finalization check for the theorem plus all audit counters. This continuation
route is supplemental evidence, not a substitute for a fresh stranger
replay.

## What the run records

`status.json` tracks the last completed stage and total checks. New v2 run receipts bind the replay script, bootstrap script and receipt, Python, Lake, and Lean executables. `stages.jsonl` records each completed command's exit status, duration, and input/output hashes; the two folders under each output named `sources` and `logs` contain the exact staged source and compiler output. The proof builds 229 original inputs, 133 composition modules, and the final theorem. The final theorem's recorded axiom output is compared with the historical result. All 23 axiom groups must reproduce their recorded text after normalizing platform line endings, cover 4,262 queries, and contain zero sorryAx reports.

The public-runtime replay uses the original source and official Mathlib revision. `historical-mathlib-inventory.sha256` contains 346 OLEAN names and hashes from the old container. The file's SHA-256 is 55431285c8f0d3e71a18991f70c010b411c12f1e138f2e7739adad9cc94c9e69, which the previously published Phase 2 output manifest binds. The runner reports which dependency binaries match those historical bytes. The old image digest, prebuilt intermediary bytes, and same-host logs are historical evidence. An earlier author-side full run reported success and its saved files match the published source/output manifests, but its receipt did not bind the runner script hash. See the [saved-run audit](runs/2026-11-23-artifact-audit/README.md); keep it as an audited historical record, not a runner-bound replay. Two runner-bound full replays passed on November 26. The Linux-container run and its path-free receipt are in [the r2 evidence folder](runs/2026-11-26-full-r2/README.md); the separate native Windows run, receipts, stage hashes, logs, and same-host artifact audit are in [the native Windows evidence folder](runs/2026-11-26-native-windows-r1/README.md). A fresh public-clone replay passed on November 28; its path-free receipt and complete stage manifest are in [the clean stranger replay folder](runs/2026-11-28-clean-stranger-r1/README.md). Independent peer review remains open.

A November 27 native-Windows attempt also preserves a useful failure-and-recovery record: the runner reached 134 module compiles, then Windows denied a progress-status replacement; a run-local recovery completed all 363 compiles, 23 audit groups, and 4,262 queries. See [the Windows recovery record](runs/2026-11-27-windows-recovery-r1/README.md). It reuses that attempt's completed outputs, so it is supplemental evidence rather than an independent stranger replay.

[Original proof bundle](https://github.com/DarthCeltic/MathCase/tree/17174a4a6311eb2e32556d9e4fb38255290a36be/reproduction/m15-m20-r2) · [Historical manifests](https://github.com/DarthCeltic/MathCase/tree/17174a4a6311eb2e32556d9e4fb38255290a36be/reproduction/m20-source-replay-2026-11-18) · [Official Mathlib source](https://github.com/leanprover-community/mathlib4/tree/0df444a360eaa60ab8c11dca51a86af692955474)

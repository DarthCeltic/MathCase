# One case through MathCase

## Two-engine CI walk

Every pull request runs `scripts/check_registry_two_engines.py`,
`scripts/build_go_command_list.py --check` and
`scripts/end_to_end_walk.py`. The first command rebuilds the committed
`CASE_REGISTRY.json` with the Python generator, compares its bytes, validates
the same summary with the Go workbench and checks that the Python connector
reports the same `source_revision`. The second command checks the 34 command
names printed by `go run ./cmd/mathcase`. The walk builds Go, validates the
registry and package index, creates and validates a catalog snapshot, stores a
dossier, then finds and reads the same R0b record through the Python connector.
Go tests and `go vet ./...` run in the same Linux job. A fresh cross-engine
receipt is not claimed: the existing Go M4 replay requires a dossier-bound
Lean execution receipt, while the connector's R0b receipt is a Python/Lean
revision receipt. The walk reports that boundary instead of inventing an
adapter.

The registry's `source_revision` is
`f71be4bcf1a2849d701e5b9f4ccbcb1e386c1f76`. It pins the source tree used for
generated registry and visitor links; it is not a claim that this local
workbench commit is the current public release. The parity check keeps that
distinction explicit.

This is a measured walk of the recorded R0b case, `r0b-nat-add-assoc-v1`:

> For all natural numbers `n`, `m`, and `k`, `(n + m) + k = n + (m + k)`.

The case was chosen because the repository contains the exact Lean source, a
three-checkpoint goal trace, an accepted receipt, a changed-proof rejection,
and a saved replay. The claim is deliberately narrow: a kernel check of this
fixed theorem is not a general statement about how English questions become
Lean propositions.

## What a person can do today

The same record has two paths. The local workbench can record the wording
in an M0 catalog snapshot and store an intake dossier. The MCP can find the
record, read its saved evidence, and (when the pinned Lean executable is
available) compile a source revision and replay the resulting receipt. The
connector never turns the saved goal trace into a fresh hosted proof: the
evidence response says `SAVED_RECORD_READ` and `NOT_RUN_ON_HOST`.

The reproducible walk is:

```text
docker run --rm \
  -v <checkout>:/src -w /src \
  golang:1.27.5 \
  bash -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-pip && python3 -m pip install --break-system-packages -q -r requirements-mcp.txt && python3 scripts/end_to_end_walk.py --work-dir /tmp/mathcase-end-to-end-run'
```

The image used for the walk was `golang:1.27.5`; the earlier walk used
`golang:1.27.4` with digest
`sha256:6c84d962396dfb090cedb41e7ec9e9f979888641bb159a317a2bcb11c4f99bd5`.
The script writes only to the supplied temporary work directory and exits
non-zero when a command that it owns fails. A small Linux image has no Lean
executable, so its fresh Lean check and fresh replay are reported as
`NOT_RUN_ON_HOST`; the saved R0b replay still has to pass.

## Real workbench run

The pinned Go build and the no-provider commands produced these records. Paths
below are relative to the temporary work directory unless marked otherwise.

```text
go version
go version go1.27.4 linux/amd64

That earlier walk was recorded on Go 1.27.4. The current pinned toolchain is
Go 1.27.5 for the standard-library security fixes.

go build -o /tmp/mathcase-end-to-end-run/mathcase ./cmd/mathcase
exit 0

mathcase registry-validate --registry reproduction/CASE_REGISTRY.json
exit 0
{"schema":"mathcase-case-registry-v1","status":"VALIDATED","source_revision":"f71be4bcf1a2849d701e5b9f4ccbcb1e386c1f76","summary":{"packages":82,"runnable":25,"documented":57,"orphaned":0,"cataloged":50,"indexed":50,"runner_wired":25,"packages_without_root_readme":0,"packages_without_native_receipts":8,"receiptless_with_evidence":8,"receiptless_without_evidence":0,"package_manifests":59,"package_manifest_id_mismatches":1},"orphan_packages":[],"duplicate_audit":{"hash_groups":82,"participating_files":747,"extra_files":665}}

mathcase package-index --root . --output /tmp/mathcase-end-to-end-run/package-index.json
exit 0; output: /tmp/mathcase-end-to-end-run/package-index.json

mathcase catalog-build --draft /tmp/mathcase-end-to-end-run/catalog.draft.json --output /tmp/mathcase-end-to-end-run/catalog.snapshot.json
exit 0
{"status":"CREATED","content_sha256":"ffa448503c4487919a9ae7008ad5b59de446d74cf4c7679cc5af5e4ee77582b3","source_count":1,"problem_count":1}

mathcase catalog-validate --snapshot /tmp/mathcase-end-to-end-run/catalog.snapshot.json
exit 0
{"schema_version":"mathcase-catalog-v1","status":"VALIDATED","captured_at":"2026-12-06T00:00:00Z","content_sha256":"ffa448503c4487919a9ae7008ad5b59de446d74cf4c7679cc5af5e4ee77582b3","source_count":1,"problem_count":1,"rights_status_counts":{"CLEARED":1,"PENDING_REVIEW":0,"RESTRICTED":0,"UNKNOWN":0}}

mathcase case-init --snapshot /tmp/mathcase-end-to-end-run/catalog.snapshot.json --problem-id r0b-nat-add-assoc --case-id r0b-case-end-to-end --created-at 2026-12-06T00:00:00Z --snapshot-reference docs/end-to-end/r0b-catalog.snapshot.json --output /tmp/mathcase-end-to-end-run/r0b-intake-dossier.json
exit 0
{"schema_version":"mathcase-case-init-output-v1","status":"CREATED_UNASSESSED","case_id":"r0b-case-end-to-end","problem_id":"r0b-nat-add-assoc","m0_status":"PROVEN","catalog_snapshot_sha256":"ffa448503c4487919a9ae7008ad5b59de446d74cf4c7679cc5af5e4ee77582b3","catalog_snapshot_path":"docs/end-to-end/r0b-catalog.snapshot.json","problem_statement_sha256":"2469ccfee3d2bc9cd881341676db15f1eddf6e2da82aefe2ebf951aff6a867a6","source_count":1,"lean_statement_loaded":true}

mathcase dossier-store --dossier /tmp/mathcase-end-to-end-run/r0b-intake-dossier.json --store-root /tmp/mathcase-end-to-end-run/dossier-store
exit 0
{"schema_version":"mathcase-dossier-store-receipt-v1","status":"STORED_IMMUTABLY","case_id":"r0b-case-end-to-end","content_sha256":"02b15f1c563743e5181e8dbb02bb59e0469ed59fdd4dd38c439cdf7738e64d07","relative_path":"cases/r0b-case-end-to-end/02b15f1c563743e5181e8dbb02bb59e0469ed59fdd4dd38c439cdf7738e64d07.json","size":3985}
```

The same walk was run through the existing Python connector on Windows. The
saved packet replay was independent of the fresh compiler run:

```text
python -I -B proofs/r0b/teaching-trace-v1/replay.py --check-saved
PASS_SAVED_R0B_TEACHING_TRACE checkpoints=3
exit 0

mathcase_find_case("Does natural-number addition satisfy Nat.add_assoc?")
[{"case_id":"r0b-nat-add-assoc-v1","availability":"saved-lean-goal-trace"}]

mathcase_get_evidence("r0b-nat-add-assoc-v1")
execution_status=SAVED_RECORD_READ
lean_status=NOT_RUN_ON_HOST
saved_trace_replay=PASS_SAVED_R0B_TEACHING_TRACE
receipt_file_sha256=e9cd72f6f0bce61735fde6a2c32c1ad2ab1ebe4206406fb9ded0a4068079e829

mathcase_check_lean_revision(source=proofs/r0b/MathCaseR0b.lean, attempt_label="end-to-end-windows")
status=target_accepted
receipt_sha256=8e32a5394af215903cd9d0b976a69d5ed221153b3f79910439d7b65beea5979f
toolchain=Lean (version 4.33.1, x86_64-w64-windows-gnu, commit 819816b2e0a3bf405af45ae5c7af2491d8f5bee6, Release)
helper_lemmas=["Nat.add_succ"]

mathcase_replay_lean_revision(receipt)
status=REPLAY_MATCH
receipt_sha256=8e32a5394af215903cd9d0b976a69d5ed221153b3f79910439d7b65beea5979f

mathcase_check_lean_revision(source with "rw [ih]" changed to "rfl")
status=target_rejected, exit_code=1
diagnostic=Tactic `rfl` failed: the left-hand side ... is not definitionally equal to the right
```

That changed source is never accepted as a proof of the original target. The
fresh Windows receipt is an ephemeral run record; the saved trace receipt
remains byte-for-byte unchanged.

## The 34 Go commands

The command inventory below is the complete `cmd/mathcase` tool list on this
commit. `PASS` means the exact command was run in the recorded Docker image and
the output/file above is real. `NOT RUN` marks a limit: the command
needs a different evidence object, a private review store, an external
provider, or a Lean/Pantograph image that is not part of this case. No output
or file is claimed for a command marked `NOT RUN`.

| # | Command | Result for R0b | Why / file |
|---:|---|---|---|
| 1 | `verify` | NOT RUN | R0b is a proof packet, not a `mathcase-package-v1` directory. |
| 2 | `package-index` | PASS, exit 0 | Repository index; `/tmp/mathcase-end-to-end-run/package-index.json`. |
| 3 | `case-init` | PASS, exit 0 | M0 intake; `r0b-intake-dossier.json`. |
| 4 | `catalog-build` | PASS, exit 0 | `catalog.snapshot.json`. |
| 5 | `catalog-validate` | PASS, exit 0 | Reopens the exact snapshot; no new file. |
| 6 | `registry-validate` | PASS, exit 0 | Reopens `reproduction/CASE_REGISTRY.json`; no new file. |
| 7 | `telescope-rank` | NOT RUN | Requires a feature-evidence file and ranked M0 corpus for this case. |
| 8 | `taste-split` | NOT RUN | Requires the approved Mathlib proof-pair dataset and source checkout. |
| 9 | `taste-labels-build` | NOT RUN | Requires the pinned taste replay manifest, labels and execution report. |
| 10 | `taste-labels-validate` | NOT RUN | Same pinned taste evidence is absent from this case. |
| 11 | `taste-validate` | NOT RUN | Requires a complete taste pair-set and replay audit. |
| 12 | `retrieve-local` | NOT RUN | R0b has no retrieval request/skeleton corpus. |
| 13 | `retrieve-evaluate` | NOT RUN | Requires human relevance judgments bound to retrieval output. |
| 14 | `score-proof` | NOT RUN | Requires a typed M4 receipt and proof metrics/dossier. |
| 15 | `proof-dependencies` | NOT RUN | Requires an execution-bound M4 receipt and M0 problem file. |
| 16 | `solve-local` | NOT RUN | Requires a selected Lean project, sandbox image and solver context. |
| 17 | `solve-local-validate` | NOT RUN | No `solve-local` result or pinned images exist for this case. |
| 18 | `solve-provider` | NOT RUN | Provider dispatch is disabled; it would need explicit credentials and a cost acknowledgement. |
| 19 | `classroom-serve` | NOT RUN | Classroom accounts/data are a separate surface, not part of R0b. |
| 20 | `attackability-forecast-validate` | NOT RUN | Requires a stored forecast artifact and exact M0 IDs. |
| 21 | `pose-local` | NOT RUN | Requires a dossier, M7 evidence and run ledger. |
| 22 | `falsify-local` | NOT RUN | Requires the same M7/dossier evidence plus a solver configuration. |
| 23 | `gate-assess` | NOT RUN | Requires V3–V7 assessment JSON, evidence root and reviewer trust. |
| 24 | `m4-replay` | NOT RUN | Requires an existing dossier, M4 receipt, Lean snapshot and sandbox. |
| 25 | `formalizer-run` | NOT RUN | Provider formalization is disabled and has no clearance/cost ledger. |
| 26 | `dossier-revise-m4` | NOT RUN | No execution-bound M4 receipt is attached to the intake dossier. |
| 27 | `dossier-attach-queue-m4` | NOT RUN | No frozen queue plan or solver receipt exists for this case. |
| 28 | `dossier-attach-m6` | NOT RUN | No M4/M6 execution chain exists. |
| 29 | `dossier-read-m6` | NOT RUN | No M6 dossier is stored for the case. |
| 30 | `dossier-revise-formalizer-candidate` | NOT RUN | No content-addressed formalizer artifact exists. |
| 31 | `formalizer-assess-v3-candidate` | NOT RUN | No formalizer artifact or typed review exists. |
| 32 | `dossier-store` | PASS, exit 0 | Immutable intake store; `dossier-store/cases/r0b-case-end-to-end/02b15f1c...json`. |
| 33 | `dossier-audit` | NOT RUN | A full audit needs all V3–V7 roots and append-only ledgers. |
| 34 | `dossier-verify` | NOT RUN | Delivery verification needs the completed dossier and every bound evidence root. |

The `--help` form of every command was also inspected in the same pinned
Docker image; it only printed the command's required inputs and wrote no
files. A missing input is not presented as a successful mathematical run.

## What reaches the MCP today

| Loop part | MCP reachable today? | Existing command/tool or next exposure |
|---|---|---|
| Pin the question and preserve wording | No | Go `case-init`; expose an M0 intake tool only after its snapshot contract is defined. |
| Choose what to attack | No | Go `telescope-rank`; expose a read-only ranked-result tool. |
| Pose a new problem | No | Go `pose-local`; expose only a receipt-bound proposal tool. |
| Try to break it | No | Go `falsify-local`; expose bounded attempts and their receipts. |
| Solve or prove | **Yes, narrowly** | `mathcase_get_lean_revision_case`, `mathcase_check_lean_revision`, and `mathcase_replay_lean_revision` for the frozen R0b target. No general Lean worker is hosted. |
| Retrieve related proofs | No | Go `retrieve-local` / `retrieve-evaluate`; both need their exact snapshot and evidence roots. |
| Judge proof quality | No | Go `score-proof` and taste commands; no human-rated taste surface is exposed. |
| Explain | No | Go dossier/expositor commands; the MCP returns the saved R0b explanation only through evidence. |
| Check and replay a registered answer | **Yes** | `mathcase_find_case`, `mathcase_get_evidence`, the Lean revision tools above, and `mathcase_replay`; all returns stay bound to receipts. |
| Registry and package integrity | No | Go `registry-validate` and `package-index`; these are repository operations, not hosted claims. |
| Gates, dossier and signing | No | Go `gate-assess`, `dossier-store`, `dossier-audit`, and `dossier-verify`; no hosted signing or provider path. |

## What this walk does not cover

The walk joins the two existing systems without pretending they are one
runtime. The Go side pins and stores an M0 case; the Python side finds the
record, verifies the saved trace, and can compile/replay a fresh revision when
the pinned Lean executable is present. Provider calls, paid calls, a general
Lean worker, retrieval, taste ratings, falsification, and completed dossier
gates remain unexposed. That is the wiring list for a future integration
part, not an assertion that those parts already run through the MCP.

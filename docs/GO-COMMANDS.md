# Go workbench commands

This list is generated from the command names printed by `go run ./cmd/mathcase`; it is not a second hand-written registry.
The workbench is command-line only. A command marked with provider or Lean requirements does not run those services implicitly.

| Command | What it is for | Requirements |
| --- | --- | --- |
| `verify` | Verify a package's bound files and optional checker. | package directory and bound files; --run-checker is optional. |
| `package-index` | List portable package manifests and integrity boundaries. | repository or evidence root. |
| `catalog-build` | Build a catalog snapshot from a strict draft. | strict draft JSON and a new output path. |
| `catalog-validate` | Validate a catalog snapshot's hashes and rights metadata. | immutable M0 catalog snapshot. |
| `registry-validate` | Validate the generated reproduction case registry. | generated CASE_REGISTRY path. |
| `case-init` | Create an immutable case intake record. | M0 snapshot, problem and case IDs, and a new output path. |
| `telescope-rank` | Rank M0 problems from M1 feature rows and hash-pinned feature evidence. | M0 snapshot, M1 feature JSON, hash-pinned evidence root and new output path. |
| `taste-validate` | Validate a Mathlib proof-pair dataset against pinned source, replay and execution evidence. | proof-pair JSON, pinned Mathlib revision/image, replay manifest, evidence root and execution report path. |
| `taste-split` | Write a stable split manifest for an approved Mathlib proof-pair dataset. | proof-pair JSON, M0 snapshot, pinned Mathlib source root, evidence root, seed and output path. |
| `taste-labels-build` | Build candidate taste labels and a hash-bound label-to-replay link. | proof-pair JSON, pinned Mathlib revision/image, replay evidence, execution report and output paths. |
| `taste-labels-validate` | Validate taste labels against pinned simplification, replay and Lean evidence. | labels/pairs JSON, pinned Mathlib revision/image, evidence root and execution report path. |
| `retrieve-local` | Retrieve ranked local evidence for a request from an M0 snapshot and bounded proof files. | M0 snapshot, retrieval request, proof root, source root and new output path. |
| `retrieve-evaluate` | Evaluate a retrieve-local ranked output against its request, judgments and evidence. | request, retrieval output, M0 snapshot, proof root, judgments, evidence root and output path. |
| `score-proof` | Score a proof request using pinned metrics, Lean, optional R0b and dossier receipts. | score request, M0 problem, pinned metrics/M4/R0b/v5 receipts as applicable and output path. |
| `proof-dependencies` | Inventory direct proof dependencies from an M4 receipt and M6 execution chain. | M0 problem, M4 receipt, M6 directory and output path. |
| `solve-local` | Run a bounded local Lean, Pantograph and solver attempt without a provider. | Lean project, Docker, Python/Pantograph, pinned Lean/Pantograph images and bounded local inputs. |
| `solve-local-validate` | Validate a local solver result against its problem, images and execution receipts. | problem, solver result, Docker/images, receipt root and retrieval/output digests. |
| `solve-provider` | Dispatch an explicitly authorized provider-backed solver under API and spend controls. | provider credentials/base URL, route authorization, cost journal, explicit --dispatch and budget. |
| `classroom-serve` | Serve the local classroom/review HTTP service; non-loopback use requires TLS. | local data/bootstrap token; TLS certificate and key for non-loopback. |
| `attackability-forecast-validate` | Validate an attackability forecast against pinned M0 problem and statement digests. | M0 problem/catalog/statement digests and forecast store root. |
| `pose-local` | Build mutation proposals from trusted signed-parent dossier references. | signed-parent request, dossier root, trusted signers, evidence/artifact/receipt roots and ledgers. |
| `falsify-local` | Check a provenance-bound M2 proposal for counterexamples with bounded evidence. | proposal, Lean project, Docker/Pantograph/Lean images and snapshot; optional Z3 and signed-parent roots. |
| `gate-assess` | Assess V3–V7 evidence for an existing dossier. | dossier, validated catalog snapshot, V3–V7 evidence root, Lean source, reviewer trust and output. |
| `m4-replay` | Replay a dossier-bound M4 Lean proof in an isolated pinned environment. | dossier/proof, Docker, pinned Lean snapshot/toolchain and optional project root. |
| `formalizer-run` | Run a provider formalizer under explicit API, artifact, timeout and spend controls. | provider credentials/base URL, route authorization, explicit --dispatch, artifact root, ledgers and budget. |
| `dossier-revise-m4` | Write a dossier revision linking a validated M0 snapshot and Lean receipt. | existing dossier, validated catalog snapshot, execution-bound Lean receipt and output. |
| `dossier-attach-queue-m4` | Attach queued M4 Lean/Pantograph evidence under pinned image and catalog checks. | intake dossier, catalog snapshot, plan ID, Docker, pinned Lean/Pantograph images and output. |
| `dossier-attach-m6` | Attach an exact M6 execution chain to a parent dossier after binding its M4 receipt. | parent dossier, M4 receipt, M6 metrics/store roots, project root and parent digest. |
| `dossier-read-m6` | Read M6 evidence from the immutable dossier store by case and dossier digest. | case and dossier digest, project root and dossier store root. |
| `dossier-revise-formalizer-candidate` | Write a dossier revision attaching a content-addressed formalizer artifact. | dossier, formalizer artifact root/digest and output. |
| `formalizer-assess-v3-candidate` | Assess a content-addressed formalizer artifact against a typed V3 review. | formalizer artifact root/digest, typed V3 review and output. |
| `dossier-store` | Store a complete or incomplete dossier as a content-addressed immutable snapshot. | dossier JSON and private content-addressed store root. |
| `dossier-audit` | Audit a dossier's pinned catalog, evidence, formalizer and cost/run-ledger bindings. | dossier, validated catalog, evidence/formalizer/Lean roots and cost/run ledgers. |
| `dossier-verify` | Verify an immutable dossier and its evidence, cost and run-ledger bindings. | case/dossier digest, catalog, evidence/formalizer/Lean roots and cost/run ledgers. |
| `research-case` | Create, list, review, search, plan, pause and resume owner-local research cases and export their immutable history. | an owner-local evidence root; the action (create, list, export, review, search, suggest-related, status, plan, run-local-roles, pause, resume) comes first. |
| `verify-imported-proof` | Check an imported or operator-authored Lean proof term in the pinned sandbox and write an imported-proof packet. | exact problem JSON, validated M0 catalog snapshot, one proof term or proof-worker response, Docker, a pinned Lean image and snapshot manifest, receipt root. |
| `dossier-attach-imported-proof` | Attach a verified imported-proof packet and its Lean receipt to an unsigned dossier revision. | unsigned dossier, imported-proof packet, validated M0 catalog snapshot, receipt root, artifact root and a new output path. |
| `dossier-sign` | Sign a stored dossier with a trusted Ed25519 signer after checking its evidence bindings. | dossier store root, case ID, dossier digest, signer ID and private key, trusted-signers file, evidence and receipt roots. |

Generated command count: **38**.

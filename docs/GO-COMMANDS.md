# Go workbench commands

This list is generated from the command names printed by `go run ./cmd/mathcase`; it is not a second hand-written registry.
The workbench is command-line only. A command marked with provider or Lean requirements does not run those services implicitly.

| Command | What it is for | Requirements |
| --- | --- | --- |
| `verify` | Verify a package's bound files and optional checker. | none beyond the source checkout and declared local inputs. |
| `package-index` | List portable package manifests and integrity boundaries. | none beyond the source checkout and declared local inputs. |
| `catalog-build` | Build a catalog snapshot from a strict draft. | none beyond the source checkout and declared local inputs. |
| `catalog-validate` | Validate a catalog snapshot's hashes and rights metadata. | none beyond the source checkout and declared local inputs. |
| `registry-validate` | Validate the generated reproduction case registry. | none beyond the source checkout and declared local inputs. |
| `case-init` | Create an immutable case intake record. | none beyond the source checkout and declared local inputs. |
| `telescope-rank` | Rank M0 problems from M1 feature rows and hash-pinned feature evidence. | none beyond the source checkout and declared local inputs. |
| `taste-validate` | Validate a Mathlib proof-pair dataset against pinned source, replay and execution evidence. | none beyond the source checkout and declared local inputs. |
| `taste-split` | Write a stable split manifest for an approved Mathlib proof-pair dataset. | none beyond the source checkout and declared local inputs. |
| `taste-labels-build` | Build candidate taste labels and a hash-bound label-to-replay link. | none beyond the source checkout and declared local inputs. |
| `taste-labels-validate` | Validate taste labels against pinned simplification, replay and Lean evidence. | none beyond the source checkout and declared local inputs. |
| `retrieve-local` | Retrieve ranked local evidence for a request from an M0 snapshot and bounded proof files. | none beyond the source checkout and declared local inputs. |
| `retrieve-evaluate` | Evaluate a retrieve-local ranked output against its request, judgments and evidence. | none beyond the source checkout and declared local inputs. |
| `score-proof` | Score a proof request using pinned metrics, Lean, optional R0b and dossier receipts. | none beyond the source checkout and declared local inputs. |
| `proof-dependencies` | Inventory direct proof dependencies from an M4 receipt and M6 execution chain. | none beyond the source checkout and declared local inputs. |
| `solve-local` | Run a bounded local Lean, Pantograph and solver attempt without a provider. | none beyond the source checkout and declared local inputs. |
| `solve-local-validate` | Validate a local solver result against its problem, images and execution receipts. | none beyond the source checkout and declared local inputs. |
| `solve-provider` | Dispatch an explicitly authorized provider-backed solver under API and spend controls. | provider credentials and an explicit operator dispatch. |
| `classroom-serve` | Serve the local classroom/review HTTP service; non-loopback use requires TLS. | none beyond the source checkout and declared local inputs. |
| `attackability-forecast-validate` | Validate an attackability forecast against pinned M0 problem and statement digests. | none beyond the source checkout and declared local inputs. |
| `pose-local` | Build mutation proposals from trusted signed-parent dossier references. | none beyond the source checkout and declared local inputs. |
| `falsify-local` | Check a provenance-bound M2 proposal for counterexamples with bounded evidence. | none beyond the source checkout and declared local inputs. |
| `gate-assess` | Assess V3â€“V7 evidence for an existing dossier. | none beyond the source checkout and declared local inputs. |
| `m4-replay` | Replay a dossier-bound M4 Lean proof in an isolated pinned environment. | pinned Lean/Docker evidence and an existing dossier. |
| `formalizer-run` | Run a provider formalizer under explicit API, artifact, timeout and spend controls. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-revise-m4` | Write a dossier revision linking a validated M0 snapshot and Lean receipt. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-attach-queue-m4` | Attach queued M4 Lean/Pantograph evidence under pinned image and catalog checks. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-attach-m6` | Attach an exact M6 execution chain to a parent dossier after binding its M4 receipt. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-read-m6` | Read M6 evidence from the immutable dossier store by case and dossier digest. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-revise-formalizer-candidate` | Write a dossier revision attaching a content-addressed formalizer artifact. | pinned Lean/Docker evidence and an existing dossier. |
| `formalizer-assess-v3-candidate` | Assess a content-addressed formalizer artifact against a typed V3 review. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-store` | Store a complete or incomplete dossier as a content-addressed immutable snapshot. | none beyond the source checkout and declared local inputs. |
| `dossier-audit` | Audit a dossier's pinned catalog, evidence, formalizer and cost/run-ledger bindings. | none beyond the source checkout and declared local inputs. |
| `dossier-verify` | Verify an immutable dossier and its evidence, cost and run-ledger bindings. | none beyond the source checkout and declared local inputs. |

Generated command count: **34**.

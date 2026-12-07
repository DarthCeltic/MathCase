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
| `telescope-rank` | Rank saved evidence candidates for a telescope view. | none beyond the source checkout and declared local inputs. |
| `taste-validate` | Validate the taste-style reference configuration. | none beyond the source checkout and declared local inputs. |
| `taste-split` | Split a taste proposal into reviewable variants. | none beyond the source checkout and declared local inputs. |
| `taste-labels-build` | Build labels for taste review records. | none beyond the source checkout and declared local inputs. |
| `taste-labels-validate` | Validate generated taste labels. | none beyond the source checkout and declared local inputs. |
| `retrieve-local` | Retrieve local evidence without a provider. | none beyond the source checkout and declared local inputs. |
| `retrieve-evaluate` | Evaluate retrieved evidence against a claim. | none beyond the source checkout and declared local inputs. |
| `score-proof` | Score proof metrics from a structured request. | none beyond the source checkout and declared local inputs. |
| `proof-dependencies` | List proof dependencies for a dossier. | none beyond the source checkout and declared local inputs. |
| `solve-local` | Run a local solver attempt without a provider. | none beyond the source checkout and declared local inputs. |
| `solve-local-validate` | Validate a local solver result. | none beyond the source checkout and declared local inputs. |
| `solve-provider` | Run an explicitly authorized provider-backed solver. | provider credentials and an explicit operator dispatch. |
| `classroom-serve` | Serve a local classroom or review session. | none beyond the source checkout and declared local inputs. |
| `attackability-forecast-validate` | Validate an attackability forecast. | none beyond the source checkout and declared local inputs. |
| `pose-local` | Pose a local claim and its assumptions. | none beyond the source checkout and declared local inputs. |
| `falsify-local` | Search local evidence for a counterexample. | none beyond the source checkout and declared local inputs. |
| `gate-assess` | Assess a claim against configured gates. | none beyond the source checkout and declared local inputs. |
| `m4-replay` | Replay a dossier-bound M4 Lean proof. | pinned Lean/Docker evidence and an existing dossier. |
| `formalizer-run` | Run the local formalizer on a dossier. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-revise-m4` | Revise a dossier with M4 evidence. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-attach-queue-m4` | Attach queued M4 evidence to a dossier. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-attach-m6` | Attach M6 evidence to a dossier. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-read-m6` | Read M6 dossier evidence. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-revise-formalizer-candidate` | Revise a dossier with a formalizer candidate. | pinned Lean/Docker evidence and an existing dossier. |
| `formalizer-assess-v3-candidate` | Assess a V3 formalizer candidate. | pinned Lean/Docker evidence and an existing dossier. |
| `dossier-store` | Store a dossier immutably. | none beyond the source checkout and declared local inputs. |
| `dossier-audit` | Audit stored dossier bindings. | none beyond the source checkout and declared local inputs. |
| `dossier-verify` | Verify dossier evidence and hashes. | none beyond the source checkout and declared local inputs. |

Generated command count: **34**.

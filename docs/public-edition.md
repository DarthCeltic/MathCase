# Public edition support and limits

## Included routes

- **Real Case Desk:** `python -B scripts/start_public_case_desk.py` runs the actual frontend and Python backend in a read-only public profile. Its explicit manifest permits only three selected saved cases and their checked evidence. No keys, Go, Lean, or package installs are needed for this reading path.
- **Static saved demo:** root `index.html` loads only included data and assets. It is read-only and makes no outbound requests.
- **Go CLI:** `go run ./cmd/mathcase` exposes the source workflows listed by its usage output. Provider dispatch requires explicit flags and owner/item authorization files supplied by the operator.
- **Python connector:** `python -m mathcase.connect.mcp_server` exposes public evidence reads and an [exact fraction identity check](mathcase-mcp-fractions.md). The check returns a receipt with a board link and runs with local integer arithmetic.
- **Tavily BYOK search:** `python -m mathcase.tavily --statement-file PATH` dispatches one bounded basic search for the operator's exact statement when `TAVILY_API_KEY` is set. It returns bounded JSON on stdout and does not persist a key or result. It does not check account balance or plan before dispatch.
- **Local Lean proof:** `proofs/r0b/MathCaseR0b.lean` rebuilds the known theorem `Nat.add_assoc` using Lean core only. `lake build` compiles the proof; `lake env lean MathCaseR0b.lean` also prints the axiom report.
- **BYOK provider protocol adapters:** Go code supports OpenAI Chat Completions, Anthropic Messages, and Google Gemini request formats. Nebius can be used only if the operator supplies a compatible endpoint and exact model identity.

## Evidence roles

- **Nebius:** historical candidate generator for the prime-divisibility example. Its saved answer is not the proof verdict.
- **Lean:** checks the exact formal statement and proof under the recorded toolchain. The included static demo preserves the limited historical result; the local setup independently rebuilds the separate R0b core-only example.
- **Tavily:** the site shows a bounded summary and six title-and-URL source locators from a separate historical search, without excerpts. The standalone public adapter can perform new, operator-initiated searches; it does not recreate that saved record or feed proof verification. Returned snippets are untrusted source leads, not proof or novelty evidence.

## Working with saved and new cases

The public Case Desk serves the three saved cases listed in [the public manifest](../public-case-desk.json). For new claims, use the [visitor board](https://darthceltic.github.io/mathcase/visitor/) or the [hosted MCP](hosted-mcp.md). For a fresh local proof check, follow [the pinned checker instructions](LOCAL_DEVELOPMENT.md).

## AI role boundary

The connected AI is the proposer; MathCase remains the local checker and
receipt authority. Pipeline events may be labelled proposer, formalizer,
critic, or explainer, and the response reports their checker outcomes. The
role prompts preserve the original wording, assumptions and unchecked scope.
They do not call a provider, store OAuth credentials, or spend paid credits.

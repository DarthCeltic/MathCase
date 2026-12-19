# MathCase roadmap

MathCase already records checked mathematics precisely. The next work makes those records uniform, visible in the product, and measurable. Items are listed in priority order.

## 1. One evidence package, one verifier

Today each research package has its own folder layout and its own audit, verify, and test scripts. Consecutive packages in a series share most of their code.

- Define a `mathcase-package-v1` manifest with these fields:
  - the exact statement
  - the claim scope: bounded computation, independently recomputed, or Lean kernel-checked
  - inputs, command, and toolchain or image digest
  - outputs with their SHA-256 hashes
  - a `supersedes` link for replacement versions
- Add a single `mathcase verify <package>` command built on the existing Go receipt machinery.
- Run every package's verifier in CI, not just the unit tests.

**Done when:** one command verifies any package, and per-package scripts are needed only for genuinely new mathematics.

## 2. Research results as cases

Once packages share a format, show them in the Case Desk next to the saved examples: the statement, trust level, receipts, history, and what replaced what. Generate a ledger of every claim MathCase makes, with its exact scope and status.

**Done when:** each entry in [RESULTS.md](RESULTS.md) can be opened as a case.

## 3. A visible trust ladder

Mark every result with exactly one level:

1. **Computed:** one implementation produced the result.
2. **Recomputed:** an independent second implementation agrees.
3. **Kernel-checked:** Lean's kernel accepted the exact statement, and the axiom report was audited.

Promote results up the ladder on purpose. For example, turn the computed residue-class counts for the 27-step Collatz rule into Lean theorems, as was already done for the 22-step rule.

## 4. From instances to theorems

Prefer general lemmas over growing lists of instances. The power-of-two lift lemma covers infinitely many cases with one proof; a new family row adds very little. Collatz work should state the general parity-count descent theorem once, with the step count and odd count as parameters, rather than one package per pair.

## 5. A measured model loop

Run the governed proof loop on a fixed, published problem set and report:

- the pass rate at a fixed number of attempts
- the cost per solved problem
- how often verifier feedback turns a rejected attempt into an accepted one

Keep the problem set, the prompts, and every receipt so the run can be repeated.

## 6. Reproducibility from a clean machine

- Add a `mathcase doctor` command that reports which features work on the current machine, covering Python, Go, Docker, the Lean image, and dependencies.
- Write receipts with repository-relative paths so they never contain machine-local paths.
- Publish pinned Lean images so that a replay does not depend on one local cache.

## 7. Smaller, clearer code

- Split `scripts/serve_ui_preview.py` and the `cmd/mathcase` package by concern.
- Move shared hashing and JSON helpers into one library.
- Keep large generated scan data out of the main source tree, compressed or in a separate evidence store.

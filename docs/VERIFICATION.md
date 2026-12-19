# Verification and saved receipts

MathCase keeps the question, formal statement, proof and explanation as separate review targets. A passing proof check does not establish that the formal statement matches the intended question, that the explanation is faithful, or that the result is new.

| Check | What it establishes | What remains separate |
|---|---|---|
| Statement review | The exact formal proposition is compared with the source-backed informal statement, assumptions and boundary cases. | Proof validity and explanation quality. |
| Kernel and axiom checks | The configured Lean environment accepts the exact candidate and its recorded axioms satisfy the applicable policy. | Statement fidelity, novelty and human meaning review. |
| Explanation review | A reviewer assesses the draft against the formal result and intended audience. | Identity/trust validation and any other missing delivery gate. |
| Receipt integrity | Saved source, request, response and check artifacts match their recorded identities. | A new execution or independent acceptance decision. |

New statement/proof checks use the configured independent Lean job and axiom audit, bound to the exact toolchain, imports, source/snapshot and candidate. Reusable import readiness is setup evidence; it does not replace a fresh check of the selected statement or proof. Missing, incompatible or changed inputs must remain unavailable or failed rather than inheriting an earlier pass.

## Read the saved examples

Open the [saved-case guide](portable-hero/README.md) and use the ordinary Case Desk **History**, **Sources** and exact-record readers.

- The prime-divisibility parent retains the original rejected model attempt, compiler feedback, corrected proof and saved Lean/axiom receipts.
- The separate arithmetic witness shows why the unrestricted composite-divisor statement fails. It is not described as input to an earlier model call.
- The linked √2 child retains its source, exact captured parent dependency and compiled child record. Reading it checks saved bindings rather than recompiling it.

Opening these records sends no provider request, runs no new proof check and promotes no review or delivery gate. A saved `PASS` belongs to its exact historical inputs. Known-result checking and library reuse are not novelty claims; explanation drafts remain drafts until their own review is complete.

Source-use permissions, paid-dispatch limits, signing requirements and locked-evaluation/training restrictions remain separate controls. See statement faithfulness, [gate assessment](GATE_ASSESS.md), [source-use policy](CORPUS_SOURCE_POLICY.md) and [budget reconciliation](CAMPAIGN_BUDGET_RECONCILIATION.md).

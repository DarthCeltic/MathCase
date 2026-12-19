# Local checked-lemma imports

`verify-imported-proof` can run one local proof using one earlier MathCase-checked theorem. The source must have a passed execution-bound Lean receipt, its exact problem JSON, and a passed imported-proof packet that binds the human M0 statement review and source-use decision.

Example:

```powershell
mathcase verify-imported-proof `
  --problem .\consumer-problem.json `
  --catalog-snapshot .\consumer-m0-catalog.json `
  --proof-term .\consumer-proof.txt `
  --packet-output .\consumer-packet.json `
  --lean-snapshot-manifest .\lean-snapshot.json `
  --lean-image sha256:<pinned-image-digest> `
  --receipt-root .\lean-receipts `
  --imports Init `
  --dependency-problem .\source-problem.json `
  --dependency-receipt .\source-lean-receipt.json `
  --dependency-packet .\source-imported-proof-packet.json `
  --timeout 2m
```

All three dependency inputs are required together. The current version accepts one `MathCaseCandidate` module at a time. It reopens the source receipt, checks the source proof packet and exact artifact bytes, and requires source and consumer to use the same qualified snapshot, image, and Lean toolchain. The prior artifact is mounted read-only at the front of `LEAN_PATH`; the new proof is compiled under a distinct module name to avoid redeclaring the source theorem.

The consumer receipt embeds the source receipt, source problem, source packet, and compiled artifact bytes with their digests, so the dependency can be reopened after the temporary Docker mount is removed. The attempt still uses a per-run `--rm` container, pinned image, disabled network, read-only root, and bounded CPU, memory, output, and time. It does not reuse a live proof container.

A passed result means Lean accepted the exact consumer statement and proof under the configured axiom policy. The packet keeps M0/M4 and novelty separate; it does not promote dossier gates or claim new mathematics. The independent consumer M0 review and source-use decision remain required before the import command will run.

# Independent review checklist

This is a checklist for a person reviewing MathCase from the public repository.
It is not an approval, signature, M0 review, or M4 promotion. A reviewer may
check software reproduction, mathematical wording, or both.

## Quick check for a result with both Python and Lean evidence

Run the two commands in the [Ising package](ising-fixed-density-log-concavity-v1/README.md).
In the Lean receipt, check the pinned source and toolchain, the exact
declaration names, the exit code, and the raw `#print axioms` output.
The Lean result assumes the count hypotheses. The Python receipt checks
named finite boards. Use the written proof to review the count argument
and report which part you checked.

## 1. Reproduce the bounded 23/14 check

1. Start from a clean checkout and use the pinned command in
   [`collatz-parity-envelopes-2026-11-v1/README.md`](collatz-parity-envelopes-2026-11-v1/README.md).
2. Record the exact commit, Lean version, operating system, command, elapsed
   time, exit code, source hashes, and the printed axiom lists.
3. Confirm that the result is only: for `n >= 3` with at most 14 odd inputs in
   the first 23 accelerated steps, a standard iterate is smaller by step 37.
4. Check that the text does **not** claim global convergence, a solved
   conjecture, an asymptotic density, or novelty.

The arithmetic companion at
[`collatz-23-14-monotone-envelope-v1`](collatz-23-14-monotone-envelope-v1/README.md)
is Python-only proof organization. It is not a substitute for the Lean
replay.

## 2. Reproduce the M20 source replay

1. Follow the [fresh-clone recipe](m20-public-source-replay-v1/ORIGINAL_REPLAY.md)
   with a new output directory.
2. Confirm `status.json` is `PASS`, all 363 modules and 23 audit groups finish,
   and all 4,262 queries are checked.
3. Confirm the recorded axiom union is `[propext, Quot.sound]` and that no
   `sorryAx` or `native_decide` appears.
4. Compare the plain statement with the actual scope: 2,652 listed affine
   progressions after 32 steps. It is not a theorem about every starting
   number or eventual convergence.
5. Preserve any failure, timeout, or mismatch. Do not replace a failed receipt
   with a later successful run in the same evidence folder.

## 3. Reproduce the bounded C7 search package

1. Open
   [`shannon-c7-368-whole-graph-greedy-v2/README.md`](../research/frontier-2026-11/shannon-c7-368-whole-graph-greedy-v2/README.md)
   from a clean checkout and verify every entry in that package's `SHA256SUMS`
   against committed Git blobs.
2. Run its `verify.py` on `base_c7.json` and `search-result.json`, then run the
   planted-conflict control described by the package and confirm that it is
   rejected.
3. Record the search seed, whole-graph scope, time cap, best size, command,
   and output digest. The package result is `NO_368_FOUND_UNKNOWN`: it is
   neither a 368-word construction nor an impossibility proof.

## 4. Reproduce the finite 3x3 Ising check

1. Run the following command with a new receipt-file path:
   ```text
   python -B reproduction/ising-3x3-fixed-up-logconcavity-v1/verify_width3_fixed_up.py --output <new-receipt-file>.json
   ```
2. Confirm that direct enumeration and the independent transfer calculation
   agree for every fixed-up-spin profile, and that the interior-zero damaged
   control is rejected.
3. Confirm the four-up/five-up profile is `45, 36, 45` at 8, 10, and 12
   broken edges, so `36^2 < 45*45`. This is a finite 3x3 result only, not a
   thermodynamic-limit theorem or a claim of priority.

## 5. Reproduce the finite Dahan criterion replay

1. Run the command in [`dahan-theorem39-extension-1000000-v1/README.md`](../research/number-theory/egyptian-fractions/dahan-theorem39-extension-1000000-v1/README.md) from a clean checkout.
2. Confirm that it reports `1000000` successes and `0` failures for primes with `n ≡ 1 (mod 24)`, using coprime `u,a <= 40`. The 500,000-, 300,000-, and 200,000-row receipts remain available as smaller replays.
3. Run the independent row audit and compare its observed count, endpoints,
   row checks, and compact receipt digest with the public record. If you restore
   the private full-row archive, also compare its generated-file SHA-256. Record
   Python version, operating system, command, elapsed time, and audit output.
4. Confirm the wording remains finite arithmetic evidence only. It is not an Erdős–Straus proof, asymptotic theorem, novelty claim, or priority claim.

## 6. Current R(6,6) Lean replay

1. From [`ramsey-r66-lean-v1/`](ramsey-r66-lean-v1/README.md), run the
   documented `lake update`, `lake exe cache get`, `lake build -Kjobs=1
   MathCase`, and `lake env lean Audit.lean` commands from a clean checkout.
2. Compare the current-lock receipt with
   [`verification/anonymous-public-main-replay-2026-11-28.json`](ramsey-r66-lean-v1/verification/anonymous-public-main-replay-2026-11-28.json)
   and its source/output hash manifest. All four documented commands should exit 0; the
   audit should report `[propext, Classical.choice, Quot.sound]` and no
   `sorryAx`.
3. Confirm that this is a fresh public-clone replay of the known 101-vertex
   witness and lower bound `R(6,6) ≥ 102`, not a new bound, exact value, or
   independent human review. Preserve the older historical-lock mismatch.

## 7. Current bounded coloring and 13/22 checks

- **Weak Schur(5):** run
  `python -B research/frontier-2026-11/weak-schur-5/block-crossover-2026-11-28/verify_result.py`.
  It must pass the direct and bitset scans, both valid 207 controls, and the
  damaged control. The saved pilot is `WALL_CAP_NO_WITNESS` with one conflict;
  it is not a 208-coloring or an impossibility proof.
- **Collatz 13/22:** use the command in
  [`collatz-at-most-thirteen-of-twenty-two-v2/README.md`](collatz-at-most-thirteen-of-twenty-two-v2/README.md).
  Confirm the exact count `3,593,934 / 4,194,304`, the ordinary step-35
  first-drop scope, and the explicit no-convergence limit.
- **C7 368-word search:** keep the existing `NO_368_FOUND_UNKNOWN` boundary;
  a bounded miss is not an impossibility result.

## 8. Replay a portable arithmetic receipt

This is a no-Lean, no-model check for a saved prime-envelope result. From the
repository root, run the command below against the committed browser fixture:

```text
python -B research/number-theory/egyptian-fractions/prime-envelope-v1/check_input.py --verify research/number-theory/egyptian-fractions/prime-envelope-v1/fixtures/browser-v1-883-s3.json
```

It should report `REPLAY_MATCH` and exit 0. Copy the fixture, change only its
`receipt_sha256` field, and run the same command against the copy; it should
report `RECEIPT_DIGEST_MISMATCH` and exit 1. This verifies the source-bound
finite arithmetic record and its tamper control. It does not prove the
English wording, start a Lean proof, or establish an all-primes theorem.

## 9. Mathematical wording review

For either result, compare the English sentence with the exact Lean statement:

- Are all hypotheses present?
- Are “accelerated” and “ordinary” step counts distinguished?
- Is the quantified domain exactly the one in the source?
- Does “2,652 families” mean the listed families, rather than all residues?
- Are finite residue counts described as counts in a stated modular space,
  rather than percentages of Collatz trajectories?
- Are prior-work and novelty claims absent or supported by a primary source?

## 10. Report a check

A useful report names the case and commit, gives the command and tool versions,
states PASS/FAIL/TIMEOUT, and links a receipt or first diagnostic. For a wording
review, quote the sentence and declaration compared, then list any missing
hypothesis, counterexample, or literature reference. Reports should preserve
negative results as carefully as positive ones.

## 11. Reproduce the bounded W(2,7) construction-family screen

1. From a clean checkout, run
   `python scripts/run_frontier_case.py vdw-2-7-block-beatty`.
2. Confirm that the launcher completes both the block/Beatty-family search and
   its independent exact checker. The saved result should report
   `PASS_EXHAUSTED_NO_WITNESS`, 9,604 ordered parameter tuples, and 4,754
   distinct colorings.
3. Check the package `SHA256SUMS` and confirm that normal and optimized Python
   verifier runs report `PASS_INDEPENDENT_EXACT_SCREEN` with the damaged-count
   control rejected.
4. Keep the interpretation narrow: this rejects only the listed two-scale
   family on `0..3703`; it is not a W(2,7) impossibility proof, an upper bound,
   or a claim about every two-coloring.

## 12. Review the triangular Ising additions

- **Fixed-height draft:** from
  `reproduction/ising-triangular-fixed-height-v1/`, run
  `python -I -B replay.py` and confirm that the normal/optimized receipts,
  named transfer rows, and damaged-middle-count control agree. The threshold
  table is derived from the written count formulas; the h=7, h=8, and h=9
  physical checks have the narrower scopes stated in that README. Treat the
  all-height statement as a review draft, not an independently established
  theorem or priority claim.
- **Finite C=66 case:** from
  `reproduction/ising-triangular-c66-boundary-v1/`, run the producer and both
  verifier commands in its README. Confirm the exact four bins and the negative
  first adjacent margin, then run the damaged receipt and require nonzero
  failure. This is one finite 4×66 counterexample to an every-even-width
  extension, not a classification of other widths or lattices.
- Record the commit, Python version, platform, commands, exit codes, receipt
  hashes, and whether the check was author-run or unaffiliated. A second run
  inside MathCase is not outside reproduction; report proof or priority review
  separately from software replay.

## 13. Review the scoped spherical and Hadamard packets

These three packets are deliberately different questions. Run each from its
own package directory in a clean checkout and keep the outputs separate.

- **D5 local maximality:** run `check_d5.py`, `verify.py`, and
  `audit_independent.py result.json` in normal and optimized Python. Verify
  the 40 roots and 780 unordered pairs, then run `verify.py
  result-damaged.json` and require nonzero failure. The claim is only that no
  extra unit vector extends this fixed D5 configuration; it is not a global
  `tau(5)` upper bound.
- **Antipodal 5D LP:** run `check_antipodal.py` and optionally
  `check_antipodal.py --output <new-receipt>.json`, verify the committed or
  new receipt in both Python modes, create a disposable damaged receipt with
  `make_damage.py`, and require both damaged verifiers to fail. Both producer
  outputs are exclusive and never overwrite the committed inputs.
  Check the exact `M <= 42` certificate and the equality obstruction
  `128/5`. This supports `M <= 40` only for the antipodal class and uses the
  stated Gegenbauer PSD fact; it does not prove the unrestricted kissing
  number.
- **Hadamard order 2396 gate:** run `check_gate.py`, `verify.py`, and both
  optimized counterparts. Confirm that the only computed obstruction is the
  finite equation `x^2+y^2=599` under the cited length-1197 Legendre-pair and
  involution hypotheses. This is not an unrestricted Hadamard nonexistence
  result.

Record the exact commit, package SHA256SUMS, Python version, platform, command,
exit code, and fresh receipt hashes. A same-host replay is author-run evidence;
outside proof review and priority review remain separate gates.

## 14. Review the CAP30 triangular-Ising proof candidate

From a clean checkout, enter
[`ising-triangular-d28-cap30-v1/`](ising-triangular-d28-cap30-v1/README.md)
and run the six commands in that package's **Reproduce** section. The two
`audit_cap30_complete.py` commands and the two authentic `verify_cap30.py`
commands must exit 0; both damaged-receipt commands must exit 1. The audit is
read-only by default and must not overwrite `receipt.json`.

The exact candidate scope is a half-filled labeled 4-by-even-`C` triangular
torus, with the three displayed formulas checked for even `C >= 10` under the
packet's two-uniform template and composition assumptions. The `C=8` endpoint
is an explicit exception, and the separately linked physical transfer covers
the finite `C=46..66` rows. The conditional sign statement is positive through
`C=64` and negative from `C=66`; it is not an all-height theorem,
thermodynamic-limit result, or priority claim.

For the mathematical review, challenge the uniform-presence lower bound, the
opposite/equal gap minima, completeness of the finite gap frontier, the labeled
`C/z` run count, composition validity at `C=10`, and the exclusion of the
`C=8` one-uniform contribution. Record whether each item was proved from the
written argument, checked only by finite computation, or remains unresolved.
An author-side replay is software evidence, not independent proof or priority
review.

## 15. Review the CAP30 algebra-only sign audit

From a clean checkout, enter
[`ising-d28-sign-audit-v1/`](ising-d28-sign-audit-v1/README.md). Run:

```text
python -I -B check_sign.py
python -I -B -O check_sign.py
python -I -B check_sign.py --damage
python -I -B check_sign.py --output NEW.json
```

The first two commands must exit 0 with identical JSON. The damaged command
must exit 1, and `NEW.json` must match the committed receipt. Reusing an
existing output path must fail rather than overwrite it. The audit checks the
displayed CAP30 formulas algebraically: every even `C=10..64` has positive
`D28`, while the exact polynomial tail is negative for every even `C>=66`.
It does not enumerate boards, prove the CAP30 formulas, validate the template
closure, or establish an all-height or priority claim. Review those
combinatorial assumptions separately in section 14 and the linked proof
candidate.

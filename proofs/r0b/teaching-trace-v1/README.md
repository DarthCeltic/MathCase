# Three Lean goal states for addition associativity

Lean 4.33.1 accepted an induction proof of `(n + m) + k = n + (m + k)` and recorded the goals below. Replacing its last rewrite with `rfl` made Lean reject the successor case. This packet pairs each goal with the next tactic in the accepted proof.

| Checkpoint in the traced proof | Next tactic in the original | What the captured state shows |
| --- | --- | --- |
| Line 10 | Line 10, `induction k with` | The initial goal is `n + m + k = n + (m + k)`. |
| Line 14 | Line 13, `simp only [Nat.add_succ]` | The successor goal contains `k + 1`. The induction hypothesis `ih` records the same equality at `k`. |
| Line 16 | Line 14, `rw [ih]` | The goal is `(n + m + k).succ = (n + (m + k)).succ`. Rewriting with `ih` makes the two sides coincide. |

The original zero branch uses `rfl` on line 11. The checkpoints cover the initial goal and successor branch. Both accepted files exited 0 and Lean reported that the theorem used no axioms. The damaged control exited 1 at line 17. Its raw diagnostic explains why `rfl` failed and its recovery declaration reports `[sorryAx]`. [Accepted diagnostics](R0bTrace.lean.stdout.jsonl) · [Control diagnostics](R0bBroken.lean.stdout.jsonl)

## Verify the saved evidence

Run this in the packet directory with Python 3.8 or later. It reads the saved Lean diagnostics, verifies their digests, and rebuilds the three checkpoint records. It also checks that removing the inserted `trace_state` lines recovers the original Git blob and that the control differs by one tactic.

```sh
python -I -B replay.py --check-saved
```

The expected result is `PASS_SAVED_R0B_TEACHING_TRACE checkpoints=3`. This check uses the recorded compiler evidence on any platform with Python.

## Rerun Lean

With the recorded compiler build installed, pass the direct path to its executable.

```sh
python -I -B replay.py --lean /path/to/pinned/lean
```

The expected result is `PASS_R0B_TEACHING_TRACE original=0 instrumented=0 control=1 checkpoints=3`. This mode checks compiler identity, runs Lean on all three files in a fresh temporary directory and compares exits, stderr and stdout bytes. The capture used the x86-64 Windows release of Lean 4.33.1 at commit `819816b2e0a3bf405af45ae5c7af2491d8f5bee6`. A different build or platform can verify the saved evidence with `--check-saved`. Fresh byte-for-byte replay is pinned to the stated build.

The source and original verification receipt are exact Git blobs at MathCase commit `17004de20cde4cb3727400745cb41c8e72e932bf`. The trace receipt gives both blob IDs, file digests and exact goal strings. Each `goal_utf8_sha256` hashes the UTF-8 bytes of Lean's diagnostic `data` field. Each `stdout_sha256` hashes the raw compiler stream. [Public source](https://github.com/DarthCeltic/MathCase/blob/17004de20cde4cb3727400745cb41c8e72e932bf/proofs/r0b/MathCaseR0b.lean) · [Original receipt](https://github.com/DarthCeltic/MathCase/blob/17004de20cde4cb3727400745cb41c8e72e932bf/proofs/r0b/verification_receipt_r0b_passed.json) · [Trace receipt](trace-receipt.json)

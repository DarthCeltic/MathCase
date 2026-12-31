# Check and replay a claim locally

The local client stores the original request and receipt in a SQLite case log. It sends the same receipt object to the existing replay tool. An assistant can use the local reference without retyping the packet. The portable packet API still works.

Run these examples from the public source checkout with Python 3.12 and the dependencies in `requirements-mcp.txt`. Choose a private, access-controlled folder outside the checkout for the log. The examples use PowerShell.

```powershell
$log = Join-Path $HOME 'mathcase-demo.sqlite'
$request = '{"name":"mathcase_check_math","arguments":{"kind":"evaluate","problem":"1+1","answer":"3"}}'
$check = $request | python -B -m mathcase.client_cli --log $log --project demo --task sum check | ConvertFrom-Json
$check
python -B -m mathcase.client_cli --log $log --project demo --task sum replay $check.reference
```

The recorded claim is false. A matching replay confirms that the checker reaches the same verdict. Read the claim truth, replay outcome, recomputation, scope and exclusions separately. For example, the identity `x/x = 1` excludes zero. A separate argument is required for any wider domain.

The log contains sensitive inputs, including rejected packets. Keep it local. The local command uses stdio. For SDK integrations the caller is responsible for identifying a trusted local transport. Private cases block remote checks, including fragments of a case. An optional connectivity check uses a fixed unrelated expression. It gives no evidence about a user claim. References are scoped to the project and task. Preserve exact candidates and require fresh approval when bytes change.

The client binds the request for structured math, unit fractions, closed arithmetic and the `rational-arithmetic` case. Other catalog cases require their own input binding. A unique prefix of at least 12 hexadecimal characters selects a local reference. A displayed hash prefix is for comparison only.

The optional obligation checks track dependencies, the captured request, and the exact artifact bytes. Supplying an argument about a restricted domain records it for review. MathCase does not prove that argument. The submission helper checks the supplied preview and locks one attempt per context. The caller supplies a trustworthy preview, an authorized submitter and an independent receipt lookup. An ambiguous send stays locked.

## Follow a review through delivery

Run `check --candidate answer.txt` with a JSON request as above. Keep the same log, project and task on each command. Substitute the returned local reference for `REF` and the review request ID for `ID`.

```text
queue REF --candidate answer.txt
reviews
ack REF --candidate answer.txt --request-id ID --reviewer peer
complete REF --candidate answer.txt --request-id ID --reviewer peer --outcome inconclusive
reviews --all
```

These subcommands record events locally. They send nothing. The reviewer acknowledges delivery explicitly. The queue shows waiting time and elapsed time in seconds. An outcome of `accepted` records the reviewer's judgment only. Reviewer names are supplied locally and do not authenticate a person. Changed candidate bytes require a fresh check.

## Check the final artifact

Define the complete checklist with `make_obligation` before attaching evidence. Call `bind_evidence` on each reference and the exact bytes. In `mathcase.submission`, `freeze` checks the format and the destination preview only. Use `checked_freeze` with the log, obligations and bindings to prepare a confirmation. The problem ID must match the local task ID. `SubmissionGate.submit` checks the evidence again, including outstanding reviews for those bytes, and requires confirmation of that exact digest before invoking a caller-supplied sender. No judge or network sender is included.

This checks a declared list of obligations. A human still has to confirm it captures the whole problem, including any domain arguments. A connectivity check supplies no binding. Never infer approval from an accepted component.

## Check two finite witnesses

```python
from mathcase.discovery.adapters.finite import (
    SignRows, PeriodicCover, check_sign_rows, check_periodic_cover,
)

rows = check_sign_rows(b"1 1\n1 -1\n", SignRows(2, 2))
print(rows.verdict, rows.verified_obligations)
cover = check_periodic_cover(b"2 0\n2 1\n", PeriodicCover(2))
print(cover.verdict, cover.domain_size)
miss = check_periodic_cover(b"2 0\n", PeriodicCover(2))
print(miss.verdict, miss.counterexample)
```

The sign rows have one pair with dot product zero. The two residue classes cover both residues modulo two. Remove the odd class and the checker returns residue one as a counterexample.

- Each sign row uses ASCII `1` and `-1` separated by one space. Supply the row count, width and desired dot product. The adapter checks every unordered pair against a second calculation using ordinary signed products.
- Each cover row gives a positive modulus and its least nonnegative residue as decimal integers separated by one space. The expected period must equal the least common multiple of every modulus. Adding that period preserves every congruence, so testing one full period suffices for this exact claim.
- Use LF between rows and optionally at the end. The adapter accepts up to 8,192 bytes, 64 rows, 64 signs per row and a period of at most 100,000. The existing finite checker's expression and execution limits also apply. A refusal gives no result. An empty pair domain earns zero verified obligations.
- A discovery pass applies only to the exact candidate and specified finite claim. It confers no external acceptance or proof of a broader statement.

Run the synthetic regressions with `python -I -B -m unittest discover -s tests -t . -p "test_finite_witness_adapter.py"` and repeat with `test_client_fidelity.py`.

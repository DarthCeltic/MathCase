# Discovery loop

The loop asks a supplied population for candidate answers, checks each new
candidate with an exact oracle, and records every attempt. Critics can reject a
pass. An unrefuted pass remains a candidate awaiting a separate decision. The
loop never makes that decision and never promotes a candidate.

The package uses only the standard library, makes no network or model calls,
and ships no run data. The included command reads a local script of proposal
bodies. The ledger is append-only and its hash chain can be checked. An
infrastructure failure says nothing about the problem. The two example oracles
count violations by two independent methods and refuse a disagreement.

## Run locally

Run these from the repository root. Use `-m` with the interpreter's `-B` flag.
Isolated mode (`-I`) removes the repository from the import path, so the
package cannot be found with it; the product commands run this way.

    python -B -m mathcase.discovery.cli run --problem sumfree --n 13 --k 3 --script mathcase/discovery/examples/sumfree-13-3-proposals.json --ledger demo.ledger.jsonl
    python -B -m mathcase.discovery.cli report --ledger demo.ledger.jsonl

The example script is in the package; the runbook shows what these two commands print. The script is a JSON array of strings. A sum-free body has one digit per
integer. A grid body has one line of digits per row. Colours start at zero. The
supported ranges are 3–14 integers with up to 3 colours and 3–5 grid rows with
up to 2 colours. A problem with no known-good control is refused.

## Keep the ledger exactly as written

A ledger is byte-exact. Its file name ends in `.ledger.jsonl` and the
repository marks that name as binary-safe, so Git does not change its line
ends. A copy converted to Windows line ends fails verification and the report
refuses it with a message that says so.

Each `run` writes the ledger head beside the ledger, in `<ledger>.head`, and
prints it as `ledger_head`. Keep that file with the ledger. `report` compares
the ledger with the recorded head and refuses a ledger whose lines were cut off
the end or added afterward. Pass `--head HEX` to check against a head kept
elsewhere. With no head available the report says `head_checked: false`.

The head file sits beside the ledger, so a ledger cut short together with a
rewritten head file would pass a check against that file alone. The head that
`run` prints is the receipt to keep outside the run folder. Check against it
with `report --expect-head HEX` (the same option as `--head`) or `run
--expect-head HEX`; the report's `head_source` says whether the head came from
outside (`argument`), from the file beside the ledger (`head file`) or was
absent (`none`).

## Parts

| Module | Role |
| --- | --- |
| `contract` | Records, outcomes, size limits and the protocols the loop uses |
| `ledger`, `records` | Append-only hash-chained file with an exclusive writer lock; checks on every record |
| `loop`, `stop`, `brief` | One bounded run, its stop rules, and briefs that carry only bounded public feedback |
| `oracle_health` | Shows an oracle accepts its known-good controls and rejects its known-bad ones before any pass is trusted |
| `closure` | A negative claim ("no solution") counts only with a checked proof from an independent checker |
| `matrix`, `proposers` | A frozen set of problems crossed with proposers, a spend ceiling, and resumable cells |
| `adapters` | Existing engines used as stages: exact checkers as oracles, the falsifier as a critic, the Lean path as the certificate stage, and labelled intake examples |

The runbook in `docs/DISCOVERY-RUNBOOK.md` covers adding a problem, a proposer
and a decision, and running the tests.

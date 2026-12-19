# Discovery loop runbook

## Run and inspect

Use a local JSON array of proposal strings. For a grid, encode row breaks as
JSON newline escapes. The package ships an example script for the sum-free
problem with 13 integers and 3 colours,
`mathcase/discovery/examples/sumfree-13-3-proposals.json`. From the repository
root:

    python -B -m mathcase.discovery.cli run --problem sumfree --n 13 --k 3 --script mathcase/discovery/examples/sumfree-13-3-proposals.json --ledger demo.ledger.jsonl
    python -B -m mathcase.discovery.cli report --ledger demo.ledger.jsonl

The example holds four proposals, tried in order: one colour for every integer
(it fails, because many sums share a colour), `01x` (invalid, because it is not
one colour digit per integer), a good colouring with its last digit changed (it
fails, with a score just under 1), and the good colouring itself (it passes and
becomes a candidate that awaits a decision). The commands write
`demo.ledger.jsonl` and `demo.ledger.jsonl.head` in the current folder; delete
both when you are done. The output is the same every time. `run` prints its
result on standard output and the ledger head on the error stream:

    {"candidate_ids": ["73fe52a8393a50e514d1ab342520ad8673be4a3343d75e945ac5466107d868dd"], "cost": 0.0, "infrastructure": 0, "ledger_head": "59cc371eb53e046d66bd1e647f3b91f4695590eab209805862eaf0021efed64a", "note": "Candidates await a separate decision.", "reason": "pass", "rounds": [{"best_score": 0.0, "cost_units": 0.0, "infrastructure": 0, "new_candidates": 1, "passes": 0, "proposals": 1, "round": 1}, {"best_score": 0.0, "cost_units": 0.0, "infrastructure": 0, "new_candidates": 0, "passes": 0, "proposals": 1, "round": 2}, {"best_score": 0.9761904761904762, "cost_units": 0.0, "infrastructure": 0, "new_candidates": 1, "passes": 0, "proposals": 1, "round": 3}, {"best_score": 1.0, "cost_units": 0.0, "infrastructure": 0, "new_candidates": 1, "passes": 1, "proposals": 1, "round": 4}], "tallies": {"fail": 2, "invalid": 1, "pass_candidate": 1}, "untried": []}
    ledger head (keep a copy outside this folder; check later with --expect-head): 59cc371eb53e046d66bd1e647f3b91f4695590eab209805862eaf0021efed64a

`report` then prints, on one line:

    {"head_checked": true, "head_note": "not compared with a head kept outside this folder: a ledger cut short together with its head file would pass; compare with the head printed at run time using --expect-head", "head_source": "head file", "ledger_head": "59cc371eb53e046d66bd1e647f3b91f4695590eab209805862eaf0021efed64a", "problems": {"sumfree-13-3": {"candidates": [{"candidate_id": "bfe882700776355a069d1d2f1d07668a51cb7c47be3d635d7d96a803b9c1db75", "evidence": ["4f4a9938356e1c431d621b975302f0dfb35b77316a8b21603e430cbea34f0212"], "status": "open"}, {"candidate_id": "4134a1cabeb53e0ee362ecc009c60b638bb8c2d9bb9211c988effcb12e86bc0b", "evidence": ["45c421642f1c1bc280e3d27ce1cc593c2b32f7d9bd36880e8e050aeec9a31601"], "status": "open"}, {"candidate_id": "73fe52a8393a50e514d1ab342520ad8673be4a3343d75e945ac5466107d868dd", "evidence": ["2d5b6b699980458e7fc8b5ebe506706cbba06a32598ebe6e57024d9e1f37227c"], "status": "candidate"}], "claims": [{"evidence": [], "id": "fab8011174ca3b794064ea38ce4a95c127bf79bd68bb316cb55479fa481f6472", "statement": "Candidate awaiting decision", "status": "candidate"}], "counts": {"candidate": 2, "open": 2}}}, "schema": "discovery/1"}

The `head_note` is there because this report compared the ledger with the head
file beside it. Copy the printed head somewhere outside this folder and pass it
as `--expect-head` to check against it (see "Ledgers are byte-exact" below).

This is the one supported command form. Isolated mode (`-I`) leaves out the
repository from the import path, so it cannot import the package; use `-B -m`
from the repository root, as the other product commands do.

A candidate needs a separate decision before it can be promoted. Promotion is
off by default.

## Ledgers are byte-exact

A ledger is a hash chain over exact bytes.

- Keep it as written, with Unix line ends. The `.gitattributes` rule for
  `*.ledger.jsonl` and `*.ledger.jsonl.head` turns off line-end conversion. A
  ledger that was converted to Windows line ends fails verification, and the
  report says a carriage return was found.
- Keep the head file written beside it (`<ledger>.head`). `run` refuses to
  append to a ledger that no longer matches its head, and `report` refuses it
  too. A chain that is intact but shorter than the recorded head means lines
  were removed from the end.
- The head file lives in the same folder as the ledger, so anyone who can cut
  the ledger can rewrite the head file to match. It does not stop that. The
  receipt to keep is the head that `run` prints (`ledger_head` in its output,
  and a line on the error stream): copy it somewhere outside the run folder,
  such as a note, a commit or a message. Check against it later with
  `report --ledger L --expect-head HEX` (`--head` is the same option), or refuse
  a run on a changed ledger with `run ... --expect-head HEX`. The report says
  `head_source`: `argument` when the head came from outside, `head file` when it
  came from the file beside the ledger, `none` when nothing was checked; the last
  two carry a `head_note` saying the check is not against a head kept elsewhere.

To keep that copy as a file instead of by hand, give `run` a path with
`--head-out PATH`. It writes the same head there after the run. The path must
lie outside the run folder (the folder of the ledger), and `run` refuses it
before it starts anything if it does not. Later, `report --ledger L --head-file
PATH` and `run ... --head-file PATH` check against that file, with the same
effect as `--expect-head`; the report then says `head_source: external file`
and carries no `head_note`. A file inside the run folder is refused, since
whoever can cut the ledger can rewrite it, and so is a file that does not hold
exactly one 64-character lower-case hexadecimal head. Cutting the end off the
ledger and rewriting the head file beside it passes the check against that
head file alone; it fails against the head file kept outside.

A second writer on the same ledger is refused while the first holds it. The
lock is a file beside the ledger and is removed when the writer finishes.

## Run the tests

From the repository root:

    python -B -m unittest discover -s tests -p "test_discovery_*.py" -t .
    python -B -O -m unittest discover -s tests -p "test_discovery_*.py" -t .

The tests do not need Lean, Docker or a network. The adapters tests use the
case catalog's saved controls.

## Add a problem

Implement the oracle contract with a stable problem id and oracle id. Parse a
body into a candidate, return a verdict with bounded public failures, and supply
independent good and bad controls. Compare two methods on every evaluation. Keep
private information out of public failures. Add controls and boundary tests
before exposing a command option.

## Use an existing engine as a stage

- **Oracle.** `adapters.oracles.CatalogOracle` wraps a case family from the
  catalog. It accepts only when the family's checker accepts and the receipt
  replays. Each oracle carries a known-good and a known-bad body and must pass
  `check_health` before a pass is trusted.
- **Critic.** `adapters.critic.FalsifyLocalCritic` runs the Go falsifier. A
  kernel-checked counterexample refutes. Finding none within the bounds does
  not show the claim is true, and the report says that. When the command gives
  no usable answer the critic raises and the loop treats the pass as refuted.
- **Certificate.** `adapters.certificate` reads a Lean verification receipt. An
  ACCEPT on a formal claim needs the receipt to pass: kernel passed, axiom audit
  passed, output not truncated, and every observed and allowed axiom inside the
  standing policy (`Classical.choice`, `Quot.sound`, `propext`; never
  `sorryAx`). A version-4 receipt counts only with its isolated-audit block.
- **Negative claims.** A claim that nothing exists reaches
  `NEGATIVE_CANDIDATE` only with a checked proof artifact from a checker other
  than the solver. Otherwise it is `UNPROVED_NEGATIVE`. A candidate of either
  kind still needs a decision.
- **Intake.** An example a model proposes while a question is read carries the
  label `unconfirmed` until a person confirms it. Unconfirmed examples are
  never offered as part of the question.

## Add a proposer

Implement the proposer protocol and pass the object to the loop. Declare its
cost tier and return an error when no proposal is available. The loop supplies
the brief, temperature, seed and round. Keep costs accurate and do not place
answer keys in briefs.

The inbox proposer reads one file per slot, `<round>-<seed>.proposal.txt`, and
records beside it, in `<round>-<seed>.served`, whether the file existed and its
SHA-256 at that moment. A proposal file for an earlier round that was not read
as it now stands (it arrived after its slot was served, its slot was never
served, or its bytes changed) is not used and not ignored: the next slot of the
run is an error that names up to three such files, and `late_files()` lists all
of them. Pre-placed files for a later round are left alone.

The markers are plain files in the inbox folder, so anyone who can write that folder can also forge a
`.served` marker. Rely on the external head file, not on the markers, to detect tampering.

## Record a decision

An independent authority supplies a decision for a candidate already in the
ledger. Use the record builder with the configured allowed authorities and
append the decision to the ledger. The authority must differ from the
proposer, oracle and critics. Promotion requires an accepted decision and
explicitly enabled promotion.

# Discovery loop runbook

## Run and inspect

Use a local JSON array of proposal strings. For a grid, encode row breaks as
JSON newline escapes. From the repository root:

    python -B -m mathcase.discovery.cli run --problem sumfree --n 13 --k 3 --script proposals.json --ledger demo.ledger.jsonl
    python -B -m mathcase.discovery.cli report --ledger demo.ledger.jsonl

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

## Record a decision

An independent authority supplies a decision for a candidate already in the
ledger. Use the record builder with the configured allowed authorities and
append the decision to the ledger. The authority must differ from the
proposer, oracle and critics. Promotion requires an accepted decision and
explicitly enabled promotion.

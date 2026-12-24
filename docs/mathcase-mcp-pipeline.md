# MathCase plain-text pipeline for any MCP client

The pipeline is a small, model-neutral front door for a mathematical idea.
It is designed for the Erdős-style workflow: write the problem first, learn
what the system understood, run the safest exact step, then keep going with
your own results and debugging notes.

## What it does

`mathcase_start_pipeline(claim, title?)` accepts one sentence (up to 4,000
characters). It uses no provider key, makes no network call, and spends no
paid credits. Today the automatic formalizer is intentionally narrow: a
question of the form `What is …?` (optionally with `= value` after it) made
only of numerals, `+`, `*` and `^`, with no parentheses, is typed as an
equality over `Nat`. For example, `What is 2 + 2?` produces
the target `(2 + 2 : Nat) = 4` and this candidate:

```lean
import Mathlib

theorem mathcase_pipeline_claim : (2 + 2 : Nat) = 4 := by
  norm_num
```

The result also explains that the exact arithmetic interpretation is not a
Lean receipt. It classifies the question as arithmetic, number theory,
geometry, probability, calculus, discrete mathematics, or an unmatched
question needing clarification, then gives a six-step
breakdown and bounded guidance for any AI helping with the next step. A human
can compare the target with the question before accepting it. A false equality
written as a question (`What is 2 + 2 =5`) receives a candidate expected to
fail; it is not reported as a proof. Every other arithmetic wording
(parentheses, subtraction, division, decimals, `Is 2 + 2 = 5?`, a bare
`2 + 2 = 5`) is answered exactly by the native checker and receives no Lean
candidate; nothing is typed over `Nat` where Lean's truncating subtraction or
division would change the meaning. A broad sentence such as “Every prime divides a square” returns
`NEEDS_FORMALIZATION_REVIEW` and asks for domains, assumptions, and an exact
conclusion. That is a safety feature, not a failed guess.

### Meaning checks are separate from proofs

Typed arithmetic and probability responses carry a separate
`mathcase-statement-check-v1` record. It repeats the original words, the
proposed formal statement, domain and assumptions, then records one exact
positive control and one changed-input control that the same native checker
accepts and rejects. Its status is
`MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING`: the controls show that the parser
and checker agree on the typed examples, but they do **not** establish that
English and the formal statement are semantically equivalent. A human review
can therefore remain pending without weakening the receipt boundary.

Routes such as factorization and rational-root solving currently expose the
same record with `MEANING_REVIEW_REQUIRED` and `control_status: NOT_AVAILABLE`,
because those checkers compute a result for each accepted input rather than
compare an expected value. They are not promoted to a meaning match until a
truthful changed-input control exists. The statement record is deliberately
not folded into historical receipt bytes; its own `record_sha256` and the
claim-tree node make the distinction visible.

`mathcase_continue_pipeline` accepts one bounded event:

- `accept_formalization` or `run_check` records the next local step. It sets
  the status to `CHECK_READY_LOCAL_ONLY`, records the step and starts no Lean
  process: a Lean receipt comes only from running the generated source in the
  separate pinned-image checker;
- `add_result` records a user result;
- `report_issue` records a debugging issue;
- `request_explanation` asks for the teaching boundary again;
- `clarify_claim` records a structured meaning, domain, assumptions and
  optional exact target without treating it as a proof;
- `accept_case` accepts the sole bounded catalog suggestion after clarification,
  or accepts one named suggestion when the list is longer; it never searches
  outside those suggestions or executes a checker;
- `select_case` records a registry-backed live or package-replay choice;
- `reuse_checked_step` accepts a supported receipt plus its exact source target;
  the receipt is replayed before the step is marked reused. A digest-only link
  is visibly `REFERENCE_ONLY_NOT_REPLAYED` (or refused when its source cannot
  be checked), and never claims that the old result applies to the current
  question.
- `revise_claim` starts the next iteration from new wording.

### AI role contracts

The caller's AI remains the proposer; MathCase does not call a model. The
continuation tool accepts an optional `role` label (`user`, `proposer`,
`formalizer`, `critic`, or `explainer`). Every new event carries that label,
and the response reports `role_event_summary` with event counts and checker
outcomes (`accepted`, `rejected`, `not_run`, or `unknown`) for each role that
has events. The short, answer-free prompts are returned by
`mathcase_get_coverage` with `section="session"` (as `ai_roles`, next to the
sharing note) instead of being repeated in every pipeline reply; the
`formalization.ai_guidance` block in the reply is unchanged:

- **proposer:** preserve the words and assumptions, suggest a bounded next
  step, and never claim a proof;
- **formalizer:** write one exact target with its domain and assumptions while
  leaving meaning review visible;
- **critic:** challenge assumptions and changed-input controls; refusal is a
  valid result;
- **explainer:** explain only the current receipt and stated scope, including
  what the checker did not test.

The default `user` label keeps old calls and checkpoint bytes compatible. Role
metadata is not folded into historical receipt hashes, and it never grants a
provider, network, OAuth, or paid-credit capability.

## Resume in a fresh chat or after a restart

Save **`data.checkpoint`** as JSON, including its two SHA-256 fields. It contains
your original wording, title, revisions and notes. Anyone with a copy can read
and replay them. Keep private work on your device.

1. Call `mathcase_start_pipeline` with `{"claim":"2+3=5"}` and save the returned checkpoint.
2. In a different connected client, call `mathcase_pipeline_status` with
   `checkpoint` set to that JSON object. The server rebuilds the pipeline and checks
   both fingerprints. No account, database or surviving server process is required.
3. Call `mathcase_continue_pipeline` with the same `checkpoint`,
   `action="revise_claim"` and `revision="2+3=6"`. Save the **new** checkpoint.
   Replaying the first one still gives the earlier result.

The dependency-free CLI exposes the same continuation actions. In particular,
`clarify_claim` makes the front-half decision explicit before a checker is
selected. Its response may include up to five bounded catalog suggestions;
these are keyword matches for review, not a checker execution. When there is
exactly one suggestion, `accept_case` can bind that reviewed suggestion without
copying an ID. With several suggestions, it accepts only a named item from
that list; otherwise the `select_case` action remains explicit. Neither action
ever makes an archive look live,
and `reuse_checked_step` keeps
the source receipt digest attached to the portable claim tree. Pass the saved
envelope with `--checkpoint-file` so these actions also work after a restart:

```sh
python -B -m mathcase.connect.pipeline_cli continue --checkpoint-file case.json \
  clarify_claim --note '{"meaning":"A finite graph has the stated property.","domain":"finite simple graphs","assumptions":["Use the named vertex set."],"exact_target":"..."}' \
  --output clarified.json
python -B -m mathcase.connect.pipeline_cli continue --checkpoint-file clarified.json \
  select_case --note matrix-exponent-2x2-v1 --output selected.json
# If clarified.json contains exactly one catalog suggestion, this accepts it:
python -B -m mathcase.connect.pipeline_cli continue --checkpoint-file clarified.json \
  accept_case --output accepted.json
python -B -m mathcase.connect.pipeline_cli continue --checkpoint-file selected.json \
  reuse_checked_step --note '{"source_case":"...","step_id":"arithmetic-result","source_receipt_sha256":"...","source_receipt":{...},"source_target":"2 + 2 = 4","source_target_sha256":"..."}' \
  --output reused.json
```

The CLI and MCP use the same action validator and checkpoint schema. A
package-replay selection remains a review/replay route rather than becoming a
live checker. The `source_target_sha256` is the canonical digest of the target
string named by the receipt; a valid reuse records `REUSED_CHECKED_RECEIPT` but
does not transfer that result to a different current claim. Existing v1
checkpoints with the older digest-only action remain readable as historical
packets; new actions cannot create that legacy status without a replayable
receipt.

The version 1 checkpoint can carry up to 32 transitions and 64 KiB of canonical
JSON. An oversized edit receives a refusal and preserves the last good state.
The optional `pipeline_id` argument still accesses the current server's cached
run. A checkpoint-based continuation is a separate reproducible branch. Use
its returned checkpoint again to resume that branch. If you supply both fields,
their IDs must agree. Historical responses from before checkpoint support
contain ordinary receipts and events.

### Optional self-hosted durable IDs

The default server is intentionally stateless across restarts: a caller saves
the checkpoint, and no account or server database is implied. A self-hosted
operator may opt into a small private file store by setting
`MATHCASE_PIPELINE_STORE` to a directory owned by the service before starting
the HTTP process:

```sh
MATHCASE_PIPELINE_STORE=/var/lib/mathcase/pipeline \
  uv run --no-project --with-requirements requirements-mcp.txt \
  uvicorn mathcase.connect.mcp_http:app --host 127.0.0.1 --port 55136
```

PowerShell equivalent:

```powershell
$env:MATHCASE_PIPELINE_STORE = "$PWD\.mathcase-pipeline-store"
uv run --no-project --with-requirements requirements-mcp.txt `
  uvicorn mathcase.connect.mcp_http:app --host 127.0.0.1 --port 55136
```

Each pipeline ID is stored as the same bounded, hash-checked checkpoint that a
caller can export. A fresh process can then use the ID alone; the store refuses
invalid IDs, symlinked records, oversized/corrupt JSON, and failed checkpoint
replays. The default remains off, and the directory is a local operator trust
boundary: this is not authentication, account isolation, backup, or a safe
public multi-tenant store. Keep it disabled on the credential-free public
deployment; the private authenticated tenant option is documented below. The
portable checkpoint route remains the interoperable cross-device path.

### Optional authenticated tenant namespaces

An operator who needs ID-only recovery for more than one trusted tenant can
enable the opt-in bearer boundary as well as the file store. Set
`MATHCASE_PIPELINE_TENANT_TOKENS` to a JSON object whose keys are short tenant
names and whose values are bearer tokens of at least 16 characters. The service
requires `MATHCASE_PIPELINE_STORE` when this setting is present:

```sh
export MATHCASE_PIPELINE_STORE=/var/lib/mathcase/pipeline
export MATHCASE_PIPELINE_TENANT_TOKENS='{"alpha":"replace-with-a-random-secret"}'
uv run --no-project --with-requirements requirements-mcp.txt \
  uvicorn mathcase.connect.mcp_http:app --host 127.0.0.1 --port 55136
```

Send `Authorization: Bearer <token>` on `/mcp`. Missing or invalid tokens are
rejected before MCP processing. Each tenant receives a separate hashed
directory under `MATHCASE_PIPELINE_STORE/tenants/`; a pipeline ID from one
tenant is therefore not visible to another, including after a process restart.
The tokens are operator configuration, not MathCase accounts, identity proof,
backup, or a public hosted multi-user service. Keep this mode behind an
operator-controlled HTTPS proxy and rotate secrets using the host's secret
manager. The public preview has no tenant tokens; `render.yaml` sets only the store path, on
the service's disk.

MathCase rebuilds each candidate and its deterministic arithmetic verdict from
the original inputs. The digest detects edits relative to the saved record.
Anyone can create a new valid history from different inputs. Authorship and
private notes remain the caller's responsibility. A user-supplied observation
remains attributed to the caller during replay. A Lean proof still needs a
separate checker receipt.

## Connect over stdio

From a clean MathCase checkout with Python 3.11+ and `uv`:

```sh
uv run --no-project --with-requirements requirements-mcp.txt \
  python -B -m mathcase.connect.mcp_server
```

The three pipeline tools are available alongside the evidence and exact-check
tools. A compatible AI may propose a revision or explain a result, but the
connector itself does not call that AI and cannot spend the user's paid credits.

## Offline replay

```sh
python -B -m mathcase.connect.pipeline_cli start "What is 2 + 2?"
python -B -m mathcase.connect.pipeline_cli start "Every prime divides a square"
```

The first command returns a candidate target and a `DETERMINISTIC_CHECKED_TRUE`
pre-check. The second returns a review queue. Run the generated Lean source in
the pinned Lean project when you want a kernel receipt; the pipeline does not
pretend that `norm_num` text is a receipt.

### Typed everyday questions

The same front door recognizes a small, deliberately closed set of
unambiguous everyday forms and runs a native exact connector immediately:
`Is 97 prime?`, `What is the gcd of 84 and 126?`, `What is 12 factorial?`,
`How many ways can I choose 3 people from 10?`, `What is 15% of 80?`,
`Convert 5 miles to kilometers`, and fair-coin questions such as “exactly two
heads in three flips”. Homework wording is read too: the greatest common
factor of two whole numbers, the prime factors of a number, one fraction divided
by another (`What is 1/2 divided by 1/4?`), a fraction as a decimal (`Convert
3/8 to a decimal`), a pair of squared or cubed numbers joined by one operator
(`What is 5 squared minus 3 squared?`), and mixed numbers (`What is 1 1/2 + 2
3/4?`). A fraction that repeats forever as a decimal, or a common factor of
three numbers, is declined and the reason says what was not done. A unit
conversion may be asked as `Convert 5 miles to kilometers`, `What is 2 miles in
feet?` or `How many feet are in a mile?`; the exact table covers length, time
and mass (yard, centimetre, minute, week, gram, pound, ounce and the units
already there), each unit carries its dimension, and a question across
dimensions (`How many feet are in an hour?`) is declined with a sentence saying
what each unit measures. A prime count
(`How many primes are below a googol?`) is answered exactly up to 10^7; above
that the answer is a range with its certain leading digits, computed from
li(x) and Schoenfeld's 1976 bound, which holds if the Riemann hypothesis holds,
and never a single count. Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann hypothesis on November 20, 2026, and the Lean FRO and the Mathlib Initiative published a joint statement on November 21, 2026 that the formal statement and the Lean proof are correct; the announcement, the joint statement and the verification page do not mention peer review (see `riemann-source-audit-v1`). A question about a Mersenne number (`Is 2^127 - 1 prime?`) runs the
Lucas–Lehmer test, which is exact and needs no unproved hypothesis, for exponents up to 14000, or
names the exact factor 2^a - 1 when the exponent is composite. An idoneal-number question (`Is 1848 an idoneal number?`) is
answered by an exact search for whole numbers 0 < a < b < c with ab + bc + ca equal to
the number: one triple shows it is not idoneal, and a finished search that finds none
shows it is (the definition is Kani 2011's, after Cox p. 65, and the triple form is his Remark 35(b); the check says nothing about how many idoneal numbers
there are). A question about Robin's inequality (`Does Robin's inequality hold for
5040?`) compares sigma(n), summed exactly from the factorization, with e^gamma n ln ln n,
enclosed between decimals with every step rounded outward and shown to 3 decimals; for n
above 5040 the answer adds that the inequality holds for every such n, which is equivalent
to the Riemann hypothesis (Robin 1984). Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann hypothesis on November 20, 2026, and the Lean FRO and the Mathlib Initiative published a joint statement on November 21, 2026 that the formal statement and the Lean proof are correct; the announcement, the joint statement and the verification page do not mention peer review (see `riemann-source-audit-v1`).
The response carries the typed inputs, computed
result, receipt digest, and replay boundary. Unknown units, malformed values, symbolic
calculus, broad universal claims, and ambiguous sentences remain reviewable
instead of being guessed. A primality question may also give a power, as in
`Is 2^127 - 1 prime?`, for any whole number of up to 1,000 digits: up to 10^12 the
answer is trial division as before; above it Miller's test decides, and the receipt
carries its certificate (the first base that fails, which needs no hypothesis, or
every prime base up to 2 (ln n)^2, which proves the number prime if the
generalized Riemann hypothesis for Dirichlet L-functions holds. Reported by others,
not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann hypothesis on November 20, 2026, and the Lean FRO and the Mathlib Initiative published a joint statement on November 21, 2026 that the formal statement and the Lean proof are correct; the announcement, the joint statement and the verification page do not mention peer review; the release also treats the generalized Riemann hypothesis for Dirichlet L-functions, which the joint statement does not name (see `riemann-source-audit-v1`). MathCase has not checked that hypothesis; the step from the hypothesis to the
test is Bach 1990, a published proof that MathCase has not replayed). Below 3317044064679887385961981 the first 13 prime bases decide it
with no hypothesis (Sorenson and Webster, Math. Comp. 86 (2017), Theorem 1.1, the
least composite that passes all 13); the Riemann route applies only above that
bound. Every receipt for a Mersenne, primality-above-10^12 or prime-count answer
carries a `rests_on` field in its evidence, and its sentence ends in a
matching "Rests on:" clause, with exactly one of exact computation, a proved
theorem, the Riemann hypothesis, the generalized one, or a stated assumption. The
stored values for the two hypotheses end in "proof reported by others", but the
source audit reports a proof of the Riemann hypothesis only: for that one the
sentence says it is reported proved by others and not checked by MathCase, and for
the generalized one it says only that MathCase has not checked it. A receipt saved
earlier
stores `certified Riemann proof` and still replays). A prime count up to
1.1 × 10^26 rests on Johnston's theorem (Ramanujan J., 2022, after Büthe 2016),
which proves Schoenfeld's bound with no unproved hypothesis from 2657 to
1.101 × 10^26; above that it rests on the Riemann hypothesis, with its proof reported by others. A receipt saved
before the field existed replays unchanged. A prime is certified up to 85 digits; a larger number is answered only
when one of its first prime bases shows it composite, and otherwise it is
declined with the number of bases tried, never called prime. The Riemann hypothesis is not treated as an open
problem: every wording the route catches gets one statement-form sentence that
starts by saying it is reported by others and not checked by MathCase (Levent
Alpöge announced a Claude-assisted proof on November 20, 2026; for the Riemann
hypothesis the Lean FRO and Mathlib Initiative published a joint statement that the
formal statement and the Lean proof are correct, and for the generalized one the
record says only that the release treats it and the joint statement does not name
it), says
that the announcement, the joint statement and the verification page do not mention peer review and that
MathCase did not prove or replay it, and the question is routed to the
`riemann-source-audit-v1` package, which compares four pinned source files and
does not replay the proof. The generalized hypothesis is answered for Dirichlet
L-functions only, the scope the source audit records the release as treating, and for the extended
hypothesis the reply says the source audit records nothing about it. Goldbach, twin primes, Collatz and P
versus NP remain declined as open. A fraction division whose slash grouping is
ambiguous (`What is 1/2 / 1/4?`) is declined with both readings offered and its
`problem_category` is `exact rational arithmetic`: the question was read, so the
board and the connector do not call it an unmatched question. The connector
uses no provider or paid credits.

### Optional provider consent

The public connector remains provider-free. A caller that deliberately injects
the optional Python model router must present a versioned
`mathcase-provider-consent-v1` record before a network or paid route can run.
The record names the provider and purpose, lists the data fields and OAuth
scopes the user approved, and carries a hard per-call dollar ceiling. It never
contains API keys, OAuth tokens, prompts, or provider responses. A pending,
tampered, wrong-provider, over-ceiling, or prompt-undisclosed record is refused
before dispatch; changing the scope or ceiling requires a new confirmed record.
This is an explicit opt-in boundary, not an automatic fallback from the free
pipeline.

## Limits and contribution path

No arbitrary code, paths, provider routes, or filesystem writes are accepted
through these tools. Inputs and notes are size-limited, event text is hashed,
and malformed session IDs fail closed. To help, run the same command, attach a
changed-claim or debugging note, and report the platform, exact output, and
receipt digest on [issue #68](https://github.com/DarthCeltic/MathCase/issues/68).
The next engineering step is a reviewed formalizer adapter behind an explicit
owner/provider boundary; it must preserve this event and receipt model rather
than silently translating arbitrary English.

A finite claim (`kind=finite_claim`) can also read a saved OEIS b-file with `oeis(<A-number>, n)`,
for example `oeis(45, n) == oeis(45, n-1) + oeis(45, n-2)`. The file is read from the folder
named by `MATHCASE_OEIS_CACHE`, never fetched by the checker; the receipt records the file's
SHA-256 and its first and last `n`, and replays only against the same bytes. A claim that holds
is evidence up to the file's last term, not a proof, and the answer says so.
`python scripts/oeis_bfile_sweep.py links --snapshot <formal-conjectures folder>` lists the
Erdős-problem / A-number pairs a local snapshot names; `fetch A005185 --cache <folder>` downloads
b-files one request at a time (at least 2 seconds apart, at most 50 per run) with a hash manifest;
`check --preset erdos-422` restates the side conditions of Erdős problem 422's
`IsHofstadterQ` over A005185's saved terms. Only that script touches the network.

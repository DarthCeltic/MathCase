# Offline proof navigation

Search a local index for related statements, follow recorded proof dependencies
and compare revisions. Lookup commands read only local files. They do not fetch
remote sources, run a prover or dispatch jobs. Every route returns
`proof_credit: false`. A suggested step still needs independent verification.

## Try a complete source update

Use Python 3.11 or later from the repository root. The example uses the
standard library. If NumPy is installed it accelerates vector scoring.
Choose a fresh working directory for the example files. In the commands below
`work` stands for an existing empty directory. Keep its contents out of Git.

Save this fictional complete manifest as `work/notes.json` in UTF-8.

```json
{
  "source": "notes",
  "revision": "1",
  "records": [{"id": "sample", "domain": "logic", "statement": "a ≤ b"}],
  "sha256": "7e3d470115b2166d5c8e317e31166a60ad94fe503b65ad6de8abeb1585a7c418"
}
```

Save this request as `work/query.json`.

```json
{"id": "example", "domain": "functions", "binders": "(x : Nat)", "goal": "x = x"}
```

```sh
python -IB -X utf8 scripts/proof_navigation/graph.py work/index.sqlite --empty
python -IB -X utf8 scripts/proof_navigation/versions.py work/index.sqlite init
python -IB -X utf8 scripts/proof_navigation/versions.py work/index.sqlite sync work/notes.json
python -IB -X utf8 scripts/proof_navigation/versions.py work/index.sqlite head
python -IB -X utf8 scripts/proof_navigation/versions.py work/index.sqlite source manifest:notes --at 1
python -IB -X utf8 scripts/proof_navigation/route.py work/index.sqlite work/query.json work/result.json --require-current
```

Edition 1 contains one unverified statement. In `work/result.json`, the
statement appears under `data.context`. There is no eligible theorem, so
`data.dispatch_allowed` is false and the tournament has no winner. An
existing result file is never overwritten.

Replace `work/notes.json` with the following second edition.

```json
{
  "source": "notes",
  "revision": "2",
  "records": [{"id": "sample", "domain": "logic", "statement": "a < b"}],
  "sha256": "5c2d6e94d863ddd8f78f1ca9b7bda9c9eb3974c4795fc3709aea3f38ad48559d"
}
```

```sh
python -IB -X utf8 scripts/proof_navigation/versions.py work/index.sqlite sync work/notes.json
python -IB -X utf8 scripts/proof_navigation/versions.py work/index.sqlite diff manifest:notes:ea48edd8d67b0ad0b73b9682a3eed82b1ab100981246a9988bfd215d1998494f
```

The diff shows `-a ≤ b` and `+a < b`. Use the same ID with `current` or
`history` to inspect the active row or all recorded versions. An optional
`--before 0 --after 2` on `diff` compares specific editions. The source
command returns the last complete manifest recorded at or before the requested
edition. Omit `--at` to see the latest one.

## Detect changes before a lookup

Pass `--source-manifest` to sync the supplied file before each query. This
requires an initialized journal. Identical content reuses the current edition.
A missing file or incorrect digest fails the lookup. The result records the
source receipt in `data.current_memory.source_receipt`. This is an explicit
check at query time. No background process watches the file.

```sh
python -IB -X utf8 scripts/proof_navigation/route.py work/index.sqlite work/query.json work/updated.json --source-manifest work/notes.json
```

## Update rules

- `sync` consumes the **entire source**. An ID missing from the next snapshot
  becomes a tombstone in history and disappears from active search. Never
  feed a partial snapshot to this command.
  Replaying the current snapshot changes nothing. Use a fresh revision label
  for new content. Reusing a revision label with different content fails,
  even after other updates. You can restore an earlier snapshot by syncing
  the exact same manifest again. The caller decides which revision is current.
- Compute `sha256` over the JSON object without the `sha256` field. The
  canonical bytes are `json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")`.
  The stable lookup ID is `manifest:` plus the source name, a colon and the
  SHA-256 hex digest of the similarly encoded array `[source, id]`.
- For an independent manual correction use `versions.py INDEX publish BATCH.json`.
  A batch has a `parent` equal to the token returned by `head`, and a nonempty
  `changes` list. Each change has `id`, a fresh `revision`, and either
  `statement` and `domain` or `"delete": true`. Only explicit deletions count
  in this mode. Use separate IDs for manual entries and synchronized feeds.
  A stale parent or invalid change rejects the entire batch.
- Updated records remain unverified. Changing a recorded proof dependency
  suspends its transitive dependents in the active view. This follows the
  recorded proof edges only. A missing edge supplies no evidence.
- Keep the sealed SQLite base and sibling `.editions` directory together.
  Treat the base as immutable. A changed base or encoder requires a fresh
  index and journal. Require `--require-current` when a missing journal must
  fail closed. Check `data.current_memory.token` against `head` before using
  a saved result. A current query builds the updated view in memory.

## Optional theorem index

For a new theorem-backed index, run the included `Export.lean` with a trusted
local Lean 4.35.0 installation and save its UTF-8 JSON Lines output. Use
`graph.py INDEX --export FILE` in place of the empty-index command. The
exporter samples bounded declarations from Init and Std, records direct theorem
references and lists axioms. The importer rejects reported axioms outside
`propext`, `Quot.sound` and `Classical.choice`. Supply only trusted local
exports. The `verified` field marks imported theorem records for routing.
The importer cannot authenticate a supplied JSON file or certify a new proof.

### Try a longer chain

The default sample can miss useful order lemmas. For a **new exploratory
index only**, request up to 32 additional comma-separated declaration names
from the same Lean sources. Existing entries are included once, the base
sample remains intact and unavailable names fail the export. Never import
partial output after an error. Keep the environment variable unset for
benchmark exports.

With Lean 4.35.0 on PATH, run the following from the repository root in a
POSIX shell with an empty `work` directory. In PowerShell 7.4 or newer, set
`$env:MATHCASE_STD_EXTRAS` for the export and clear it immediately afterwards.
Check that each command succeeded before continuing.

```sh
MATHCASE_STD_EXTRAS=Nat.le_trans,Nat.lt_of_le_of_lt,Nat.lt_of_lt_of_le,Int.le_trans,Int.lt_of_le_of_lt,Int.lt_of_lt_of_le lean scripts/proof_navigation/Export.lean > work/extra.jsonl
python -IB scripts/proof_navigation/graph.py work/extra.db --export work/extra.jsonl
python -IB examples/proof-navigation-repair/chains.py work/extra.db work/Chains.lean
lean work/Chains.lean
```

Inspect the generated proof of `a < e` from four inequalities, then the
counterexample after one premise changes direction. Lean checks 16 order
inputs over Nat, Int, Bool and Fin 2, eight orderings of divisibility
hypotheses over Nat and Int, and 24 reversed controls. These are disclosed
variations of two exercises. They do not measure blind proof discovery.

To add an existing catalogue use `graph.py INDEX --catalogue ROOT`, optionally
with `--export FILE`. Under `ROOT/library/catalogue`, the importer reads
`OVERVIEW.json` for coverage, `COLLECTIONS.json` for classified rows and
`PACKAGES.json` for supported statement packages. It reads the named local
shards from that directory or `ROOT/external`, verifying their SHA-256 and
row counts. Package relations stay separate from theorem-use edges, even
when a source calls a relation a proof. The repository includes no corpus
or index.

## How to read a result

The index stores normalized structural features as 128-dimensional vectors.
Similarity can miss a match or suggest an unrelated statement. Search reserves
at least half its returned rows for other known domains, so fewer than the
requested `k` (1–100) can appear. The router compares three to five distinct
method families when possible. Its winner is a search suggestion.
`dispatch_allowed` describes that decision only. No command dispatches it.

With the existing dependencies in `requirements-mcp.txt`, run
`python -IB scripts/proof_navigation/validate_schemas.py work/result.json`
to check the envelope digest and decision schema. A checksum detects changed
bytes but cannot establish who produced them.

Run the synthetic tests with
`python -IB -m unittest discover -s tests -t . -p "test_proof_navigation*.py"`.

## Inspect a dependency or try a composition

Run `python -IB -X utf8 scripts/proof_navigation/versions.py INDEX impact ID --limit 50`
to see a shortest registered chain of uses for each dependent. The limit controls
display, while counts include all registered uses. Check whether a result is
suspended, superseded or a recorded use. This reports dependencies in the
original proof graph. An alternative proof could survive a correction.

Set `"derive_steps": true` in a route request to try composing registered
implications with named hypotheses over flat relations on the same carrier.
The optional `proof_chain` is a proposed Lean term or null. The bounded search
is disabled on masked requests. Only an independent check can establish that
the term elaborates and proves the intended result.

The following optional diagnostics explicitly run a trusted local Lean 4.35.0
executable. Use an existing temporary directory as SCRATCH.

- `python -IB scripts/proof_navigation/dependency_audit.py INDEX LEAN SCRATCH OUT.json`
  inspects one-hop dependencies of registered Std declarations. Supply
  `--references OUT.json` to the impact command to inspect a missing endpoint
  in the same index. Reference records never enter the candidate pool.
- `python -IB examples/proof-navigation-repair/replay.py . LEAN SCRATCH`
  checks hashes on the published prime-divisibility and square-root records,
  models withdrawal of a hypothesis, and checks a counterexample and the
  arithmetic part of a narrower repair. The historical rational and irrational
  conclusions receive no new proof credit.

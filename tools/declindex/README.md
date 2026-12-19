# declindex: a declaration-level index of Lean repositories

A development tool. It reads a Lean repository one declaration at a time and writes what each declaration is, which
axioms it rests on and what it refers to into one SQLite file, plus a plain nodes/edges export for a graph viewer.
It indexes Lean declarations; it is not part of the hosted service and no product command calls it.

## Pieces

| piece | file | needs Lean? | status |
|---|---|---|---|
| environment dumper | `lean/Dump.lean` | yes (the target's own toolchain) | written, not compiled or run here |
| loader, SQLite schema, neutral export | `declindex/loader.py`, `schema.py`, `export.py` | no | unit-tested |
| static fallback parser | `declindex/static_lean.py` | no | unit-tested; approximate |
| query commands | `declindex/commands.py`, `queries.py` | no | unit-tested |
| on-demand dump planner | `declindex/need.py` | no (plans, and can run a given dumper under a memory watchdog) | unit-tested with fake processes |
| checklist | `declindex/check.py`, `CHECKLIST.md` | no | unit-tested |

Run the tests from this folder: `python -m unittest discover -s tests`. They use small fixtures in `tests/fixtures`,
need no Lean and no network, and take a few seconds.

## What a row records

`fidelity = kernel_olean` means the row came from the compiled `.olean` files as stored. Loading one does not re-check
any proof: the dumper reads the stored declarations and does not run the kernel on them. A row says "this is what the
compiled file contains", not "this was verified just now". Rows from the static parser have fidelity `static` and are
guesses from source text. A kernel row is never overwritten by a static row.

`.olean` files load only under the exact Lean version that wrote them, so the dumper must run with the target's own
toolchain. Every dump records the version string and git hash in its header; the loader stores them and refuses a second
dump for the same repository from a different version.

## Typical use

```
python -m declindex static <root> --repo NAME --out static.jsonl          # no Lean
python -m declindex load-static index.db static.jsonl
python -m declindex load-dump index.db dump.jsonl                          # a dump written by lean/Dump.lean
python -m declindex check index.db --repo NAME --prefix TOP                # the checklist; exit 1 on any FAIL
python -m declindex reverse-cone index.db some.Declaration --repo NAME --md
python -m declindex export index.db --repo NAME out_dir
```

Commands:

| command | what it does |
|---|---|
| `static`, `load-static` | parse a `.lean` tree into JSONL; load it |
| `load-dump` | load the dumper's JSONL (refuses a truncated or miscounted dump; `--allow-missing-values` for a dump without proof bodies) |
| `axcheck-probe`, `axcheck-compare` | write a Lean file of `#print axioms` commands for a sample; compare its output with the stored axiom lists |
| `load-status`, `load-overlay` | join statuses (`proved`, `open`, `conditional`, `barrier`, `refuted`) from a JSONL; load refuted statements with the refuting theorem |
| `tags` | static tag pass (path, header, attributes) into the `tags` table |
| `need`, `cache-import` | plan which modules still need a kernel dump for given targets, in memory-bounded batches; record batch results |
| `check` | the dump checklist (`CHECKLIST.md`); `--edges FILE` adds required edges, `--overlay`, `--axcheck-output` and `--source-root` add checks |
| `reverse-cone`, `boundary-cut`, `axiom-trace`, `type-skeleton`, `find-skeleton` | read-only queries |
| `export` | neutral nodes/edges JSONL (`--include-external` keeps targets outside the repository) |

## Flags come from kernel facts

Flags such as `uses_sorry`, `uses_native_decide` and `uses_decide` are computed by rules in `schema.py` from the raw
axiom lists and referenced names the dump stores, so a rule can change without re-running the dumper. Toolchains before
v4.35 use the axioms `Lean.ofReduceBool` and `Lean.trustCompiler` for compiler-trusting proofs; v4.35 adds a per-use
axiom whose name has a `_native` component. Both are recognised. Auxiliary constants (`_proof_N`, `match_N`, generated
inductive helpers) are folded into their parent so counts are over user-visible declarations.

## Schema (SQLite)

`nodes` (one row per declaration: module, kind, fidelity, status, axiom list, flags, statement, degrees), `edges`
(`type_ref`, `proof_ref`, `module_import`), `modules`, `sources` (one row per loaded file: repository, fidelity, Lean
version, git hash, file sha256, row count), `kind_disagreements` (where kernel and source disagree on a declaration's
kind), `status_table`, `tags`, `cache`, `meta`. The full definition is in `declindex/schema.py` and `loader.py`.

## Static parser limits

The static parser is a text parser, not Lean. It never sees elaboration, so declarations produced by macros, tactics or
`deriving` are not seen and every row is a best guess; the footer of its output counts what it could not resolve. Use it
to get a first graph without Lean and to cross-check a kernel dump, not as evidence.

## Not tested

`lean/Dump.lean` has not been compiled or run in building this tool, so its use of the Lean API, its output on a real
environment, its memory and time on large repositories, and the `--attrs` path are unchecked here. The axiom walk has not
been compared with `#print axioms` on a real library (`axcheck-probe` and `axcheck-compare` exist for that comparison).
There is no test against Mathlib.

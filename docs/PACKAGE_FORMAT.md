# Portable evidence packages

MathCase package manifests use the `mathcase-package-v1` schema. A package is
a directory containing `mathcase-package.json` plus the exact files named by
its `inputs` and `outputs` bindings.

The manifest records the exact statement, claim scope, evidence class, file
hashes, checker command, toolchain metadata, and an optional `supersedes`
identifier. Paths are forward-slash, package-relative paths; absolute paths,
parent traversal, duplicate bindings, and symlinked files are refused.

Verify the portable record without executing its checker:

```powershell
go run ./cmd/mathcase verify path/to/package
```

This returns `PASS_INTEGRITY` after rehashing every bound input and output. It
does not turn a saved receipt into a fresh mathematical result. To run the
package's recorded checker as well, opt in explicitly:

```powershell
go run ./cmd/mathcase verify path/to/package --run-checker
```

Checker commands are package-authored processes, not a sandbox. Their runtime
and image metadata are recorded for review, and a bounded timeout applies, but
the command may only be treated as a fresh result when its own output and
execution evidence support that claim. Historical package-specific verifiers
remain valid and are not rewritten by this adapter.

## Discover package-backed cases

The package index turns the same manifests into a deterministic, machine-readable
discovery surface without running arbitrary checker commands:

```powershell
go run ./cmd/mathcase package-index --root . --check reproduction/PACKAGE_INDEX.json
```

The checked-in [`reproduction/PACKAGE_INDEX.json`](../reproduction/PACKAGE_INDEX.json)
is the public release artifact. The command verifies every bound input and output
first and compares the canonical bytes, so CI and a fresh checkout can detect
registry drift without trusting a generated file. To write a disposable fresh
copy instead, use `--output package-index.json`; the output is never used as a
checker receipt. Each record includes the
statement, claim scope, evidence class, manifest digest, input/output bindings, and
the recorded checker command. `integrity_status: PASS_INTEGRITY` means the saved
bytes match; `execution_mode: EXPLICIT_OPT_IN_RECORDED_CHECKER` makes clear that
the checker was not run by discovery. A package therefore appears as a saved
case with an honest replay boundary, not as a live theorem or an implicit proof.
Paths in the emitted index are repository-relative and no local checkout path is
serialized.

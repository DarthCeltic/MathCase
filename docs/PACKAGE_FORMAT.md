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

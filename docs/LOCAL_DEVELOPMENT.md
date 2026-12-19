# Run a local check

Run commands from the repository root. The public Case Desk reads the three saved cases with Python 3.11 or newer. See the [reader guide](public-case-desk.md) for the counterexample, prime lemma and √2 reuse.

```sh
python -B scripts/start_public_case_desk.py
```

## Bring a Lean claim

In the checkout's proof workbench use **Save a backup** to export the case packet. Install the pinned Lean 4.33.1 toolchain, then run the checker with your packet filename.

```sh
python -B scripts/check_visitor_case.py --case-packet MyCase.mathcase.json --receipt MyCase.receipt.json
```

Use **Load checker receipt** to compare the result with your draft. A replay binds the target and source bytes to the compiler verdict and reported axioms. A person still needs to check whether the target expresses the English claim. Projects importing Mathlib also need an existing compatible Lake project and its dependencies. Use `--lake-project PATH` to select it. The [published proof packets](../reproduction/README.md) specify their own compiler and environment.

## Repeat the public tests

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) to run the full suite with the pinned MCP dependency. Both commands use local fixtures, loopback transports, and temporary files.

```sh
uv pip compile deploy/mcp-bundle/pyproject.toml --universal --generate-hashes --no-annotate --custom-compile-command "uv pip compile deploy/mcp-bundle/pyproject.toml --universal --generate-hashes --no-annotate -o requirements-mcp.txt" -o requirements-mcp.txt
uv run --no-project --with-requirements requirements-mcp.txt python -I -B -m unittest discover -s tests -t . -v
uv run --no-project --with-requirements requirements-mcp.txt python -I -B -O -m unittest discover -s tests -t . -v
```

For the dependency-free subset, run `python -I -B -m unittest discover -s tests -t . -v`. Tests that require the MCP SDK report a skip when it is absent. With the Go version declared by `go.mod`, run `go test ./...` for the CLI and provider core.

## Run the release gate

Run the complete provider-free release gate with `uv run --no-project --with-requirements requirements-mcp.txt python -I -B scripts/check_all.py`. Add `--site-root PATH` to include the companion Pages checkout; the command runs the same source, connector-parity, encoding, line-ending and shallow-clone guards before the site checks. The gate needs `uv`, a network connection for the first install of the pinned requirements, Python 3.11 or newer and the Go version declared by `go.mod`. When every check passes it exits 0 and its last line is `CHECK_ALL_PASS`.

## Other entry points

- Replay the checked [23-step Collatz theorem](../reproduction/collatz-parity-envelopes-2026-11-v1/README.md#reproduce-the-reviewed-2314-proof) or [13-of-22 parity condition](../reproduction/collatz-at-most-thirteen-of-twenty-two-v2/README.md).
- Check a saved prime-envelope example with `python -B research/number-theory/egyptian-fractions/prime-envelope-v1/check_input.py --verify research/number-theory/egyptian-fractions/prime-envelope-v1/fixtures/browser-v1-883-s3.json`. A matching fixture returns `REPLAY_MATCH`.
- Use the [CLI and notebook](mathcase-fraction-cli.md), [classroom service](private-classroom-service.md), or [static reader export](static-case-desk.md).
- Run `go run ./cmd/mathcase` to list local CLI commands. Provider-backed jobs use operator credentials and a separate explicit dispatch action. The public Case Desk opens without credentials.

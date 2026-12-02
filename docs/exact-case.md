# Replay a MathCase exact case

A case packet records an input and three expectations: the mathematical verdict, the fingerprint of the checker’s native receipt, and the fingerprint of the checker source file. Someone else can recompute all three from a checkout. The JSON contract is versioned as `mathcase-exact-case-v1`.

## Try both cases

From the repository root, with Python 3.11 or newer, run either command. Both work offline with the standard library.

```sh
python -B -m mathcase.case verify examples/exact-case-v1/fraction-157-true.json
python -B -m mathcase.case verify examples/exact-case-v1/midpoint-oblique.json
```

| Input | Mathematical verdict | Replay |
| --- | --- | --- |
| 4/157 compared with 1/40 + 1/2094 + 1/6575160 | `IDENTITY_VERIFIED` | `REPLAY_MATCH`, exit 0 |
| A=(0,0), B=(1,0), C=(1,2) | `NOT_RIGHT_ANGLE` | `REPLAY_MATCH`, exit 0 |

The second packet succeeds because the independently recomputed dot product is 1 and the saved verdict correctly says that the right-angle condition fails. Open `data.board_url` from either response to see that case on the public board.

Copy the [fraction packet](../examples/exact-case-v1/fraction-157-true.json), increase the last denominator by one, and keep the original expectations. Verifying the copy exits 1 with `CASE_REPLAY_MISMATCH`. The recomputed verdict and receipt differ. A malformed packet, unsupported version or unsupported case exits 2 with a specific refusal code.

## Make a case for someone else

Save this object as `input.json` using UTF-8.

```json
{"A":[2,3],"B":[5,3],"C":[2,7]}
```

```sh
python -B -m mathcase.case create right-triangle-midpoint input.json > triangle.case.json
python -B -m mathcase.case verify triangle.case.json
```

The creation command prints a case packet. Use a shell that writes redirected UTF-8 output, such as PowerShell 7 or Bash. The verification command prints a JSON result with the native board receipt, sources, scope, and hashes. The case fingerprint covers compact UTF-8 JSON with sorted keys. The checker fingerprint identifies the domain checker module's file bytes. A changed checker requires reopening the case against the original version or creating a new packet that records the new expectation.

## Replay in an AI client

Connect to the [source stdio connector](mathcase-mcp-fractions.md#connect-your-client). Call `mathcase_verify_case` with one `packet` object containing the full JSON from either example. The tool accepts only the supported case fields. The CLI and MCP use the same verifier. Ask the client to return the replay status, mathematical verdict, `case_sha256`, and original board link.

The [JSON Schema](../schemas/mathcase-exact-case-v1.schema.json) describes both inputs. Fraction checks accept a target denominator and three distinct positive decimal strings, each at most 80 digits. Midpoint checks accept three points with integer coordinates in [−1,000,000, 1,000,000] and evaluate perpendicularity and squared distances. Each replay concerns those supplied inputs. The digest identifies content; authorship and an independently reviewed proof need separate evidence.

## Replay a versioned receipt adapter packet

The source connector’s generic `mathcase_replay` tool also accepts a
`mathcase-receipt-adapter-v1` packet. Use one of the
[example packets](../examples/receipt-adapter-v1) as the `packet` argument.
A successful response has `data.status = ADAPTER_REPLAY_MATCH`, the
mathematical verdict, the original native receipt and its board URL when
the case supports a board. The older exact-case packets and native receipt
schemas still replay as before.

The adapter binds the exact typed input, original legacy payload, saved
native result and registered source revision. The two solver source files
have explicit fingerprints for the original Windows checkout and the same
revision's LF Git blobs. The legacy payload SHA-256
covers compact, sorted UTF-8 JSON plus one trailing newline. The checker
recomputes the result from the same input. Fraction, midpoint and rational
arithmetic receipts require exact agreement. Linear integer implications
can use a different valid model or counterexample. The replay checks each
supplied assignment and preserves the documented Windows Z3 version
spelling. An inconclusive solver run stays inconclusive. The HTTP service
applies its ordinary request size limit. Use local stdio for larger packets.

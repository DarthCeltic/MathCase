# MathCase tools over Streamable HTTP

The hosted and self-hosted service defaults to twelve MCP tools and an eighteen-entry checker catalog. The tools cover discovery, evidence, checking, replay, plain questions, coverage, and the guided pipeline; the catalog covers fractions, geometry, rational equalities, bounded affine-integer implications, probability, polynomial differentiation, and orbital escape speed. Z3 checks each submitted implication on demand. Older client prompts can still call the 1.2 names directly. Explicit `core` and `legacy-extended` profiles retain their older discovery lists.

## Run locally

From the MathCase repository root, build the narrow Docker image and bind its port to loopback.

```sh
docker build -f deploy/mcp-http/Dockerfile -t mathcase-fractions-mcp .
docker run --rm -e MATHCASE_MCP_TOOLSET=extended -p 127.0.0.1:7860:7860 mathcase-fractions-mcp
```

Enter `http://127.0.0.1:7860/mcp` as a Streamable HTTP server URL in a compatible client. Try asking it to check `4/157` with denominators `40`, `2094` and `6575160`. The result should be `IDENTITY_VERIFIED`, with both cross-products equal to `2202941606400` and a link labeled **Open on your board**. Changing the last denominator to `6575161` should return `IDENTITY_FALSE`.

For source development, install the pinned MCP SDK with `python -m pip install -r requirements-mcp.txt`. Then run the focused tests from the repository root.

```sh
python -B -m unittest discover -s tests -p 'test_fraction_mcp*.py' -v
```

The HTTP tests use a real loopback socket. They cover 2025-11-25 initialization,
2026-07-28 client discovery, the default and extended tool sets, fraction receipt parity with stdio,
pipeline continuation, and rejection of unsupported tools, invalid arguments,
unlisted origins and ordinary requests over 8 KiB. Pipeline status and
continuation calls carrying a saved checkpoint allow an 80 KiB HTTP envelope
around a checkpoint of up to 64 KiB. The transport returns JSON. ID-only runs
use a bounded process cache. A [portable checkpoint](../../docs/mathcase-mcp-pipeline.md#resume-in-a-fresh-chat-or-after-a-restart)
works after a restart and across clients. The transport
answers standalone stream requests with HTTP 405.

For a self-hosted operator that needs ID-only pipeline recovery, mount a
private volume and set `MATHCASE_PIPELINE_STORE` explicitly:

```sh
docker volume create mathcase-pipeline
docker run --rm -e MATHCASE_MCP_TOOLSET=extended \
  -e MATHCASE_PIPELINE_STORE=/var/lib/mathcase/pipeline \
  -v mathcase-pipeline:/var/lib/mathcase \
  -p 127.0.0.1:7860:7860 mathcase-fractions-mcp
```

The image pre-creates `/var/lib/mathcase/pipeline` as UID 1000 before the
volume is first mounted. Use a new empty volume (or fix ownership on an older
volume) so the non-root service user can create its atomic checkpoint files.
The image smoke test covers health, bearer rejection, tenant separation, and
ID recovery after a container restart; it does not turn this private operator
configuration into a hosted account service.

The store keeps only the current hash-checked checkpoint for each bounded
pipeline ID and is local operator state, not authentication, tenant isolation,
backup, or a safe public multi-user database. Keep it disabled on the public
credential-free service; the authenticated tenant option below is for a private
operator deployment. Portable checkpoints remain the recommended cross-client
interchange.

### Private tenant-scoped deployment

The image also supports an opt-in bearer map for a private operator deployment.
Set both variables; the tenant map is JSON and each token must be at least 16
characters:

```sh
docker run --rm -e MATHCASE_MCP_TOOLSET=extended \
  -e MATHCASE_PIPELINE_STORE=/var/lib/mathcase/pipeline \
  -e 'MATHCASE_PIPELINE_TENANT_TOKENS={"alpha":"replace-with-a-random-secret"}' \
  -v mathcase-pipeline:/var/lib/mathcase \
  -p 127.0.0.1:7860:7860 mathcase-fractions-mcp
```

Clients must send `Authorization: Bearer <token>` on `/mcp`. Missing or wrong
tokens receive `401` before MCP processing. Checkpoints are written below a
hashed tenant directory, so a valid pipeline ID from one configured tenant is
not readable by another after restart. This is not MathCase account login,
identity verification, backup, or safe public multi-tenant hosting; keep the
token map in the host secret manager and leave it disabled on the public
credential-free preview.

## Host and verify

Deploy the image to an HTTPS container host using internal port 7860 and `GET /healthz` for the health check. The health response includes the source version and the Render commit when the platform supplies `RENDER_GIT_COMMIT`; an unknown commit is returned as an empty string, never guessed. It also carries `catalog`, the named counts of what the service holds (`typed_cases`, `registry_packages`, `runnable_packages`, `documented_packages`, `cataloged_packages`), which count different things; the hosted verifier checks that they match `mathcase_find_case`. The image build fetches the pinned formal index (four files at one fixed revision) into `/app/formal-index`, comparing each file with its SHA-256 and failing the build on a mismatch; at start `formal_index` reports `fetched`, with the revision and the counts from `SOURCES.json`, only when all four files are present and match, and `not-fetched` otherwise. Set `MATHCASE_MCP_PUBLIC_HOST` to the exact public hostname, with a port only when the proxy sends one in `Host`. The app enforces that value along with loopback values. Put ingress rate limits and request timeouts at the host. The container runs without credentials and copies only the public catalog, checker, adapter and license files. The visitor uses only the HTTPS endpoint in an MCP client.

For the archived hosted 1.9.1 preview, use the deploy-specific verifier linked in the [hosted setup guide](../../docs/hosted-mcp.md#reproduce-the-archived-191-service-check). The current main-built 1.21.0 service reports eighteen catalog entries (`PASS_PUBLIC_HTTPS_CATALOG_18`); the 1.4.0 released profile below is for installations running that version. That historical profile checks its five released 1.4.0 cases and eight-tool surface, plus board links, checkpoint recovery and changed-input controls.

For this source tree, run `python -I -B deploy/mcp-http/verify_hosted.py --allow-loopback --profile integrated http://127.0.0.1:7860/mcp` against the local image. The verifier reads the expected version from `mathcase/connect/fraction_server.py`, checks every current catalog record, and replays the checked-in `config/plain_question_contract.json` through `mathcase_plain_question`. For an integrated server on HTTPS, add `--profile integrated`. To verify a released image on loopback, add `--profile released`. The opt-in `--profile candidate` expects the bounded integer factorization and rational quadratic-root records plus exact-decimal probes; candidate is loopback-only and is not a public release profile.

The default expected version is the source-tree release (currently 1.21.0). Use `--expect-version` to select a supported historical release or `--profile legacy` to select the compatibility surface. The JSON report identifies the selected profile, version, catalog IDs and question-contract count. A mismatch exits non-zero.

## Operator diagnostics

Set `MATHCASE_DEBUG_TOKEN` in your host’s secret settings to enable authenticated diagnostics. Keep the token in the operator environment. The public MCP client needs no secret. The container writes aggregate request outcomes and durations without recording submitted claims. See [client setup and replay](../../docs/hosted-mcp.md).

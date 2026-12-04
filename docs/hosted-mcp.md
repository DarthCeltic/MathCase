# Connect MathCase to your AI client

Add a Streamable HTTP server named `mathcase_preview` at **`https://mathcase-mcp.onrender.com/mcp`**. The free public preview needs no MathCase account or installation. It may take 20 seconds or longer to wake. If the first connection times out, [wake the service](https://mathcase-mcp.onrender.com/healthz) and retry.

| Client | Add the server |
| --- | --- |
| Grok in Chrome | Open [Connectors](https://grok.com/connectors), select **New Connector → Custom**, and enter the server URL. Business or Enterprise teams may need an admin to enable it. [Grok setup](https://docs.x.ai/grok/connectors) |
| Gemini web app in Chrome | Open **Settings → Connected Apps → Custom apps** at gemini.google.com. Enter the URL and select **Next**. In chat, type @ and choose the app. Google lists US availability in English for personal accounts with History on, age 18+. [Gemini setup](https://support.google.com/gemini/answer/17209137?hl=en) |
| Claude Code | Run `claude mcp add --transport http --scope user mathcase_preview https://mathcase-mcp.onrender.com/mcp`. Start a new conversation and check `/mcp`. |
| Kiro | Add `"mathcase_preview": {"url": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers` in the user MCP config. |
| Antigravity | Add `"mathcase_preview": {"serverUrl": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers` in the server manager's raw config. Refresh the server list. |
| Codex | Run `codex mcp add mathcase_preview --url https://mathcase-mcp.onrender.com/mcp`, check `codex mcp list` and open a new chat. |

Ask your client to do this in a new conversation.

> Use mathcase_preview to call mathcase_check_fraction with n=157 and denominators 40, 2094, 6575160. Return the verdict, receipt SHA-256, and original board link. Increase the last denominator by one and return the second verdict and board link.

Open the first board and check that the verdict is `IDENTITY_VERIFIED`. The changed claim gives `IDENTITY_FALSE`. Each link contains the inputs, so its recipient can repeat the calculation. The hosted service receives the data you submit. Use the [local bundle](mathcase-mcp-fractions.md#download-a-local-mcp-bundle) for offline calculations after installation.

## Bring your own problem

Start with the decision you need to make or the statement you want to check. This prompt works in a connected chat. Replace the last sentence with your question.

> Use MathCase on my problem. Tell me what I need to decide. Keep the given quantities and units visible. If a missing assumption would change the answer, ask me or show both interpretations. Translate the agreed interpretation into math. Run the available MathCase checks and give me the answer, the steps and the original receipts. Label estimates, assumptions and anything the tools could not verify. Show me one input I can change. My problem is …

The connected AI proposes the interpretation. Check the units, the meaning of the inputs and which question each equation answers. A correct calculation can answer the wrong question. A link carrying a pipeline claim restores the question and its formalization. The full receipt and event list are separate fields in the tool response.

| What you bring | What the client can do today | Evidence you can keep |
| --- | --- | --- |
| A budget, rate or quantity decision | Translate the assumptions into closed rational equalities, check each one and compare alternatives. | Each equality has a replayable JSON receipt. [Worked ordering decision](../examples/kit-order/README.md) |
| A fraction identity or coordinate triangle | Run the dedicated checker and try a changed input. | Original board URL, verdict and [versioned case packet](exact-case.md) |
| A bounded linear implication about integers | Run Z3 on typed premises and the negated conclusion. | Solver version, exact claim and a replayable verdict. A failed implication includes a counterexample. |
| A research claim or external Lean proof | Prepare a case, identify the exact statement, and consult the relevant source or published replay. Larger Lean checks require a compatible runner. | The pipeline records its review status. A proof receipt requires an actual compiler run for the named target. |
| An underspecified question | Keep the original wording and identify the information needed to proceed. | Open assumptions and questions. Add the missing information in the next turn. |

## Where the work runs

The public URL runs in a free Render container. A visitor can use it with the publisher’s computer turned off. Its tools receive their declared arguments and read the public files bundled into the container. The operator diagnostics credential stays on the server. The downloadable bundle runs on the machine where it is installed. A separately enabled IDE terminal or filesystem tool has its own permissions.

### Free hosting choices and the data boundary

The static visitor can stay on GitHub Pages at no hosting cost for a public
repository. GitHub documents a 1 GB published-site limit, a soft 100 GB/month
bandwidth limit and a soft ten-builds/hour limit; Pages is not a suitable host
for a commercial SaaS or a service that collects sensitive transactions. The
current MCP preview is on Render Free: it is useful for a public, credential-
free demo, but the service sleeps after 15 minutes of inactivity, has an
ephemeral filesystem and is explicitly not a production tier.

Cloudflare Pages is the strongest no-cost next option for the static site:
static requests are free and unlimited. A small Pages Function/Worker can
serve a light API on the Workers Free allowance (100,000 requests/day and 10
ms CPU per invocation). That is enough for routing, receipts and health checks,
not for Lean or long Z3 jobs; those remain local or require a separately
provisioned worker. Cloudflare Workers Paid starts at $5/month when the free
CPU/request envelope is not enough, with a spend limit available. A durable
cross-device case store is not claimed by any free option here.

The public connector remains provider-free. A user may opt in to a paid or
OAuth-backed route only through a `mathcase-provider-consent-v1` record that
names the provider, purpose, fields, scopes, network permission and hard cost
ceiling. MathCase stores no token, key, prompt or provider response in that
record; pending, tampered or changed-scope consent is refused. No provider
call or paid credit is made without that explicit confirmation.

Official limits and pricing: [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits), [Cloudflare Pages Functions pricing](https://developers.cloudflare.com/pages/functions/pricing/), [Cloudflare Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/), and [Render Free](https://render.com/docs/free).

[Try a practical decision with exact receipts](../examples/kit-order/README.md).

## What the service checks

Version 1.4.0 advertises eight tools across the case catalog and pipeline. Its discovery response describes all sixteen arguments, including which fields accept a JSON object and how to resume a pipeline from a checkpoint. Four tools work across the case catalog. Call `mathcase_find_case` with an empty object to list supported cases; the list includes the retained package-backed cases and the connector-only probability, polynomial-derivative, and orbital model examples. Call `mathcase_get_evidence` with a `case_id` for its scope and example. Pass that ID and the example as `inputs` to `mathcase_check_case`. Give the returned receipt or exact-case packet to `mathcase_replay` to run the check again. The remaining tools are the interactive fraction card and the three pipeline actions. The 1.2 tool names still accept direct calls from saved prompts.

| Case ID | Question the checker answers |
| --- | --- |
| `egyptian-fractions` | Do these three unit fractions sum to 4/n? |
| `right-triangle-midpoint` | For these integer coordinates, is the angle at A right and is the midpoint of BC equidistant from A, B and C? |
| `rational-arithmetic` | Are these two closed rational expressions equal? |
| `linear-integer-implication` | For all integers in the specified bounds, do these linear assumptions imply the proposed inequality or equality? |

Try this in a connected chat.

> Use MathCase to find the linear integer case. Run its evidence example with x and y between 0 and 10. Given x ≤ y, check whether 2x ≤ 2y always holds. Then require 2x < 2y instead. Give me the two solver results and the counterexample. Replay the saved receipt.

The first claim holds. The changed claim fails for x = y, and any such pair in bounds is a counterexample. Z3 runs on the submitted data each time. It checks feasibility first and reports infeasible premises and timeouts separately. The hosted checker accepts up to eight bounded integer variables and sixteen affine premises. External Lean proofs still require the appropriate Lean toolchain.

## Check a minimum order

Ask for the evidence for `kit-order`, confirm the fixed loss per pack, then call `mathcase_check_case` with the exact counts. The result shows the minimum and compares one pack fewer. Open its board link to replay, change an input, and share the new result. [Worked case](../examples/kit-order/README.md)

## Resume a pipeline

To continue a pipeline in another chat or on a restarted server, save the latest `data.checkpoint` privately and pass it as `checkpoint` to `mathcase_pipeline_status` or `mathcase_continue_pipeline`. It contains your claim and edits. The server reconstructs the work and checks the digests. Use `action="clarify_claim"` with a JSON note containing `meaning`, `domain`, `assumptions`, and optional `exact_target` to record the front-half decision without calling it a proof. If clarification yields one bounded catalog suggestion, `accept_case` can bind that sole reviewed match; with several, name one suggested ID or use `select_case` for the explicit review path. Neither action executes a checker. A `pipeline_id` alone is a shortcut on the same running server. [Checkpoint format and limits](mathcase-mcp-pipeline.md#resume-in-a-fresh-chat-or-after-a-restart).

The public credential-free preview keeps its ID cache process-local and does
not enable `MATHCASE_PIPELINE_STORE`. Use the checkpoint for cross-client or
restart recovery. The opt-in file-backed store is documented for a private,
self-hosted operator; it is not an account or tenant service.

For a private operator deployment that needs ID-only recovery per trusted
tenant, enable the store and bearer map together:

```sh
MATHCASE_PIPELINE_STORE=/var/lib/mathcase/pipeline
MATHCASE_PIPELINE_TENANT_TOKENS='{"alpha":"replace-with-a-random-secret"}'
```

Pass the matching `Authorization: Bearer ...` header on `/mcp`. The app rejects
missing or invalid credentials before the MCP request is parsed and stores each
tenant under a hashed directory below `MATHCASE_PIPELINE_STORE/tenants/`.
This is an operator-owned boundary, not MathCase account authentication or a
credential-free hosted feature. Keep the public Render service in its current
stateless mode; do not put bearer tokens in a client prompt, repository, or
public deployment log.

The [1.4.0 live protocol receipt](../deploy/mcp-http/verification/1.4.0.json)
records 52 MCP requests against the [deployed revision](https://github.com/DarthCeltic/MathCase/tree/3ee61af255b5d1b8944333c12448889f45338837).
It checks both kit-order receipts, refuses a rehashed wrong minimum and an average-only loss assumption, and reads back all three linked board routes.
The [versioned receipt replay record](../deploy/mcp-http/verification/1.4.0-adapter.json) covers four archived examples and changed-provenance controls.

The [1.3.2 live protocol receipt](../deploy/mcp-http/verification/1.3.2.json)
records a successful run of the [verifier at revision 4da5374b](https://github.com/DarthCeltic/MathCase/blob/4da5374b01be0d3c2fd1d89e405d8573827fe9bb/deploy/mcp-http/verify_hosted.py)
against the public endpoint. Its 44 MCP requests exercised the case catalog,
compatibility calls, checkpoint replay, and refusal controls. Both board routes
returned HTTP 200. This run measures protocol behavior. A first connection
after idle and use from a model conversation need separate checks.

The [1.3.0 live protocol receipt](../deploy/mcp-http/verification/1.3.0.json) records 44 requests, including Z3, checkpoint replay, changed-input controls and compatibility calls against [this deployed revision](https://github.com/DarthCeltic/MathCase/tree/db4687d082e7307f8474a13e9d2acea123ea3767).

The [1.2.0 live protocol receipt](../deploy/mcp-http/verification/1.2.0.json) exercises all twelve tools across 23 requests against [the deployed revision](https://github.com/DarthCeltic/MathCase/tree/7f1c2b0dc3a17061c198805417f180a6338162e7). The [browser record](https://github.com/DarthCeltic/MathCase/blob/2c3d9c87cc9ce936f3cde3967bc13a7cba5c2fbc/verification/fraction-boards.json) checks both fraction board verdicts. The [earlier eleven-tool protocol record](https://github.com/DarthCeltic/MathCase/blob/2c3d9c87cc9ce936f3cde3967bc13a7cba5c2fbc/verification/hosted-tools.json) documents the previous build. A successful connection or a correct answer alone does not demonstrate a native tool invocation. For a client check, keep the two tool results, original board URLs and elapsed time.

## Reproduce the public service check

From the [repository](../deploy/mcp-http/README.md), run the standalone verifier with Python 3.11 or newer.

```sh
python -I -B deploy/mcp-http/verify_hosted.py https://mathcase-mcp.onrender.com/mcp --expect-version 1.4.0
```

The expected status is `PASS_PUBLIC_HTTPS_CATALOG_EIGHT`. If a call fails, record the client, tool name, time and request ID. [Report a problem](https://github.com/DarthCeltic/MathCase/issues)

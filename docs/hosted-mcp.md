# Connect MathCase to your AI client

Add a Streamable HTTP server named `mathcase_preview` at **`https://mathcase-mcp.onrender.com/mcp`**. The public preview needs no MathCase account or installation. The first call after a deploy or a restart can take 20 seconds or longer. If the first connection times out, [wake the service](https://mathcase-mcp.onrender.com/healthz) and retry.

| Client | Add the server |
| --- | --- |
| Claude (web or desktop) | In Claude, open **Customize → Connectors → + Add → Add custom connector → paste the server address**. Start a new conversation and ask it to use MathCase. |
| ChatGPT | In ChatGPT desktop, open **Settings → Plugins → MCPs → Add MCP server**, paste the server address, then start a new chat and ask it to use MathCase. |
| Gemini web app in Chrome | Open **Settings → Connected Apps → Custom apps** at gemini.google.com. Enter the URL and select **Next**. In chat, type @ and choose the app. Google lists US availability in English for personal accounts with History on, age 18+. [Gemini setup](https://support.google.com/gemini/answer/17209137?hl=en) |
| Grok in Chrome | Open [Connectors](https://grok.com/connectors), select **New Connector → Custom**, and enter the server URL. Business or Enterprise teams may need an admin to enable it. [Grok setup](https://docs.x.ai/grok/connectors) |
| Gemini CLI | [Add MathCase from the terminal](#gemini-cli) and check that the server connects. |
| Claude Code | Run `claude mcp add --transport http --scope user mathcase_preview https://mathcase-mcp.onrender.com/mcp`. Start a new conversation and check `/mcp`. |
| Kiro | Add `"mathcase_preview": {"url": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers` in the user MCP config. |
| Antigravity | Add `"mathcase_preview": {"serverUrl": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers` in the server manager's raw config. Refresh the server list. |
| Codex | Run `codex mcp add mathcase_preview --url https://mathcase-mcp.onrender.com/mcp`, check `codex mcp list` and open a new chat. |

Ask your client to do this in a new conversation.

> Use mathcase_preview to call `mathcase_check_case` with `{"case_id":"egyptian-fractions","inputs":{"n":"157","denominators":["40","2094","6575160"]}}`. Return the verdict, receipt SHA-256 and board link. Change the last denominator to `"6575161"` and call the same tool again.

Open the first board and check that the verdict is `IDENTITY_VERIFIED`. The changed claim gives `IDENTITY_FALSE`. Each link contains the inputs, so its recipient can repeat the calculation. The hosted service receives the data you submit. Use the [local bundle](mathcase-mcp-fractions.md#download-a-local-mcp-bundle) for offline calculations after installation.

## Gemini CLI

Run these commands from a workspace you trust.

```sh
gemini mcp add --scope user --transport http mathcase https://mathcase-mcp.onrender.com/mcp
gemini mcp list
```

The list should show `mathcase` as connected. [Gemini CLI MCP docs](https://geminicli.com/docs/tools/mcp-server/)

In a new Gemini CLI session, paste this prompt.

> Use MathCase to check whether 4/157 = 1/40 + 1/2094 + 1/6575160. Change the final denominator to 6575161 and check again. Replay both receipts and show the two math verdicts and both receipt hashes.

The exact checker returns `IDENTITY_VERIFIED` for the original and
`IDENTITY_FALSE` for the changed equation. Both valid receipts return
`RECEIPT_VERIFIED` on replay. Replay verifies that each recorded verdict
matches the calculation.

## Bring your own problem

Start with the decision you need to make or the statement you want to check. This prompt works in a connected chat. Replace the last sentence with your question.

> Use MathCase on my problem. Tell me what I need to decide. Keep the given quantities and units visible. If a missing assumption would change the answer, ask me or show both interpretations. Translate the agreed interpretation into math. Run the available MathCase checks and give me the answer, the steps and the original receipts. Label estimates, assumptions and anything the tools could not verify. Show me one input I can change. My problem is …

The connected AI proposes the interpretation. Check the units, the meaning of the inputs and which question each equation answers. A correct calculation can answer the wrong question. A link carrying a pipeline claim restores the question and its formalization. The full receipt and event list are separate fields in the tool response.

| What you bring | What the client can do today | Evidence you can keep |
| --- | --- | --- |
| A budget, rate or quantity decision | Translate the assumptions into closed rational equalities, check each one and compare alternatives. | Each equality has a replayable JSON receipt. [Worked ordering decision](../examples/kit-order/README.md) |
| A fraction identity or coordinate triangle | Run the dedicated checker and try a changed input. | Original board URL, verdict and [versioned case packet](exact-case.md) |
| A linear implication about integers | Run Z3 on the premises and the negated conclusion, over all integers or with explicitly supplied bounds. | Solver version, exact claim and a replayable verdict. A failed implication includes a counterexample. |
| A research claim or external Lean proof | Prepare a case, identify the exact statement, and consult the relevant source or published replay. Larger Lean checks require a compatible runner. | The pipeline records its review status. A proof receipt requires an actual compiler run for the named target. |
| An underspecified question | Keep the original wording and identify the information needed to proceed. | Open assumptions and questions. Add the missing information in the next turn. |

## Where the work runs

The public URL runs in a Render container, set up as `render.yaml` describes: a web service on the Starter plan with a 1 GB disk. A visitor can use it with the publisher’s computer turned off. Its tools receive their declared arguments and read the public files bundled into the container. The operator diagnostics credential stays on the server. The downloadable bundle runs on the machine where it is installed. A separately enabled IDE terminal or filesystem tool has its own permissions.

### Free hosting and privacy limits

The static visitor can stay on GitHub Pages at no hosting cost for a public
repository. GitHub documents a 1 GB published-site limit, a soft 100 GB/month
bandwidth limit and a soft ten-builds/hour limit; Pages is not a suitable host
for a commercial SaaS or a service that collects sensitive transactions. The
MCP preview is a Render web service on the plan `render.yaml` names (Starter),
used here as a public, credential-free demo. The transport is stateless, and
`render.yaml` keeps pipeline checkpoints on the service's disk. The host's own
pages state its current limits and prices.

Cloudflare Pages is the strongest no-cost next option for the static site:
static requests are free and unlimited. A small Pages Function/Worker can
serve a light API on the Workers Free allowance (100,000 requests/day and 10
ms CPU per invocation). That is enough for routing, receipts and health checks,
not for Lean or long Z3 jobs; those remain local or require a separately
provisioned worker. Cloudflare Workers Paid starts at $5/month when the free
CPU/request envelope is not enough, with a spend limit available. A durable
cross-device case store is not claimed by any free option here.

The public connector does not call an AI provider. A user may opt in to a paid or
OAuth-backed route only through a `mathcase-provider-consent-v1` record that
names the provider, purpose, fields, scopes, network permission and hard cost
ceiling. MathCase stores no token, key, prompt or provider response in that
record; pending, tampered or changed-scope consent is refused. No provider
call or paid credit is made without that explicit confirmation.

For a copy-pasteable disclosure, create a pending record locally and review it
before granting it:

```sh
python -I -B scripts/create_provider_consent.py \
  --provider my-provider --purpose "review this exact proof draft" \
  --data-field prompt --data-field formal_target \
  --oauth-scope model:invoke --max-cost-usd 0.25 \
  --allow-network --output consent.json
```

The command makes no network or paid call. It prints the fields, OAuth scopes,
network permission, ceiling and digest, and writes no credential. Add
`--confirm` only after the disclosure is correct; a router still checks that
the confirmed record names the same provider and includes the prompt field.
Choose a scratch output path; the command refuses to overwrite an existing
record.
The static visitor can prepare this disclosure, but it cannot dispatch a
provider request or turn a pending record into a grant by itself.

Official limits and pricing: [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits), [Cloudflare Pages Functions pricing](https://developers.cloudflare.com/pages/functions/pricing/), [Cloudflare Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/), and [Render Free](https://render.com/docs/free).

[Try a practical decision with exact receipts](../examples/kit-order/README.md).

## What the service checks

The source `extended` profile exposes 11 hosted MCP tools and 18 entries in its checker catalog. A deployed service reports its version during `initialize`; use the verifier command below to compare that report with this checkout. The downloadable bundle has its own versioned surface.

Use the catalog and replay path like this:

1. Call `mathcase_find_case` with `{}` to list cases. A reply describes each registry package once, in `matches`, and shows at most 25 of them; when more than two packages match, `registry_matches` gives the same ranking by `case_id` and `registry_matches_total` says how many matched. A question made only of common words (`the`, `what is`) matches no package, and `what is 3/4 + 1/8` points to `rational-arithmetic`; `mathcase_get_coverage` with `section="registry"` or `section="replays"` pages the rest, 10 rows at a time. The verifier derives its status suffix from the returned IDs, so this catalog reports `PASS_PUBLIC_HTTPS_CATALOG_18`; the older 1.9.1 receipt below intentionally reports `PASS_PUBLIC_HTTPS_CATALOG_FOURTEEN` and is historical, not current release evidence.
2. Call `mathcase_get_evidence` with a `case_id` for its scope and example.
   The numbers differ because they count different things: `find_case` with `{}` and `/healthz` report `typed_cases` (the checks `mathcase_check_case` runs from typed input, 18 today and the figure in the hosted verifier's `CATALOG_18` status), `registry_packages` (evidence packages in the repository, listed by `mathcase_get_coverage`), `runnable_packages`, `documented_packages` and `cataloged_packages`, each named for what it counts. The hosted verifier checks that `/healthz` and `find_case` give the same figures and that `typed_cases` equals the discovered case IDs.
3. Pass the ID and example as `inputs` to `mathcase_check_case`, then give the returned receipt or an exact-case packet to `mathcase_replay` to check it again.
4. For formal notation, use `mathcase_check_math` with an exact `kind`, `problem` and `answer`. It supports the algebra, whole-number, sequence, calculus, matrix, statistics, probability, geometry, unit, ratio, rate, linear-system, power, root, logarithm, trigonometry and rectangular-complex kinds listed in [the structured door](structured-door.md); it does not interpret English.

To find the MathCase case for a problem named elsewhere, ask `mathcase_find_case` with an Erdős problem number (`Erdős 242`) or a formal-conjectures declaration name (`ramsey_number_five_five_lower_bound`). The reply's `external_id_lookup` lists the matching registry cases with the declaration, its file and the pinned snapshot commit, or says `No MathCase case for that problem yet.` Each case's `relation` says which statement it checks (`same-statement`, `finite-instances` or `source-audit`); it says nothing about whether the problem is open or solved. The crosswalk is `reproduction/CASE_EXTERNAL_IDS.json`, built into each registry entry's `external_ids`.

The guided-session tools remain source-stdio only until their receipt-linking acceptance gate is released. The compatibility `legacy-extended` profile retains its historical surface. The other tools open the interactive fraction card or work with a pipeline.

| Case ID | Question the checker answers |
| --- | --- |
| `egyptian-fractions` | Do these three unit fractions sum to 4/n? |
| `right-triangle-midpoint` | For these integer coordinates, is the angle at A right and is the midpoint of BC equidistant from A, B and C? |
| `rational-arithmetic` | Are these two closed rational expressions equal? The hosted checker also accepts finite decimal literals. |
| `linear-integer-implication` | Do these affine premises imply the conclusion? The hosted checker accepts an explicit all-integers domain or supplied finite bounds. |
| `kit-order` | What is the minimum number of packs needed to reach the kit target after a fixed loss per pack? |
| `finite-binomial-probability` | What is the exact probability of this event in independent fair trials? |
| `polynomial-derivative` | Is this proposed derivative correct for a polynomial with exact coefficients? |
| `orbital-escape-speed-squared` | What squared escape speed does this Newtonian model give for the supplied inputs? |
| `integer-primality-factorization` | Is this integer prime, and what is its prime factorization? The input is bounded by 10^12. |
| `quadratic-rational-roots` | What are the rational roots of this linear or quadratic equation with integer coefficients? |
| `odd-sum-parity` | Is the sum of two odd integers even? The checker replays the symbolic identity for all odd integers. |
| `diagonal-quadratic-modular-descent` | Can a residue check at a small prime rule out every nonzero integer solution to a homogeneous diagonal quadratic equation? Surviving primitive residues leave the question open. |
| `ising-fixed-eight-by-eight-cut-counts` | What are the exact cut counts at 116, 118 and 120 for the half-filled 8×8 square torus? The server recomputes the fixed histogram using cyclic row transfer. |
| `bounded-concrete-math` | Does a supplied small, fully specified arithmetic task have this exact result? Supported operations include means, interpolation estimates, one bisection step, Lorentz factors, Bayes updates, fair-coin entropy, polynomial checks and several elementary model calculations. |
| `structured-math` | Does a formal exact expression evaluate to the supplied value, or do two rational polynomial/function expressions agree? The formal checker is bounded by the receipt's expression, variable, degree and witness limits. |
| `r0b-nat-add-assoc-v1` | Does the recorded Lean file prove associativity of natural-number addition? |
| `ramsey-r66-paley101-v1` | Does the saved finite Paley construction provide the stated R(6,6) lower-bound evidence? |
| `prime-sqrt2-source-replay-v1` | Do the recorded source files support the stated square-root-of-two result? |
| `ising-fixed-density-log-concavity-v1` | Does the saved finite fixed-density Ising computation support its stated profile result? |

The source connector has a separate tool surface. For saved research cases, browse the package registry. [Source connector setup](mathcase-mcp-fractions.md#connect-your-client) · [Research package registry](../reproduction/CASE_REGISTRY.json)

`bounded-concrete-math` is a small allowlisted set of typed calculations, not a general word-problem solver. Results name their model and limits: interpolation is an estimate, Bayes uses the supplied rates for one population and test, entropy covers one fair binary variable, and polynomial checks cover the supplied finite polynomial. Unsupported or irrational exact outputs are refused rather than rounded into an exact result. These checks produce deterministic receipts; they do not run Lean.

Try this in a connected chat.

> Use MathCase to find the linear integer case. Run its evidence example with x and y between 0 and 10. Given x ≤ y, check whether 2x ≤ 2y always holds. Then require 2x < 2y instead. Give me the two solver results and the counterexample. Replay the saved receipt.

The first claim holds. The changed claim fails for x = y, and any such pair in bounds is a counterexample. Z3 runs on the submitted data each time. It checks feasibility first and reports infeasible premises and timeouts separately. The hosted checker accepts up to eight integer variables and sixteen affine premises. `mathcase_get_evidence` returns `unbounded_example_input` for claims quantified over all integers. In that form each variable has a name and type `Int`. The separate bounded form takes explicit lower and upper bounds. External Lean proofs still require the appropriate Lean toolchain.

> Use `mathcase_start_pipeline` for “If x < 5 and y < 3, is x + y < 8 for integers?” and “The sum of two odd numbers is always even.” Replay each result from `data.typed_checks` with `mathcase_replay`.

## Replay a research computation

> Use MathCase to find the half-filled 8×8 Ising torus. Read the case evidence, run the check with its example inputs, and pass the returned receipt to `mathcase_replay`. Give me the three counts and explain which log-concavity inequality they test.

The counts at cuts 116, 118 and 120 are 37,504, 2,048 and 1,920. Their neighbor product exceeds the middle count squared by 67,813,376. This calculation fixes the number of marked sites at 32. It establishes a finite instance. See the separate package for the general claim and its proof status. [Public 8×8 research replay](ising-8x8-replay.md)

For a separate number theory check, ask `mathcase_start_pipeline` whether `5y^2 - 4x^2 = 2z^2` has a nonzero integer solution and replay its receipt. The checker exhausts residues modulo 25 and uses divisibility by 5 and homogeneity to establish that only the zero integer solution exists. The question as written here specifies both the integer domain and what to check. This is a finite modular-descent argument for this exact equation; it does not imply that the service proves arbitrary Diophantine claims.

## Find research evidence

From an empty catalog, ask `mathcase_find_case` for the half-filled 8×8 Ising torus or use the exact case ID `ising-fixed-eight-by-eight-cut-counts`. The service recomputes the fixed finite histogram and returns a replayable receipt. This checks only the stated 8×8 instance and cuts; it does not establish a thermodynamic-limit or general log-concavity theorem.

For `Is √2 rational?`, the service can point to `prime-sqrt2-source-replay-v1`. This is a saved Lean result. The service replays the saved files; it does not compile Lean again. The Ramsey `ramsey-r66-paley101-v1` row is likewise saved evidence for a finite Paley graph check, not a proof of the exact value of R(6,6). Its registry source and public MathCase package snapshot are separate references: [source record](https://github.com/DarthCeltic/DarthCeltic.github.io/blob/558625c51c3a083826681222728ae0b296906da7/evidence/finite-graphs/ramsey-r66-paley101/README.md) · [MathCase replay package](https://github.com/DarthCeltic/MathCase/blob/9d44cbe937d0c55149c80e004c72b0caa9dc46f8/reproduction/ramsey-r66-paley101-v1/README.md).

## Explain a checked result

Check `quadratic-rational-roots` with `{"coefficients":[1,-5,6]}`. The receipt records the discriminant, exact formula values, roots with multiplicities and the polynomial value at each root. `mathcase_replay` recomputes the witness and returns the same explanation. Roots-only receipts from earlier versions still replay.

`request_explanation` reports whether current checker receipts are available, a saved Lean trace is available, or the claim still lacks checked evidence. Its response points to the actual evidence. Treat any extra reasoning supplied by the client as an interpretation.

> Use MathCase to find the saved Lean goal trace for natural-number addition associativity. Read its evidence. Walk me through the recorded goals and show why replacing the final rewrite failed.

For `r0b-nat-add-assoc-v1`, `mathcase_get_evidence` returns Lean's three recorded goal states, source lines, compiler identity and rejected rewrite control. The hosted service verifies and reads the pinned record; its `lean_status` is `NOT_RUN_ON_HOST`. The record also includes an isolated, pinned **local offline worker** result: Lean 4.33.1 checks an instrumented copy of the theorem, and a changed proof line fails with the recorded diagnostic. This worker is not callable by hosted users and does not run user-supplied code. [Proof, trace and local replay](https://github.com/DarthCeltic/MathCase/tree/c119a1eaf85cfd5014f5428f1410e35c8ff75e8e/proofs/r0b/teaching-trace-v1)

## Check a minimum order

Ask for the evidence for `kit-order`, confirm the fixed loss per pack, then call `mathcase_check_case` with the exact counts. The result shows the minimum and compares one pack fewer. Open its board link to replay, change an input, and share the new result. [Worked case](../examples/kit-order/README.md)

## Resume a pipeline

To continue a pipeline in another chat or on a restarted server, save the latest `data.checkpoint` privately and pass it as `checkpoint` to `mathcase_pipeline_status` or `mathcase_continue_pipeline`. It contains your claim and edits. The server reconstructs the work and checks the digests. Use `action="clarify_claim"` with a JSON note containing `meaning`, `domain`, `assumptions`, and optional `exact_target` to record the front-half decision without calling it a proof. If clarification yields one bounded catalog suggestion, `accept_case` can bind that sole reviewed match; with several, name one suggested ID or use `select_case` for the explicit review path. Neither action executes a checker. A `pipeline_id` alone is a shortcut on the same running server. [Checkpoint format and limits](mathcase-mcp-pipeline.md#resume-in-a-fresh-chat-or-after-a-restart).

The public credential-free preview, as `render.yaml` sets it up, keeps pipeline
checkpoints on the service's disk (`MATHCASE_PIPELINE_STORE`) and has no tenant
tokens. Use the checkpoint for cross-client or restart recovery. The file-backed
store is not an account or tenant service.

For a private operator deployment that needs ID-only recovery per trusted
tenant, enable the store and bearer map together:

```sh
MATHCASE_PIPELINE_STORE=/var/lib/mathcase/pipeline
MATHCASE_PIPELINE_TENANT_TOKENS='{"alpha":"replace-with-a-random-secret"}'
```

Pass the matching `Authorization: Bearer ...` header on `/mcp`. The app rejects
missing or invalid credentials before the MCP request is parsed and stores each
tenant under a hashed directory below `MATHCASE_PIPELINE_STORE/tenants/`.
This is an operator-owned setting, not MathCase account authentication or a
credential-free hosted feature. Keep the public Render service without tenant
tokens; do not put bearer tokens in a client prompt, repository, or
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

## Reply sizes

Every hosted reply has a size budget, measured in bytes on the wire (the JSON-RPC response body as sent). The budgets are named constants in [`verify_hosted.py`](../deploy/mcp-http/verify_hosted.py); the size tests and the six-hourly host check read the same constants.

| Reply | Budget |
| --- | --- |
| `mathcase_find_case` for `{}`, `fraction`, `Is 91 prime?`, `prove`, `Collatz`, `case` and a question of common words only | `FIND_CASE_WIRE_BUDGET` = 16,000 |
| `mathcase_start_pipeline` and a fresh `mathcase_pipeline_status` | `PIPELINE_START_BUDGET` = 26,000 |
| each `mathcase_continue_pipeline` or `mathcase_pipeline_status` reply, against the previous reply in the same session | at most `PIPELINE_STEP_GROWTH` = 1,500 bytes larger |
| `tools/list` | `TOOLS_LIST_WIRE_BUDGET` = 24,000 |

Pipeline replies grow by the event history as a session goes on. The start reply is capped, and each step adds a bounded amount. A session holds at most 32 transitions on the public host, so the longest reply stays near the start size plus 32 steps of growth. The text copy of each reply is the same JSON as `structuredContent`, without indentation.

Content that used to repeat in every reply is reached when it is needed: `mathcase_get_coverage` with `section="registry"` or `section="replays"` pages the full registry rows and the registered replays (10 rows at a time, from `offset`), and `section="session"` returns the role prompts and sharing note that earlier replies carried in `ai_roles` and `sharing`. The tool with no `section` still returns the coverage map.

## Reproduce the archived 1.9.1 service check

Save [`verify_host.py` from the deployed 1.9.1 source](https://github.com/DarthCeltic/MathCase/blob/b63e8b7f71381f6303798b14f9d1ef2d00e4e365/verify_host.py) and run it with Python 3.11 or newer.

```sh
python -I -B verify_host.py https://mathcase-mcp.onrender.com/mcp --expect-version 1.9.1
```

The expected status for this archived capture is `PASS_PUBLIC_HTTPS_CATALOG_FOURTEEN`. This versioned protocol verifier checks the deployed catalog, receipts, replay and refusal controls. It does not certify that an AI client chose to call a tool in a conversation. If a call fails, record the client, tool name, time and request ID. [Report a problem](https://github.com/DarthCeltic/MathCase/issues)

To verify a service built from this source, run `python -I -B deploy/mcp-http/verify_hosted.py https://mathcase-mcp.onrender.com/mcp --expect-version 1.22.0 --question-contract config/plain_question_contract.json`. A successful current run checks the source-tree version, the current catalog and titles, the 40-question plain-language contract, replay controls, the guided-action boundary and the reply size budgets above (including a start, a status and three continue steps on a native-check claim and on an open problem). The service's `initialize` response is the authority for the version; a mismatch is a release failure. `GET /healthz` also returns `{"status":"ok","version":"1.22.0","commit":"<40-hex Render commit or empty when unknown>"}`.

The blueprint records the intended Render settings, but a merge does not change an existing service until the owner enables auto-deploy (On Commit) in the Render dashboard or links that service to the Blueprint. Once enabled, the host deploys on every commit to `main`; only pull requests whose checks passed are merged. Because the service has a disk, a deploy is not zero-downtime, and a failed health check can leave the host unavailable until the next good deploy. The host-verification workflow is therefore gated by the repository variable `MATHCASE_HOST_AUTODEPLOY=on`; it can also be started with `workflow_dispatch` after that setting is in place. The same workflow also runs `verify_hosted.py` against the public host every six hours, whether or not that variable is set, so a host that is down, behind the source or over a reply budget shows as a failed scheduled run. With the setting enabled, the release path is: merge to `main` (only pull requests whose checks passed) -> Render deploys that commit -> the host-verification workflow waits for `/healthz` to report it and runs `verify_hosted.py` -> a version bump creates the bundle, release and registry handoff.

The persistent `/var/lib/mathcase` disk keeps the pipeline store across restarts, but it adds a monthly cost, limits the service to one instance, and disables zero-downtime deploys, so a deployment can be unavailable for a few seconds. Without that disk, the same path is writable in the image but its contents are wiped on every deploy. The current 1 GB disk and Starter plan are an owner decision, not a claim about the live service until the dashboard is changed.

Right after a deploy, a few calls can wait 10 to 20 seconds. In the host's request log for such a deploy the application had timed every call at under 60 ms (its timer starts when the request reaches it) and kept answering other requests during the wait, so the time was spent before the request reached the application. Tool functions run in worker threads, so a slow tool does not hold up the single worker's other requests. For each call, `verify_hosted.py` records the address it reached and the milliseconds spent connecting, waiting for the reply and reading it (`peer`, `connect_ms`, `wait_ms`, `read_ms`), and a call over the 5-second budget names the slow phase in its error, so a stalled run shows where the time went instead of only that it was slow.

The pinned Lean 4.33.1 core is about 2.9 GB unpacked inside the 3.27 GB local image; the application and Python dependencies occupy about 99 MB in the same image. A cached local rebuild is not a Render Starter build-time measurement; record the actual Render build duration after the owner enables the Blueprint or On Commit path.

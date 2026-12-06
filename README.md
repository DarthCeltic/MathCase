# MathCase

[![MathCase exact checks MCP server](https://mcprush.com/badge/mathcase-fractions-mcp/card.svg)](https://mcprush.com/to/mathcase-fractions-mcp?ref=badge)

MathCase turns a plain-language math question into a bounded, checkable case.
An exact checker decides, and the result keeps its scope, receipt and replay boundary.

**[Try MathCase in your browser](https://darthceltic.github.io/mathcase/)** · [Connect Claude](docs/hosted-mcp.md#claude-code) · [Connect ChatGPT](docs/hosted-mcp.md#chatgpt) · [Connect Gemini](docs/hosted-mcp.md#gemini-web-app-in-chrome)

Paste `What is 2 + 2 = 5?` to see MathCase catch the false claim and show the
computed value. Every checked result has a receipt that can be replayed.

[Plain-question scoreboard](docs/MATHCASE-SCOREBOARD.md) · [Arithmetic interpretation correction](docs/MATHCASE-ARITHMETIC-CORRECTION-2026-12-04.md) · [Stable JSON report](docs/scoreboard-20261204.json) · [Cost and consent](https://darthceltic.github.io/mathcase/provider-consent.html) · [Hosting and data boundary](docs/hosted-mcp.md#free-hosting-choices-and-the-data-boundary)

## Try MathCase in your AI client

The same checker, receipt and replay boundary is available from Claude, ChatGPT and Gemini. Choose the connection your client supports.

| Connection | Tools | Setup |
| --- | ---: | --- |
| Hosted preview | 11 | Add a **Streamable HTTP** server at `https://mathcase-mcp.onrender.com/mcp`. No installation or login. The host reports its version when a client connects; verify it with [`verify_hosted.py`](deploy/mcp-http/verify_hosted.py). [Client instructions](docs/hosted-mcp.md) |
| Downloadable MCP bundle | 8 | Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11+, then use the bundle. The manifest is the source of its version and tool list: [`deploy/mcp-bundle/manifest.json`](deploy/mcp-bundle/manifest.json). [Local instructions](docs/mathcase-mcp-fractions.md#download-a-local-mcp-bundle) |
| Source checkout | 16 | The [local stdio connector](docs/mathcase-mcp-fractions.md) adds project and saved-evidence lookup and tools for checking Lean proof revisions. |

In a new connected chat, ask the following question.

> Call `mathcase_check_case` with `{"case_id":"egyptian-fractions","inputs":{"n":"157","denominators":["40","2094","6575160"]}}`. Give me the verdict and board link. Change the last denominator to `"6575161"` and call the same tool again.

Open each returned board link to inspect its receipt and let someone else replay the comparison.

Ask “If two integer orders are between 0 and 10 units and the first is no larger than the second, could twice the first exceed twice the second?” MathCase can run the translated implication in Z3 and check a changed version that has a counterexample. Save a pipeline checkpoint to carry work into another chat. [Supported cases, solver example and replay](docs/hosted-mcp.md#what-the-service-checks).

<!-- GENERATED-STRUCTURED-DOOR:START -->
## The structured door

`mathcase_check_math` accepts the documented kinds below. The examples are formal inputs, not English interpretation. A kind marked as recognised but not yet checkable is explained so a caller knows what to supply; it does not produce a checked result until its listed checker is available.

| Kind | State | Example | Checked by |
| --- | --- | --- | --- |
| exact arithmetic | answers | What is 2 + 2?<br>Is 7 times 8 equal to 54? | bounded-concrete-math and decimal-rational receipt replay |
| formal rational expressions | checked_structured_not_plain | kind=evaluate, problem='1/2 + 1/3', answer='5/6'<br>kind=identity, problem='(x + 1)^2', answer='x^2 + 2*x + 1'<br>kind=simplify, problem='(x^2 - 1)/(x - 1)', answer='x + 1' | mathcase_check_math exact rational parser, canonical polynomial comparison and bounded rational witnesses |
| polynomial roots | checked_structured_not_plain | kind=roots, problem='x^2 - 5*x + 6', answer='2, 3' | mathcase_check_math exact substitution and quadratic discriminant |
| factorization | checked_structured_not_plain | kind=factorization, problem='x^2 - 5*x + 6', answer='(x - 2)*(x - 3)' | mathcase_check_math exact expansion and canonical comparison |
| linear systems | checked_structured_not_plain | kind=linear_system, problem='x+y=5; x-y=1', answer='x=3; y=2' | mathcase_check_math exact determinant and substitution |
| linear inequalities | checked_structured_not_plain | kind=inequality, problem='2*x+3 < 11', answer='x < 4' | mathcase_check_math exact coefficient sign and boundary comparison |
| gcd and lcm certificates | checked_structured_not_plain | kind=gcd, problem='84,30', answer='6'<br>kind=lcm, problem='4,6', answer='12' | mathcase_check_math exact Euclidean algorithm and Bezout certificate |
| modular arithmetic | checked_structured_not_plain | kind=modular, problem='14 mod 5', answer='4'<br>kind=modular_inverse, problem='3 mod 7', answer='5' | mathcase_check_math exact remainder, extended Euclidean inverse and CRT |
| simultaneous congruences | checked_structured_not_plain | kind=congruences, problem='x ≡ 2 (mod 3); x ≡ 3 (mod 5)', answer='8' | mathcase_check_math exact two-row Chinese remainder calculation |
| divisibility | checked_structured_not_plain | kind=divisibility, problem='6\|42', answer='true' | mathcase_check_math exact quotient and remainder certificate |
| bounded primality | checked_structured_not_plain | kind=primality, problem='97', answer='prime' | mathcase_check_math exact trial division and factorization |
| integer factorization | checked_structured_not_plain | kind=integer_factorization, problem='360', answer='2^3 * 3^2 * 5' | mathcase_check_math exact prime factors multiplied back |
| base conversion | checked_structured_not_plain | kind=base_conversion, problem='value=255; from=10; to=16', answer='FF' | mathcase_check_math exact repeated division in bases 2 through 36 |
| factorials | checked_structured_not_plain | kind=factorial, problem='5', answer='120' | mathcase_check_math exact bounded factorial recurrence |
| combinations and permutations | checked_structured_not_plain | kind=choose, problem='n=8; k=3', answer='56'<br>kind=permutations, problem='n=5; k=2', answer='20' | mathcase_check_math exact product recurrence |
| arithmetic and geometric sequences | checked_structured_not_plain | kind=sequence_sum, problem='type=arithmetic; first=1; difference=2; terms=5', answer='25' | mathcase_check_math exact direct bounded summation |
| sequence terms | checked_structured_not_plain | kind=sequence_term, problem='type=geometric; first=3; ratio=2; index=4', answer='48' | mathcase_check_math exact nth-term recurrence |
| finite affine recurrence terms | checked_structured_not_plain | kind=recurrence_term, problem='first=2; multiplier=3; increment=1; index=4', answer='202' | mathcase-sequences-series-v1 exact Fraction recurrence replay |
| finite recurrence series | checked_structured_not_plain | kind=recurrence_sum, problem='first=1; multiplier=2; increment=0; terms=5', answer='31' | mathcase-sequences-series-v1 exact finite-term generation and Fraction summation |
| calculus derivatives | checked_structured_not_plain | kind=derivative, problem='x^3 + 2*x', answer='3*x^2 + 2'<br>kind=derivative, problem='sin(x^2)', answer='2*x*cos(x^2)' | mathcase_check_math exact symbolic sum, product, quotient and chain rules |
| polynomial antiderivatives | checked_structured_not_plain | kind=antiderivative, problem='3*x^2 + 2', answer='x^3 + 2*x' | mathcase_check_math differentiates the claimed antiderivative back to the integrand |
| exact integrals and limits | checked_structured_not_plain | kind=definite_integral, problem='x^2; a=0; b=3', answer='9'<br>kind=limit, problem='(x^2-1)/(x-1); at=2', answer='3' | mathcase_check_math exact rational polynomial antiderivatives and rational-function limits |
| tangent lines | checked_structured_not_plain | kind=tangent_line, problem='x^2; at=2', answer='4*x - 4' | mathcase_check_math evaluates f(a) and f'(a) exactly and substitutes both into the line |
| rational matrix sums and products | checked_structured_not_plain | kind=matrix_sum, problem='{"A": [[1,2]], "B": [[3,4]]}', answer='[[4,6]]'<br>kind=matrix_product, problem='{"A": [[1,2]], "B": [[3],[4]]}', answer='[[11]]' | mathcase_check_math exact row/column arithmetic over Fraction |
| determinants, inverses and rank | checked_structured_not_plain | kind=determinant, problem='[[1,2],[3,4]]', answer='-2'<br>kind=matrix_inverse, problem='[[1,2],[3,4]]', answer='[[-2,1],[3/2,-1/2]]' | mathcase_check_math independent determinant methods, exact Gauss-Jordan inverse and RREF rank |
| linear systems and rational eigenpairs | checked_structured_not_plain | kind=linear_solve, problem='{"A": [[2,0],[0,3]], "b": [4,9]}', answer='[2,3]'<br>kind=eigenpair, problem='[[2,0],[0,3]]', answer='{"value": 2, "vector": [1,0]}' | mathcase_check_math exact RREF substitution and Av = lambda v |
| exact 2x2 and 3x3 linear systems | checked_structured_not_plain | kind=linear_systems, problem='{"matrix":[[2,1],[1,-1]],"rhs":[5,1],"variables":["x","y"]}', answer='{"x":"2","y":"1"}'<br>kind=linear_systems, problem='{"matrix":[[1,1,1],[2,-1,1],[1,2,-1]],"rhs":[6,3,2]}', answer='{"x1":"1","x2":"2","x3":"3"}' | mathcase_check_math exact Gaussian elimination followed by substitution into every row |
| descriptive statistics | checked_structured_not_plain | kind=mean, problem='[1,2,4]', answer='7/3'<br>kind=median, problem='[1,2,4,8]', answer='3'<br>kind=mode, problem='[1,2,2,3]', answer='[2]'<br>kind=range, problem='[-2,1,5]', answer='7'<br>kind=variance, problem='[1,2,3]', answer='2/3' | mathcase_check_math exact Fraction sum, order statistics, frequencies and population variance |
| binomial probability | checked_structured_not_plain | kind=binomial_probability, problem='{"n":3,"k":2,"p":"1/2"}', answer='3/8'<br>kind=binomial_probability, problem='{"n":5,"k":1,"p":"1/3"}', answer='80/243' | mathcase_check_math exact binomial coefficient and rational probability multiplication |
| formal ratios, proportions and rates | checked_structured_not_plain | kind=ratio_simplify, problem='{"left":12,"right":18}', answer='2:3'<br>kind=ratio_equal, problem='{"left":"2:3","right":"4:6"}', answer='true'<br>kind=proportion, problem='{"a":2,"b":3,"c":4}', answer='6'<br>kind=unit_rate, problem='{"total":18,"count":4,"total_unit":"dollars","count_unit":"boxes"}', answer='9/2'<br>kind=percent_change, problem='{"old":100,"new":125}', answer='25%' | mathcase_check_math exact ratio reduction, cross-multiplication, rate division and Fraction percentage change |
| geometry areas, perimeters and volume | checked_structured_not_plain | kind=circle_area, problem='{"radius":"3"}', answer='9*pi'<br>kind=rectangle_perimeter, problem='{"width":6,"height":9}', answer='30'<br>kind=triangle_area, problem='{"base":6,"height":4}', answer='12'<br>kind=cube_volume, problem='{"side":3}', answer='27' | mathcase_check_math exact Fraction geometry formulas with symbolic pi |
| coordinate geometry | checked_structured_not_plain | kind=pythagoras, problem='{"a":3,"b":4}', answer='5'<br>kind=distance, problem='{"x1":0,"y1":0,"x2":3,"y2":4}', answer='5'<br>kind=midpoint, problem='{"x1":0,"y1":0,"x2":4,"y2":6}', answer='[2,3]' | mathcase_check_math exact rational differences and symbolic square roots |
| lines through two points | checked_structured_not_plain | kind=slope, problem='{"x1":0,"y1":1,"x2":2,"y2":5}', answer='2'<br>kind=line_through_points, problem='{"x1":0,"y1":1,"x2":2,"y2":5}', answer='{"slope":2,"intercept":1}' | mathcase_check_math exact slope and substitution-derived intercept |
| exact unit conversion | checked_structured_not_plain | kind=unit_conversion, problem='{"value":12,"from":"miles","to":"kilometers"}', answer='301752/15625'<br>kind=unit_conversion, problem='{"value":5,"from":"feet","to":"meters"}', answer='381/25' | mathcase_check_math pinned exact unit table and Fraction conversion |
| exact powers | checked_structured_not_plain | kind=power, problem='{"base":"2","exponent":10}', answer='1024' | mathcase-exponents-roots-v1 exact Fraction exponentiation and receipt replay |
| exact roots | checked_structured_not_plain | kind=root, problem='{"radicand":"144","index":2}', answer='12'<br>kind=root, problem='{"radicand":"2","index":2}', answer='sqrt(2)' | mathcase-exponents-roots-v1 exact perfect-rational-root and symbolic square-root replay |
| integral logarithms | checked_structured_not_plain | kind=log, problem='{"base":"2","argument":"8"}', answer='3' | mathcase-exponents-roots-v1 exact bounded search for an integer exponent |
| power identities | checked_structured_not_plain | kind=power_identity, problem='{"base":"2","left_exponent":3,"right_exponent":5,"operator":"+"}', answer='true' | mathcase-exponents-roots-v1 exact comparison of both identity sides and receipt replay |
| exact trigonometric values | checked_structured_not_plain | kind=sin, problem='{"angle":"30","unit":"degrees"}', answer='1/2'<br>kind=cos, problem='{"angle":"pi/4","unit":"radians"}', answer='sqrt(2)/2'<br>kind=tan, problem='{"angle":"60","unit":"degrees"}', answer='sqrt(3)' | mathcase-trigonometry-v1 exact standard-angle table and receipt replay |
| exact complex arithmetic | checked_structured_not_plain | kind=complex_add, problem='{"left":{"real":"1","imag":"2"},"right":{"real":"3","imag":"-1"}}', answer='{"real":"4","imag":"1"}'<br>kind=complex_multiply, problem='{"left":{"real":"1","imag":"2"},"right":{"real":"3","imag":"-1"}}', answer='{"real":"5","imag":"5"}'<br>kind=complex_divide, problem='{"left":{"real":"1","imag":"2"},"right":{"real":"3","imag":"-1"}}', answer='{"real":"1/2","imag":"5/2"}'<br>kind=complex_modulus_squared, problem='{"value":{"real":"3","imag":"4"}}', answer='25' | mathcase-complex-arithmetic-v1 exact Fraction component arithmetic and receipt replay |
| number properties | answers | Is 91 prime?<br>What is the gcd of 84 and 126?<br>What is 15% of 80? | typed bounded-concrete-math receipt |
| roots and factors | answers | What is the square root of 144?<br>Factor 1001 | integer and quadratic root/factor receipts |
| circle area | answers | What is the area of a circle with radius 3?<br>Find the area of a circle with radius 3.<br>Calculate the area of a circle of radius 3.<br>A circle has radius 3. What is its area?<br>Circle area for radius 3? | exact coefficient-of-pi receipt and replay |
| geometry basics | answers | What is the area of a rectangle with width 5 and height 3?<br>A rectangle is 5 by 3. What is its area?<br>What is the perimeter of a rectangle with width 5 and height 3?<br>A rectangle is 5 by 3. What is its perimeter?<br>What is the area of a triangle with base 6 and height 4? | exact rectangle and triangle geometry receipts with replay |
| ratios and rates | answers | What is the ratio of 12 to 18?<br>Simplify the ratio 12:18<br>What is the ratio of 4 to 6?<br>What is the unit rate for 120 miles in 3 hours?<br>A car travels 60 kilometers in 2 hours. | exact ratio reduction and unit-rate receipts with replay |
| triangle midpoint | recognised_not_yet_checkable | Check a right-triangle midpoint | typed coordinate midpoint checker is available through MCP |
| probability | answers | What is the probability of exactly two heads in three coin flips? | finite binomial probability receipt |
| symbolic polynomial calculus | answers | What is the derivative of x^3? | bounded polynomial coefficient differentiation receipt |
| linear inequalities | recognised_not_yet_checkable | If x < 5 and y < 3, is x + y < 8 for integers? | linear SMT checker is available for typed bounds |
| research and open problems | not_yet | Is every even number greater than 2 the sum of two primes?<br>Is there a largest prime number? | Explore links and bounded saved evidence, never an unrestricted proof |
| guided proof and revision | recognised_not_yet_checkable | Odd numbers build squares (TS01)<br>n^2+n+41 counterexample (TS12)<br>gcd certificate (TS14) | ordered provider-free session records linked to replayed checker receipts |

If a question does not fit one of these bounded forms, MathCase declines with the nearest kind, the missing input or assumption, and an example that can be checked. Open research questions are evidence-up-to-a-bound and belong in Explore, not a proof claim.
<!-- GENERATED-STRUCTURED-DOOR:END -->

To replay someone else’s saved fraction or midpoint case, pass the same [versioned case file](docs/exact-case.md) to Python or to the MCP tool `mathcase_replay`. The checker recomputes the verdict and compares the saved receipt and checker fingerprints.

**[Bring your own problem](docs/hosted-mcp.md#bring-your-own-problem).** [How many kits should we order?](examples/kit-order/README.md) shows how a connected AI can turn an everyday decision into a calculation, check one pack fewer and keep receipts for the answer. [Try the editable kit-order board](https://darthceltic.github.io/mathcase/visitor/kit-order.html).

## Follow a proof

Does 4 dividing a square mean 4 divides its root? Try 2. Its square is 4, yet 4 does not divide 2. The [saved case reader](https://darthceltic.github.io/mathcase/reader.html?scope=public#case/hero-composite-counterexample-r1) follows that counterexample, the corrected theorem about prime divisors, and its reuse in a proof about √2.

The prime-divisibility case is a scaffolded proof repair. The first prompt included the relevant Mathlib signature and a suggested proof. The case preserves the model's first attempt, Lean's rejection and the accepted correction. [Original model request](docs/portable-hero/evidence/proofdesk-ui-hero-prime-divisibility-r1-20261028T152753Z-8d06f9d0e04b/calls/provider-call-03fc4531d62acfb94a871d921ad5bc67.request.json) · [Proof walkthrough](docs/RESULTS_EXPLAINED.md) · [2:57 demo](https://www.youtube.com/watch?v=-zTEJr35Q2k)

For a separate formal check, see the [saved Anthropic proof comparison](reproduction/anthropic-nc-eval-one-line-v1/README.md).

## Reproduce a result

| Question | What you can inspect |
| --- | --- |
| When do four-cycle counts force a dip? | The four-vertex slice in triangle-free cubic graphs, a 64-vertex sharpness witness, and the published counting antecedents. [Note and checker](reproduction/ising-first-cycle-cubic-archive-v1/FOUR-CYCLE-CUTOFF.md) |
| What happens on an 8×8 Ising grid at half filling? | At boundary lengths 116, 118 and 120, a separate row transfer counts 37,504, 2,048 and 1,920 arrangements. [One-command recount and altered-count check](docs/ising-8x8-replay.md) · [Flagship receipt](reproduction/ising-fixed-density-log-concavity-v1/receipt.json) · [Outside replay of the flagship Python checker](https://github.com/DarthCeltic/MathCase/issues/68#issuecomment-7276805216) |
| When must a Collatz trajectory drop? | A Lean-checked sufficient condition for a first drop under a specified parity condition. [23-step result and replay](reproduction/collatz-parity-envelopes-2026-11-v1/README.md#reproduce-the-reviewed-2314-proof) |

[All replay packages](reproduction/README.md) · [Machine-readable case registry](reproduction/CASE_REGISTRY.json) · [Portable package index](reproduction/PACKAGE_INDEX.json) · [Registry view](docs/CASE_REGISTRY.md) · [Integration ledger](docs/MATHCASE-INTEGRATION-LEDGER.md) · [Replay envelope schema](schemas/mathcase-registered-replay-v1.schema.json) · [Datasets](DATASETS.md) · [Research atlas](paper/mathcase-research-atlas-v1/README.md) · [Public wiki and roadmap](docs/MATHCASE-WIKI.md)

The live connector source/citation inventory is also checked offline by
[`scripts/check_citations.py`](scripts/check_citations.py) against the
committed [`reproduction/CITATION_AUDIT.json`](reproduction/CITATION_AUDIT.json).
Its `located` status means that a URL or tracked source path was declared; it
does not claim that an external page was fetched or that the cited passage was
semantically reviewed. `reviewed_supporting` is reserved for a separate pinned
source-review record, and missing locators are `not_found`.

The live connector explanation boundary is checked separately by
[`scripts/check_explanations.py`](scripts/check_explanations.py) against
[`reproduction/EXPLANATION_AUDIT.json`](reproduction/EXPLANATION_AUDIT.json).
It requires every live example to expose a non-empty scope, claim/check
labels, a source locator, and a receipt that replays as `RECEIPT_VERIFIED`.
This is an evidence-contract audit, not a claim of English/formal semantic
equivalence, prose review, or literature review; package and archive records
remain outside its live-connector scope.

## Work on your own claim

Use the [visitor board](https://darthceltic.github.io/mathcase/visitor/) for your inputs. The [local Case Desk](docs/public-case-desk.md) opens saved records with `python -B scripts/start_public_case_desk.py`. For Lean, the checkout's proof workbench has **Save the whole claim** and **Load checker receipt**. The pinned checker binds the submitted statement and source to the compiler verdict and axiom report. [Run a local check](docs/LOCAL_DEVELOPMENT.md)

[Collaborate or report a replay](CONTRIBUTING.md) · [Case catalog](research/public-question-catalog-v1/README.md) · [What ships](PUBLIC_SNAPSHOT_SCOPE.md) · [Cite MathCase](CITATION.cff) · [License](LICENSE) · [Third-party credits](NOTICE)

## Portable package index

The repository currently exposes 60 `mathcase-package-v1` manifests through the committed [portable package index](reproduction/PACKAGE_INDEX.json). From a clean checkout, run `go run ./cmd/mathcase package-index --root . --check reproduction/PACKAGE_INDEX.json` to verify that the checked-in index is exactly reproducible, or omit `--check` to inspect a freshly generated copy. This discovery step rehashes every bound file without executing a checker. Run `go run ./cmd/mathcase verify PACKAGE` for hash-only verification, or add `--run-checker` to opt into the package's recorded checker. A package pass confirms the saved bytes and declared scope; it does not silently turn a saved receipt into a new proof. See [the package format](docs/PACKAGE_FORMAT.md), [the registry view](docs/CASE_REGISTRY.md) and [the integration ledger](docs/MATHCASE-INTEGRATION-LEDGER.md).

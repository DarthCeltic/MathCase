# MathCase plain-question scoreboard v1

This is a deterministic local front-door baseline. Checked rows carry a native receipt and are replayed through the catalog; useful declines are not failures. No provider or paid call is used.

- Suite: `mathcase-30-plain-questions-v1` (30 questions)
- Checked and right: **23**
- Checked and wrong: **0**
- Declined with a useful reason: **7**
- Declined with no route: **0**
- Changed-input controls passed: **23**
- Provider calls / paid credits: **0 / 0**
- Wall time on this run: **omitted from the stable release artifact** (machine-dependent)

| # | Question | Outcome | Case | Receipt / reason |
|---:|---|---|---|---|
| 1 | Is 91 prime? | checked_right | bounded-concrete-math | `d8a3a22638736a2acbc318191f6b84a42d28e90bf0f2739c9acd70683ff2c0c3` |
| 2 | What is the derivative of x^3? | checked_right | polynomial-derivative | `10bc831da609573618b4fbd0e9e402b1fc0cf413783b8093d05c2456e7cdfdb4` |
| 3 | Is 0.1 + 0.2 equal to 0.3? | checked_right | rational-arithmetic | `9585520ba9d17a842b9238d82bffec2cc247c5a66985a2c60205b1c48f177ac4` |
| 4 | Is the sum of two odd numbers always even? | checked_right | odd-sum-parity | `1308b779e54d01a672d43696ca293362f4260ae1c7cc33b84fa67583cff26d33` |
| 5 | How many ways can I choose 3 people from 10? | checked_right | bounded-concrete-math | `79865f6f308ee868a7da5ca7f1fd642075f7e42ab6ae7277a69cb3db0fde049c` |
| 6 | Solve x^2 - 5x + 6 = 0 | checked_right | quadratic-rational-roots | `b8c5593fd78d9b25776a6c6c41edf5bb91528ea81aebd78bd14166d136ca98d4` |
| 7 | What is the probability of exactly two heads in three coin flips? | checked_right | finite-binomial-probability | `0e9157d47d465c1b9f9551c2130e55bd8cd85a0cf04bbe6ae6fc9d786724da4c` |
| 8 | Is every even number greater than 2 the sum of two primes? | declined_useful_reason | — | `This is Goldbach's conjecture. MathCase does not claim a proof from a bounded se` |
| 9 | Is 1/3 + 1/6 = 1/2? | checked_right | rational-arithmetic | `d1873a40ecfb74c58ecac56dd473f8f6d3e02df2a63d9ebb99f0b61a6d1e3f19` |
| 10 | If x < 5 and y < 3, is x + y < 8 for integers? | declined_useful_reason | — | `I found the bounded linear-integer implication checker, but it needs closed lowe` |
| 11 | I need 37 kits and packs come in 6, how many packs? | declined_useful_reason | — | `I found the kit-order checker, but a guaranteed pack count needs the kits alread` |
| 12 | What is 15% of 80? | checked_right | bounded-concrete-math | `b1c9ee64d543caed24c3b7711e2d02787b4717f188a6fd5191b77a9f2f3bcb9a` |
| 13 | Is the square root of 2 rational? | declined_useful_reason | — | `MathCase has a saved Lean proof for this. It can replay the saved proof, but it ` |
| 14 | Convert 5 miles to kilometers | checked_right | bounded-concrete-math | `9eb321acb70adc1582505f7568781d1a5286470610960f753d285b1a73a1078f` |
| 15 | What is 2 + 2? | checked_right | rational-arithmetic | `442efb0e091b4b8c79384885fdf07f37bb4aac7e3379a97753b81b4881ff4b13` |
| 16 | Is 7 times 8 equal to 54? | checked_right | rational-arithmetic | `09071194f8a695356f0ad48768939ef0c344c196844834c25fcf5f45908607bf` |
| 17 | Factor 1001 | checked_right | integer-primality-factorization | `52eed339f06bd346ad172bc43cde9ff81ca09f12b7bccc44e88a1a5459bb02b9` |
| 18 | Is 97 a prime number? | checked_right | bounded-concrete-math | `ffaf6fba507ba5901f785db7578a04604039d15f1c7bdf432400a69f059d1155` |
| 19 | What is 3/4 + 1/8? | checked_right | rational-arithmetic | `d9a5bf2a7a7024360b9168d880489a580ef6393b00eab789c85128df85bb73ec` |
| 20 | What is the area of a circle with radius 3? | checked_right | bounded-concrete-math | `0240393ac1a855bc40e6bbdd828ba86867400077249f0cafc768a3d1fee10a67` |
| 21 | Is 2^10 equal to 1024? | checked_right | rational-arithmetic | `bd3fcbcbc8edb4faebef1c6a4118ea96da91ef6918cc1af06672fee0b7afd234` |
| 22 | What is the gcd of 84 and 126? | checked_right | bounded-concrete-math | `d27b526fed9ef9d35ba8447665b5f445cf30323c23a5d43f6f366447da178bf6` |
| 23 | Is the sum of the angles in a triangle 180 degrees? | declined_useful_reason | — | `I recognize a geometry question, but this wording does not give a supported shap` |
| 24 | Solve 3x + 7 = 22 | checked_right | quadratic-rational-roots | `872efce4d5638a9391af679720469b7db8024262e77dab8c146b791954e1294c` |
| 25 | What is 12 factorial? | checked_right | bounded-concrete-math | `af27044d549a240416c731429a6fb2c0b5f3b3ad11321ec2d6e3547dea7a6c12` |
| 26 | Is 0.999... equal to 1? | declined_useful_reason | — | `The exact-rational check declined this notation; I left the original wording unc` |
| 27 | What is the average of 4, 8 and 15? | checked_right | bounded-concrete-math | `2f3182d28a2e6aa7fb1e2a83a874c7a2698a54279bceb20ce4c54ace0dd8d0c8` |
| 28 | If I flip 10 coins what is the chance of exactly 5 heads? | checked_right | finite-binomial-probability | `ed0c4f9d8cb5a3adaca24f78c77b25c66a2a638e122fdd816b8e550da28b7a42` |
| 29 | Is there a largest prime number? | declined_useful_reason | — | `This asks whether the primes have an endpoint. MathCase does not check that unbo` |
| 30 | What is the derivative of 4x^5 - 2x? | checked_right | polynomial-derivative | `0aaf0ede59fc7f9879e18b3a6f2b995543846f6960156e260dee8abf0457c5cc` |

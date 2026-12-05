# MathCase plain-question scoreboard v1

This is a deterministic local front-door baseline. Checked rows carry a native receipt and are replayed through the catalog; useful declines are not failures. No provider or paid call is used.

- Suite: `mathcase-30-plain-questions-v1` (30 questions)
- Checked and right: **20**
- Checked and wrong: **0**
- Declined with a useful reason: **10**
- Declined with no route: **0**
- Changed-input controls passed: **20**
- Provider calls / paid credits: **0 / 0**
- Wall time on this run: **omitted from the stable release artifact** (machine-dependent)

| # | Question | Outcome | Case | Receipt / reason |
|---:|---|---|---|---|
| 1 | Is 91 prime? | checked_right | bounded-concrete-math | `1233c2765ca37b2b8d6f4e2024ff6642bc85be1f1fc17c5a2e4fe1791cadced8` |
| 2 | What is the derivative of x^3? | declined_useful_reason | — | `I did not find a unique safe proposition in this sentence. Before Lean can check` |
| 3 | Is 0.1 + 0.2 equal to 0.3? | checked_right | rational-arithmetic | `9585520ba9d17a842b9238d82bffec2cc247c5a66985a2c60205b1c48f177ac4` |
| 4 | Is the sum of two odd numbers always even? | declined_useful_reason | — | `I did not find a unique safe proposition in this sentence. Before Lean can check` |
| 5 | How many ways can I choose 3 people from 10? | checked_right | bounded-concrete-math | `616456d940130c7f3f44414c4ab03c3fff898134fd187f4cdd777547b5412f73` |
| 6 | Solve x^2 - 5x + 6 = 0 | checked_right | quadratic-rational-roots | `b8c5593fd78d9b25776a6c6c41edf5bb91528ea81aebd78bd14166d136ca98d4` |
| 7 | What is the probability of exactly two heads in three coin flips? | checked_right | finite-binomial-probability | `0e9157d47d465c1b9f9551c2130e55bd8cd85a0cf04bbe6ae6fc9d786724da4c` |
| 8 | Is every even number greater than 2 the sum of two primes? | declined_useful_reason | — | `I did not find a unique safe proposition in this sentence. Before Lean can check` |
| 9 | Is 1/3 + 1/6 = 1/2? | checked_right | rational-arithmetic | `d1873a40ecfb74c58ecac56dd473f8f6d3e02df2a63d9ebb99f0b61a6d1e3f19` |
| 10 | If x < 5 and y < 3, is x + y < 8 for integers? | declined_useful_reason | — | `I did not find a unique safe proposition in this sentence. Before Lean can check` |
| 11 | I need 37 kits and packs come in 6, how many packs? | declined_useful_reason | — | `I did not find a unique safe proposition in this sentence. Before Lean can check` |
| 12 | What is 15% of 80? | checked_right | bounded-concrete-math | `b973c09580d03331ee48eedcdcc8b493e264a81e1e910c42e2e2b66e2e3350d6` |
| 13 | Is the square root of 2 rational? | declined_useful_reason | — | `I did not find a unique safe proposition in this sentence. Before Lean can check` |
| 14 | Convert 5 miles to kilometers | checked_right | bounded-concrete-math | `05b404665bacbd16cd09873d28ad7b58aefabc677bc3ab6b28962844e0406ad8` |
| 15 | What is 2 + 2? | checked_right | rational-arithmetic | `442efb0e091b4b8c79384885fdf07f37bb4aac7e3379a97753b81b4881ff4b13` |
| 16 | Is 7 times 8 equal to 54? | checked_right | rational-arithmetic | `09071194f8a695356f0ad48768939ef0c344c196844834c25fcf5f45908607bf` |
| 17 | Factor 1001 | checked_right | integer-primality-factorization | `52eed339f06bd346ad172bc43cde9ff81ca09f12b7bccc44e88a1a5459bb02b9` |
| 18 | Is 97 a prime number? | checked_right | bounded-concrete-math | `a617505ca463d17ce472a7812cb2660e217606eace5c9096260ffea6d0a72893` |
| 19 | What is 3/4 + 1/8? | checked_right | rational-arithmetic | `d9a5bf2a7a7024360b9168d880489a580ef6393b00eab789c85128df85bb73ec` |
| 20 | What is the area of a circle with radius 3? | checked_right | bounded-concrete-math | `43dff397d0b5d97b2cae9515218e2ba93d2d6b7b6b7ed65c90ccc668ca604fc5` |
| 21 | Is 2^10 equal to 1024? | checked_right | rational-arithmetic | `bd3fcbcbc8edb4faebef1c6a4118ea96da91ef6918cc1af06672fee0b7afd234` |
| 22 | What is the gcd of 84 and 126? | checked_right | bounded-concrete-math | `b8769a1b140168b34b6b37b520a98c9bd9d0b00dd1b02f396fbed3e4883c5922` |
| 23 | Is the sum of the angles in a triangle 180 degrees? | declined_useful_reason | — | `I did not find a unique safe proposition in this sentence. Before Lean can check` |
| 24 | Solve 3x + 7 = 22 | checked_right | quadratic-rational-roots | `872efce4d5638a9391af679720469b7db8024262e77dab8c146b791954e1294c` |
| 25 | What is 12 factorial? | checked_right | bounded-concrete-math | `1470b1a7eb6bb5a889af07e8cff3deb94e2ade0995665eed61a58b09b9b103fc` |
| 26 | Is 0.999... equal to 1? | declined_useful_reason | — | `The exact-rational checker declined this notation; I left the original wording u` |
| 27 | What is the average of 4, 8 and 15? | checked_right | bounded-concrete-math | `50a9e9f14f3a884d66849fa628283014eac3f3b94152b7a652fb1ab5a9052719` |
| 28 | If I flip 10 coins what is the chance of exactly 5 heads? | checked_right | finite-binomial-probability | `ed0c4f9d8cb5a3adaca24f78c77b25c66a2a638e122fdd816b8e550da28b7a42` |
| 29 | Is there a largest prime number? | declined_useful_reason | — | `I did not find a unique safe proposition in this sentence. Before Lean can check` |
| 30 | What is the derivative of 4x^5 - 2x? | declined_useful_reason | — | `I did not find a unique safe proposition in this sentence. Before Lean can check` |

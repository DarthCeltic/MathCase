# Why MathCase's checked results are true

These sketches explain the arguments behind the [published results](MATH_RESULTS.md). Each package identifies the exact Lean declaration, finite computation or written argument that supports its claim.

None of these results proves the Collatz conjecture or a new Ramsey bound. Where a result is an explicit instance of a classical argument, the source is cited.

## 1. The model-to-Lean loop: a prime dividing a square

**Statement.** For every prime *p* and natural number *n*, if *p* ∣ *n*², then *p* ∣ *n*.

**Why it is true.** This is Euclid's lemma. A prime that divides a product *ab* divides *a* or *b*; take *a* = *b* = *n*.

**What the model received.** MathCase sent NVIDIA Nemotron 3.5 Lightning the target statement, the Mathlib lemma’s signature and a suggested proof ending in `exact hp.dvd_of_dvd_pow h`. That hint already supplies the primality hypothesis. The record shows how a checker handled an error even with that help. [First request sent to the model](portable-hero/evidence/proofdesk-ui-hero-prime-divisibility-r1-20261028T152753Z-8d06f9d0e04b/calls/provider-call-03fc4531d62acfb94a871d921ad5bc67.request.json)

1. The first proposal, `exact Nat.Prime.dvd_of_dvd_pow h`, names the right library lemma but omits the primality hypothesis. Lean rejected the term because the lemma expected a proof that *p* is prime in that argument position.
2. MathCase returned that exact diagnostic to the model as untrusted feedback. The second proposal, `exact Nat.Prime.dvd_of_dvd_pow hp h`, passed.
3. The compiled result was then reused unchanged in a separate infinite-descent proof that √2 is irrational. If *p*² = 2*q*², then *p* is even, so *q* is even, and halving both gives a smaller solution, which is impossible.

The two call records give a combined estimated cost of $0.00066. The engineering result is visible in the saved exchange. A reviewer can inspect the hint, the rejected term, the repair and the later use of the compiled result. [Open the saved case](https://darthceltic.github.io/mathcase/reader.html?scope=public#case/hero-prime-divisibility-r1) · [√2 source replay](../reproduction/prime-sqrt2-source-replay-v1/README.md)

## 2. Collatz: descent from a parity count

Let *C* be the ordinary Collatz map (*n*/2 if *n* is even, 3*n* + 1 if *n* is odd) and *T* the accelerated map (*n*/2 if even, (3*n* + 1)/2 if odd). One odd step of *T* equals two steps of *C*, so *t* accelerated steps containing *h* odd inputs equal *t* + *h* ordinary steps.

**The rule.** Suppose that among the first *t* accelerated steps from *n*, exactly *h* start on an odd number. Then *C*^(*t*+*h*)(*n*) < *n*, provided *h* is small enough and *n* is large enough.

**Why it is true.** An odd step multiplies by about 3/2 and an even step halves. The Lean sources prove the exact bound

  2^*t* · (*T*^*t*(*n*) + 1) ≤ 3^*h* · (*n* + 2^(*t*−*h*)),

by induction on *t*. So *T*^*t*(*n*) < *n* whenever

  3^*h* · (*n* + 2^(*t*−*h*)) < 2^*t* · (*n* + 1).

If 3^*h* < 2^*t*, this holds for every sufficiently large *n*. Lean checks it separately for each allowed value of *h*. Small starts below the threshold are either checked directly or excluded by hypothesis, and each package states which.

**How many classes qualify.** The parity pattern of the first *t* steps depends only on *n* mod 2^*t*, and each of the 2^*t* patterns occurs exactly once (Terras, 1976). So the qualifying classes are counted by a binomial sum, ∑ over *h* ≤ *H* of C(*t*, *h*).

| Rule: at most *H* odd of *t* | 3^*H* / 2^*t* | The inequality alone needs | Qualifying classes | Package |
|---|---:|---:|---:|---|
| 13 of 22 | 0.380 | *n* ≥ 313 | 3,593,934 of 2²² | [22/13](../reproduction/collatz-at-most-thirteen-of-twenty-two-v2/README.md) |
| 14 of 23 | 0.570 | *n* ≥ 677 | 7,507,638 of 2²³ | [23/14](../reproduction/collatz-parity-envelopes-2026-11-v1/README.md) |
| 17 of 27 | 0.962 | *n* ≥ 26,018 | 126,025,204 of 2²⁷ | [27/17](../reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/README.md) |

The thresholds come from the worst case *h* = *H*. For 13 of 22, Lean checks every start from 3 to 312 by direct computation, so the theorem holds for all *n* ≥ 3. For 17 of 27, the ratio is only about 4% below 1, which pushes the threshold to 26,018; that theorem assumes *n* ≥ 26,018. The exploratory 24/15, 31/19 and 32/20 cases in [MATH_RESULTS.md](MATH_RESULTS.md) follow the same argument.

**Where it sits.** This is the classical stopping-time argument of Terras (1976) and Everett (1977), who showed that almost every integer eventually falls below its starting value. MathCase states specific instances exactly, with exact class counts, and has Lean check them. A class count is not a percentage of Collatz trajectories that converge.

## 3. Collatz: the power-of-two lift lemma

**Lemma.** Run *d* ordinary steps from *n*, meeting *a* odd values. Then for every *k*,

  *C*^*d*(*n* + 2^*d* · *k*) = *C*^*d*(*n*) + 6^*a* · *k*.

**Why it is true.** Adding a multiple of 2^*d* leaves the parities of the first *d* values unchanged. Each even step halves the extra term and each odd step triples it. After *d* steps, the extra 2^*d* · *k* has been halved *d* − *a* times and tripled *a* times, which leaves 2^*a* · 3^*a* · *k* = 6^*a* · *k*.

**Consequence.** If *C*^*d*(*n*) < *n* and 6^*a* < 2^*d*, then every member of the progression *n* + 2^*d* · *k* also falls below its start after *d* steps. The endpoint grows by 6^*a* per unit of *k*, and the start grows faster, by 2^*d*.

Lean proves the lemma once, by induction on *d*, and then checks the four numeric facts (endpoint, odd count, and the two inequalities) for each of 860 listed progressions. The general lemma is the reusable mathematics; the 860 rows are explicit instances. [Package](../reproduction/collatz-m31-lift-v1/README.md)

## 4. Collatz: affine families modulo 2²⁰

Each of the 2,652 M20 theorems follows one residue class along its fixed parity path for 32 ordinary steps:

  *C*^32(2²⁰*k* + *r*) = 3¹²*k* + *q*.

Twelve odd steps contribute the slope 3¹², and twenty halvings divide out 2²⁰. Because 2²⁰ − 3¹² = 517,135 > 0 and *r* > *q*, the endpoint is below the start for every *k*. That is the coefficient-gap check in [MATH_RESULTS.md](MATH_RESULTS.md#a-precise-bounded-collatz-statement). The [shared affine-structure review](collatz-shared-affine-structure-2026-11-20.md) explains why the 2,652 trajectory equalities do not reduce to a smaller set.

## 5. R(6,6) ≥ 102 from the Paley graph

**Statement.** There is a graph on 101 vertices with no clique of size 6 and no independent set of size 6.

**The witness.** It is the Paley graph on ℤ/101: two vertices are adjacent when their difference is a nonzero square modulo 101.

**Why the check is small.** A 6-clique through an edge {*a*, *b*} needs a 4-clique among the common neighbours of *a* and *b*. The map *x* ↦ *c*(*x* − *a*), where *c* = (*b* − *a*)⁻¹ is a square, preserves the graph and moves the edge {*a*, *b*} to {0, 1}. So Lean checks one edge exhaustively, then transfers the check to every edge by symmetry. Multiplying by the non-square 2 maps the graph onto its complement, so the same check also rules out independent sets of size 6.

This is the known lower bound listed in Radziszowski's survey; it is not a new result. [Package](../reproduction/ramsey-r66-lean-v1/README.md)

## References

- R. Terras, "A stopping time problem on the positive integers," *Acta Arithmetica* 30 (1976), 241–252.
- C. J. Everett, "Iteration of the number-theoretic function f(2n) = n, f(2n+1) = 3n+2," *Advances in Mathematics* 25 (1977), 42–45.
- J. C. Lagarias, "The 3x+1 problem and its generalizations," *American Mathematical Monthly* 92 (1985), 3–23.
- S. P. Radziszowski, "Small Ramsey Numbers," *Electronic Journal of Combinatorics*, Dynamic Survey DS1.

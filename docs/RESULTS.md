# MathCase results, explained

This page explains every machine-checked result in this repository in plain mathematical language: what is true, why it is true, what the computer actually checked, and where the claim stops. Each entry links to its evidence package, which contains the exact Lean source, compiler output, axiom report, and a replay command.

**Read this first.** Nothing here proves the Collatz conjecture, the Erdős–Straus conjecture, or a new Ramsey bound. Most entries are known mathematics, re-proved and machine-checked with an exact receipt. That is the point of MathCase: to make a checked result *inspectable*, from the formal statement and the kernel's verdict to a human-readable account of why it holds. Where a result connects to published work, the literature is cited.

| Result | Kind | Lean axioms | Package |
|---|---|---|---|
| A prime dividing *n*² divides *n*, proved by a model with Lean feedback, then reused to show √2 is irrational | Known result, model-assisted | `propext, Classical.choice, Quot.sound` | [hero case](portable-hero/README.md) |
| Collatz: a parity-count descent rule (13 odd steps out of 22) | Explicit instance of a classical argument | `propext, Quot.sound` (descent) | [package](../research/collatz/structure-sample/at-most-thirteen-of-twenty-two-v2/README.md) |
| Collatz: the same rule with 17 of 27, for *n* ≥ 26,018 | Explicit instance | `propext, Classical.choice, Quot.sound` | [package](../research/collatz/structure-sample/at-most-seventeen-of-twenty-seven-v1/README.md) |
| Collatz: the power-of-two lift lemma, and 860 descending families | General lemma + explicit families | `propext, Quot.sound` | [package](../research/collatz/m31-branch-lifted-descent-2026-11-25-v1/README.md) |
| Collatz: affine descent families modulo 2¹⁵ … 2²⁰ | Explicit families | `propext, Quot.sound` (M16–M20) | [index](../research/collatz/README.md) |
| Collatz: "every number eventually drops" implies "every number reaches 1" | Conditional lemma | `propext, Quot.sound` | [affine-trace](../research/collatz/affine-trace/README.md) |
| Erdős–Straus for *n* = 28*k* + 21 | Known identity family | `propext, Classical.choice, Quot.sound` | [package](../research/number-theory/egyptian-fractions/erdos-straus-n28k-plus-21-2026-11-24/README.md) |
| R(6,6) ≥ 102 from the Paley graph on 101 vertices | Known lower bound | `propext, Classical.choice, Quot.sound` | [package](../research/finite-graphs/ramsey-r66-lean-v1/README.md) |
| The midpoint of a right triangle's hypotenuse is equidistant from all three vertices | Known elementary fact | `propext, Classical.choice, Quot.sound` | [package](../research/geometry/coordinate-right-triangle-midpoint-2026-11-24/README.md) |
| Weak Schur number S(5) and van der Waerden W(2,7): bounded searches | Searches that found no witness, with verified certificates | not Lean | [Weak Schur](../research/combinatorics/weak-schur-5-near-miss-208-2026-11-24/README.md), [W(2,7)](../research/frontier-2026-11/van-der-waerden/two-block-shift-r1/README.md) |

No listed axiom set contains `sorryAx`. None of the proofs uses `sorry`, `admit`, or `native_decide`.

---

## 1. The model-to-Lean loop: a prime dividing a square

**Statement.** For every prime *p* and natural number *n*, if *p* divides *n*², then *p* divides *n*.

**Why it is true.** This is Euclid's lemma. If *p* is prime and divides a product *ab*, it divides *a* or *b*. Apply this with *a* = *b* = *n*.

**What happened.** MathCase sent the exact Lean statement, and only the statement, to NVIDIA's Nemotron 3.5 Lightning model through the Nebius Token Factory API. The local proof was withheld.

1. **First attempt (rejected).** The model proposed `exact Nat.Prime.dvd_of_dvd_pow h`, which is the right lemma, but it left out the primality hypothesis. Lean's kernel rejected it with a type error: the lemma expected a proof that *p* is prime, and was given the divisibility fact instead.
2. **Second attempt (accepted).** MathCase returned Lean's exact error message to the model as untrusted feedback. The model replied `exact Nat.Prime.dvd_of_dvd_pow hp h`, and Lean accepted it.
3. **Reuse.** The compiled, accepted proof was then imported unchanged into a separate proof that √2 is irrational. That proof is the classical infinite descent: if *p*² = 2*q*², then *p* is even, so *q* is even, which gives a strictly smaller solution, and that is impossible. It uses the model's lemma with *p* = 2 for both evenness steps.

Two provider calls cost 660 micro-dollars in total. Every request, response, Lean receipt, and the parent-to-child link is saved by hash.

**What this shows, and what it does not.** It shows the full loop working: a model proposes, the Lean kernel decides, the error is fed back, the correction is checked, and the checked proof becomes a dependency of later work. The theorem is textbook mathematics and the model's contribution is a one-line application of a library lemma. It is a demonstration of the loop, not of the model's mathematical ability.

---

## 2. Collatz: descent from a parity count

Write *C* for the ordinary Collatz map (*n*/2 if *n* is even, 3*n* + 1 if odd) and *T* for the accelerated map (*n*/2 if even, (3*n* + 1)/2 if odd). One step of *T* from an odd number is two steps of *C*.

**Statement (13 of 22).** Let *n* ≥ 3. Among the first 22 steps of *T* starting at *n*, suppose at most 13 start from an odd number, and call that count *h*. Then *C*^(22+*h*)(*n*) < *n*. So *n* drops below itself within 35 ordinary steps.

**Statement (17 of 27).** Let *n* ≥ 26,018. If at most 17 of the first 27 accelerated steps are odd, then *n* drops below itself within 44 ordinary steps.

**Why it is true.** Each odd step multiplies by about 3/2 and each even step divides by 2. After *t* accelerated steps with *h* odd ones, the Lean file proves the exact bound

  2^*t* · (*T*^*t*(*n*) + 1) ≤ 3^*h* · (*n* + 2^(*t*−*h*)).

So *T*^*t*(*n*) < *n* as soon as 3^*h* · (*n* + 2^(*t*−*h*)) < 2^*t* · (*n* + 1). Since 3¹³ < 2²² (1,594,323 < 4,194,304), this inequality holds for every *h* ≤ 13 once *n* is large enough. The worst case, *h* = 13, needs *n* ≥ 313. Lean checks each of the 14 cases *h* = 0, …, 13 separately. It also checks every start from 3 to 312 directly, so the 22-step theorem has no gaps. For 27 steps, 3¹⁷ < 2²⁷ by only about 4%, so the threshold rises to 26,018. The 27-step theorem simply assumes *n* ≥ 26,018 and does not check smaller starts.

**How many numbers it covers.** The parity pattern of the first *t* steps depends only on *n* mod 2^*t*, and every one of the 2^*t* patterns occurs exactly once (Terras, 1976). So the number of residue classes with at most *h* odd steps is a binomial sum:

- 22 steps: 3,593,934 of 4,194,304 classes (85.69%). Lean proves this count.
- 27 steps: 126,025,204 of 134,217,728 classes (93.90%). This count is computed and cross-checked in Python, not in Lean.

**Where it sits.** This is the classical stopping-time argument of Terras (1976) and Everett (1977), who proved that almost every integer eventually drops below its starting value. The new part is that one specific instance is stated exactly and checked by a proof kernel, with an exact residue count. It does not establish that every number reaches 1.

---

## 3. Collatz: the power-of-two lift lemma and 860 families

**Lemma.** Run *d* ordinary Collatz steps from *n* and let *a* be the number of odd values met along the way. Then for every *k*,

  *C*^*d*(*n* + 2^*d* · *k*) = *C*^*d*(*n*) + 6^*a* · *k*.

**Why it is true.** Adding a multiple of 2^*d* does not change the parity of the first *d* values. Along the way, each even step halves the extra term and each odd step triples it. After *d* steps, the extra 2^*d* · *k* has been halved *d* − *a* times and tripled *a* times, which leaves 3^*a* · 2^*a* · *k* = 6^*a* · *k*. Lean proves this by induction on *d*.

**Consequence.** If *C*^*d*(*n*) < *n* and 6^*a* < 2^*d*, then every member of the progression *n* + 2^*d* · *k* also drops below its start after *d* steps. The endpoint grows by 6^*a* per unit of *k*, and the start grows faster, by 2^*d*.

**The families.** The package applies this lemma to 860 explicit starting residues, with drop times from 52 to 207 steps. For each one, Lean checks the endpoint, the odd count, and both inequalities. The 860 classes are pairwise disjoint and disjoint from the 2,652 classes of the M20 package. Their combined density is about 0.253% of all integers. The 860 new classes contribute only about 4 × 10⁻¹² percentage points of that, because their moduli are enormous. The lemma is the reusable mathematics; the families are explicit instances of it.

---

## 4. Collatz: affine families and a conditional bridge

The M15–M20 packages prove statements of the form

  *C*^24(32768*k* + 127) = 19683*k* + 77, and 19683*k* + 77 < 32768*k* + 127, for every *k*,

which is one family modulo 2¹⁵. Each theorem follows one residue class along its exact parity path. The slope becomes 3^*a* (here 3⁹ = 19,683), and the class drops because 3^*a* < 2^*m*. Lean checks 173, 476, 961, and 2,652 new families at moduli 2¹⁵, 2¹⁶, 2¹⁸, and 2²⁰. Combined with the earlier baseline, the packages report a certified first drop for 97.4% of residue classes modulo 2²⁰.

A separate lemma proves: *if* every *n* > 1 eventually drops below itself, *then* every positive *n* eventually reaches 1. The proof is strong induction. The premise is the open part of the Collatz conjecture and is not proved anywhere in this repository.

---

## 5. Erdős–Straus for *n* = 28*k* + 21

**Statement.** Let *n* = 28*k* + 21, *Q* = 7*k* + 7 and *t* = *n*(*k* + 1). Then

  4/*n* = 1/*Q* + 1/(*t* + 1) + 1/(*t*(*t* + 1)),

with three distinct positive denominators.

**Why it is true.** 4*Q* = *n* + 7, so 4/*n* − 1/*Q* = 7/(*nQ*) = 1/*t*. Then 1/*t* = 1/(*t* + 1) + 1/(*t*(*t* + 1)). Lean checks the cross-multiplied identity using only natural-number arithmetic.

**Where it sits.** Every such *n* equals 7(4*k* + 3), so it is a multiple of 7 and has a divisor that is 3 mod 4. Classical identities already cover these numbers, and the package also proves the scaled identity 4/(7*m*) = 1/(2*m*) + 1/(21*m*) + 1/(42*m*). This is a cleanly checked identity, not progress on the conjecture. For the state of the art, see Elsholtz and Tao (2013).

---

## 6. R(6,6) ≥ 102

**Statement.** There is a graph on 101 vertices with no clique of size 6 and no independent set of size 6.

**The witness.** It is the Paley graph on ℤ/101: two vertices are adjacent when their difference is a nonzero square modulo 101.

**Why the check is small.** A 6-clique containing an edge {*a*, *b*} needs a 4-clique among the common neighbours of *a* and *b*. The map *x* ↦ *c*(*x* − *a*), where *c* = (*b* − *a*)⁻¹ is a square, preserves the graph and sends the edge {*a*, *b*} to {0, 1}. So Lean checks one edge by exhaustive computation, then transfers that check to every edge by symmetry. Multiplying by a non-square (2) maps the graph onto its own complement, so the same check also rules out independent sets of size 6.

**Where it sits.** This is the known bound listed in Radziszowski's survey of small Ramsey numbers, so it is not a new result. One reproducibility item is open: the recorded build-lock hash differs from the current lock file, and a fresh replay under the current lock has not been run.

---

## 7. The midpoint of the hypotenuse

For the right triangle with vertices (0, 0), (*a*, 0) and (0, *b*), the midpoint (*a*/2, *b*/2) of the hypotenuse has squared distance (*a*² + *b*²)/4 to each vertex. Lean checks this by expanding the squares. The step that moves an arbitrary right triangle into these coordinates is not formalized.

---

## 8. Searches that did not find a witness

- **Weak Schur number S(5).** A bounded local search for a 5-colouring of 1…208 with no same-coloured *a* + *b* = *c* (*a* < *b*) did not find one. Its best colouring has 3 violations. A verified certificate shows this particular colouring needs at least 6 changes to repair. That says nothing about whether a valid 208-colouring exists.
- **Van der Waerden W(2,7).** Starting from a known valid colouring of 1…3,703, the search screened 7,854 of 13,712,209 "two-block shift" extensions to 3,704 points, within a 20-second cap. It found none with zero monochromatic 7-term progressions; the best has exactly one. This is a sample, not an impossibility proof, and the known bound is unchanged.

Searches that come up empty are recorded with the same care as successes.

---

## References

- R. Terras, "A stopping time problem on the positive integers," *Acta Arithmetica* 30 (1976), 241–252.
- C. J. Everett, "Iteration of the number-theoretic function f(2n) = n, f(2n+1) = 3n+2," *Advances in Mathematics* 25 (1977), 42–45.
- J. C. Lagarias, "The 3x+1 problem and its generalizations," *American Mathematical Monthly* 92 (1985), 3–23.
- C. Elsholtz and T. Tao, "Counting the number of solutions to the Erdős–Straus equation on unit fractions," *Journal of the Australian Mathematical Society* 94 (2013), 50–105.
- S. P. Radziszowski, "Small Ramsey Numbers," *Electronic Journal of Combinatorics*, Dynamic Survey DS1.

## Verify a result yourself

Every package README gives a replay command with a pinned Lean version (4.33.1). The parity-count and lift packages (sections 2 and 3) need only Lean core: no Mathlib, Docker, network, or model. The others name their pinned Mathlib snapshot or container image. A passing replay confirms the exact recorded statement and source bytes. It is not peer review.

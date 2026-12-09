"""Generated, independent controls for the Rung 3 whole-number door."""

from __future__ import annotations

import json
import math
import random
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server, number_theory


def _call(kind: str, problem: str, answer: str):
    return fraction_server.mathcase_check_math(kind, problem, answer)["data"]


def _factor(n: int) -> list[tuple[int, int]]:
    result = []
    d = 2
    while d * d <= n:
        if n % d == 0:
            e = 0
            while n % d == 0:
                n //= d
                e += 1
            result.append((d, e))
        d += 1
    if n > 1:
        result.append((n, 1))
    return result


def _factor_text(factors):
    return " * ".join(str(p) if e == 1 else f"{p}^{e}" for p, e in factors) or "1"


def _digits(value: int, base: int) -> str:
    if value == 0:
        return "0"
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    out = []
    while value:
        value, rest = divmod(value, base)
        out.append(chars[rest])
    return "".join(reversed(out))


class NumberTheoryTests(unittest.TestCase):
    def assert_true_false_replay(self, kind, problem, good, bad):
        checked = _call(kind, problem, str(good))
        self.assertEqual(checked["verdict"], "NUMBER_TRUE")
        packet = checked["receipt"]
        self.assertEqual(catalog.replay(packet)["data"]["verdict"], "RECEIPT_VERIFIED")
        forged = dict(packet)
        forged["answer"] = str(bad)
        with self.assertRaises(Exception):
            catalog.replay(forged)
        wrong = _call(kind, problem, str(bad))
        self.assertEqual(wrong["verdict"], "NUMBER_FALSE")

    def test_examples_and_refusal_boundaries(self):
        self.assert_true_false_replay("gcd", "84,30", 6, 7)
        self.assert_true_false_replay("lcm", "4,6", 12, 10)
        self.assert_true_false_replay("modular", "14 mod 5", 4, 3)
        self.assert_true_false_replay("modular_inverse", "3 mod 7", 5, 4)
        self.assert_true_false_replay("congruences", "x ≡ 2 (mod 3); x ≡ 3 (mod 5)", 8, 7)
        self.assert_true_false_replay("divisibility", "6|42", "true", "false")
        self.assert_true_false_replay("primality", "97", "prime", "composite")
        self.assert_true_false_replay("integer_factorization", "360", "2^3 * 3^2 * 5", "2^2 * 3^2 * 5")
        self.assert_true_false_replay("base_conversion", "value=255; from=10; to=16", "FF", "FE")
        self.assert_true_false_replay("factorial", "5", 120, 121)
        self.assert_true_false_replay("choose", "n=8; k=3", 56, 55)
        self.assert_true_false_replay("permutations", "n=5; k=2", 20, 21)
        self.assert_true_false_replay("sequence_sum", "type=arithmetic; first=1; difference=2; terms=5", 25, 26)
        self.assert_true_false_replay("sequence_term", "type=geometric; first=3; ratio=2; index=4", 48, 49)
        for kind, problem, answer in (
            ("modular_inverse", "6 mod 9", "1"),
            ("congruences", "x ≡ 0 (mod 2); x ≡ 1 (mod 4)", "1"),
            ("divisibility", "0|4", "false"),
            ("factorial", "-1", "1"),
            ("sequence_sum", "type=arithmetic; first=1; difference=2", "3"),
        ):
            with self.assertRaises(Exception):
                _call(kind, problem, answer)

    def test_generated_200_true_and_false_cases_per_kind(self):
        rng = random.Random(20261206)
        counts = {kind: 0 for kind in number_theory.KINDS}
        for i in range(100):
            a, b = rng.randint(1, 10_000), rng.randint(1, 10_000)
            g = math.gcd(a, b)
            self.assertEqual(_call("gcd", f"{a},{b}", str(g))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("gcd", f"{a},{b}", str(g + 1))["verdict"], "NUMBER_FALSE")
            l = math.lcm(a, b)
            self.assertEqual(_call("lcm", f"{a},{b}", str(l))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("lcm", f"{a},{b}", str(l + 1))["verdict"], "NUMBER_FALSE")
            counts["gcd"] += 2; counts["lcm"] += 2

            modulus = rng.randint(2, 1000)
            value = rng.randint(-10000, 10000)
            remainder = value % modulus
            self.assertEqual(_call("modular", f"{value} mod {modulus}", str(remainder))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("modular", f"{value} mod {modulus}", str((remainder + 1) % modulus))["verdict"], "NUMBER_FALSE")
            counts["modular"] += 2

            inverse_base = rng.randint(1, 1000)
            inverse_modulus = 1009
            inverse = pow(inverse_base, -1, inverse_modulus) if math.gcd(inverse_base, inverse_modulus) == 1 else None
            if inverse is not None:
                self.assertEqual(_call("modular_inverse", f"{inverse_base} mod {inverse_modulus}", str(inverse))["verdict"], "NUMBER_TRUE")
                self.assertEqual(_call("modular_inverse", f"{inverse_base} mod {inverse_modulus}", str((inverse + 1) % inverse_modulus))["verdict"], "NUMBER_FALSE")
                counts["modular_inverse"] += 2

            r1, r2 = i % 3, (i * 2) % 5
            # x = r1 mod 3 and x = r2 mod 5; the direct search is the test oracle.
            expected_crt = next(x for x in range(15) if x % 3 == r1 and x % 5 == r2)
            problem = f"x ≡ {r1} (mod 3); x ≡ {r2} (mod 5)"
            self.assertEqual(_call("congruences", problem, str(expected_crt))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("congruences", problem, str((expected_crt + 1) % 15))["verdict"], "NUMBER_FALSE")
            counts["congruences"] += 2

            divisor = i + 2
            value = divisor * (i + 3)
            self.assertEqual(_call("divisibility", f"{divisor}|{value}", "true")["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("divisibility", f"{divisor}|{value + 1}", "true")["verdict"], "NUMBER_FALSE")
            counts["divisibility"] += 2

            n = i + 2
            factors = _factor(n)
            expected_prime = len(factors) == 1 and factors[0] == (n, 1)
            label = "prime" if expected_prime else "composite"
            other = "composite" if expected_prime else "prime"
            self.assertEqual(_call("primality", str(n), label)["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("primality", str(n), other)["verdict"], "NUMBER_FALSE")
            counts["primality"] += 2
            factor_text = _factor_text(factors)
            self.assertEqual(_call("integer_factorization", str(n), factor_text)["verdict"], "NUMBER_TRUE")
            bad_factors = list(factors)
            bad_prime, bad_exponent = bad_factors[-1]
            bad_factors[-1] = (bad_prime, bad_exponent + 1)
            self.assertEqual(_call("integer_factorization", str(n), _factor_text(bad_factors))["verdict"], "NUMBER_FALSE")
            counts["integer_factorization"] += 2

            base_value = i * 17 + 1
            expected_base = _digits(base_value, 16)
            self.assertEqual(_call("base_conversion", f"value={base_value}; from=10; to=16", expected_base)["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("base_conversion", f"value={base_value}; from=10; to=16", expected_base + "0")["verdict"], "NUMBER_FALSE")
            counts["base_conversion"] += 2

            factorial_n = i % 12
            expected_factorial = math.factorial(factorial_n)
            self.assertEqual(_call("factorial", str(factorial_n), str(expected_factorial))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("factorial", str(factorial_n), str(expected_factorial + 1))["verdict"], "NUMBER_FALSE")
            counts["factorial"] += 2

            n_choose = 10 + (i % 40); k_choose = i % min(7, n_choose + 1)
            expected_choose = math.comb(n_choose, k_choose)
            choose_problem = f"n={n_choose}; k={k_choose}"
            self.assertEqual(_call("choose", choose_problem, str(expected_choose))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("choose", choose_problem, str(expected_choose + 1))["verdict"], "NUMBER_FALSE")
            expected_perm = math.perm(n_choose, k_choose)
            self.assertEqual(_call("permutations", choose_problem, str(expected_perm))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("permutations", choose_problem, str(expected_perm + 1))["verdict"], "NUMBER_FALSE")
            counts["choose"] += 2; counts["permutations"] += 2

            terms = 1 + i % 20
            difference = Fraction((i % 5) - 2)
            first = Fraction(i + 1)
            expected_sum = terms * (2 * first + (terms - 1) * difference) / 2
            sum_problem = f"type=arithmetic; first={first}; difference={difference}; terms={terms}"
            self.assertEqual(_call("sequence_sum", sum_problem, str(expected_sum))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("sequence_sum", sum_problem, str(expected_sum + 1))["verdict"], "NUMBER_FALSE")
            counts["sequence_sum"] += 2
            index = i % 20
            ratio = Fraction(2)
            expected_term = first * ratio ** index
            term_problem = f"type=geometric; first={first}; ratio={ratio}; index={index}"
            self.assertEqual(_call("sequence_term", term_problem, str(expected_term))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("sequence_term", term_problem, str(expected_term + 1))["verdict"], "NUMBER_FALSE")
            counts["sequence_term"] += 2
        self.assertTrue(all(count >= 200 for count in counts.values()), counts)

    def test_every_rung3_receipt_replays_and_forgery_refuses(self):
        examples = [
            ("gcd", "84,30", "6"), ("lcm", "4,6", "12"), ("modular", "14 mod 5", "4"),
            ("modular_inverse", "3 mod 7", "5"), ("congruences", "x ≡ 2 (mod 3); x ≡ 3 (mod 5)", "8"),
            ("divisibility", "6|42", "true"), ("primality", "97", "prime"),
            ("integer_factorization", "360", "2^3 * 3^2 * 5"), ("base_conversion", "value=255; from=10; to=16", "FF"),
            ("factorial", "5", "120"), ("choose", "n=8; k=3", "56"), ("permutations", "n=5; k=2", "20"),
            ("sequence_sum", "type=arithmetic; first=1; difference=2; terms=5", "25"),
            ("sequence_term", "type=geometric; first=3; ratio=2; index=4", "48"),
        ]
        for kind, problem, answer in examples:
            with self.subTest(kind=kind):
                packet = _call(kind, problem, answer)["receipt"]
                self.assertEqual(catalog.replay(packet)["data"]["verdict"], "RECEIPT_VERIFIED")
                forged = dict(packet)
                forged["receipt_sha256"] = "0" * 64
                with self.assertRaises(Exception):
                    catalog.replay(forged)


def _lucas_lehmer(exponent: int) -> bool:
    """An independent exact test for 2^p - 1 (p an odd prime)."""
    modulus = 2**exponent - 1
    state = 4
    for _ in range(exponent - 2):
        state = (state * state - 2) % modulus
    return state == 0


class MillerPrimalityTests(unittest.TestCase):
    """Primality above 10^12: Miller's test, exact under GRH for Dirichlet L-functions."""

    PRIMES = {
        "2^61 - 1": 2**61 - 1,
        "2^89 - 1": 2**89 - 1,
        "2^127 - 1": 2**127 - 1,
        "2^255 - 19": 2**255 - 19,
        "2^256 - 189": 2**256 - 189,
        "10^12 + 39": 10**12 + 39,
    }
    COMPOSITES = {
        # (value, a known factor); each witness is re-checked below by direct arithmetic
        "2^128 + 1": (2**128 + 1, 59649589127497217),
        "10^12 + 1": (10**12 + 1, 73),
        "3317044064679887385961981": (3317044064679887385961981, None),
        "2^257 - 1": (2**257 - 1, 535006138814359),
    }

    def test_known_primes_are_decided_with_the_bases_range_and_the_reason(self):
        for label, n in self.PRIMES.items():
            with self.subTest(label):
                data = _call("primality", str(n), "prime")
                self.assertEqual(data["verdict"], "NUMBER_TRUE")
                result = data["receipt"]["result"]
                self.assertEqual(result["n"], str(n))
                self.assertEqual(result["expected"], "prime")
                self.assertEqual(result["base_bound"], number_theory.miller_base_bound(n))
                self.assertIn("Dirichlet L-functions only (not Dedekind or Hecke L-functions)", result["hypothesis"])
                self.assertIn("not Dedekind or Hecke L-functions", " ".join(data["how_worked"]))
                self.assertIn("Theorem 2", result["hypothesis"])
                self.assertIn("By Bach (1990, Theorem 2)", " ".join(data["how_worked"]))
                self.assertEqual(result["last_base"], max(number_theory._primes_through(result["base_bound"])))
                # Bach's bound is strict, p < 2 (ln n)^2; every prime up to the integer bound is run, which includes those.
                self.assertGreaterEqual(result["base_bound"], 2 * math.log(n) ** 2)
                self.assertEqual(result["bases_tested"], len(number_theory._primes_through(result["base_bound"])))
                self.assertIn("exact because GRH for Dirichlet L-functions is proved (certified November 21, 2026; see riemann-source-audit-v1)", data["answer_sentence"])
                self.assertTrue(data["answer_sentence"].endswith("The step from GRH to this test is Bach 1990, a published proof that MathCase has not replayed."))
                self.assertNotIn("probabl", data["answer_sentence"].lower())
                self.assertEqual(_call("primality", str(n), "composite")["verdict"], "NUMBER_FALSE")
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_independent_checks_agree_on_the_primes_and_composites(self):
        for exponent in (61, 89, 127):
            self.assertTrue(_lucas_lehmer(exponent))
            self.assertEqual(_call("primality", str(2**exponent - 1), "prime")["verdict"], "NUMBER_TRUE")
        for label in ("2^255 - 19", "2^256 - 189"):
            n = self.PRIMES[label]
            for base in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47):
                self.assertEqual(pow(base, n - 1, n), 1, (label, base))
        for label, (n, factor) in self.COMPOSITES.items():
            with self.subTest(label):
                data = _call("primality", str(n), "composite")
                self.assertEqual(data["verdict"], "NUMBER_TRUE")
                witness = data["receipt"]["result"]["witness"]
                self.assertEqual(data["receipt"]["result"]["hypothesis"], "none")
                # one modular power re-checks the witness without the library
                odd, twos = n - 1, 0
                while odd % 2 == 0:
                    odd //= 2
                    twos += 1
                x = pow(witness, odd, n)
                self.assertNotIn(1, (x,))
                seen = [x]
                for _ in range(twos - 1):
                    x = x * x % n
                    seen.append(x)
                self.assertNotIn(n - 1, seen)
                self.assertNotEqual(seen[0], 1)
                self.assertIn(f"base {witness} is a witness", data["answer_sentence"])
                if factor is not None:
                    self.assertEqual(n % factor, 0)
        self.assertEqual(2**128 + 1, 59649589127497217 * 5704689200685129054721)
        self.assertEqual(10**12 + 1, 73 * 137 * 99990001)

    def test_the_strong_pseudoprime_rows_are_caught_by_the_next_base(self):
        # 3215031751 = 151 * 751 * 28351 passes bases 2, 3, 5 and 7; base 11 is its witness.
        n = 3215031751
        self.assertEqual(n, 151 * 751 * 28351)
        odd, twos = n - 1, 0
        while odd % 2 == 0:
            odd //= 2
            twos += 1
        self.assertEqual([base for base in (2, 3, 5, 7, 11) if number_theory._fails_strong_test(n, base, odd, twos)], [11])
        # Below 10^12 the answer keeps trial division and its factor list.
        data = _call("primality", str(n), "composite")
        self.assertEqual(data["receipt"]["result"]["factors"], "151 * 751 * 28351")
        self.assertNotIn("witness", data["receipt"]["result"])
        # The 25-digit strong pseudoprime to the first twelve prime bases fails at the thirteenth.
        big = 3317044064679887385961981
        self.assertEqual(_call("primality", str(big), "composite")["receipt"]["result"]["witness"], 43)

    def test_base_bound_is_integer_exact_and_never_below_two_ln_squared(self):
        from decimal import Decimal, getcontext

        getcontext().prec = 60
        for n in [10**12 + 1, 2**61 - 1, 2**127 - 1, 2**255 - 19, 10**77, 10**300, 10**999 + 7, 2**3321]:
            exact = 2 * Decimal(n).ln() ** 2
            bound = number_theory.miller_base_bound(n)
            self.assertGreaterEqual(bound, int(exact), n)
            self.assertLess(bound, int(exact) + int(exact) // 20 + 2, n)
        self.assertEqual(number_theory.miller_base_bound(2**127 - 1), 15499)

    def test_least_prime_witness_stays_under_the_bound_for_every_small_composite(self):
        # A check of what Bach's theorem predicts, on every odd composite below 60,000.
        primes = number_theory._primes_through(60_000)
        prime_set = set(primes)
        for n in range(9, 60_000, 2):
            if n in prime_set:
                continue
            odd, twos = n - 1, 0
            while odd % 2 == 0:
                odd //= 2
                twos += 1
            bound = number_theory.miller_base_bound(n)
            witness = next((p for p in primes if p < n and number_theory._fails_strong_test(n, p, odd, twos)), None)
            self.assertIsNotNone(witness, n)
            self.assertLessEqual(witness, max(bound, 2), n)

    def test_the_limit_is_measured_in_digits_and_a_prime_past_it_is_declined_in_the_stated_words(self):
        self.assertEqual(number_theory.PRIMALITY_CERTIFIED_DIGITS, 85)
        inside, past = 10**84 + 261, 10**85 + 103  # two primes, 85 and 86 digits
        self.assertEqual((len(str(inside)), len(str(past))), (85, 86))
        self.assertEqual(_call("primality", str(inside), "prime")["verdict"], "NUMBER_TRUE")
        refusal = fraction_server.mathcase_check_math("primality", str(past), "prime")
        self.assertEqual(refusal["code"], "NUMBER_LIMIT_EXCEEDED")
        probes = number_theory.primality_probe_count(past)
        sentence = f"No witness among the first {probes} prime bases. A full proof for a number this size takes longer than this service allows."
        self.assertEqual(number_theory.primality_decline_sentence(probes), sentence)
        self.assertIn(sentence, json.dumps(refusal, ensure_ascii=False))
        plain = fraction_server.mathcase_plain_question(f"Is 10^85 + 103 prime?")["data"]
        self.assertEqual(plain["answer_sentence"], sentence)
        self.assertNotIn("prime.", plain["answer_sentence"].replace("prime bases.", ""))

    def test_the_probe_count_depends_on_the_size_only_and_stays_inside_the_budget(self):
        counts = [number_theory.primality_probe_count(10**digits) for digits in (86, 100, 200, 400, 700, 1000)]
        self.assertEqual(counts, [number_theory.primality_probe_count(10**digits) for digits in (86, 100, 200, 400, 700, 1000)])
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertGreaterEqual(counts[-1], 10)
        self.assertLessEqual(counts[0], 6_000)
        self.assertLessEqual(counts[0], len(number_theory._primes_through(70_000)))

    def test_prime_bases_alone_decide_exactly_what_every_base_decides(self):
        # The test-only cross-check the specification asks for: on every row of 60 digits or fewer,
        # the decision from the prime bases agrees with the decision from every base up to the bound.
        rows = [2**61 - 1, 2**89 - 1, 2**127 - 1, 3317044064679887385961981, 2**128 + 1, 10**12 + 39, 10**12 + 1,
                10**59 + 1, 10**30 + 57, 2**100 + 277]
        for n in rows:
            with self.subTest(n=n):
                odd, twos = n - 1, 0
                while odd % 2 == 0:
                    odd //= 2
                    twos += 1
                every_base_prime = not any(number_theory._fails_strong_test(n, a, odd, twos) for a in range(2, min(n, number_theory.miller_base_bound(n) + 1)))
                self.assertEqual(number_theory.primality_evidence(n)["prime"], every_base_prime)

    def test_a_300_digit_composite_with_a_small_factor_is_answered_with_its_witness(self):
        n = 2**1000 + 1  # 302 digits, divisible by 257
        self.assertEqual((len(str(n)), n % 257), (302, 0))
        data = _call("primality", str(n), "composite")
        self.assertEqual(data["verdict"], "NUMBER_TRUE")
        witness = data["receipt"]["result"]["witness"]
        odd, twos = n - 1, 0
        while odd % 2 == 0:
            odd //= 2
            twos += 1
        self.assertTrue(number_theory._fails_strong_test(n, witness, odd, twos))
        self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_size_limits_refuse_instead_of_guessing(self):
        thousand_digits_composite = 10**999 + 1
        self.assertEqual(_call("primality", str(thousand_digits_composite), "composite")["verdict"], "NUMBER_TRUE")
        for text in (str(10**1000), str(10**999 + 7), str(2**1279 - 1)):
            refusal = fraction_server.mathcase_check_math("primality", text, "prime")
            self.assertEqual(refusal["code"], "NUMBER_LIMIT_EXCEEDED", text[:20])
            self.assertNotIn("prime", refusal.get("verdict", ""))
        for value in ("0", "1", "-7"):
            self.assertEqual(fraction_server.mathcase_check_math("primality", value, "prime")["code"], "NUMBER_PRIMALITY_DOMAIN")
        with self.assertRaises(Exception):
            number_theory.primality_evidence(10**12)

    def test_receipt_replays_and_a_forged_witness_or_bound_is_refused(self):
        for text, answer in ((str(2**127 - 1), "prime"), (str(2**128 + 1), "composite")):
            receipt = _call("primality", text, answer)["receipt"]
            self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
            for key, value in (("witness", 999983), ("base_bound", 15), ("bases_tested", 999999)):
                if key in receipt["result"]:
                    forged = {**receipt, "result": {**receipt["result"], key: value}}
                    with self.assertRaises(Exception):
                        catalog.replay(forged)

    def test_receipts_at_or_below_ten_to_the_twelve_keep_their_bytes(self):
        # Hashes taken on main before this change.
        self.assertEqual(_call("primality", "97", "prime")["receipt"]["receipt_sha256"], "ad8fa9d04420efacd9d506eb1bb5b9ff023e531ce6e5e3e45a9f0665160306b8")
        self.assertEqual(_call("primality", "97", "composite")["receipt"]["receipt_sha256"], "35287a7c6a95e1310d7c15b0fcd7aded397a2af69936da059081b64a5d477dd3")
        data = _call("primality", str(10**12 - 11), "prime")
        self.assertIn("factors", data["receipt"]["result"])
        self.assertEqual(data["limits"], {"integer_absolute_value": 10**12, "sequence_terms": 10000})
        self.assertEqual(_call("primality", str(10**12 + 39), "prime")["limits"]["primality_digits"], 1000)


if __name__ == "__main__":
    unittest.main()

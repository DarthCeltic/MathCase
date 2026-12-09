"""Generated, independent controls for the Rung 3 whole-number door."""

from __future__ import annotations

import math
import random
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server, number_theory, projection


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



MERSENNE_PRIME_EXPONENTS = (2, 3, 5, 7, 13, 17, 19, 31, 61, 89, 107, 127, 521, 607, 1279, 2203, 2281, 3217, 4253, 4423, 9689, 9941, 11213)


def _is_prime_by_trial(n: int) -> bool:
    return n > 1 and all(n % d for d in range(2, math.isqrt(n) + 1))


def _strong_probable_prime(n: int, base: int) -> bool:
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    x = pow(base, d, n)
    if x in (1, n - 1):
        return True
    return any((x := x * x % n) == n - 1 for _ in range(s - 1))


class MersenneTests(unittest.TestCase):
    def test_every_exponent_below_2000_agrees_with_the_known_list_of_mersenne_prime_exponents(self):
        for p in range(2, 2000):
            self.assertEqual(number_theory.mersenne_evidence(p)["prime"], p in MERSENNE_PRIME_EXPONENTS, p)

    def test_the_larger_known_exponents_and_the_primes_next_to_them(self):
        for p in (2203, 2281, 3217, 4253, 4423, 9689, 9941, 11213):
            self.assertTrue(number_theory.mersenne_evidence(p)["prime"], p)
        for p in (2207, 2287, 3221, 4259, 4441, 9697, 9949, 11239):
            self.assertTrue(_is_prime_by_trial(p) and p not in MERSENNE_PRIME_EXPONENTS, p)
            evidence = number_theory.mersenne_evidence(p)
            self.assertFalse(evidence["prime"], p)
            self.assertEqual(evidence["method"], "Lucas-Lehmer test")

    def test_an_independent_strong_probable_prime_check_agrees_up_to_exponent_200(self):
        bases = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
        for p in range(2, 200):
            n = 2**p - 1
            independent = all(_strong_probable_prime(n, b) for b in bases if b < n)
            self.assertEqual(number_theory.mersenne_evidence(p)["prime"], independent, p)

    def test_a_composite_exponent_gives_an_exact_proper_factor(self):
        for p in range(4, 600):
            if _is_prime_by_trial(p):
                continue
            evidence = number_theory.mersenne_evidence(p)
            factor = int(evidence["factor"])
            self.assertEqual(evidence["method"], "algebraic factor")
            self.assertEqual((2**p - 1) % factor, 0, p)
            self.assertTrue(1 < factor < 2**p - 1, p)

    def test_digit_count_matches_the_written_number(self):
        for p in (2, 3, 31, 127, 521, 1279, 4423):
            self.assertEqual(number_theory.mersenne_digits(p), len(str(2**p - 1)), p)

    def test_the_typed_door_uses_lucas_lehmer_beyond_10_to_the_12_and_says_so(self):
        data = _call("primality", "2^127-1", "prime")
        self.assertEqual(data["verdict"], "NUMBER_TRUE")
        self.assertEqual(
            data["answer_sentence"],
            "True \u2014 2^127 \u2212 1 is prime. MathCase ran the Lucas\u2013Lehmer test for exponent 127; that test is exact and needs no unproved hypothesis.",
        )
        result = data["receipt"]["result"]
        self.assertEqual(result["method"], "Lucas-Lehmer test")
        self.assertEqual(result["hypothesis"], "none")
        self.assertEqual(result["final_residue_low_hex"], "0000000000000000")
        self.assertEqual(data["receipt"]["limits"]["mersenne_max_exponent"], number_theory.MERSENNE_MAX_EXPONENT)
        self.assertEqual(_call("primality", "2^127-1", "composite")["verdict"], "NUMBER_FALSE")
        composite = _call("primality", "2^67-1", "composite")
        self.assertEqual(composite["verdict"], "NUMBER_TRUE")
        self.assertNotEqual(composite["receipt"]["result"]["final_residue_low_hex"], "0000000000000000")
        self.assertIn("does not find a factor", composite["answer_sentence"])
        # The same number written out in digits takes the same road; a number that is not 2^p - 1 does not.
        self.assertEqual(_call("primality", str(2**127 - 1), "prime")["receipt"]["result"]["method"], "Lucas-Lehmer test")
        refusal = fraction_server.mathcase_check_math("primality", str(2**127 - 3), "prime")
        self.assertEqual(refusal["code"], "NUMBER_LIMIT_EXCEEDED")

    def test_small_mersenne_numbers_keep_the_trial_division_receipt(self):
        by_notation = _call("primality", "2^31-1", "prime")
        by_digits = _call("primality", "2147483647", "prime")
        self.assertEqual(by_notation["answer_sentence"], by_digits["answer_sentence"])
        self.assertEqual(by_notation["receipt"]["result"], by_digits["receipt"]["result"])
        self.assertEqual(by_notation["receipt"]["limits"], {"integer_absolute_value": number_theory.MAX_ABS, "sequence_terms": number_theory.MAX_TERMS})
        self.assertIn("factors", by_notation["receipt"]["result"])

    def test_limits_and_domain(self):
        too_big = number_theory.MERSENNE_MAX_EXPONENT + 1
        self.assertEqual(fraction_server.mathcase_check_math("primality", f"2^{too_big}-1", "prime")["code"], "NUMBER_LIMIT_EXCEEDED")
        self.assertEqual(fraction_server.mathcase_check_math("primality", "2^1-1", "prime")["code"], "NUMBER_PRIMALITY_DOMAIN")
        self.assertEqual(fraction_server.mathcase_check_math("primality", "2^127-1", "maybe")["code"], "NUMBER_PRIMALITY_INVALID")
        with self.assertRaises(projection.ConnectRefusal):
            number_theory.mersenne_evidence(too_big)

    def test_replay_and_forged_receipts(self):
        for exponent, claim in ((127, "prime"), (67, "composite"), (91, "composite")):
            data = _call("primality", f"2^{exponent}-1", claim)
            self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        receipt = _call("primality", "2^67-1", "composite")["receipt"]
        for forged in (
            {**receipt, "result": {**receipt["result"], "final_residue_low_hex": "0000000000000000"}},
            {**receipt, "result": {**receipt["result"], "expected": "prime"}},
            {**receipt, "result": {**receipt["result"], "hypothesis": "generalized Riemann hypothesis"}},
        ):
            with self.assertRaises(Exception):
                catalog.replay(forged)

    def test_receipts_saved_before_the_mersenne_path_still_replay_byte_for_byte(self):
        pinned = (
            ("primality", "97", "prime", "ad8fa9d04420efacd9d506eb1bb5b9ff023e531ce6e5e3e45a9f0665160306b8"),
            ("primality", "97", "composite", "35287a7c6a95e1310d7c15b0fcd7aded397a2af69936da059081b64a5d477dd3"),
            ("gcd", "12,18", "6", "869c0dfd3e67dba8ab0ea37f193f7bb4caecce3bc64fb11e2ecf9fb3f5aea1b0"),
            ("factorial", "10", "3628800", "60cb5d4be1f50ce85954e78b4a6134239005c7ec4c1418294ce3924287a78152"),
            ("integer_factorization", "360", "2^3 * 3^2 * 5", "d957948eb0ca318d35be60614292e8b6846e1df42addc27cf802c01a1d462ce7"),
        )
        for kind, problem, answer, digest in pinned:
            self.assertEqual(_call(kind, problem, answer)["receipt"]["receipt_sha256"], digest, (kind, problem))


if __name__ == "__main__":
    unittest.main()

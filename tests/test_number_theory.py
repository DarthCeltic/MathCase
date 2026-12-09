"""Generated, independent controls for the Rung 3 whole-number door."""

from __future__ import annotations

import math
import random
import unittest
from decimal import Decimal, localcontext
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

            robin_n = rng.randint(3, 100_000)
            robin_holds = number_theory.robin_evidence(robin_n)["holds"]
            right, wrong = ("holds", "fails") if robin_holds else ("fails", "holds")
            self.assertEqual(_call("robin", str(robin_n), right)["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("robin", str(robin_n), wrong)["verdict"], "NUMBER_FALSE")
            counts["robin"] += 2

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



ROBIN_FAILS = (3, 4, 5, 6, 8, 9, 10, 12, 16, 18, 20, 24, 30, 36, 48, 60, 72, 84, 120, 180, 240, 360, 720, 840, 2520, 5040)


def _sigma_by_division(n: int) -> int:
    return sum(d + n // d if d * d != n else d for d in range(1, math.isqrt(n) + 1) if n % d == 0)


def _decimal_euler_gamma(places: int) -> Decimal:
    """Brent-McMillan algorithm B1: gamma = U / V - ln n, with error about e^(-4n)."""
    with localcontext() as context:
        context.prec = places + 30
        n = int(places * 0.58) + 5
        a = -Decimal(n).ln()
        b = Decimal(1)
        u, v = a, b
        n2 = Decimal(n * n)
        for k in range(1, 4 * n + 10):
            b = b * n2 / (k * k)
            a = (a * n2 / k + b) / k
            u += a
            v += b
        return +(u / v)


class RobinTests(unittest.TestCase):
    def test_the_inequality_fails_for_exactly_the_twenty_six_numbers_from_3_to_20000(self):
        failing = [n for n in range(3, 20_001) if not number_theory.robin_evidence(n)["holds"]]
        self.assertEqual(failing, list(ROBIN_FAILS))
        self.assertEqual(len(ROBIN_FAILS), 26)

    def test_the_two_reference_rows(self):
        self.assertEqual(number_theory.robin_evidence(5040), {"sigma": 19344, "bound": "19237.062", "holds": False, "precision_digits": 30})
        self.assertEqual(number_theory.robin_evidence(10080), {"sigma": 39312, "bound": "39877.519", "holds": True, "precision_digits": 30})

    def test_sigma_agrees_with_summing_every_divisor(self):
        rng = random.Random(1984)
        for n in list(range(3, 400)) + [rng.randint(10**5, 10**9) for _ in range(40)]:
            self.assertEqual(number_theory.robin_evidence(n)["sigma"], _sigma_by_division(n), n)

    def test_gamma_matches_an_independent_recomputation(self):
        with localcontext() as context:
            context.prec = 130
            independent = _decimal_euler_gamma(110)
            self.assertLess(abs(independent - number_theory._ROBIN_GAMMA), Decimal(10) ** -99)
            self.assertLessEqual(number_theory._ROBIN_GAMMA, independent)

    def test_the_enclosure_contains_an_independent_high_precision_value(self):
        rng = random.Random(5040)
        sample = [3, 4, 7, 5040, 5041, 10080, 99_991, 10**6, 10**9 + 7, 10**12] + [rng.randint(3, 10**12) for _ in range(30)]
        with localcontext() as context:
            context.prec = 90
            gamma = _decimal_euler_gamma(95)
            for n in sample:
                exact = gamma.exp() * n * Decimal(n).ln().ln()
                for precision in (30, 60):
                    low, high = number_theory._robin_bound_enclosure(n, precision)
                    self.assertLessEqual(low, exact, (n, precision))
                    self.assertGreaterEqual(high, exact, (n, precision))
                    self.assertLess(high - low, exact * Decimal(10) ** (3 - precision), (n, precision))

    def test_the_enclosure_and_verdicts_do_not_depend_on_the_ambient_decimal_context(self):
        from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, ROUND_DOWN, ROUND_UP
        reference = {n: number_theory.robin_evidence(n) for n in (5040, 5041)}
        for rounding in (ROUND_FLOOR, ROUND_CEILING, ROUND_DOWN, ROUND_UP, ROUND_HALF_EVEN):
            for prec in (5, 28, 200):
                with localcontext() as context:
                    context.rounding = rounding
                    context.prec = prec
                    for n in (5040, 5041, 10**12):
                        for precision in (30, 60, 120):
                            low, high = number_theory._robin_bound_enclosure(n, precision)
                            self.assertLessEqual(low, high, (rounding, prec, n, precision))
                    for n in (5040, 5041):
                        self.assertEqual(number_theory.robin_evidence(n), reference[n], (rounding, prec, n))
        self.assertFalse(reference[5040]["holds"])
        self.assertTrue(reference[5041]["holds"])

    def test_the_sentence_and_the_formal_door(self):
        data = _call("robin", "5040", "fails")
        self.assertEqual(data["verdict"], "NUMBER_TRUE")
        self.assertEqual(data["answer_sentence"], "True — sigma(5040) = 19344. The bound e^gamma 5040 ln ln 5040 is 19237.062 (to 3 decimals). The inequality fails.")
        self.assertEqual(_call("robin", "5040", "holds")["verdict"], "NUMBER_FALSE")
        above = _call("robin", "10080", "holds")["answer_sentence"]
        self.assertTrue(above.endswith("It holds for every number above 5040; that statement is equivalent to the Riemann hypothesis (Robin 1984) and is now a theorem."))
        self.assertNotIn("equivalent to the Riemann hypothesis", _call("robin", "5040", "fails")["answer_sentence"])
        self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_one_two_and_oversized_numbers_are_refused_with_a_reason(self):
        for value in ("1", "2", "0", "-5"):
            refusal = fraction_server.mathcase_check_math("robin", value, "holds")
            self.assertEqual(refusal["code"], "NUMBER_ROBIN_DOMAIN", value)
            self.assertNotIn("holds.", str(refusal.get("message", "")))
        self.assertEqual(fraction_server.mathcase_check_math("robin", str(10**12 + 1), "holds")["code"], "NUMBER_LIMIT_EXCEEDED")
        self.assertEqual(fraction_server.mathcase_check_math("robin", "5040", "maybe")["code"], "NUMBER_ROBIN_INVALID")

    def test_a_forged_receipt_is_refused(self):
        receipt = _call("robin", "5040", "fails")["receipt"]
        for forged in (
            {**receipt, "result": {**receipt["result"], "sigma": 19345}},
            {**receipt, "result": {**receipt["result"], "bound": "19237.063"}},
            {**receipt, "result": {**receipt["result"], "expected": "holds"}},
        ):
            with self.assertRaises(Exception):
                catalog.replay(forged)

    def test_receipts_saved_before_the_robin_kind_still_replay_byte_for_byte(self):
        pinned = (
            ("primality", "97", "prime", "ad8fa9d04420efacd9d506eb1bb5b9ff023e531ce6e5e3e45a9f0665160306b8"),
            ("gcd", "12,18", "6", "869c0dfd3e67dba8ab0ea37f193f7bb4caecce3bc64fb11e2ecf9fb3f5aea1b0"),
            ("factorial", "10", "3628800", "60cb5d4be1f50ce85954e78b4a6134239005c7ec4c1418294ce3924287a78152"),
        )
        for kind, problem, answer, digest in pinned:
            self.assertEqual(_call(kind, problem, answer)["receipt"]["receipt_sha256"], digest)


if __name__ == "__main__":
    unittest.main()

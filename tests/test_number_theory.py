"""Generated, independent controls for the Rung 3 whole-number door."""

from __future__ import annotations

import math
import random
import unittest
from fractions import Fraction
from unittest import mock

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

            idoneal_n = rng.randint(1, 5000) if i % 4 else EULER_IDONEAL[i % len(EULER_IDONEAL)]
            right, wrong = ("idoneal", "not idoneal") if idoneal_n in EULER_IDONEAL else ("not idoneal", "idoneal")
            self.assertEqual(_call("idoneal", str(idoneal_n), right)["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("idoneal", str(idoneal_n), wrong)["verdict"], "NUMBER_FALSE")
            counts["idoneal"] += 2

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



EULER_IDONEAL = (
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 15, 16, 18, 21, 22, 24, 25, 28, 30, 33, 37, 40, 42, 45, 48, 57, 58, 60, 70,
    72, 78, 85, 88, 93, 102, 105, 112, 120, 130, 133, 165, 168, 177, 190, 210, 232, 240, 253, 273, 280, 312, 330, 345,
    357, 385, 408, 462, 520, 760, 840, 1320, 1365, 1848,
)


class IdonealTests(unittest.TestCase):
    def test_the_idoneal_numbers_up_to_twenty_thousand_are_exactly_eulers_sixty_five(self):
        self.assertEqual(len(EULER_IDONEAL), 65)
        found = [n for n in range(1, 20_001) if number_theory.idoneal_evidence(n)["idoneal"]]
        self.assertEqual(found, list(EULER_IDONEAL))

    def test_the_search_agrees_with_a_brute_force_over_every_triple(self):
        limit = 400
        representable = {a * b + b * c + c * a for a in range(1, limit) for b in range(a + 1, limit) for c in range(b + 1, limit) if a * b + b * c + c * a <= limit}
        for n in range(1, limit + 1):
            self.assertEqual(number_theory.idoneal_evidence(n)["idoneal"], n not in representable, n)

    def test_every_witness_is_one_line_of_arithmetic_with_a_below_b_below_c(self):
        for n in list(range(1, 3000)) + [10**12, 10**12 - 1, 999_999_999_989, 2 * 10**11 + 3, 1849]:
            evidence = number_theory.idoneal_evidence(n)
            if not evidence["idoneal"]:
                a, b, c = evidence["witness"]
                self.assertTrue(0 < a < b < c, n)
                self.assertEqual(a * b + b * c + c * a, n)

    def test_the_formal_door_gives_the_verdicts_and_replayable_receipts(self):
        data = _call("idoneal", "11", "not idoneal")
        self.assertEqual(data["verdict"], "NUMBER_TRUE")
        self.assertEqual(data["receipt"]["result"]["witness"], [1, 2, 3])
        self.assertIn("11 = 1×2 + 2×3 + 3×1", data["answer_sentence"])
        self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        wrong = _call("idoneal", "11", "idoneal")
        self.assertEqual(wrong["verdict"], "NUMBER_FALSE")
        self.assertTrue(wrong["answer_sentence"].startswith("False — 11 is not idoneal"))
        self.assertTrue(wrong["answer_sentence"].endswith("; the claim was: idoneal."))
        self.assertNotIn("not not", _call("idoneal", "1848", "not idoneal")["answer_sentence"])
        self.assertIn("the claim was: not idoneal.", _call("idoneal", "1848", "not idoneal")["answer_sentence"])
        for n in (1, 1848):
            self.assertEqual(_call("idoneal", str(n), "idoneal")["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("idoneal", str(n), "not idoneal")["verdict"], "NUMBER_FALSE")

    def test_a_forged_witness_or_verdict_is_refused(self):
        receipt = _call("idoneal", "1849", "not idoneal")["receipt"]
        for forged in (
            {**receipt, "result": {**receipt["result"], "witness": [1, 4, 370]}},
            {**receipt, "result": {**receipt["result"], "expected": "idoneal"}},
            {**receipt, "verdict": "NUMBER_FALSE"},
        ):
            with self.assertRaises(Exception):
                catalog.replay(forged)

    def test_zero_negative_and_oversized_numbers_are_refused_with_a_reason(self):
        for value in ("0", "-3"):
            self.assertEqual(fraction_server.mathcase_check_math("idoneal", value, "idoneal")["code"], "NUMBER_IDONEAL_DOMAIN")
        self.assertEqual(fraction_server.mathcase_check_math("idoneal", str(10**12 + 1), "idoneal")["code"], "NUMBER_LIMIT_EXCEEDED")
        self.assertEqual(fraction_server.mathcase_check_math("idoneal", "1848", "maybe")["code"], "NUMBER_IDONEAL_INVALID")

    def test_a_search_that_cannot_finish_never_calls_a_number_idoneal(self):
        with mock.patch.object(number_theory, "_IDONEAL_SEARCH_LIMIT", 0):
            refusal = fraction_server.mathcase_check_math("idoneal", "1000000000000", "idoneal")
        self.assertEqual(refusal["code"], "NUMBER_LIMIT_EXCEEDED")
        self.assertNotIn("is idoneal", str(refusal))

    def test_receipts_saved_before_the_idoneal_kind_still_replay_byte_for_byte(self):
        pinned = (
            ("primality", "97", "prime", "ad8fa9d04420efacd9d506eb1bb5b9ff023e531ce6e5e3e45a9f0665160306b8"),
            ("gcd", "12,18", "6", "869c0dfd3e67dba8ab0ea37f193f7bb4caecce3bc64fb11e2ecf9fb3f5aea1b0"),
            ("factorial", "10", "3628800", "60cb5d4be1f50ce85954e78b4a6134239005c7ec4c1418294ce3924287a78152"),
        )
        for kind, problem, answer, digest in pinned:
            self.assertEqual(_call(kind, problem, answer)["receipt"]["receipt_sha256"], digest)


if __name__ == "__main__":
    unittest.main()

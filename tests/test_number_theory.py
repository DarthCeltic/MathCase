"""Generated, independent controls for the Rung 3 whole-number door."""

from __future__ import annotations

import json
import math
import random
import unittest
from unittest import mock
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
from pathlib import Path
import re

from mathcase.connect import catalog, concrete_math, fraction_server, number_theory, projection, records
from mathcase.connect.answer_printout import render_printout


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


def _pi_table(limit: int) -> list[int]:
    """pi(n) for every n up to limit, from a plain list sieve (the oracle for the sieve in the module)."""
    flags = [True] * (limit + 1)
    flags[0:2] = [False, False]
    for number in range(2, int(limit**0.5) + 1):
        if flags[number]:
            for multiple in range(number * number, limit + 1, number):
                flags[multiple] = False
    table, running = [], 0
    for flag in flags:
        running += flag
        table.append(running)
    return table


_SMALL_PI = _pi_table(200_001)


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

            below = 2 + (i * 4999) % 200000
            expected_pi = _SMALL_PI[below]
            self.assertEqual(_call("prime_count", str(below), str(expected_pi))["verdict"], "NUMBER_TRUE")
            self.assertEqual(_call("prime_count", str(below), str(expected_pi + 1))["verdict"], "NUMBER_FALSE")
            counts["prime_count"] += 2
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
            "True \u2014 2^127 \u2212 1 is prime. MathCase ran the Lucas\u2013Lehmer test for exponent 127; that test is exact and needs no unproved hypothesis. Rests on: exact computation.",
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
        # The same number written out in digits keeps the Miller-test receipt it has always had.
        self.assertEqual(_call("primality", str(2**127 - 1), "prime")["receipt"]["result"]["method"], "miller-strong-probable-prime-test")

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
                if n < number_theory.SORENSON_WEBSTER_PSI13:
                    # Below psi_13 the first 13 prime bases decide it, with no hypothesis.
                    self.assertEqual(result["rests_on"], "proved theorem")
                    self.assertEqual(result["hypothesis"], "none")
                    self.assertEqual((result["bases_tested"], result["last_base"]), (13, 41))
                    self.assertNotIn("base_bound", result)
                    self.assertIn("Sorenson and Webster", data["answer_sentence"])
                    self.assertTrue(data["answer_sentence"].endswith("Rests on: a proved theorem."))
                    self.assertNotIn("GRH", data["answer_sentence"])
                    self.assertEqual(_call("primality", str(n), "composite")["verdict"], "NUMBER_FALSE")
                    self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                    continue
                self.assertEqual(result["rests_on"], "generalized Riemann hypothesis, proof reported by others")
                self.assertEqual(result["base_bound"], number_theory.miller_base_bound(n))
                self.assertIn("Dirichlet L-functions only (not Dedekind or Hecke L-functions)", result["hypothesis"])
                self.assertIn("not Dedekind or Hecke L-functions", " ".join(data["how_worked"]))
                self.assertIn("Theorem 2", result["hypothesis"])
                self.assertIn("By Bach (1990, Theorem 2)", " ".join(data["how_worked"]))
                self.assertEqual(result["last_base"], max(number_theory._primes_through(result["base_bound"])))
                # Bach's bound is strict, p < 2 (ln n)^2; every prime up to the integer bound is run, which includes those.
                self.assertGreaterEqual(result["base_bound"], 2 * math.log(n) ** 2)
                self.assertEqual(result["bases_tested"], len(number_theory._primes_through(result["base_bound"])))
                self.assertIn("that test is exact if GRH for Dirichlet L-functions holds. Reported by others, not checked by MathCase:", data["answer_sentence"])
                self.assertIn("Rests on: the generalized Riemann hypothesis for Dirichlet L-functions, reported proved by others and not checked by MathCase.", data["answer_sentence"])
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


# pi(10^n): OEIS A006880.  The integer nearest li(10^n), li being the
# principal-value integral of dt/ln t from 0: OEIS A057754.
OEIS_PI_OF_POWERS_OF_TEN = {1: 4, 2: 25, 3: 168, 4: 1229, 5: 9592, 6: 78498, 7: 664579, 8: 5761455, 9: 50847534, 10: 455052511, 11: 4118054813, 12: 37607912018, 13: 346065536839, 14: 3204941750802, 15: 29844570422669, 16: 279238341033925, 17: 2623557157654233, 18: 24739954287740860, 19: 234057667276344607, 20: 2220819602560918840, 21: 21127269486018731928, 22: 201467286689315906290, 23: 1925320391606803968923, 24: 18435599767349200867866, 25: 176846309399143769411680, 26: 1699246750872437141327603, 27: 16352460426841680446427399, 28: 157589269275973410412739598, 29: 1520698109714272166094258063}
OEIS_NEAREST_LI_OF_POWERS_OF_TEN = {8: 5762209, 9: 50849235, 10: 455055615, 11: 4118066401, 12: 37607950281, 13: 346065645810, 14: 3204942065692, 15: 29844571475288, 16: 279238344248557, 17: 2623557165610822, 18: 24739954309690415, 19: 234057667376222382, 20: 2220819602783663484, 21: 21127269486616126182, 22: 201467286691248261498, 23: 1925320391614054155139, 24: 18435599767366347775144, 25: 176846309399198930392619, 26: 1699246750872593033005724, 27: 16352460426842189113085405, 28: 157589269275974838158399972, 29: 1520698109714276717287880527, 30: 14692398897720447639079087669, 31: 142115097348080932014151407892, 32: 1376110866993766004917522323514, 33: 13338384833104449976987996079882, 34: 129408626505158942694528690454892, 35: 1256635328818316477984258713989890, 36: 12212914297619365454914525220396542, 37: 118788158912168251751964753230428581, 38: 1156251261026516898117818363873334559, 39: 11262619405559203146275209663402371852, 40: 109778913489828302828088665405117758934}


def _decimal_pi(places: int) -> Decimal:
    """Machin: pi = 16 atan(1/5) - 4 atan(1/239), summed in decimal arithmetic (call inside a wide enough context)."""
    def arctan_inverse(n: int) -> Decimal:
        total = term = Decimal(1) / n
        square, k, sign = n * n, 1, 1
        while abs(term) > Decimal(10) ** -(places + 10):
            term /= square
            k += 2
            sign = -sign
            total += sign * term / k
        return total
    with localcontext() as context:
        context.prec = places + 20
        return +(16 * arctan_inverse(5) - 4 * arctan_inverse(239))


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


def _scaled(value_function, places: int, scale: int) -> int:
    """floor(constant * 10**scale), multiplied in a context wide enough not to round it."""
    with localcontext() as context:
        context.prec = places + scale + 40
        return int(value_function(places) * Decimal(10) ** scale)


def _decimal_enclosure(x: int) -> tuple[int, int]:
    """ceil(li - E) and floor(li + E) from a 60-digit-margin decimal run (the oracle for the module)."""
    digits = len(str(x)) + 60
    with localcontext() as context:
        context.prec = digits
        t = Decimal(x).ln()
        total = term = t
        k = 1
        while True:
            k += 1
            term = term * t / k
            total += term / k
            if k > 2 * t and term / k < Decimal(10) ** -30:
                break
        li = _decimal_euler_gamma(digits) + t.ln() + total
        error = Decimal(x).sqrt() * t / (8 * _decimal_pi(digits))
        low, high = li - error, li + error
        return int(low.to_integral_value(rounding="ROUND_CEILING")), int(high.to_integral_value(rounding="ROUND_FLOOR"))


class PrimeCountTests(unittest.TestCase):
    def test_the_two_constants_match_an_independent_recomputation(self):
        # Machin's formula and the Brent-McMillan algorithm, in decimal arithmetic.
        self.assertEqual(_scaled(_decimal_pi, 110, 100), number_theory._PI_SCALED)
        self.assertEqual(_scaled(_decimal_euler_gamma, 110, 100), number_theory._EULER_SCALED)

    def test_exact_counts_agree_with_a_plain_sieve_and_the_published_counts(self):
        for x in list(range(1, 3000)) + [9973, 10007, 99991, 100000, 200001]:
            self.assertEqual(number_theory.prime_count_exact(x), _SMALL_PI[x], x)
        for power in range(1, 8):
            evidence = number_theory.prime_count_evidence(10**power)
            self.assertTrue(evidence["exact"])
            self.assertEqual(evidence["count"], OEIS_PI_OF_POWERS_OF_TEN[power], power)

    def test_both_sides_of_the_theorem_threshold_are_exact(self):
        for x, expected in ((2656, 383), (2657, 384)):
            evidence = number_theory.prime_count_evidence(x)
            self.assertEqual((evidence["exact"], evidence["count"]), (True, expected))
            self.assertNotIn("ledger", evidence)

    def test_receipts_saved_before_the_prime_count_kind_still_replay_byte_for_byte(self):
        pinned = (
            ("primality", "97", "prime", "ad8fa9d04420efacd9d506eb1bb5b9ff023e531ce6e5e3e45a9f0665160306b8"),
            ("primality", "97", "composite", "35287a7c6a95e1310d7c15b0fcd7aded397a2af69936da059081b64a5d477dd3"),
            ("gcd", "12,18", "6", "869c0dfd3e67dba8ab0ea37f193f7bb4caecce3bc64fb11e2ecf9fb3f5aea1b0"),
            ("factorial", "10", "3628800", "60cb5d4be1f50ce85954e78b4a6134239005c7ec4c1418294ce3924287a78152"),
            ("integer_factorization", "360", "2^3 * 3^2 * 5", "d957948eb0ca318d35be60614292e8b6846e1df42addc27cf802c01a1d462ce7"),
        )
        for kind, problem, answer, digest in pinned:
            with self.subTest(kind=kind, problem=problem):
                self.assertEqual(_call(kind, problem, answer)["receipt"]["receipt_sha256"], digest)

    def test_the_range_is_not_offered_at_or_below_2657(self):
        for x in (2, 1000, 2656, 2657):
            with self.subTest(x=x):
                with self.assertRaises(projection.ConnectRefusal) as caught:
                    number_theory.prime_count_enclosure(x)
                self.assertEqual(caught.exception.code, "NUMBER_PRIME_COUNT_DOMAIN")

    def test_every_published_count_lies_inside_the_guaranteed_range(self):
        for power in range(8, 30):
            evidence = number_theory.prime_count_evidence(10**power)
            self.assertFalse(evidence["exact"])
            self.assertLessEqual(int(evidence["lower"]), OEIS_PI_OF_POWERS_OF_TEN[power], power)
            self.assertGreaterEqual(int(evidence["upper"]), OEIS_PI_OF_POWERS_OF_TEN[power], power)

    def test_the_enclosure_holds_pi_of_x_for_many_x_between_the_threshold_and_a_million(self):
        table = _pi_table(1_000_000)
        rng = random.Random(2657)
        sample = [2658, 2659, 3000, 10_000, 99_999, 100_000, 999_999, 1_000_000] + [rng.randint(2658, 1_000_000) for _ in range(300)]
        for x in sample:
            evidence = number_theory.prime_count_enclosure(x)
            self.assertLessEqual(int(evidence["lower"]), table[x], x)
            self.assertGreaterEqual(int(evidence["upper"]), table[x], x)

    def test_li_matches_the_published_nearest_integer_to_li_of_a_power_of_ten(self):
        for power, nearest in OEIS_NEAREST_LI_OF_POWERS_OF_TEN.items():
            evidence = number_theory.prime_count_evidence(10**power)
            low = Fraction(*number_theory._decimal_to_integer_ratio(evidence["li_low"]))
            high = Fraction(*number_theory._decimal_to_integer_ratio(evidence["li_high"]))
            self.assertLessEqual(low, nearest + Fraction(1, 2), power)
            self.assertGreaterEqual(high, nearest - Fraction(1, 2), power)
            self.assertLess(high - low, Fraction(1, 10**6), power)  # a tight enclosure, not a loose one

    def test_a_googol_gives_46_certain_digits(self):
        evidence = number_theory.prime_count_evidence(10**100)
        # the leading digits were also worked out in a separate 200-digit decimal run
        self.assertTrue(evidence["lower"].startswith("436197198714070315909950911322916461153875721162"))
        self.assertTrue(evidence["upper"].startswith("436197198714070315909950911322916461153875721180"))
        self.assertEqual(evidence["digits"], 98)
        self.assertEqual(evidence["certain_digits"], 46)
        self.assertEqual(evidence["certain_prefix"], "4361971987140703159099509113229164611538757211")

    def test_ten_to_the_twentieth_gives_seven_certain_digits(self):
        evidence = number_theory.prime_count_evidence(10**20)
        # li(10^20) = 2220819602783663483.548... and E = 18323389971.985..., so
        # li - E = ...273511.56 (ceil ...512) and li + E = ...053455.53 (floor ...455).
        self.assertEqual((evidence["lower"], evidence["upper"]), ("2220819584460273512", "2220819621107053455"))
        self.assertEqual((evidence["certain_digits"], evidence["certain_prefix"]), (7, "2220819"))

    def test_the_enclosure_matches_a_separate_decimal_run_for_awkward_x(self):
        for x in (10**8 + 7, 3 * 10**9 + 1, 2**200 + 1, 7 * 10**50 + 3, 10**100 - 1, 10**300 + 12345, 2**1200 - 3):
            decimal_low, decimal_high = _decimal_enclosure(x)
            evidence = number_theory.prime_count_evidence(x)
            # The module uses pi to 100 decimals as an enclosure, so its error term E is loose by a
            # relative 10^-100; for x up to 10^50 that is less than one unit.
            slack = 1 + (int(evidence["upper"]) - int(evidence["lower"])) // 10**99
            self.assertLessEqual(int(evidence["lower"]), decimal_low, x)
            self.assertLessEqual(decimal_low - int(evidence["lower"]), slack, x)
            self.assertGreaterEqual(int(evidence["upper"]), decimal_high, x)
            self.assertLessEqual(int(evidence["upper"]) - decimal_high, slack, x)

    def test_the_top_of_the_range_is_accepted_and_one_above_it_refused(self):
        evidence = number_theory.prime_count_evidence(10**1000)
        self.assertEqual(evidence["digits"], 997)
        self.assertGreater(evidence["certain_digits"], 480)
        self.assertLess(len(str(evidence)), 8000)
        for problem in ("10^1001", "10^99999999", "9" * 1002, "2^4000"):
            with self.subTest(problem=problem):
                with self.assertRaises(projection.ConnectRefusal) as caught:
                    number_theory.check_number_theory("prime_count", problem, "1")
                self.assertEqual(caught.exception.code, "NUMBER_LIMIT_EXCEEDED")
        for problem, code in (("1", "NUMBER_PRIME_COUNT_DOMAIN"), ("0", "NUMBER_PRIME_COUNT_DOMAIN"), ("-5", "NUMBER_NOTATION_INVALID"), ("1e5", "NUMBER_NOTATION_INVALID"), ("ten", "NUMBER_NOTATION_INVALID")):
            with self.subTest(problem=problem):
                with self.assertRaises(projection.ConnectRefusal) as caught:
                    number_theory.check_number_theory("prime_count", problem, "1")
                self.assertEqual(caught.exception.code, code)

    def test_the_sentence_says_up_to_or_below_and_one_prime_not_one_primes(self):
        self.assertEqual(number_theory.prime_count_sentence(number_theory.prime_count_evidence(2)), "There is 1 prime up to 2. Rests on: exact computation.")
        self.assertEqual(number_theory.prime_count_sentence(number_theory.prime_count_evidence(1), inclusive=False), "There are 0 primes below 1. Rests on: exact computation.")
        self.assertEqual(number_theory.prime_count_sentence(number_theory.prime_count_evidence(1000)), "There are 168 primes up to 1000. Rests on: exact computation.")
        sentence = number_theory.prime_count_sentence(number_theory.prime_count_evidence(10**20))
        self.assertTrue(sentence.startswith("The number of primes up to 10^20 is between 2220819584460273512 and 2220819621107053455. The first 7 digits are certain: 2220819. MathCase did not count them."))
        # Up to 1.101 x 10^26 Johnston's theorem makes the bound unconditional, so nothing here rests on the Riemann hypothesis.
        self.assertIn("Johnston", sentence)
        self.assertTrue(sentence.endswith("Rests on: a proved theorem."))
        self.assertNotIn("Riemann hypothesis is proved", sentence)
        self.assertEqual(number_theory.prime_count_evidence(10**20)["rests_on"], "proved theorem")
        self.assertEqual(number_theory.prime_count_evidence(number_theory.PRIME_COUNT_PROVED_LIMIT)["rests_on"], "proved theorem")
        # Above that the bound rests on the certified Riemann proof.
        above = number_theory.prime_count_evidence(number_theory.PRIME_COUNT_PROVED_LIMIT + 1)
        self.assertEqual(above["rests_on"], "Riemann hypothesis, proof reported by others")
        sentence = number_theory.prime_count_sentence(number_theory.prime_count_evidence(10**30))
        self.assertIn("if the Riemann hypothesis holds. Reported by others, not checked by MathCase:", sentence)
        self.assertIn("Rests on: the Riemann hypothesis, reported proved by others and not checked by MathCase.", sentence)
        self.assertIn("Schoenfeld's published proof, which MathCase has not replayed", sentence)

    def test_the_formal_door_checks_a_claimed_count(self):
        self.assertEqual(_call("prime_count", "1000", "168")["answer_sentence"], "True — there are 168 primes up to 1000")
        self.assertEqual(_call("prime_count", "10^3", "169")["answer_sentence"], "False — there are 168 primes up to 1000, not 169")
        evidence = number_theory.prime_count_evidence(10**20)
        lower, upper = int(evidence["lower"]), int(evidence["upper"])
        for claim in (lower - 1, upper + 1, 0):
            data = _call("prime_count", "10^20", str(claim))
            self.assertEqual(data["verdict"], "NUMBER_FALSE")
            self.assertIn(f"between {lower} and {upper}", data["answer_sentence"])
        for claim in (lower, OEIS_PI_OF_POWERS_OF_TEN[20], upper):
            with self.assertRaises(projection.ConnectRefusal) as caught:
                number_theory.check_number_theory("prime_count", "10^20", str(claim))
            self.assertEqual(caught.exception.code, "NUMBER_PRIME_COUNT_UNDECIDED")
        with self.assertRaises(projection.ConnectRefusal):
            number_theory.check_number_theory("prime_count", "1000", "about 168")

    def test_prime_count_receipts_replay_and_forgery_refuses(self):
        for problem, answer in (("1000", "168"), ("10^20", "0"), ("10^100", "5")):
            with self.subTest(problem=problem):
                packet = _call("prime_count", problem, answer)["receipt"]
                self.assertEqual(catalog.replay(packet)["data"]["verdict"], "RECEIPT_VERIFIED")
                changes = [("receipt_sha256", "0" * 64)]
                if packet["result"]["exact"]:
                    changes.append(("result", {**packet["result"], "count": packet["result"]["count"] + 1}))
                else:
                    changes.append(("result", {**packet["result"], "lower": str(int(packet["result"]["lower"]) + 1)}))
                    changes.append(("result", {**packet["result"], "li_low": packet["result"]["li_high"]}))
                for field, value in changes:
                    with self.assertRaises(Exception):
                        catalog.replay({**packet, field: value})


class RestsOnTests(unittest.TestCase):
    """Every number-theory answer says what it rests on, and receipts saved before that replay unchanged."""

    PSI13 = 3317044064679887385961981  # Sorenson and Webster, Math. Comp. 86 (2017), Theorem 1.1
    JAESCHKE = 341550071728321  # a strong pseudoprime to the first seven prime bases, 2 through 17

    def _primality(self, n, word):
        return _call("primality", str(n), word)

    def test_the_bound_is_the_published_number(self):
        self.assertEqual(number_theory.SORENSON_WEBSTER_PSI13, self.PSI13)
        self.assertEqual(number_theory.SORENSON_WEBSTER_BASES, (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41))

    def test_primes_below_the_bound_rest_on_a_proved_theorem(self):
        for n in (999999999999989, 10**12 + 39, 3317044064679887385961813):  # the last is the largest prime below psi_13
            with self.subTest(n=n):
                data = self._primality(n, "prime")
                self.assertEqual(data["verdict"], "NUMBER_TRUE")
                result = data["receipt"]["result"]
                self.assertEqual((result["rests_on"], result["hypothesis"], result["bases_tested"], result["last_base"]), ("proved theorem", "none", 13, 41))
                self.assertIn("Rests on: a proved theorem.", data["answer_sentence"])
                self.assertNotIn("GRH", data["answer_sentence"])
                self.assertNotIn("Riemann", data["answer_sentence"])
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_a_prime_just_above_the_bound_rests_on_the_certified_riemann_proof(self):
        n = 3317044064679887385962123  # the least prime above psi_13
        data = self._primality(n, "prime")
        result = data["receipt"]["result"]
        self.assertEqual(result["rests_on"], "generalized Riemann hypothesis, proof reported by others")
        self.assertEqual(result["base_bound"], number_theory.miller_base_bound(n))
        self.assertIn("Rests on: the generalized Riemann hypothesis for Dirichlet L-functions, reported proved by others and not checked by MathCase.", data["answer_sentence"])
        self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_the_bound_itself_and_the_jaeschke_pseudoprime_are_composites_found_by_exact_computation(self):
        for n, base in ((self.PSI13, 43), (self.JAESCHKE, 23), (self.PSI13 - 2, 2)):
            with self.subTest(n=n):
                data = self._primality(n, "composite")
                self.assertEqual(data["verdict"], "NUMBER_TRUE")
                result = data["receipt"]["result"]
                self.assertEqual((result["expected"], result["witness"], result["rests_on"]), ("composite", base, "exact computation"))
                self.assertIn("Rests on: exact computation.", data["answer_sentence"])
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_every_rests_on_value_is_one_of_the_four(self):
        values = {
            number_theory.primality_evidence(n)["rests_on"] for n in (10**12 + 39, 10**12 + 1, 2**127 - 1, 2**128 + 1)
        } | {number_theory.mersenne_evidence(127)["rests_on"], number_theory.prime_count_evidence(1000)["rests_on"],
             number_theory.prime_count_evidence(10**20)["rests_on"], number_theory.prime_count_evidence(10**30)["rests_on"]}
        self.assertEqual(values, {"exact computation", "proved theorem", "generalized Riemann hypothesis, proof reported by others",
                                  "Riemann hypothesis, proof reported by others"})
        self.assertTrue(values <= set(number_theory.RESTS_ON))

    def test_receipts_saved_before_the_field_existed_still_replay_byte_for_byte(self):
        from pathlib import Path
        from mathcase.connect import concrete_math

        saved = json.loads((Path(__file__).parent / "fixtures" / "receipts_before_rests_on.json").read_text(encoding="utf-8"))
        self.assertEqual(len(saved), 13)
        for name, receipt in saved.items():
            with self.subTest(name=name):
                self.assertNotIn("rests_on", json.dumps(receipt))
                replay = number_theory.replay if receipt["schema"] == number_theory.SCHEMA else concrete_math.replay
                result = replay(receipt)["data"]
                self.assertEqual(result["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(result["receipt"]["receipt_sha256"], receipt["receipt_sha256"])

    def test_a_new_digit_string_receipt_is_a_different_receipt_from_the_saved_one(self):
        from pathlib import Path
        from mathcase.connect import concrete_math

        saved = json.loads((Path(__file__).parent / "fixtures" / "receipts_before_rests_on.json").read_text(encoding="utf-8"))
        old = saved["v1_is_prime_above_1e12"]
        self.assertEqual(old["schema"], "mathcase-bounded-concrete-math-v1")
        new = concrete_math.check({"operation": "is_prime", "arguments": {"n": 10**12 + 39}, "expected": None})["data"]["receipt"]
        self.assertEqual(new["schema"], "mathcase-bounded-concrete-math-v2")
        self.assertEqual(new["evidence"]["rests_on"], "proved theorem")
        self.assertNotEqual(new["receipt_sha256"], old["receipt_sha256"])
        # Numbers up to 10^12 keep their v1 receipts, with no evidence.
        small = concrete_math.check({"operation": "is_prime", "arguments": {"n": 97}, "expected": None})["data"]["receipt"]
        self.assertEqual(small["schema"], "mathcase-bounded-concrete-math-v1")
        self.assertNotIn("evidence", small)
        with self.assertRaises(projection.ConnectRefusal):
            concrete_math.replay({**small, "schema": "mathcase-bounded-concrete-math-v2"})

    def test_an_edited_rests_on_does_not_replay(self):
        data = self._primality(10**12 + 39, "prime")
        packet = data["receipt"]
        forged = {**packet, "result": {**packet["result"], "rests_on": "exact computation"}}
        with self.assertRaises(Exception):
            catalog.replay(forged)

ROBIN_FAILS = (3, 4, 5, 6, 8, 9, 10, 12, 16, 18, 20, 24, 30, 36, 48, 60, 72, 84, 120, 180, 240, 360, 720, 840, 2520, 5040)


def _sigma_by_division(n: int) -> int:
    return sum(d + n // d if d * d != n else d for d in range(1, math.isqrt(n) + 1) if n % d == 0)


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
        self.assertTrue(above.endswith("It holds for every number above 5040 if the Riemann hypothesis holds, and only then (Robin 1984). Reported by others, not checked by MathCase: the Lean release of November 20, 2026 (Levent Alpöge, working with Claude) includes that hypothesis, and the Lean FRO and the Mathlib Initiative published a joint statement on November 21, 2026 that its formal statement and Lean proof are correct; the announcement, the joint statement and the verification page do not mention peer review (see riemann-source-audit-v1)."))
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

    def test_receipts_saved_before_the_robin_and_idoneal_kinds_still_replay_byte_for_byte(self):
        pinned = (
            ("primality", "97", "prime", "ad8fa9d04420efacd9d506eb1bb5b9ff023e531ce6e5e3e45a9f0665160306b8"),
            ("gcd", "12,18", "6", "869c0dfd3e67dba8ab0ea37f193f7bb4caecce3bc64fb11e2ecf9fb3f5aea1b0"),
            ("factorial", "10", "3628800", "60cb5d4be1f50ce85954e78b4a6134239005c7ec4c1418294ce3924287a78152"),
        )
        for kind, problem, answer, digest in pinned:
            self.assertEqual(_call(kind, problem, answer)["receipt"]["receipt_sha256"], digest)



OLD_HYPOTHESIS = (
    "generalized Riemann hypothesis for Dirichlet L-functions only (not Dedekind or Hecke L-functions), proved "
    "(Bach 1990, Math. Comp. 55, 355-380, Theorem 2, is the published step from it to this test)"
)
NEW_HYPOTHESIS = (
    "generalized Riemann hypothesis for Dirichlet L-functions only (not Dedekind or Hecke L-functions); a Lean proof "
    "is reported by others and was not checked by MathCase (Bach 1990, Math. Comp. 55, 355-380, Theorem 2, is the "
    "published step from it to this test, not replayed by MathCase)"
)
OLD_NEEDS = (
    "the Riemann hypothesis, proved (certified November 21, 2026; comparator "
    "leanprover-community/riemann-hypothesis@0df13c60, pinned in riemann-source-audit-v1)"
)
NEW_NEEDS = (
    "the Riemann hypothesis (a Lean proof is reported by others and was not checked by MathCase; "
    "see riemann-source-audit-v1)"
)
OLD_RESTS = "certified Riemann proof"
GRH_RESTS = "generalized Riemann hypothesis, proof reported by others"
RH_RESTS = "Riemann hypothesis, proof reported by others"
# Every place "proved" or "certified" may still appear: someone else is named as saying it, or it is about a theorem
# that does not rest on the Riemann hypothesis.
ATTRIBUTED = (
    "reported proved by others and not checked by MathCase",
        "Not yet proved in Lean",
)


def _sealed(receipt: dict) -> dict:
    """The receipt with its digest recomputed, as someone editing it would."""
    core = {key: item for key, item in receipt.items() if key != "receipt_sha256"}
    raw = json.dumps(core, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {**core, "receipt_sha256": hashlib.sha256(raw).hexdigest()}


def _new_receipts() -> dict[str, dict]:
    """Receipts that rest on the Riemann hypothesis, from both engines."""
    prime = str(2**127 - 1)
    limit = "1" + "0" * 30

    def typed(kind, problem, answer):
        return number_theory.check_number_theory(kind, problem, answer)["data"]["receipt"]

    def concrete(operation, arguments):
        return concrete_math.check({"operation": operation, "arguments": arguments, "expected": None})["data"]["receipt"]

    return {
        "typed primality": typed("primality", prime, "prime"),
        "typed prime count": typed("prime_count", "10^30", "1"),
        "is_prime": concrete("is_prime", {"n": prime}),
        "is_composite": concrete("is_composite", {"n": prime}),
        "prime_count": concrete("prime_count", {"limit": limit, "inclusive": True}),
    }


def _replay(receipt: dict) -> dict:
    replay = number_theory.replay if receipt["schema"] == number_theory.SCHEMA else concrete_math.replay
    return replay(receipt)["data"]


class ReceiptWordingTests(unittest.TestCase):
    def test_receipts_saved_with_the_earlier_wording_still_replay(self):
        saved = json.loads((Path(__file__).parent / "fixtures" / "receipts_before_attribution.json").read_text(encoding="utf-8"))
        self.assertEqual(len(saved), 10)
        for name, receipt in saved.items():
            with self.subTest(name=name):
                result = _replay(receipt)
                self.assertEqual(result["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(result["receipt"], receipt)

    def test_new_receipts_carry_the_attributed_wording_and_replay(self):
        for name, receipt in _new_receipts().items():
            with self.subTest(name=name):
                evidence = receipt["result"] if receipt["schema"] == number_theory.SCHEMA else receipt["evidence"]
                if "count" in name:
                    self.assertEqual(evidence["ledger"]["needs"], NEW_NEEDS)
                    self.assertEqual(evidence["rests_on"], RH_RESTS)
                else:
                    self.assertEqual(evidence["hypothesis"], NEW_HYPOTHESIS)
                    self.assertEqual(evidence["rests_on"], GRH_RESTS)
                self.assertEqual(_replay(receipt)["verdict"], "RECEIPT_VERIFIED")
                # The earlier wording was not left behind in any cached value.
                self.assertNotIn(OLD_RESTS, json.dumps(receipt))

    def test_a_mix_of_earlier_and_new_wording_does_not_replay(self):
        for name, receipt in _new_receipts().items():
            key = "result" if receipt["schema"] == number_theory.SCHEMA else "evidence"
            counting = "count" in name
            texts = (OLD_NEEDS, NEW_NEEDS) if counting else (OLD_HYPOTHESIS, NEW_HYPOTHESIS)
            rests = (OLD_RESTS, RH_RESTS if counting else GRH_RESTS, GRH_RESTS if counting else RH_RESTS, None)
            for text in texts:
                for rest in rests:
                    consistent = (text == texts[0] and rest in (OLD_RESTS, None)) or (text == texts[1] and rest == rests[1])
                    if consistent:
                        continue
                    evidence = json.loads(json.dumps(receipt[key]))
                    if counting:
                        evidence["ledger"]["needs"] = text
                    else:
                        evidence["hypothesis"] = text
                    if rest is None:
                        del evidence["rests_on"]
                    else:
                        evidence["rests_on"] = rest
                    with self.subTest(name=name, text=text[-30:], rests_on=rest):
                        with self.assertRaises(projection.ConnectRefusal):
                            _replay(_sealed({**receipt, key: evidence}))

    def test_nothing_new_says_proved_or_certified_in_mathcases_own_voice(self):
        results = []
        for question in ("Is 2^127 - 1 + 0 prime?", "How many primes are below a googol?"):
            results.append(fraction_server.mathcase_plain_question(question))
        results.append(fraction_server.mathcase_check_math("primality", str(2**127 - 1), "prime"))
        results.append(fraction_server.mathcase_check_math("prime_count", "10^30", "1"))
        results += [catalog.replay(result["data"]["receipt"]) for result in list(results)]
        shown = [json.dumps(result["data"], ensure_ascii=False) + render_printout(result) for result in results]
        shown += [json.dumps(receipt, ensure_ascii=False) for receipt in _new_receipts().values()]
        for index, text in enumerate(shown):
            for phrase in ATTRIBUTED:
                text = text.replace(phrase, "")
            with self.subTest(index=index):
                self.assertNotRegex(text, r"\b(?:proved|certified)\b")

    def test_record_method_text_reads_the_new_stored_value(self):
        for stored in (OLD_RESTS, RH_RESTS):
            self.assertEqual(
                records.method_text("prime_count", "10^30", "1", {"rests_on": stored}),
                "prime count bounds resting on the Riemann hypothesis, reported proved by others and not checked by MathCase",
            )

    def test_the_board_maps_every_stored_rests_on_value_to_a_state(self):
        source = (Path(__file__).resolve().parents[1] / "visitor" / "workbench.js").read_text(encoding="utf-8")
        table = source.split("const restsOnStates = {", 1)[1].split("};", 1)[0]
        states = dict(re.findall(r'"([^"]+)": "([^"]+)"', table))
        for value in number_theory.RESTS_ON:
            self.assertIn(value, states)
        for value in (OLD_RESTS, GRH_RESTS, RH_RESTS):
            self.assertEqual(states.get(value), "cited")

_FIXTURES = ("receipts_before_rests_on.json", "receipts_before_attribution.json")


def _saved_receipts() -> dict[str, dict]:
    folder = Path(__file__).parent / "fixtures"
    return {f"{name}:{key}": receipt for name in _FIXTURES
            for key, receipt in json.loads((folder / name).read_text(encoding="utf-8")).items()}


class PublicReplayTests(unittest.TestCase):
    """The replay a person reaches: catalog.replay and the mathcase_replay tool, not the module functions."""

    def _verified(self, receipt: dict) -> None:
        for replay in (catalog.replay, fraction_server.mathcase_replay):
            result = replay(json.loads(json.dumps(receipt)))
            self.assertEqual(result.get("data", {}).get("verdict"), "RECEIPT_VERIFIED", result.get("code"))
            self.assertEqual(result["data"]["receipt"], receipt)

    def test_every_saved_receipt_replays_publicly(self):
        saved = _saved_receipts()
        self.assertEqual(len(saved), 23)
        for name, receipt in saved.items():
            with self.subTest(name=name):
                self._verified(receipt)

    def test_fresh_receipts_replay_publicly(self):
        fresh = _new_receipts()
        for question in ("Is 2^127 - 1 + 0 prime?", "How many primes are below a googol?"):
            fresh[question] = fraction_server.mathcase_plain_question(question)["data"]["receipt"]
        fresh["decimal arguments"] = concrete_math.check(
            {"operation": "mean", "arguments": {"values": ["0.5", "1.25"]}, "expected": None})["data"]["receipt"]
        for name, receipt in fresh.items():
            with self.subTest(name=name):
                self._verified(receipt)

    def test_forged_receipts_are_rejected_publicly(self):
        forged = {}
        for name, receipt in _new_receipts().items():
            key = "result" if receipt["schema"] == number_theory.SCHEMA else "evidence"
            counting = "count" in name
            own = RH_RESTS if counting else GRH_RESTS
            old, new = (OLD_NEEDS, NEW_NEEDS) if counting else (OLD_HYPOTHESIS, NEW_HYPOTHESIS)
            # Earlier text with no rests_on is not listed: that is what an older receipt looks like.
            for text, rest in ((old, own), (new, OLD_RESTS), (new, None), (old, GRH_RESTS if counting else RH_RESTS)):
                evidence = json.loads(json.dumps(receipt[key]))
                if counting:
                    evidence["ledger"]["needs"] = text
                else:
                    evidence["hypothesis"] = text
                if rest is None:
                    del evidence["rests_on"]
                else:
                    evidence["rests_on"] = rest
                forged[f"{name}:{text[-20:]}:{rest}"] = _sealed({**receipt, key: evidence})
        for name, receipt in _saved_receipts().items():
            if receipt["schema"] != number_theory.SCHEMA and "evidence" in receipt:
                forged[f"{name}:result"] = _sealed({**receipt, "result": "forged"})
        for name, receipt in forged.items():
            with self.subTest(name=name):
                with self.assertRaises(projection.ConnectRefusal) as refused:
                    catalog.replay(receipt)
                self.assertEqual(refused.exception.code, "REPLAY_MISMATCH" if receipt["schema"] != number_theory.SCHEMA else "NUMBER_RECEIPT_MISMATCH")
                self.assertIn("code", fraction_server.mathcase_replay(receipt))
                self.assertNotIn("data", fraction_server.mathcase_replay(receipt))

if __name__ == "__main__":
    unittest.main()

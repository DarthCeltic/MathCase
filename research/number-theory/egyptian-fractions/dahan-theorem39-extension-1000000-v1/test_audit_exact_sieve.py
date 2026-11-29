"""Controls for the exact-sieve audit and witness validation boundary."""

from math import isqrt
import unittest

from audit_exact_sieve import primes_one_mod_24, verify_record


ARCHIVED_ROW = {"n": 73, "a": 1, "u": 2, "s": 15, "v": 5, "c": 7, "alpha": 2}


class ArchiveControls(unittest.TestCase):
    def test_sieve_matches_trial_division(self):
        limit = 100_000
        trial_primes = [
            n for n in range(25, limit + 1, 24)
            if all(n % divisor for divisor in range(2, isqrt(n) + 1))
        ]
        self.assertEqual(list(primes_one_mod_24(limit)), trial_primes)
        self.assertEqual(len(trial_primes), 1_181)

    def test_authentic_witness_passes(self):
        verify_record(ARCHIVED_ROW, 73)

    def test_damaged_witness_fails_reconstruction(self):
        damaged = dict(ARCHIVED_ROW, alpha=3)
        with self.assertRaisesRegex(ValueError, r"^Invalid reconstruction at 73$"):
            verify_record(damaged, 73)


if __name__ == "__main__":
    unittest.main()

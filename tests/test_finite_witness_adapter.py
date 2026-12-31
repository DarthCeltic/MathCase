import copy
import hashlib
from itertools import combinations
import json
import math
import random
import unittest
from unittest.mock import patch

from mathcase.connect import catalog, finite_claims, structured_math
from mathcase.discovery.adapters import finite, oracles
from mathcase.discovery.contract import Candidate, Outcome, Proposal


def signs(rows):
    return b"\n".join(b" ".join(str(x).encode("ascii") for x in row) for row in rows)


def cover(pairs):
    return b"\n".join(f"{m} {r}".encode("ascii") for m, r in pairs)


class SignRowsTests(unittest.TestCase):
    def test_true_false_and_changed_valid_bytes(self):
        raw = b"1 1\n1 -1\n"
        spec = finite.SignRows(2, 2)
        result = finite.check_sign_rows(raw, spec)
        self.assertEqual((result.verdict, result.domain_size, result.verified_obligations),
                         ("FINITE_TRUE", 1, 1))
        self.assertEqual(result.artifact_sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(catalog.replay(result.receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        alternative = finite.check_sign_rows(b"1 -1\n-1 -1", spec)
        self.assertEqual(alternative.verdict, "FINITE_TRUE")
        self.assertNotEqual(result.artifact_sha256, alternative.artifact_sha256)
        bad = finite.check_sign_rows(b"1 1\n1 1", spec)
        self.assertEqual(bad.verdict, "FINITE_FALSE")
        self.assertEqual(bad.counterexample, {"row_indices": [0, 1], "differing_bits": 0,
                                              "signed_dot": 2, "expected_dot": 0})
        self.assertEqual(bad.verified_obligations, 0)
        self.assertEqual(catalog.replay(bad.receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_empty_pair_domain_has_no_verified_obligations(self):
        for raw, spec in ((b"", finite.SignRows(0, 3)), (b"1 -1 1", finite.SignRows(1, 3))):
            result = finite.check_sign_rows(raw, spec)
            self.assertEqual((result.verdict, result.domain_size, result.points_checked,
                              result.verified_obligations), ("FINITE_TRUE", 0, 0, 0))

    def test_malformed_and_incomplete_rows_are_refused(self):
        for raw in (b"1 1", b"1 1\n1", b"1 1\n1 0", b"1 1\r\n1 -1\r\n",
                    b"1  1\n1 -1", b"1\t1\n1 -1", b"+1 1\n1 -1",
                    b"1 1\n\n1 -1", b"1 1\n1 -1\n\n", b"\xff 1\n1 -1"):
            with self.subTest(raw=raw), self.assertRaises(finite.WitnessError):
                finite.check_sign_rows(raw, finite.SignRows(2, 2))
        for args in ((True, 2), (2, 0), (65, 2), (2, 65), (2, 2, 3)):
            with self.subTest(args=args), self.assertRaises(finite.WitnessError):
                finite.SignRows(*args)
        with self.assertRaises(finite.WitnessError):
            finite.check_sign_rows(b"1" * (finite.MAX_BYTES + 1), finite.SignRows(1, 1))

    def test_seeded_rows_against_direct_signed_sums(self):
        rng = random.Random(1729)
        for _ in range(45):
            height, width = rng.randrange(1, 6), rng.randrange(1, 8)
            target = rng.randrange(-width, width + 1)
            rows = [tuple(rng.choice((-1, 1)) for _ in range(width)) for _ in range(height)]
            expected = [(i, j, sum(rows[i][k] * rows[j][k] for k in range(width)))
                        for i, j in combinations(range(height), 2)]
            first = next(((i, j, dot) for i, j, dot in expected if dot != target), None)
            with self.subTest(rows=rows, target=target):
                result = finite.check_sign_rows(signs(rows), finite.SignRows(height, width, target))
                self.assertEqual(result.domain_size, height * (height - 1) // 2)
                self.assertEqual(result.verdict, "FINITE_TRUE" if first is None else "FINITE_FALSE")
                if first is not None:
                    i, j, dot = first
                    self.assertEqual(result.counterexample["row_indices"], [i, j])
                    self.assertEqual(result.counterexample["signed_dot"], dot)

    def test_bad_independent_dot_and_bad_receipt_are_blocked(self):
        with patch.object(finite, "_signed_dot", return_value=42):
            with self.assertRaises(finite.WitnessCheckError):
                finite.check_sign_rows(b"1 1\n1 -1", finite.SignRows(2, 2))
        original = finite_claims.check_finite

        def forged(*args):
            data = copy.deepcopy(original(*args))
            data["data"]["receipt"]["points_checked"] += 1
            return data

        with patch.object(finite_claims, "check_finite", side_effect=forged):
            with self.assertRaises(finite.WitnessCheckError):
                finite.check_sign_rows(b"1 1\n1 -1", finite.SignRows(2, 2))

    def test_checker_limit_is_not_a_false_claim(self):
        rows = [tuple(-1 if ((i * 2654435769) >> k) & 1 else 1 for k in range(32))
                for i in range(64)]
        with self.assertRaises(finite.ConnectRefusal):
            finite.check_sign_rows(signs(rows), finite.SignRows(64, 32))


class PeriodicCoverTests(unittest.TestCase):
    def test_complete_changed_complete_and_uncovered_residue(self):
        spec = finite.PeriodicCover(6)
        complete = b"2 0\n3 1\n3 3"
        with self.assertRaises(finite.WitnessError):
            finite.check_periodic_cover(complete, spec)
        complete = b"2 0\n2 1\n3 1"
        result = finite.check_periodic_cover(complete, spec)
        self.assertEqual((result.verdict, result.domain_size, result.verified_obligations),
                         ("FINITE_TRUE", 6, 6))
        self.assertIn("Each modulus divides 6", result.scope)
        changed = finite.check_periodic_cover(b"3 0\n3 1\n3 2", finite.PeriodicCover(3))
        self.assertEqual(changed.verdict, "FINITE_TRUE")
        bad = finite.check_periodic_cover(b"2 0\n3 1", spec)
        self.assertEqual((bad.verdict, bad.counterexample), ("FINITE_FALSE", {"uncovered_residue": 3}))
        self.assertEqual(catalog.replay(bad.receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_never_accepts_an_empty_or_shortened_range(self):
        for period in (0, -1, True, 100001):
            with self.subTest(period=period), self.assertRaises(finite.WitnessError):
                finite.PeriodicCover(period)
        for period in (1, 2, 3, 5, 12):
            with self.subTest(period=period), self.assertRaises(finite.WitnessError):
                finite.check_periodic_cover(b"2 0\n3 1", finite.PeriodicCover(period))
        with self.assertRaises(finite.WitnessError):
            finite.check_periodic_cover(b"99991 0\n99989 0", finite.PeriodicCover(1))

    def test_every_pair_is_validated_even_after_a_complete_row(self):
        for raw in (b"", b"1 0\n0 0", b"1 0\n2 2", b"1 0\n2 -1", b"01 0",
                    b"2 00", b"2 0\r\n", b"2 0\n\n", b"2  0", b"2,0",
                    b"100001 0", b"1 0\nx 0"):
            with self.subTest(raw=raw), self.assertRaises(finite.WitnessError):
                finite.check_periodic_cover(raw, finite.PeriodicCover(1))

    def test_seeded_covers_against_direct_residues(self):
        rng = random.Random(2718)
        for _ in range(45):
            moduli = [rng.randrange(1, 7) for _ in range(rng.randrange(1, 6))]
            pairs = [(m, rng.randrange(m)) for m in moduli]
            period = 1
            for m in moduli:
                period = period * m // math.gcd(period, m)
            uncovered = [n for n in range(period) if all(n % m != r for m, r in pairs)]
            with self.subTest(pairs=pairs):
                result = finite.check_periodic_cover(cover(pairs), finite.PeriodicCover(period))
                self.assertEqual(result.domain_size, period)
                self.assertEqual(result.verdict, "FINITE_FALSE" if uncovered else "FINITE_TRUE")
                self.assertEqual(result.counterexample,
                                 {"uncovered_residue": uncovered[0]} if uncovered else None)

    def test_independent_lcm_disagreement_and_replay_failure(self):
        with patch.object(finite, "_factor_lcm", return_value=9):
            with self.assertRaises(finite.WitnessCheckError):
                finite.check_periodic_cover(b"2 0\n2 1", finite.PeriodicCover(2))
        with patch.object(catalog, "replay", return_value={"data": {"verdict": "OTHER"}}):
            with self.assertRaises(finite.WitnessCheckError):
                finite.check_periodic_cover(b"2 0\n2 1", finite.PeriodicCover(2))


class ConsumerTests(unittest.TestCase):
    def test_approval_binds_bytes_and_claim_and_never_silently_reuses_it(self):
        raw = b"2 0\n2 1"
        spec = finite.PeriodicCover(2)
        approval = finite.ArtifactApproval(hashlib.sha256(raw).hexdigest(), spec)
        self.assertEqual(finite.check_approved_witness(raw, spec, approval).verdict, "FINITE_TRUE")
        for changed, changed_spec in ((raw + b"\n", spec), (b"1 0", finite.PeriodicCover(1)),
                                      (raw, finite.SignRows(2, 2))):
            with self.subTest(changed=changed), self.assertRaises(finite.WitnessError):
                finite.check_approved_witness(changed, changed_spec, approval)

    def test_consumer_distinguishes_false_invalid_blocked_and_vacuous(self):
        oracle = oracles.finite_witness_oracle(
            problem_id="synthetic", spec=finite.SignRows(2, 2),
            good=("1 1\n1 -1",), bad=("1 1\n1 1",))

        def evaluate(body, problem="synthetic"):
            return oracle.evaluate(Candidate(problem, body, "test", 1))

        self.assertIsNotNone(oracle.parse(Proposal("test", 1, 0.0, 0, "1 1\n1 -1")))
        self.assertIsNone(oracle.parse(Proposal("test", 1, 0.0, 0, "1 1")))
        self.assertEqual(evaluate("1 1\n1 -1").outcome, Outcome.PASS_CANDIDATE)
        bad = evaluate("1 1\n1 1")
        self.assertEqual(bad.outcome, Outcome.FAIL)
        self.assertIn("counterexample", bad.failures[0])
        self.assertEqual(json.loads(bad.private)["counterexample"]["row_indices"], [0, 1])
        self.assertEqual(json.loads(bad.private)["verdict"], "FINITE_FALSE")
        self.assertEqual(evaluate("1 1").outcome, Outcome.INVALID)
        self.assertEqual(evaluate("1 1\n1 -1", "other").outcome, Outcome.INVALID)
        with patch.object(finite, "_signed_dot", return_value=99):
            self.assertEqual(evaluate("1 1\n1 -1").outcome, Outcome.BLOCKED_ENVIRONMENT)
        empty = oracles.finite_witness_oracle(problem_id="empty", spec=finite.SignRows(1, 1),
                                              good=(), bad=())
        result = empty.evaluate(Candidate("empty", "1", "test", 1))
        self.assertEqual(result.outcome, Outcome.INVALID)
        self.assertEqual(json.loads(result.private)["verified_obligations"], 0)

    def test_receipt_is_a_copy_and_forgery_does_not_replay(self):
        result = finite.check_periodic_cover(b"2 0\n2 1", finite.PeriodicCover(2))
        forged = result.receipt
        forged["verdict"] = "FINITE_FALSE"
        self.assertEqual(result.receipt["verdict"], "FINITE_TRUE")
        with self.assertRaises(finite.ConnectRefusal):
            catalog.replay(forged)

    def test_existing_typed_route_remains_replayable(self):
        data = structured_math.check_math("finite_claim", "n in range(3)", "n < 2")["data"]
        self.assertEqual(data["verdict"], "FINITE_FALSE")
        self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")


if __name__ == "__main__":
    unittest.main()

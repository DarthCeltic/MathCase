"""Independent checks for the small colouring problems."""
import random
import unittest
from itertools import combinations

from mathcase.discovery.contract import Candidate, Outcome, Proposal
from mathcase.discovery.problems import gridrect, sumfree


def evaluate(oracle, body):
    return oracle.evaluate(Candidate(oracle.problem_id, body, "test", 1))


def sum_partition_exists(n, k):
    # Add each integer to a colour's set. A new sum can only be the largest
    # element of the triple, so check membership against the earlier sets.
    sets = [set() for _ in range(k)]

    def extend(z):
        if z > n:
            return True
        for members in sets:
            if any(z - x in members for x in range(1, z // 2 + 1)
                   if x in members or x == z - x):
                continue
            # Equal addends are allowed, so test z/2 separately.
            if z % 2 == 0 and z // 2 in members:
                continue
            members.add(z)
            found = extend(z + 1)
            members.remove(z)
            if found:
                return True
            if not members:
                break
        return False

    return extend(1)


def grid_exists(n):
    # Row order does not affect rectangles. Identical rows already contain
    # a rectangle for these sizes, so enumerate distinct row masks.
    mask = (1 << n) - 1
    rows = range(1 << n)

    def compatible(a, b):
        return (a & b).bit_count() < 2 and ((~a & ~b) & mask).bit_count() < 2

    for choice in combinations(rows, n):
        if all(compatible(a, b) for a, b in combinations(choice, 2)):
            return True
    return False


class SumTests(unittest.TestCase):
    def test_controls_and_search(self):
        oracle = sumfree.SumFree(13, 3)
        good = oracle.known_good()
        self.assertEqual(len(set(good)), 2)
        for body in good:
            self.assertEqual(evaluate(oracle, body).outcome, Outcome.PASS_CANDIDATE)
        bad = oracle.known_bad()
        self.assertEqual(len(set(bad)), 3)
        for body in bad:
            self.assertEqual(evaluate(oracle, body).outcome, Outcome.FAIL)
        self.assertTrue(sum_partition_exists(13, 3))
        self.assertFalse(sum_partition_exists(14, 3))

    def test_methods_and_scores(self):
        rng = random.Random(21)
        for n in range(3, 15):
            for _ in range(30):
                body = "".join(str(rng.randrange(3)) for _ in range(n))
                colours = tuple(map(int, body))
                bad = sum(colours[x - 1] == colours[y - 1] == colours[x + y - 1]
                          for x in range(1, n + 1) for y in range(x, n + 1)
                          if x + y <= n)
                first = sumfree.count_direct(colours)
                self.assertEqual(first, sumfree.count_pairs(colours))
                self.assertEqual(first[0], bad)
                verdict = evaluate(sumfree.SumFree(n, 3), body)
                self.assertAlmostEqual(verdict.score, 1 - bad / first[1])
                self.assertEqual(verdict.outcome, Outcome.FAIL if bad else Outcome.PASS_CANDIDATE)

    def test_bad_input_and_limits(self):
        oracle = sumfree.SumFree()
        self.assertIsNone(oracle.parse(Proposal("p", 1, 0, 0, "012")))
        self.assertEqual(evaluate(oracle, "?").outcome, Outcome.FAIL)
        for n, k in ((2, 3), (15, 3), (13, 0), (13, 4), (True, 3)):
            with self.assertRaises(ValueError):
                sumfree.SumFree(n, k)


class GridTests(unittest.TestCase):
    def test_controls_and_search(self):
        oracle = gridrect.GridRect(4, 2)
        good = oracle.known_good()
        self.assertEqual(len(set(good)), 2)
        for body in good:
            self.assertEqual(evaluate(oracle, body).outcome, Outcome.PASS_CANDIDATE)
        bad = oracle.known_bad()
        self.assertEqual(len(set(bad)), 3)
        for body in bad:
            self.assertEqual(evaluate(oracle, body).outcome, Outcome.FAIL)
        self.assertTrue(grid_exists(4))
        self.assertFalse(grid_exists(5))

    def test_methods_and_scores(self):
        rng = random.Random(31)
        for n in range(3, 6):
            for _ in range(40):
                rows = tuple(tuple(rng.randrange(2) for _ in range(n)) for _ in range(n))
                body = "\n".join("".join(map(str, row)) for row in rows)
                bad, total = gridrect.count_corners(rows)
                self.assertEqual((bad, total), gridrect.count_rows(rows, 2))
                verdict = evaluate(gridrect.GridRect(n, 2), body)
                self.assertAlmostEqual(verdict.score, 1 - bad / total)
                self.assertEqual(verdict.outcome, Outcome.FAIL if bad else Outcome.PASS_CANDIDATE)

    def test_bad_input_and_limits(self):
        oracle = gridrect.GridRect()
        self.assertIsNone(oracle.parse(Proposal("p", 1, 0, 0, "0000\n0000")))
        self.assertEqual(evaluate(oracle, "?").outcome, Outcome.FAIL)
        for n, c in ((2, 2), (6, 2), (4, 0), (4, 3), (True, 2)):
            with self.assertRaises(ValueError):
                gridrect.GridRect(n, c)

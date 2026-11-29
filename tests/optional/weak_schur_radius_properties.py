"""Compare MathCase's bounded repair search with exhaustive tiny cases."""
import itertools
import sys
import unittest
from pathlib import Path

from hypothesis import example, given, settings
from hypothesis import strategies as st

CASE_DIR = Path(__file__).resolve().parents[2] / "research/frontier-2026-11/weak-schur-5"
sys.path.insert(0, str(CASE_DIR))

from search_radius import try_color


def valid_coloring(colors):
    return all(
        not (colors[a - 1] == colors[b - 1] == colors[a + b - 1])
        for a in range(1, len(colors))
        for b in range(a + 1, len(colors) - a + 1)
    )


class RadiusSearchProperties(unittest.TestCase):
    @given(
        old=st.lists(st.integers(1, 2), min_size=1, max_size=7),
        append=st.integers(1, 2),
        radius=st.integers(0, 7),
    )
    @example(old=[1, 1], append=1, radius=0)
    @example(old=[1, 1], append=1, radius=1)
    @example(old=[1], append=1, radius=0)
    @settings(max_examples=150, derandomize=True, database=None, deadline=None)
    def test_matches_exhaustive_repair_question(self, old, append, radius):
        exists = any(
            valid_coloring((*candidate, append))
            for candidate in itertools.product((1, 2), repeat=len(old))
            if sum(a != b for a, b in zip(old, candidate)) <= radius
        )
        result = try_color([0, *old], append, radius, cap=10_000, palette=2)
        expected = "SAT" if exists else "UNSAT_WITHIN_RADIUS"
        self.assertEqual(result["status"], expected, (old, append, radius, result))
        if exists:
            candidate = result["candidate"]
            self.assertEqual(len(candidate), len(old) + 1)
            self.assertEqual(candidate[-1], append)
            self.assertTrue(valid_coloring(candidate))
            self.assertLessEqual(
                sum(a != b for a, b in zip(old, candidate[:-1])), radius
            )


if __name__ == "__main__":
    unittest.main()

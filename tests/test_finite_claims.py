import copy
import json
import time
import unittest

from mathcase.connect import catalog, finite_claims, fraction_server, projection

EULER = "(n*n + n + 41) % 2 == 1"
PRIME_AT_EVERY_N = "len([d for d in range(1, n*n + n + 42) if (n*n + n + 41) % d == 0]) == 2"
# Every map of four points to itself with no fixed point and every point hit
# is claimed to be one 4-cycle.  (2 1 4 3) is a pair of 2-cycles instead.
DIGRAPH = (
    "implies(all([f[i] != i for i in range(4)]) and set(f) == set(range(4)), "
    "set([0, f[0], f[f[0]], f[f[f[0]]]]) == set(range(4)))"
)


def refusal_code(problem, claim, kind="finite_claim"):
    try:
        finite_claims.check_finite(kind, problem, claim)
    except projection.ConnectRefusal as exc:
        return exc.code
    return None


class FiniteClaimTests(unittest.TestCase):
    def test_a_claim_that_holds_everywhere_says_how_many_points_and_nothing_more(self):
        data = finite_claims.check_finite("finite_claim", "n in range(0, 40)", EULER)["data"]
        self.assertEqual(data["verdict"], "FINITE_TRUE")
        self.assertEqual((data["receipt"]["domain_points"], data["receipt"]["points_checked"]), (40, 40))
        self.assertIn("held at all 40 points", data["answer_sentence"])
        self.assertIn("nothing outside it", data["not_checked"])
        self.assertEqual(data["limits"]["domain_points"], 100_000)

    def test_a_false_claim_names_the_first_failing_point(self):
        data = finite_claims.check_finite("finite_claim", "n in range(0, 41)", PRIME_AT_EVERY_N)["data"]
        self.assertEqual(data["verdict"], "FINITE_FALSE")
        self.assertEqual(data["receipt"]["result"]["counterexample"], {"n": 40})
        self.assertEqual(data["receipt"]["points_checked"], 41)
        self.assertIn("n = 40", data["answer_sentence"])

    def test_the_four_point_digraph_claim_fails_where_the_reader_said_it_would(self):
        data = finite_claims.check_finite("finite_claim", "f in product(range(4), repeat=4)", DIGRAPH)["data"]
        self.assertEqual(data["verdict"], "FINITE_FALSE")
        # The first failing map pairs the points: 0 <-> 1 and 2 <-> 3.
        self.assertEqual(data["receipt"]["result"]["counterexample"], {"f": [1, 0, 3, 2]})
        self.assertEqual(data["receipt"]["domain_points"], 256)

    def test_sets_tuples_and_comprehensions_are_supported_and_deterministic(self):
        problem = "s in subsets(range(5)); t in subsets(range(5))"
        claim = "len(s | t) + len(s & t) == len(s) + len(t)"
        first = finite_claims.check_finite("finite_claim", problem, claim)["data"]
        second = finite_claims.check_finite("finite_claim", problem, claim)["data"]
        self.assertEqual(first["verdict"], "FINITE_TRUE")
        self.assertEqual(first["receipt"]["domain_points"], 32 * 32)
        self.assertEqual(first["receipt"], second["receipt"])
        pairs = finite_claims.check_finite("finite_claim", "p in combinations(range(6), 2)", "p[0] < p[1] and gcd(p[0], p[1]) >= 0")
        self.assertEqual(pairs["data"]["receipt"]["domain_points"], 15)

    def test_a_domain_over_the_limit_is_refused_not_sampled(self):
        self.assertEqual(refusal_code("x in range(0, 1000); y in range(0, 1000)", "x + y >= 0"), "FINITE_DOMAIN_TOO_LARGE")
        self.assertEqual(refusal_code("n in range(0, 1000000)", "n >= 0"), "FINITE_COLLECTION_LIMIT")
        at_limit = finite_claims.check_finite("finite_claim", "x in range(0, 100); y in range(0, 100)", "x >= 0")["data"]
        self.assertEqual(at_limit["receipt"]["domain_points"], 10_000)

    def test_work_is_bounded_and_refused_quickly(self):
        started = time.monotonic()
        self.assertEqual(
            refusal_code("n in range(0, 50000)", "sum([k for k in range(60)]) == 1770"), "FINITE_WORK_EXCEEDED",
        )
        self.assertLess(time.monotonic() - started, 20)

    def test_building_or_walking_a_collection_is_charged_per_element_and_refused_quickly(self):
        for claim in (
            "len(subsets(range(16))) > 0",
            "sum(range(100000)) > 0",
            "len(sorted(range(100000))) > 0",
            "len(set(range(100000))) > 0",
            "len(tuple(range(100000))) > 0",
            "len(product(range(300), range(300))) > 0",
            "len(permutations(range(8))) > 0",
            "x in range(0, 100000)",
        ):
            with self.subTest(claim=claim):
                started = time.monotonic()
                self.assertEqual(refusal_code("x in range(0, 100)", claim), "FINITE_WORK_EXCEEDED")
                self.assertLess(time.monotonic() - started, 1.5)

    def test_a_whole_number_is_never_above_or_below_a_tuple(self):
        for claim in ("x < (0,)", "(x,) > 100", "(0,) >= x", "(x, 1) <= 7", "min([1, (2,)]) == 1", "max([(1,), 2]) == 2",
                      "sorted([(1,), 2]) == ((1,), 2)", "sorted([x, (x,)]) == ((x,), x)", "(1, x) < (1, (2,))"):
            with self.subTest(claim=claim):
                self.assertEqual(refusal_code("x in range(0, 5)", claim), "FINITE_TYPE_ERROR")

    def test_tuples_and_integers_are_still_ordered_like_python_does_among_their_own_kind(self):
        data = finite_claims.check_finite(
            "finite_claim", "x in range(0, 5)",
            "(1, 2) < (1, 3) and (1,) < (1, 0) and (x,) < (x + 1,) and True <= 1 and min([(2, 1), (1, 9)]) == (1, 9) and sorted([3, 1, 2]) == (1, 2, 3)",
        )["data"]
        self.assertEqual(data["verdict"], "FINITE_TRUE")

    def test_anything_outside_the_small_language_is_refused(self):
        cases = {
            "n.__class__": "FINITE_UNSUPPORTED",
            "open(1)": "FINITE_UNSUPPORTED",
            "__import__('os')": "FINITE_UNSUPPORTED",
            "(lambda: 1)() == 1": "FINITE_UNSUPPORTED",
            "n / 2 == 1": "FINITE_UNSUPPORTED",
            "'a' == 'a'": "FINITE_UNSUPPORTED",
            "1.5 > n": "FINITE_UNSUPPORTED",
            "n": "FINITE_NOT_BOOLEAN",
            "m > 0": "FINITE_NAME_UNKNOWN",
            "n // 0 == 1": "FINITE_ARITHMETIC_LIMIT",
            "2 ** (2 ** 20) > 0": "FINITE_ARITHMETIC_LIMIT",
            "n +": "FINITE_SYNTAX",
            "(" * 220 + "n" + ")" * 220 + " == 0": "FINITE_SYNTAX",
        }
        for claim, code in cases.items():
            with self.subTest(claim=claim[:40]):
                self.assertEqual(refusal_code("n in range(3)", claim), code)
        for problem in ("", "n range(3)", "n in range(3); n in range(4)", "range in range(3)", "a in range(2); b in range(2); c in range(2); d in range(2); e in range(2)"):
            with self.subTest(problem=problem):
                self.assertEqual(refusal_code(problem, "True"), "FINITE_INPUT_INVALID")

    def test_the_receipt_replays_and_a_changed_field_is_refused(self):
        receipt = finite_claims.check_finite("finite_claim", "n in range(0, 41)", PRIME_AT_EVERY_N)["data"]["receipt"]
        self.assertEqual(finite_claims.replay(copy.deepcopy(receipt))["data"]["verdict"], "RECEIPT_VERIFIED")
        for field, value in (
            ("verdict", "FINITE_TRUE"), ("points_checked", 40), ("answer", "n >= 0"), ("domain_sizes", [40]),
            ("receipt_sha256", "0" * 64), ("limits", {"domain_points": 10**9}),
        ):
            with self.subTest(field=field):
                changed = copy.deepcopy(receipt)
                changed[field] = value
                with self.assertRaises(projection.ConnectRefusal) as caught:
                    finite_claims.replay(changed)
                self.assertEqual(caught.exception.code, "FINITE_RECEIPT_MISMATCH")

    def test_it_runs_through_the_structured_door_and_the_shared_replay(self):
        result = fraction_server.mathcase_check_math("finite_claim", "n in range(0, 40)", EULER)
        data = result["data"]
        self.assertEqual(data["verdict"], "FINITE_TRUE")
        replayed = catalog.replay(json.loads(json.dumps(data["receipt"])))
        self.assertEqual(replayed["data"]["verdict"], "RECEIPT_VERIFIED")


if __name__ == "__main__":
    unittest.main()

"""No printout line may say "checked" without saying what the verdict rests on."""

from __future__ import annotations

import hashlib
import unittest

from mathcase.connect import fraction_server, number_theory
from mathcase.connect.answer_printout import render_printout

M127 = str(2**127 - 1)
WHOLE_NUMBER_SCOPE = (
    "Only this exact formal whole-number statement was checked; no English meaning, floating-point approximation, "
    "or unrestricted theorem was inferred."
)
CITED_LINE = (
    "Checked with exact arithmetic, resting on a cited result named in the answer. "
    "MathCase did not check that result itself. Not yet proved in Lean."
)
GENERALIZED_LINE = (
    "Checked with exact arithmetic, resting on the generalized Riemann hypothesis for Dirichlet L-functions. "
    "MathCase did not check that hypothesis. Not yet proved in Lean."
)
IDONEAL_LINE = (
    "Checked with exact arithmetic, resting on a cited result (Kani 2011, Remark 35(b): n is idoneal exactly when it "
    "is not ab + bc + ca with 0 < a < b < c). MathCase did not check that result itself. Not yet proved in Lean."
)
RH_REST = "Rests on: the Riemann hypothesis, reported proved by others and not checked by MathCase."
GRH_REST = "Rests on: the generalized Riemann hypothesis for Dirichlet L-functions, which MathCase has not checked."
THEOREM_REST = "Rests on: a proved theorem."
COMPUTED = "Computed; no claimed value was compared. "


def _line(printout: str, label: str) -> str:
    return next(line for line in printout.splitlines() if line.startswith(f"**{label}:** "))[len(label) + 6:]


def _case(operation: str, arguments: dict, expected=None) -> dict:
    return fraction_server.mathcase_check_case(
        "bounded-concrete-math", {"operation": operation, "arguments": arguments, "expected": expected})


def _basis(sentence: str) -> str:
    return sentence[sentence.index("MathCase did not count them."):]


class WholeNumberCheckTests(unittest.TestCase):
    def test_a_false_prime_count_above_the_exact_limit_names_what_it_rests_on(self):
        for limit, rest in (("10^12", THEOREM_REST), ("10^27", RH_REST), ("10^30", RH_REST)):
            with self.subTest(limit=limit):
                result = fraction_server.mathcase_check_math("prime_count", limit, "0")
                plain = fraction_server.mathcase_plain_question(f"How many primes are below {limit}?")
                answer = result["data"]["answer_sentence"]
                self.assertTrue(answer.startswith(f"False — the number of primes up to {limit} is between "), answer)
                self.assertIn("0 is outside that range. " + _basis(plain["data"]["answer_sentence"]), answer)
                self.assertIn(rest, answer)
                line = f"{WHOLE_NUMBER_SCOPE} {CITED_LINE}"
                self.assertEqual(result["data"]["not_checked"], line)
                self.assertEqual(_line(render_printout(result), "Not checked"), line)
                self.assertIn(rest, _line(render_printout(result), "Answer"))

    def test_an_undecided_prime_count_claim_names_what_its_range_rests_on(self):
        for limit, rest in (("10^20", THEOREM_REST), ("10^30", RH_REST)):
            with self.subTest(limit=limit):
                evidence = number_theory.prime_count_evidence(int(10 ** int(limit[3:])))
                result = fraction_server.mathcase_check_math("prime_count", limit, evidence["lower"])
                self.assertEqual(result["code"], "NUMBER_PRIME_COUNT_UNDECIDED")
                printout = render_printout(result)
                self.assertIn(rest, printout)
                self.assertNotIn("guaranteed range", printout)

    def test_a_large_prime_verdict_qualifies_the_scope_line(self):
        for number, rest_line in (("1000000000039", CITED_LINE), (M127, GENERALIZED_LINE)):
            for claim in ("prime", "composite"):
                with self.subTest(number=number, claim=claim):
                    result = fraction_server.mathcase_check_math("primality", number, claim)
                    line = f"{WHOLE_NUMBER_SCOPE} {rest_line}"
                    self.assertEqual(result["data"]["not_checked"], line)
                    self.assertEqual(_line(render_printout(result), "Not checked"), line)

    def test_an_idoneal_verdict_names_the_equivalence_it_rests_on(self):
        for label, result, scope in (
            ("math", fraction_server.mathcase_check_math("idoneal", "1848", "idoneal"), WHOLE_NUMBER_SCOPE + " "),
            ("plain", fraction_server.mathcase_plain_question("Is 1848 idoneal?"), ""),
        ):
            with self.subTest(label=label):
                self.assertEqual(_line(render_printout(result), "Not checked"), scope + IDONEAL_LINE)
        for expected in (True, None):
            with self.subTest(expected=expected):
                self.assertTrue(_line(render_printout(_case("is_idoneal", {"n": 1848}, expected)), "Not checked").endswith(IDONEAL_LINE))


class RegisteredCaseTests(unittest.TestCase):
    def test_a_compared_verdict_names_what_it_rests_on(self):
        for operation, number, expected, rest in (
            ("is_prime", 1000000000039, True, THEOREM_REST),
            ("is_prime", 1000000000039, False, THEOREM_REST),
            ("is_prime", M127, True, GRH_REST),
            ("is_composite", M127, False, GRH_REST),
        ):
            with self.subTest(operation=operation, number=number, expected=expected):
                printout = render_printout(_case(operation, {"n": number}, expected))
                self.assertIn(rest, _line(printout, "Answer"))
                expected_line = GENERALIZED_LINE if rest == GRH_REST else CITED_LINE
                self.assertTrue(_line(printout, "Not checked").endswith(" " + expected_line))

    def test_a_computed_value_is_reported_as_computed_and_not_compared(self):
        for operation, arguments, body in (
            ("is_prime", {"n": 7}, "7 is prime."),
            ("is_composite", {"n": 7}, "7 is not composite."),
            ("gcd", {"a": 12, "b": 18}, "gcd(12, 18) = 6."),
            ("lcm", {"a": 4, "b": 6}, "lcm(4, 6) = 12."),
            ("factorial", {"n": 5}, "factorial = 120."),
            ("mean", {"values": ["1", "2"]}, "mean = 3/2."),
            ("circle_area", {"radius": 2}, "circle_area = 4π."),
            ("ratio_simplify", {"a": 4, "b": 6}, "ratio_simplify = 2:3."),
            ("prime_count", {"limit": 100, "inclusive": True}, "There are 25 primes up to 100. Rests on: exact computation."),
        ):
            with self.subTest(operation=operation, arguments=arguments):
                self.assertEqual(_line(render_printout(_case(operation, arguments)), "Answer"), COMPUTED + body)

    def test_a_computed_cited_value_names_what_it_rests_on(self):
        for operation, arguments, rest in (
            ("is_prime", {"n": 1000000000039}, THEOREM_REST),
            ("is_prime", {"n": M127}, GRH_REST),
            ("prime_count", {"limit": "1" + "0" * 20, "inclusive": True}, THEOREM_REST),
            ("prime_count", {"limit": "1" + "0" * 30, "inclusive": False}, RH_REST),
        ):
            with self.subTest(operation=operation, arguments=arguments):
                printout = render_printout(_case(operation, arguments))
                answer = _line(printout, "Answer")
                self.assertTrue(answer.startswith(COMPUTED), answer)
                self.assertIn(rest, answer)
                expected_line = GENERALIZED_LINE if rest == GRH_REST else CITED_LINE
                self.assertTrue(_line(printout, "Not checked").endswith(" " + expected_line))

    def test_uncertified_results_keep_the_current_sentence(self):
        refused = _case("is_prime", {}, None)
        self.assertEqual(_line(render_printout(refused), "Answer"), "MathCase did not certify an answer.")
        for data in ({}, {"verdict": "CONCRETE_COMPUTED"}, {"verdict": "CONCRETE_COMPUTED", "receipt": {"schema": "unknown"}}):
            with self.subTest(data=data):
                self.assertIn("**Answer:** MathCase did not certify an answer.", render_printout({"data": data}))


class TeachingTests(unittest.TestCase):
    def test_the_teaching_text_says_what_the_verdict_rests_on(self):
        start = "MathCase checked the exact values it read"
        end = ". The receipt can be checked again; it does not prove a broader theorem and no AI service was called."
        for question, caveat in (
            ("Is 91 prime?", ""),
            (f"Is {M127} prime?", ", resting on the generalized Riemann hypothesis for Dirichlet L-functions. MathCase did not check that hypothesis"),
        ):
            with self.subTest(question=question):
                state = fraction_server.pipeline.start_pipeline(question)["data"]["pipeline"]
                self.assertEqual(state["formalization"]["teaching"], start + caveat + end)


# The printouts of answers that rest on nothing else, as they were before these lines changed.
UNCHANGED = [
    ('plain', 'Is 91 prime?',
     "025ce92e2e0b1223d715b3ec476c37d19b65cbebdcb0cbeba304c8c001e3b653"),
    ('plain', 'Is 7 prime?',
     "beebb8a6592c65be292559a7714943c30a3ba27aab962e29e2c8eac57aa83f47"),
    ('plain', 'How many primes are below 100?',
     "c509118ec50ad2d37714a2f69ab2db493f0f90dc2e981f9abc00bc20ed23a0f1"),
    ('plain', 'What is 12 x 12?',
     "6d94b1bd49d6c209edb242961aa6369ec8d374594305d5aba83c341a952849cb"),
    ('plain', 'Is 2^31 - 1 prime?',
     "3db730b7c0d2d074ee4067583d9328ef326e3c8ed78a96002c101c9443a8279c"),
    ('plain', "Does Robin's inequality hold for 10080?",
     "faba8ae4105d4f27844301b5a63b41666fd3978c0eb0e69272466c0fcc720a6d"),
    ('plain', 'What is the square root of 2?',
     "b39b9eab1184fdad1efff2160cb294075b2716917ce436c74a80969c3c689887"),
    ('math', ('prime_count', '100', '25'),
     "7a65a4b6e6de37263680302dadceb4c38295fb463778f5ca0c0da218b519307f"),
    ('math', ('prime_count', '100', '24'),
     "1f2bed79ebb0c43887742328b913111368f050f63a70feb08b8e99c7a51e2529"),
    ('math', ('prime_count', '10^7', '664579'),
     "048692a3da412a0f8a9167564b7cf39ffc6e99f9e1ebb4bddc762a3b93bce0c3"),
    ('math', ('primality', '97', 'prime'),
     "8bb8416862bd7f575a43417bd0ccdc74ce9516fd4552da20765720f40a821bef"),
    ('math', ('primality', '91', 'prime'),
     "801267858624a2fb6b4466013428afc677aa81605d648cf0408870777a12c60d"),
    ('math', ('primality', '1000000000041', 'prime'),
     "f082dde8aa72fe32d9c7e98e6255728ea72e7c8bc7109a306cd00e1d559d3464"),
    ('math', ('primality', '2^127-1', 'prime'),
     "b6def249326149366131333942730e0bc92a79fd8de5acc393043b650964dbb9"),
    ('math', ('primality', '1000000000000000000000000000001', 'prime'),
     "8646a6790be66977c61deabc4080f4410d61fd45c9cbb142e9740b79b23860d5"),
    ('math', ('robin', '10080', 'holds'),
     "356ee20f0c13067e401836376b820531cce2f4083b79757038678af9d676973f"),
    ('math', ('gcd', '12,18', '6'),
     "79e407901b5ae7565c1c989302d2890b8c376ab8555fdf7dd64333a50be105ee"),
    ('case', ('is_prime', {'n': 7}, True),
     "6c68226566aef527f2abd5a423b8698a0a3e3d414b28892d85c4b44b3e60b89a"),
    ('case', ('is_prime', {'n': 91}, True),
     "c25a071f527c30a7faf1456d6ede77418a2186ff53cdba7138ccf9636d5df1c6"),
    ('case', ('gcd', {'a': 12, 'b': 18}, 6),
     "33d5fc056857c27948d31adec41d831cf59ce1f868da5bd0b433a7b1d081f08e"),
    ('case', ('prime_count', {'limit': 100, 'inclusive': True}, 25),
     "4eeda0a94afa15ac1638a0580d9a781788cd7c9e8c2dc79bdbf9aa053a7e31b7"),
    ('case', ('choose', {'n': 5, 'k': 2}, None),
     "02746ba3ba44416ef460aed6e039dec23c50ac5f693a87805a419a91cdb39689"),
]


class UnchangedPrintoutTests(unittest.TestCase):
    def test_answers_that_rest_on_nothing_else_print_byte_for_byte_as_before(self):
        for kind, argument, digest in UNCHANGED:
            with self.subTest(kind=kind, argument=argument):
                if kind == "plain":
                    result = fraction_server.mathcase_plain_question(argument)
                elif kind == "math":
                    result = fraction_server.mathcase_check_math(*argument)
                else:
                    result = _case(*argument)
                self.assertEqual(hashlib.sha256(render_printout(result).encode("utf-8")).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()

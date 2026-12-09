"""Generated exact controls for descriptive statistics and binomial probability."""

from __future__ import annotations

import json
import random
import unittest
from fractions import Fraction
import math

from mathcase.connect import catalog, fraction_server


KINDS = ("mean", "median", "mode", "range", "variance")


def _text(value: object) -> str:
    return json.dumps(value, separators=(",", ":"))


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _stats(values: list[Fraction], kind: str):
    ordered = sorted(values)
    if kind == "mean":
        return sum(values, Fraction(0)) / len(values)
    if kind == "median":
        middle = len(ordered) // 2
        return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
    if kind == "mode":
        counts = {value: values.count(value) for value in set(values)}
        maximum = max(counts.values())
        return sorted(value for value, count in counts.items() if count == maximum)
    if kind == "range":
        return ordered[-1] - ordered[0]
    mean = sum(values, Fraction(0)) / len(values)
    return sum((value - mean) ** 2 for value in values) / len(values)


class StatisticsProbabilityTests(unittest.TestCase):
    def _check(self, kind: str, problem: str, answer: str, wrong: str) -> None:
        result = fraction_server.mathcase_check_math(kind, problem, answer)
        self.assertEqual(result["data"]["verdict"], "STATISTICS_TRUE")
        receipt = result["data"]["receipt"]
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        forged = dict(receipt)
        forged["answer"] = wrong
        with self.assertRaises(Exception):
            catalog.replay(forged)
        false = fraction_server.mathcase_check_math(kind, problem, wrong)
        self.assertEqual(false["data"]["verdict"], "STATISTICS_FALSE")

    def test_examples_and_refusal_boundaries(self):
        self._check("mean", _text([1, 2, 4]), "7/3", "3")
        self._check("median", _text([1, 2, 4, 8]), "3", "4")
        self._check("mode", _text([1, 2, 2, 3]), "[2]", "[1]")
        self._check("range", _text([-2, 1, 5]), "7", "8")
        self._check("variance", _text([1, 2, 3]), "2/3", "1")
        binomial = _text({"n": 3, "k": 2, "p": "1/2"})
        self._check("binomial_probability", binomial, "3/8", "1/2")
        for kind, problem, answer in (
            ("mean", "not json", "1"),
            ("median", _text([]), "1"),
            ("mode", _text([1, 2]), "1"),
            ("range", _text([1, "bad"]), "1"),
            ("variance", _text([1, 2]), "1/0"),
            ("binomial_probability", _text({"n": 3, "k": 4, "p": "1/2"}), "0"),
            ("binomial_probability", _text({"n": 3, "k": 2, "p": "3/2"}), "0"),
        ):
            with self.subTest(kind=kind, problem=problem):
                refused = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertIn("code", refused)

    def test_generated_200_true_and_false_cases_per_kind(self):
        rng = random.Random(20261209)
        counts = {kind: 0 for kind in (*KINDS, "binomial_probability")}
        for index in range(200):
            length = 3 + (index % 4)
            values = [Fraction(rng.randint(-20, 20), 1 + (index % 3)) for _ in range(length)]
            # Ensure mode has a deterministic non-tied maximum in every case.
            values[0] = Fraction(2)
            values[1] = Fraction(2)
            for kind in KINDS:
                expected = _stats(values, kind)
                answer = _text([_fraction_text(value) for value in expected]) if isinstance(expected, list) else _fraction_text(expected)
                if isinstance(expected, list):
                    wrong = _text([_fraction_text(expected[0] + 1)])
                else:
                    wrong = _fraction_text(expected + 1)
                self._check(kind, _text([_fraction_text(value) for value in values]), answer, wrong)
                counts[kind] += 1
            n = 4 + index % 8
            k = index % (n + 1)
            p = Fraction(1 + index % 4, 5)
            expected_probability = Fraction(math.comb(n, k)) * p**k * (1 - p) ** (n - k)
            problem = _text({"n": n, "k": k, "p": _fraction_text(p)})
            self._check("binomial_probability", problem, _fraction_text(expected_probability), _fraction_text(expected_probability + 1))
            counts["binomial_probability"] += 1
        self.assertTrue(all(value >= 200 for value in counts.values()), counts)

    def test_changed_input_and_forged_receipts_refuse(self):
        packet = fraction_server.mathcase_check_math("mean", _text([1, 2, 3]), "2")["data"]["receipt"]
        changed = dict(packet)
        changed["problem"] = _text([1, 2, 4])
        with self.assertRaises(Exception):
            catalog.replay(changed)
        forged = dict(packet)
        forged["computed"] = "99"
        with self.assertRaises(Exception):
            catalog.replay(forged)


def _oracle_quartiles(values):
    """Median of halves written out independently: split at the middle, leave the median out for an odd count."""
    ordered = sorted(values)
    n = len(ordered)
    lower = ordered[: n // 2]
    upper = ordered[(n + 1) // 2:]

    def med(items):
        m = len(items) // 2
        return items[m] if len(items) % 2 else (items[m - 1] + items[m]) / 2

    return med(lower), med(ordered), med(upper)


class IntroStatisticsTests(unittest.TestCase):
    """The ten hand-worked quiz answers, through the structured door and the plain door."""

    def _plain(self, question):
        data = fraction_server.mathcase_plain_question(question)["data"]
        return data, data.get("receipt")

    def test_structured_kinds_match_the_hand_worked_answers(self):
        sd_data = _text([2, 4, 4, 4, 5, 5, 7, 9])
        for kind, problem, answer in (
            ("median", _text([3, 8, 1, 9, 4]), "4"),
            ("range", _text([3, 8, 1]), "7"),
            ("standard_deviation", sd_data, "2"),
            ("sample_standard_deviation", sd_data, "sqrt(32/7)"),
            ("sample_variance", sd_data, "32/7"),
            ("iqr", _text([1, 3, 5, 7, 9, 11]), "6"),
            ("quartiles", _text([1, 3, 5, 7, 9, 11]), '["3","6","9"]'),
            ("five_number_summary", _text([1, 3, 5, 7, 9]), '["1","2","5","8","9"]'),
            ("outliers", _text([1, 2, 3, 4, 40]), "[]"),
            ("outliers", _text([1, 2, 3, 4, 5, 6, 100]), '["100"]'),
            ("z_score", _text({"x": 85, "mean": 70, "sd": 10}), "3/2"),
            ("mode", _text([1, 2, 2, 3, 3]), '["2","3"]'),
        ):
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, answer)["data"]
                self.assertEqual(result["verdict"], "STATISTICS_TRUE")
                self.assertEqual(catalog.replay(result["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                tampered = dict(result["receipt"])
                tampered["computed"] = "999"
                with self.assertRaises(Exception):
                    catalog.replay(tampered)

    def test_a_wrong_claim_is_false_and_an_irrational_sd_is_not_a_rounded_equality(self):
        data = _text([2, 4, 4, 4, 5, 5, 7, 9])
        self.assertEqual(fraction_server.mathcase_check_math("standard_deviation", data, "3")["data"]["verdict"], "STATISTICS_FALSE")
        # 2.138 is a rounding of the sample sd, not equal to it, so it must not verify.
        self.assertEqual(fraction_server.mathcase_check_math("sample_standard_deviation", data, "2.138")["data"]["verdict"], "STATISTICS_FALSE")
        receipt = fraction_server.mathcase_check_math("sample_standard_deviation", data, "sqrt(32/7)")["data"]["receipt"]
        self.assertEqual(receipt["computed"], "4*sqrt(14)/7")
        self.assertEqual(receipt["computed_decimal_3dp_rounded"], "2.138")

    def test_quartiles_agree_with_an_independent_median_of_halves_on_generated_lists(self):
        rng = random.Random(7)
        for index in range(120):
            values = [Fraction(rng.randint(-30, 30), 1 + index % 4) for _ in range(2 + index % 9)]
            q1, q2, q3 = _oracle_quartiles(values)
            problem = _text([_fraction_text(v) for v in values])
            quartiles = fraction_server.mathcase_check_math("quartiles", problem, _text([_fraction_text(q1), _fraction_text(q2), _fraction_text(q3)]))["data"]
            self.assertEqual(quartiles["verdict"], "STATISTICS_TRUE", values)
            iqr = fraction_server.mathcase_check_math("iqr", problem, _fraction_text(q3 - q1))["data"]
            self.assertEqual(iqr["verdict"], "STATISTICS_TRUE", values)
            lower, upper = q1 - Fraction(3, 2) * (q3 - q1), q3 + Fraction(3, 2) * (q3 - q1)
            expected = sorted(v for v in values if v < lower or v > upper)
            outliers = fraction_server.mathcase_check_math("outliers", problem, _text([_fraction_text(v) for v in expected]))["data"]
            self.assertEqual(outliers["verdict"], "STATISTICS_TRUE", values)

    def test_sample_and_population_spread_agree_with_an_independent_formula(self):
        rng = random.Random(11)
        for index in range(80):
            values = [Fraction(rng.randint(-20, 20), 1 + index % 3) for _ in range(2 + index % 7)]
            mean = sum(values) / len(values)
            squares = sum((v - mean) ** 2 for v in values)
            problem = _text([_fraction_text(v) for v in values])
            self.assertEqual(fraction_server.mathcase_check_math("variance", problem, _fraction_text(squares / len(values)))["data"]["verdict"], "STATISTICS_TRUE")
            self.assertEqual(fraction_server.mathcase_check_math("sample_variance", problem, _fraction_text(squares / (len(values) - 1)))["data"]["verdict"], "STATISTICS_TRUE")
            for kind, variance in (("standard_deviation", squares / len(values)), ("sample_standard_deviation", squares / (len(values) - 1))):
                claim = f"sqrt({_fraction_text(variance)})"
                self.assertEqual(fraction_server.mathcase_check_math(kind, problem, claim)["data"]["verdict"], "STATISTICS_TRUE")

    def test_the_plain_door_answers_the_quiz_questions_with_replaying_receipts(self):
        cases = (
            ("What is the median of 3, 8, 1, 9, 4?", "= 4", "STATISTICS_TRUE"),
            ("range of 3, 8, 1", "= 7", "STATISTICS_TRUE"),
            ("Find the IQR of 1, 3, 5, 7, 9, 11", "= 6", "STATISTICS_TRUE"),
            ("five-number summary of 1, 3, 5, 7, 9", "min 1, Q1 2, median 5, Q3 8, max 9", "STATISTICS_TRUE"),
            ("What is the z-score of 85 with mean 70 and standard deviation 10?", "= 1.5", "STATISTICS_TRUE"),
            ("What is the mode of 1, 2, 2, 3, 3?", "= 2 and 3", "STATISTICS_TRUE"),
            ("What is the sample standard deviation of 2, 4, 4, 4, 5, 5, 7, 9?", "4√14/7 ≈ 2.138 (rounded to 3 places)", "STATISTICS_TRUE"),
        )
        for question, expected, verdict in cases:
            with self.subTest(question=question):
                data, receipt = self._plain(question)
                self.assertEqual(data["status"], "NATIVE_CHECKED")
                self.assertEqual(receipt["verdict"], verdict)
                self.assertIn(expected, data["answer_sentence"])
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_quartile_sentences_name_the_method_and_the_other_convention(self):
        data, _ = self._plain("Find the IQR of 1, 3, 5, 7, 9, 11")
        sentence = data["answer_sentence"]
        self.assertIn("median-of-halves", sentence)
        self.assertIn("other conventions give other values", sentence)
        self.assertIn("Q1 = 3.5, Q3 = 8.5", sentence)
        self.assertIn("Q1 = 3, Q3 = 9", sentence)

    def test_standard_deviation_and_variance_without_a_qualifier_show_both(self):
        data, _ = self._plain("What is the standard deviation of 2, 4, 4, 4, 5, 5, 7, 9?")
        self.assertIn("population σ = 2", data["answer_sentence"])
        self.assertIn("sample s = 4√14/7 ≈ 2.138 (rounded to 3 places)", data["answer_sentence"])
        data, _ = self._plain("What is the variance of 2, 4, 4, 4, 5, 5, 7, 9?")
        self.assertIn("population σ² = 4", data["answer_sentence"])
        self.assertIn("sample s² = 32/7", data["answer_sentence"])

    def test_outlier_questions_show_the_fences_and_get_the_hard_case_right(self):
        data, _ = self._plain("Is 40 an outlier in 1, 2, 3, 4, 40?")
        self.assertTrue(data["answer_sentence"].startswith("No — 40 is not an outlier"))
        for shown in ("Q1 = 1.5", "Q3 = 22", "IQR = 20.5", "52.75"):
            self.assertIn(shown, data["answer_sentence"])
        data, _ = self._plain("Is 100 an outlier in 1, 2, 3, 4, 5, 6, 100?")
        self.assertTrue(data["answer_sentence"].startswith("Yes — 100 is an outlier"))
        for shown in ("Q1 = 2", "Q3 = 6", "IQR = 4", "12"):
            self.assertIn(shown, data["answer_sentence"])

    def test_judgement_questions_get_the_honest_decline_and_no_checker_runs(self):
        for question in (
            "Is 'How tall are students at my school?' a statistical question?",
            "Which sampling method is this?",
            "Is the survey biased?",
            "Is this an observational study or an experiment?",
            "Which measure of center should I use for 1, 2, 3, 100?",
        ):
            with self.subTest(question=question):
                data, receipt = self._plain(question)
                self.assertIsNone(receipt)
                self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
                self.assertIn("a judgement about wording or study design, not a calculation", data["answer_sentence"])

    def test_a_mode_with_no_repeated_value_names_the_convention(self):
        data, receipt = self._plain("What is the mode of 1, 2, 3?")
        self.assertIn("every value appears once", data["answer_sentence"])
        self.assertIn("Most classes say there is no mode", data["answer_sentence"])
        self.assertIn("'most frequent value' definition, all 3 tie (1, 2 and 3)", data["answer_sentence"])
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        data, _ = self._plain("What is the mode of 1, 2, 2, 3, 3?")
        self.assertIn("= 2 and 3 (a tie", data["answer_sentence"])

    def test_a_perfect_square_variance_shows_an_exact_root_not_a_radical_of_zero(self):
        data, _ = self._plain("What is the standard deviation of 5, 5, 5?")
        self.assertIn("population σ = 0; sample s = 0", data["answer_sentence"])
        self.assertNotIn("√", data["answer_sentence"])
        self.assertNotIn("0.000", data["answer_sentence"])
        data, receipt = self._plain("What is the population standard deviation of 2, 4, 4, 4, 5, 5, 7, 9?")
        self.assertIn("= 2", data["answer_sentence"])
        self.assertNotIn("≈", data["answer_sentence"])

    def test_a_claimed_value_is_checked_and_a_rounded_one_is_not_an_exact_match(self):
        data, receipt = self._plain("Is 2.138 the sample standard deviation of 2, 4, 4, 4, 5, 5, 7, 9?")
        self.assertEqual(data["status"], "NATIVE_CHECKED")
        self.assertEqual(receipt["verdict"], "STATISTICS_FALSE")
        self.assertIn("not as an exact value", data["answer_sentence"])
        self.assertIn("4√14/7 ≈ 2.138 (rounded to 3 places)", data["answer_sentence"])
        self.assertNotIn("could not read", data["answer_sentence"])
        for question, verdict, start in (
            ("Is 4 the median of 3, 8, 1, 9, 4?", "STATISTICS_TRUE", "Yes — 4 is right."),
            ("Is 7 the median of 3, 8, 1, 9, 4?", "STATISTICS_FALSE", "No — 7 is not the median."),
            ("Is the median of 3, 8, 1, 9, 4 equal to 4?", "STATISTICS_TRUE", "Yes"),
            ("The median of 3, 8, 1, 9, 4 is 5. True or false?", "STATISTICS_FALSE", "No — 5 is not the median."),
            ("Is 2 the standard deviation of 2, 4, 4, 4, 5, 5, 7, 9?", "STATISTICS_TRUE", "Yes — 2 is right."),
        ):
            with self.subTest(question=question):
                data, receipt = self._plain(question)
                self.assertEqual(receipt["verdict"], verdict)
                self.assertTrue(data["answer_sentence"].startswith(start), data["answer_sentence"])
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_a_statistics_wording_it_cannot_match_never_claims_the_numbers_were_unreadable(self):
        data, receipt = self._plain("Please tell me roughly how spread out the data 3, 8, 1, 9, 4 is, in terms of standard deviation")
        if receipt is None:
            self.assertNotIn("could not read its exact numbers", data["answer_sentence"])

    def test_a_list_it_cannot_read_still_says_what_it_could_not_read(self):
        data, receipt = self._plain("What is the median of 3, eight, 1?")
        self.assertIsNone(receipt)
        self.assertNotEqual(data["status"], "NATIVE_CHECKED")


if __name__ == "__main__":
    unittest.main()

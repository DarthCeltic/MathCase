import collections
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import re
import sys
import threading
import unittest
from unittest.mock import Mock, patch

from mathcase.connect import catalog, fraction_server as public, pipeline, registered_replay, registry
from mathcase.connect.projection import ConnectRefusal


ROOT = Path(__file__).resolve().parents[1]


def _without_pipeline_id(result):
    normalized = deepcopy(result)
    normalized.get("data", {}).pop("pipeline_id", None)
    return normalized
CASES = {
    "egyptian-fractions": ("unit fractions", "IDENTITY_VERIFIED"),
    "right-triangle-midpoint": ("right triangle midpoint", "RIGHT_ANGLE_EQUAL_DISTANCES"),
    "rational-arithmetic": ("exact rational equality", "ARITHMETIC_TRUE"),
    "linear-integer-implication": ("linear implication", "TRUE"),
    "kit-order": ("how many packs of kits", "KIT_ORDER_VERIFIED"),
    "finite-binomial-probability": ("probability of exactly two heads", "PROBABILITY_VERIFIED"),
    "polynomial-derivative": ("differentiate a polynomial", "DERIVATIVE_VERIFIED"),
    "orbital-escape-speed-squared": ("orbital escape velocity", "MODEL_RELATION_VERIFIED"),
    "integer-primality-factorization": ("prime factorization of 360", "COMPOSITE"),
    "quadratic-rational-roots": ("solve x^2 - 5x + 6 = 0", "EXACT_RATIONAL_SOLUTIONS"),
    "bounded-concrete-math": ("What is the gcd of 84 and 126?", "CONCRETE_COMPUTED"),
}
LINEAR = "linear-integer-implication"


def rehash(receipt):
    body = {key: value for key, value in receipt.items() if key != "receipt_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")) + "\n"
    return {**body, "receipt_sha256": hashlib.sha256(canonical.encode()).hexdigest()}


class OverviewTests(unittest.TestCase):
    def test_ramsey_navigation_and_saved_matches_remain_lower_bound_records_only(self):
        warning = {
            "status": "MATCHING_RECORDS_ONLY",
            "reason_code": "RAMSEY_LOWER_BOUND_RECORDS",
            "next_step": "These records concern known lower bounds for R(6,6). They do not determine its exact value. No checker ran during this search.",
        }
        questions = (
            ("How do I verify the lower bound for R(6,6)?", ["ramsey-r66-lean-v1", "ramsey-r66-paley101-v1"]),
            ("How can I check the lower bound for R(6, 6)?", ["ramsey-r66-lean-v1", "ramsey-r66-paley101-v1"]),
            ("Can you reproduce the known lower bounds for R(6,6)?", ["ramsey-r66-lean-v1", "ramsey-r66-paley101-v1"]),
            ("Is R(6,6) exactly 102?", ["ramsey-r66-paley101-v1"]),
            ("Is R(6, 6) equal to 102?", ["ramsey-r66-paley101-v1"]),
            ("Does R(6,6) have exact value 102?", ["ramsey-r66-paley101-v1"]),
        )
        with patch.object(catalog, "check_case", side_effect=AssertionError("discovery must not run a checker")):
            for question, expected in questions:
                with self.subTest(question=question):
                    data = public.mathcase_find_case(question)["data"]
                    self.assertEqual([row["case_id"] for row in data["matches"]], expected)
                    self.assertEqual(data["question_routing"], warning)
                    self.assertTrue(all("lower bound" in row["purpose"] for row in data["matches"]))
                    self.assertNotIn("receipt", data)
                    self.assertNotIn("verdict", data)
        for question in (
            "How do I verify the lower bound for R(7,7)?",
            "How do I check the lower bound for R(6,6) and R(5,5)?",
            "How do I validate the unicorn lower bound for R(6,6)?",
            "How do I verify the lower bound R(6,6) >= 103?",
        ):
            with self.subTest(nonmatching=question):
                data = catalog.find_case(question)["data"]
                self.assertEqual(data["matches"], [])
                self.assertEqual(data["registry_matches"], [])
                self.assertNotEqual(data["question_routing"]["reason_code"], "RAMSEY_LOWER_BOUND_RECORDS")
        for question, expected in (
            ("R(7,7) Riemann hypothesis proof", ["riemann-source-audit-v1"]),
            ("R(6,6) sqrt(2) irrational proof", ["prime-sqrt2-source-replay-v1"]),
        ):
            with self.subTest(unrelated=question):
                data = catalog.find_case(question)["data"]
                self.assertEqual([row["case_id"] for row in data["matches"]], expected)
                self.assertNotEqual(data.get("question_routing", {}).get("reason_code"), "RAMSEY_LOWER_BOUND_RECORDS")

    def test_an_erdos_number_or_a_declaration_name_finds_the_matching_case(self):
        for question in ("Erdős 242", "Erdos problem 242", "erdos_242", "https://www.erdosproblems.com/242", "Is there a case for Erdos #242?"):
            with self.subTest(question):
                data = catalog.find_case(question)["data"]
                lookup = data["external_id_lookup"]
                self.assertEqual(lookup["status"], "MATCH")
                self.assertEqual([case["case_id"] for case in lookup["cases"]], ["egyptian-fractions-v9"])
                self.assertEqual(lookup["cases"][0]["relation"], "finite-instances")
                self.assertEqual(data["matches"][0]["case_id"], "egyptian-fractions-v9")
                self.assertNotIn("question_routing", data)
        for question, expected in (
            ("ramsey_number_five_five_lower_bound", ["ramsey-r55-lean-v1"]),
            ("RamseyNumbers.ramsey_number_six_six_lower_bound", ["ramsey-r66-lean-v1", "ramsey-r66-paley101-v1"]),
            ("riemannHypothesis", ["riemann-source-audit-v1"]),
        ):
            with self.subTest(question):
                lookup = catalog.find_case(question)["data"]["external_id_lookup"]
                self.assertEqual([case["case_id"] for case in lookup["cases"]], expected)
                self.assertEqual(lookup["cases"][0]["formal_conjectures"]["commit"], "90d18f666eb98adec4eee4d12f1d37e30b4eb204")
                self.assertEqual(
                    set(lookup["cases"][0]),
                    {"case_id", "matched", "relation", "erdos_problem", "formal_conjectures"},
                )
                self.assertEqual(set(lookup["cases"][0]["formal_conjectures"]), {"repository", "commit", "declaration", "file"})

    def test_an_erdos_problem_without_a_case_gets_a_plain_no(self):
        for question in ("Erdős 307", "erdos problem 307", "erdos_307"):
            with self.subTest(question):
                data = catalog.find_case(question)["data"]
                lookup = data["external_id_lookup"]
                self.assertEqual(lookup["status"], "NO_MATHCASE_CASE_YET")
                self.assertEqual(lookup["message"], "No MathCase case for that problem yet.")
                self.assertEqual(lookup["asked_erdos_problems"], [307])
                self.assertEqual(lookup["cases"], [])
                self.assertEqual(data["matches"], [])
                self.assertEqual(data["question_routing"]["reason_code"], "EXTERNAL_PROBLEM_NO_CASE")
                self.assertNotIn("solved", json.dumps(data["question_routing"]).casefold())

    def test_an_external_id_query_returns_only_the_cases_carrying_that_id(self):
        for question in ("Erdős 1", "Erdős problem 1", "erdos #7", "erdos 422", "Erdős problem 24", "Erdős 2420"):
            with self.subTest(question):
                data = catalog.find_case(question)["data"]
                self.assertEqual(data["external_id_lookup"]["status"], "NO_MATHCASE_CASE_YET")
                self.assertEqual(data["matches"], [])
                self.assertEqual(data["registry_matches"], [])
                self.assertEqual(data["registry_matches_total"], 0)
        for question in ("Erdős 242", "Erdos problem 242", "erdos #242"):
            with self.subTest(question):
                data = catalog.find_case(question)["data"]
                self.assertEqual([row["case_id"] for row in data["matches"]], ["egyptian-fractions-v9"])
                self.assertEqual([row["case_id"] for row in data["registry_matches"]], ["egyptian-fractions-v9"])
                self.assertEqual(data["registry_matches_total"], 1)

    def test_questions_that_only_look_like_an_erdos_number_are_left_alone(self):
        for question in ("Erdős–Straus 4/n", "erdos 4/n = 1/x + 1/y + 1/z", "is 7 prime"):
            with self.subTest(question):
                self.assertNotIn("external_id_lookup", catalog.find_case(question)["data"])

    def test_an_empty_search_names_each_count_for_what_it_counts(self):
        data = catalog.find_case("")["data"]
        counts = data["counts"]
        self.assertEqual(counts["typed_cases"], len(data["matches"]))
        self.assertTrue(all(not isinstance(row.get("package_id"), str) for row in data["matches"]))
        self.assertEqual(counts["registry_packages"], data["registry"]["packages"])
        self.assertEqual(counts["runnable_packages"], data["registry"]["runnable"])
        self.assertEqual(counts["documented_packages"], data["registry"]["documented"])
        self.assertEqual(counts["cataloged_packages"], data["registry"]["cataloged"])
        self.assertEqual(counts["runnable_packages"] + counts["documented_packages"], counts["registry_packages"])
        self.assertIn("not the same list", counts["note"])
        self.assertNotIn("counts", catalog.find_case("is 7 prime")["data"])

    def test_decimal_equalities_are_exact_and_replayable(self):
        for claim, verdict, left, right in (
            ("0.1 + 0.2 = 0.3", "ARITHMETIC_TRUE", "3/10", "3/10"),
            ("10/4 = 2.5.", "ARITHMETIC_TRUE", "5/2", "5/2"),
            ("Evaluate 10/4 = 2.5.", "ARITHMETIC_TRUE", "5/2", "5/2"),
            ("10/4 = 2.5", "ARITHMETIC_TRUE", "5/2", "5/2"),
            ("0.1 + 0.2 = 0.30000000000000004", "ARITHMETIC_FALSE", "3/10", "7500000000000001/25000000000000000"),
            ("Is 2 + 2 = 5?", "ARITHMETIC_FALSE", "4", "5"),
        ):
            with self.subTest(claim=claim):
                discovery = catalog.find_case(claim)["data"]
                self.assertEqual([row["case_id"] for row in discovery["matches"]], ["rational-arithmetic"])
                receipt = catalog.check_case("rational-arithmetic", {"claim": claim})["data"]["receipt"]
                self.assertEqual(receipt["schema"], "mathcase-decimal-rational-equality-v2")
                self.assertEqual((receipt["verdict"], receipt["left"], receipt["right"]), (verdict, left, right))
                self.assertEqual(receipt["claim"], claim)
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                self.assertNotIn("bounded_check", discovery)
                altered = {**receipt, "claim": claim.replace("=", "= ")}
                with self.assertRaises(ConnectRefusal) as refusal:
                    catalog.replay(altered)
                self.assertEqual(refusal.exception.code, "ARITHMETIC_RECEIPT_MISMATCH")

        old_receipt = catalog.check_case("rational-arithmetic", {"claim": "1/2+1/2=1"})["data"]["receipt"]
        self.assertEqual(old_receipt["schema"], "mathcase-decimal-rational-equality-v2")
        self.assertEqual(catalog.replay(old_receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        spaced_receipt = catalog.check_case("rational-arithmetic", {"claim": "  1/2+1/2=1  "})["data"]["receipt"]
        self.assertEqual(spaced_receipt["schema"], "mathcase-decimal-rational-equality-v2")

    def test_intent_first_discovery_avoids_arithmetic_false_routes(self):
        for question in (
            "Solve x^2 - 5x + 6 = 0",
            "Is sqrt(2) rational?",
            "Is 1/3 + 1/6 = 1/2?",
            "Is 0.1 + 0.2 = 0.3?",
            "Is 2 + 2 = 5?",
        ):
            with self.subTest(question=question):
                rows = catalog.find_case(question)["data"]["matches"]
                ids = {row["case_id"] for row in rows}
                self.assertNotIn("egyptian-fractions", ids)
                if "=" in question and not any(token in question for token in ("x^2", "sqrt")):
                    self.assertEqual([row["case_id"] for row in rows], ["rational-arithmetic"])
                else:
                    self.assertNotIn("rational-arithmetic", ids)
        sqrt2 = catalog.find_case("Is √2 rational?")["data"]["matches"]
        self.assertEqual([row["case_id"] for row in sqrt2], ["prime-sqrt2-source-replay-v1"])
        self.assertEqual(sqrt2[0]["availability"], "package-replay")
        self.assertFalse(sqrt2[0]["live_checker"])
        for question in (
            "Is the Riemann hypothesis true?", "Prove the Riemann hypothesis", "riemann hypothesis", "RH", "zeta zeros",
            "Is RH solved?", "Is RH still open?", "zeta function zeros", "zeros of the zeta function",
            "nontrivial zeta function zeros",
        ):
            with self.subTest(question=question):
                found = catalog.find_case(question)["data"]
                self.assertEqual([row["case_id"] for row in found["matches"]], ["riemann-source-audit-v1"])
                self.assertNotIn("question_routing", found)
        for question in ("rhombus", "What is the RH factor of 12?"):
            with self.subTest(unrelated=question):
                ids = {row["case_id"] for row in catalog.find_case(question)["data"]["matches"]}
                self.assertNotIn("riemann-source-audit-v1", ids)
        route = catalog.find_case(
            "If x < 5 and y < 3, is x + y < 8 for integers?"
        )["data"]["matches"]
        linear = next(row for row in route if row["case_id"] == LINEAR)
        self.assertIn("Supply finite lower and upper bounds", linear["routing_note"])
        goldbach = {row["case_id"] for row in catalog.find_case(
            "Is every even integer greater than 2 the sum of two primes?"
        )["data"]["matches"]}
        self.assertNotIn(LINEAR, goldbach)
        goldbach_response = catalog.find_case(
            "Is every even integer greater than 2 the sum of two primes?"
        )["data"]
        self.assertEqual(goldbach_response["question_routing"]["reason_code"], "BROAD_THEOREM_NOT_SUPPORTED")
        ambiguous = catalog.find_case("Can you solve this?")["data"]
        self.assertEqual(ambiguous["question_routing"]["reason_code"], "NO_SUPPORTED_CHECKER_MATCH")

    def test_short_case_search_uses_kind_and_simple_stemming(self):
        expected = {
            "prime": "integer-primality-factorization",
            "primality": "integer-primality-factorization",
            "factor": "integer-primality-factorization",
            "factorization": "integer-primality-factorization",
            "egyptian fractions": "egyptian-fractions",
            "gcd": "bounded-concrete-math",
            "lcm": "bounded-concrete-math",
            "integral": "structured-calculus",
            "integrals": "structured-calculus",
            "derivatives": "polynomial-derivative",
            "matrix": "structured-matrices",
            "matrices": "structured-matrices",
            "determinants": "structured-matrices",
            "fraction": "rational-arithmetic",
            "ratio": "structured-ratios-rates",
            "ratios": "structured-ratios-rates",
            "rates": "structured-ratios-rates",
            "probabilities": "finite-binomial-probability",
            "roots": "quadratic-rational-roots",
            "limits": "structured-calculus",
            "squared": "structured-exponents-roots-logs",
            "powers": "structured-exponents-roots-logs",
            "exponents": "structured-exponents-roots-logs",
            "derivative": "polynomial-derivative",
            "probability": "finite-binomial-probability",
            "midpoint": "right-triangle-midpoint",
        }
        for query, case_id in expected.items():
            with self.subTest(query=query):
                self.assertEqual(catalog.find_case(query)["data"]["matches"][0]["case_id"], case_id)
        self.assertEqual(
            catalog.find_case("Is 97 prime?")["data"]["matches"][0]["case_id"],
            "integer-primality-factorization",
        )
        for query in ("What is 12 squared?", "Is 2 to the power of 10 equal to 1024?"):
            with self.subTest(query=query):
                self.assertEqual(
                    catalog.find_case(query)["data"]["matches"][0]["case_id"],
                    "structured-exponents-roots-logs",
                )

    def test_discovery_routes_ratio_shape_and_integral_log_questions(self):
        ratio = catalog.find_case("ratio 4:6")["data"]["matches"]
        self.assertEqual(ratio[0]["case_id"], "structured-ratios-rates")
        self.assertNotIn("collatz-parity-bridge-v2", {row["case_id"] for row in ratio})
        logarithm = catalog.find_case("What is log base 2 of 8?")["data"]["matches"]
        self.assertEqual(logarithm[0]["case_id"], "structured-exponents-roots-logs")

    def test_plain_integer_question_points_to_pipeline_precheck(self):
        result = catalog.find_case("What is 2 + 2?")["data"]["matches"]
        path = next(row for row in result if row["case_id"] == "plain-text-pipeline")
        self.assertEqual(path["tool"], "mathcase_start_pipeline")
        self.assertEqual(path["availability"], "candidate")
        self.assertIn("not a Lean receipt", path["reason"])

    def test_pipeline_bounded_check_is_a_projection_not_checkpoint_state(self):
        started = pipeline.start_pipeline("Is 2 + 2 = 5?")["data"]
        state = started["pipeline"]
        self.assertEqual(state["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_FALSE")
        self.assertEqual(state["formalization"]["lean_source"], "")
        bounded = started["bounded_check"]
        self.assertEqual((bounded["status"], bounded["verdict"]), (
            "EXACT_RATIONAL_EQUALITY_CHECKED", "ARITHMETIC_FALSE",
        ))
        self.assertIn("left = 4, right = 5", bounded["explanation"])
        checkpoint = started["checkpoint"]
        self.assertNotIn("bounded_check", checkpoint)
        resumed = pipeline.pipeline_status(checkpoint=checkpoint)["data"]
        self.assertEqual(resumed["checkpoint"], checkpoint)
        self.assertEqual(resumed["bounded_check"], bounded)
        self.assertEqual(catalog.replay(bounded["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

        clarified = pipeline.continue_pipeline(
            state["pipeline_id"],
            "clarify_claim",
            note=json.dumps({
                "meaning": "A different claim with a new interpretation",
                "domain": "review needed",
                "assumptions": [],
            }),
        )["data"]
        self.assertNotIn("bounded_check", clarified)
        self.assertNotIn("bounded_check", pipeline.pipeline_status(checkpoint=clarified["checkpoint"])["data"])

    def test_pipeline_question_guidance_separates_routes_from_formalization(self):
        polynomial = pipeline.start_pipeline("Solve x^2 - 5x + 6 = 0")["data"]
        self.assertEqual(polynomial["question_guidance"]["discovery_tool"], "mathcase_find_case")
        self.assertEqual(polynomial["question_guidance"]["matches"][0]["case_id"], "quadratic-rational-roots")
        self.assertEqual(polynomial["pipeline"]["formalization"]["deterministic_verdict"], "EXACT_RATIONAL_SOLUTIONS")
        self.assertEqual(polynomial["pipeline"]["formalization"]["native_case_id"], "quadratic-rational-roots")
        self.assertNotIn("question_guidance", polynomial["checkpoint"])

        broad = pipeline.start_pipeline(
            "Is every even integer greater than 2 the sum of two primes?"
        )["data"]
        self.assertEqual(broad["question_guidance"]["status"], "BROAD_THEOREM_NOT_SUPPORTED")
        self.assertIn("Reduce the question", broad["question_guidance"]["next_step"])
        self.assertEqual(broad["pipeline"]["formalization"]["deterministic_verdict"], "NOT_INTERPRETED")

        integer_inequality = pipeline.start_pipeline(
            "If x < 5 and y < 3, is x + y < 8 for integers?"
        )["data"]["question_guidance"]
        linear = next(row for row in integer_inequality["matches"] if row["case_id"] == LINEAR)
        self.assertIn("Supply finite lower and upper bounds", linear["routing_note"])

        square_root = pipeline.start_pipeline("Is √2 rational?")["data"]["question_guidance"]
        self.assertEqual(square_root["matches"][0]["case_id"], "prime-sqrt2-source-replay-v1")
        self.assertEqual(square_root["matches"][0]["availability"], "package-replay")

    def test_exact_integer_and_polynomial_intents_are_bounded(self):
        prime = catalog.find_case("Is 97 prime?")["data"]["matches"]
        self.assertIn("integer-primality-factorization", {row["case_id"] for row in prime})
        self.assertNotIn("integer-primality-factorization", {
            row["case_id"] for row in catalog.find_case("Is the prime number theorem true?")["data"]["matches"]
        })
        self.assertNotIn("integer-primality-factorization", {
            row["case_id"] for row in catalog.find_case("Can every even integer be a sum of two primes?")["data"]["matches"]
        })
        factor_polynomial = {
            row["case_id"] for row in catalog.find_case("Factor x^2 - 5x + 6")["data"]["matches"]
        }
        self.assertNotIn("integer-primality-factorization", factor_polynomial)
        self.assertIn("quadratic-rational-roots", factor_polynomial)
        for unsupported in (
            "Solve x^3 = 8",
            "Solve x³ = 8",
            "Solve sin(x) = 0",
            "Solve y^2 - 5y + 6 = 0",
            "Prove every quadratic equation has rational roots",
        ):
            with self.subTest(unsupported=unsupported):
                ids = {row["case_id"] for row in catalog.find_case(unsupported)["data"]["matches"]}
                self.assertNotIn("quadratic-rational-roots", ids)

    def test_family_lists_and_checkpoint_guidance_match_available_tools(self):
        from mathcase.application import MathCaseApplication

        overview = MathCaseApplication().overview()["data"]
        cases = {row["case_id"] for row in catalog.find_case()["data"]["matches"]}
        for field in ("local_tool_families", "hosted_tool_families"):
            self.assertCountEqual(overview[field], cases | {"plain-text-pipeline", "exact-case-replay"})
        guidance = overview["action_limits"]["pipeline_session"]
        self.assertIn("data.checkpoint", guidance)
        self.assertIn("data.pipeline.receipt", guidance)

    def test_question_search_surfaces_registry_status_without_promoting_archives(self):
        result = catalog.find_case("Paley R(6,6) graph")["data"]
        self.assertEqual([row["case_id"] for row in result["registry_matches"]], ["ramsey-r66-paley101-v1"])
        row = result["registry_matches"][0]
        self.assertEqual(row["availability"], "live")
        self.assertTrue(row["live_checker"])
        self.assertEqual(row["tool"], "mathcase_check_case")
        self.assertEqual(result["matches"][0]["case_id"], "ramsey-r66-paley101-v1")
        self.assertEqual(catalog.check_case(row["case_id"], {"action": "run"})["data"]["status"], "PASS")

        archive = catalog.get_evidence("anthropic-nc-eval-one-line-v1")["data"]
        self.assertEqual(archive["availability"], "package-replay")
        self.assertFalse(archive["live_checker"])
        with self.assertRaises(ConnectRefusal) as error:
            catalog.check_case("anthropic-nc-eval-one-line-v1", {"action": "run"})
        self.assertEqual(error.exception.code, "PACKAGE_NOT_LIVE")

    def test_discovery_projection_stays_bounded_and_defers_full_pointers(self):
        payload = catalog.find_case()
        self.assertLess(len(json.dumps(payload, ensure_ascii=False)), 16 * 1024)
        data = payload["data"]
        self.assertNotIn("registry_cases", data)
        self.assertNotIn("flagship_replays", data)
        self.assertEqual(data["inventory"]["tool"], "mathcase_get_coverage")
        self.assertEqual(data["inventory"]["sections"], ["registry", "replays", "session"])
        rows = catalog.inventory_page("registry")["data"]["rows"]
        self.assertTrue(rows)
        self.assertNotIn("pointers", rows[0])
        self.assertTrue(rows[0]["replay_command"] or rows[0]["availability"] == "explain-only")

    def test_inventory_pages_reach_every_registry_package_and_flagship_replay(self):
        for section, whole, case_id in (
            ("registry", catalog._registry_cases(), lambda row: row["case_id"]),
            ("replays", registered_replay.summary(), lambda row: row["package_id"]),
        ):
            with self.subTest(section=section):
                offset, rows = 0, []
                while offset is not None:
                    data = catalog.inventory_page(section, offset)["data"]
                    self.assertEqual((data["section"], data["total"], data["offset"]), (section, len(whole), offset))
                    self.assertLessEqual(len(data["rows"]), catalog.INVENTORY_PAGE_ROWS)
                    rows.extend(data["rows"])
                    offset = data.get("next_offset")
                self.assertEqual(rows, whole)
        self.assertEqual(
            [row["case_id"] for row in catalog._registry_cases()],
            [row["id"] for row in registry.entries()],
        )
        past_the_end = catalog.inventory_page("registry", 10_000)["data"]
        self.assertEqual((past_the_end["rows"], "next_offset" in past_the_end), ([], False))

    def test_inventory_pages_refuse_unknown_sections_and_bad_offsets(self):
        for section, offset, code in (
            ("everything", 0, "COVERAGE_SECTION_UNSUPPORTED"),
            ("registry", -1, "COVERAGE_OFFSET_INVALID"),
            ("registry", True, "COVERAGE_OFFSET_INVALID"),
            ("replays", "10", "COVERAGE_OFFSET_INVALID"),
        ):
            with self.subTest(section=section, offset=offset):
                with self.assertRaises(ConnectRefusal) as error:
                    catalog.inventory_page(section, offset)
                self.assertEqual(error.exception.code, code)

    def test_every_discovery_search_caps_registry_rows_and_keeps_main_ranking(self):
        for question in ("collatz", "ising", "number", "lean", "replay"):
            with self.subTest(question=question):
                data = catalog.find_case(question)["data"]
                found = [row["id"] for row in registry.search(question)]
                self.assertGreater(len(found), 2)
                shown = [row["case_id"] for row in data["registry_matches"]]
                self.assertEqual(shown, found[:catalog.REGISTRY_ROWS_PER_REPLY])
                self.assertEqual(data["registry_matches_total"], len(found))
                in_matches = [row["case_id"] for row in data["matches"] if row["case_id"] in set(found)]
                self.assertLessEqual(len(in_matches), catalog.REGISTRY_ROWS_PER_REPLY)
                self.assertEqual(in_matches, found[:len(in_matches)])
                for row in data["registry_matches"]:
                    self.assertLessEqual(set(row), set(catalog._DISCOVERY_ROW_FIELDS))
        self.assertEqual(catalog.find_case("collatz")["data"]["registry_matches_total"], 30)
        self.assertEqual(len(catalog.find_case("collatz")["data"]["registry_matches"]), 25)

    def test_discovery_top_matches_are_the_ones_main_returned(self):
        # Recorded from main at 7ef196d3 before replies were bounded.
        for question, first, registry_first in (
            ("", "egyptian-fractions", None),
            ("fraction", "rational-arithmetic", "egyptian-fractions-v9"),
            ("Is 91 prime?", "integer-primality-factorization", None),
            ("collatz", "collatz-23-14-monotone-envelope-v1", "collatz-23-14-monotone-envelope-v1"),
            ("ising", "ising-3x3-fixed-up-logconcavity-v1", "ising-3x3-fixed-up-logconcavity-v1"),
            ("lean", "collatz-23-14-residue-aware-screen-v1", "collatz-23-14-residue-aware-screen-v1"),
            ("ramsey", "ramsey-r55-lean-v1", "ramsey-r55-lean-v1"),
            ("Paley R(6,6) graph", "ramsey-r66-paley101-v1", "ramsey-r66-paley101-v1"),
            ("matrix", "structured-matrices", "ising-width3-transfer-identity-v1"),
            ("replay", "anthropic-nc-eval-one-line-v1", "anthropic-nc-eval-one-line-v1"),
        ):
            with self.subTest(question=question):
                data = catalog.find_case(question)["data"]
                self.assertEqual(data["matches"][0]["case_id"], first)
                self.assertEqual(
                    data["registry_matches"][0]["case_id"] if data["registry_matches"] else None, registry_first,
                )

    def test_a_focused_search_keeps_every_field_and_a_broad_one_gets_short_rows(self):
        focused = catalog.find_case("Paley R(6,6) graph")["data"]["registry_matches"][0]
        self.assertIn("purpose", focused)
        self.assertIn("replay_command", focused)
        data = catalog.find_case("ising")["data"]
        broad = data["matches"][0]
        self.assertNotIn("purpose", broad)
        self.assertEqual(broad["tool"], "mathcase_get_evidence")
        self.assertEqual(data["registry_matches"][0], {"case_id": broad["case_id"]})

    def test_a_package_is_described_once_and_the_ranking_names_it_by_id(self):
        for question in ("collatz", "case", "ising", "number", "lean"):
            with self.subTest(question=question):
                data = catalog.find_case(question)["data"]
                described = [row["case_id"] for row in data["matches"] if registry.get(row["case_id"]) is not None]
                self.assertEqual(len(described), len(set(described)))
                for row in data["registry_matches"]:
                    self.assertEqual(set(row), {"case_id"})
                    self.assertIn(row["case_id"], described)
        # A focused search still carries the full row in both places.
        focused = catalog.find_case("Paley R(6,6) graph")["data"]
        self.assertIn("purpose", focused["registry_matches"][0])

    def test_no_single_word_search_comes_near_the_wire_budget(self):
        words = set()
        for row in registry.load()["entries"]:
            for field in ("id", "title", "purpose", "path"):
                words.update(word for word in re.findall(r"[a-z0-9]+", str(row.get(field, "")).casefold()) if len(word) >= 3)
        words.update(("collatz", "case", "ising", "number", "lean", "all", "count"))
        largest = 0
        for word in sorted(words)[::6] + ["collatz", "case", "ising", "all", "count"]:
            # structuredContent and its text copy carry the same JSON, plus the JSON-RPC frame.
            largest = max(largest, 2 * len(json.dumps(catalog.find_case(word), separators=(",", ":"))) + 1_000)
        self.assertLessEqual(largest, 16_000)

    def test_question_words_alone_match_no_package(self):
        for question in ("the", "is of a", " ".join(["the"] * 20), "what is", "please tell me about"):
            with self.subTest(question=question):
                self.assertEqual(registry.search(question), [])
                data = catalog.find_case(question)["data"]
                self.assertEqual(data["matches"], [])
                self.assertEqual(data["registry_matches"], [])
                self.assertEqual(data["registry_matches_total"], 0)
                self.assertEqual(data["question_routing"]["status"], "NO_TYPED_CHECKER_MATCH")
        # A common word beside a content word still searches as before.
        with_word = {row["id"] for row in registry.search("the collatz")}
        self.assertTrue(with_word)
        self.assertLessEqual(with_word, {row["id"] for row in registry.search("collatz")})

    def test_a_closed_arithmetic_question_routes_to_rational_arithmetic_first(self):
        for question in ("what is 3/4 + 1/8", "What is 3/4 + 1/8?", "what is 0.5 + 1/4", "What is (1/2) * (2/3)?"):
            with self.subTest(question=question):
                data = catalog.find_case(question)["data"]
                self.assertEqual(data["matches"][0]["case_id"], "rational-arithmetic")
                self.assertEqual(data["registry_matches"], [])
                self.assertIn("pipeline", data["matches"][0]["routing_note"])
        # Whole numbers keep their existing route; open questions are not arithmetic.
        self.assertEqual(catalog.find_case("what is 2+3")["data"]["matches"][0]["case_id"], "plain-text-pipeline")
        self.assertNotIn("rational-arithmetic", [row["case_id"] for row in catalog.find_case("what is a prime")["data"]["matches"]])
        self.assertNotIn("rational-arithmetic", [row["case_id"] for row in catalog.find_case("what is the derivative of x^3")["data"]["matches"]])


@unittest.skipUnless(find_spec("z3"), "Install requirements-mcp.txt for Z3.")
class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.claim = catalog.get_evidence(LINEAR)["data"]["example_input"]

    def refusal(self, code, fn, *args):
        with self.assertRaises(ConnectRefusal) as error:
            fn(*args)
        self.assertEqual(error.exception.code, code)

    def test_cases_discover_run_replay_and_cite_their_sources(self):
        rows = catalog.find_case()["data"]["matches"]
        ids = {r["case_id"] for r in rows}
        self.assertTrue(set(CASES) <= ids)
        self.assertEqual(len(rows), 18)
        self.assertEqual({r["tool"] for r in rows if r["case_id"] in CASES}, {"mathcase_check_case"})
        for case_id, (query, verdict) in CASES.items():
            with self.subTest(case_id=case_id):
                self.assertIn(case_id, [row["case_id"] for row in catalog.find_case(query)["data"]["matches"]])
                evidence = catalog.get_evidence(case_id)
                self.assertEqual(evidence["data"]["case_id"], case_id)
                result = catalog.check_case(case_id, evidence["data"]["example_input"])
                self.assertTrue(set(result["sources"]) & set(evidence["sources"]))
                data = result["data"]
                self.assertEqual(data.get("verdict", data.get("status")), verdict)
                receipt = data["receipt"]
                replay = catalog.replay(receipt)
                self.assertEqual(replay["data"]["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(replay["data"]["receipt"], receipt)
                self.assertTrue(set(result["sources"]) & set(replay["sources"]))
                for src in evidence["sources"]:
                    if not src.startswith("https://"):
                        self.assertTrue((ROOT / src).is_file(), src)
        self.assertEqual(catalog.find_case("unicorn choreography")["data"]["matches"], [])
        self.refusal("CASE_UNSUPPORTED", catalog.get_evidence, "made-up")
        self.refusal("REPLAY_UNSUPPORTED", catalog.replay, {"schema":"made-up"})

    def test_extended_cases_reject_changed_inputs_and_receipt_bytes(self):
        examples = {
            "finite-binomial-probability": {
                "n": 4, "k": 2, "expected_numerator": "3", "expected_denominator": "8",
            },
            "polynomial-derivative": {
                "coefficients": [1, 0, 1], "x": {"numerator": 2, "denominator": 1},
                "expected": {"numerator": 4, "denominator": 1},
            },
            "orbital-escape-speed-squared": {
                "mu_m3_s2": "398600441800000", "radius_m": "7000000",
                "expected_numerator": "3986004418", "expected_denominator": "35",
            },
        }
        for case_id, inputs in examples.items():
            with self.subTest(case_id=case_id):
                receipt = catalog.check_case(case_id, inputs)["data"]["receipt"]
                damaged = deepcopy(receipt)
                if case_id == "finite-binomial-probability":
                    damaged["input"]["k"] = 1
                elif case_id == "polynomial-derivative":
                    damaged["input"]["coefficients"][0] = 2
                else:
                    damaged["input"]["radius_m"] = "7000001"
                self.refusal("REPLAY_MISMATCH", catalog.replay, damaged)
                self.refusal("REPLAY_MISMATCH", catalog.replay, {**receipt, "receipt_sha256": "0" * 64})

    def test_integer_factor_and_rational_root_receipts_refuse_changes(self):
        factor = catalog.check_case("integer-primality-factorization", {"n": "360"})["data"]["receipt"]
        self.assertEqual(factor["factors"], [
            {"prime": "2", "exponent": 3}, {"prime": "3", "exponent": 2}, {"prime": "5", "exponent": 1},
        ])
        self.assertEqual(catalog.replay(factor)["data"]["verdict"], "RECEIPT_VERIFIED")
        self.refusal(
            "INTEGER_FACTOR_RECEIPT_MISMATCH", catalog.replay,
            {**factor, "input": {"n": "361"}},
        )
        prime_two = catalog.check_case("integer-primality-factorization", {"n": "2"})["data"]["receipt"]
        self.refusal(
            "INTEGER_FACTOR_RECEIPT_MISMATCH", catalog.replay,
            {**prime_two, "factors": [{"prime": "2", "exponent": True}]},
        )

        roots = catalog.check_case("quadratic-rational-roots", {"coefficients": [1, -5, 6]})["data"]["receipt"]
        self.assertEqual(roots["roots"], ["2", "3"])
        self.assertEqual(catalog.replay(roots)["data"]["verdict"], "RECEIPT_VERIFIED")
        self.refusal("EQUATION_RECEIPT_MISMATCH", catalog.replay, {**roots, "roots": ["1", "6"]})
        self.refusal(
            "EQUATION_RECEIPT_MISMATCH", catalog.replay,
            {**roots, "input": {"coefficients": [1.0, -5, 6]}},
        )
        self.refusal(
            "EQUATION_IRRATIONAL_ROOTS_UNSUPPORTED", catalog.check_case,
            "quadratic-rational-roots", {"coefficients": [1, 0, -2]},
        )
        self.refusal(
            "EQUATION_COMPLEX_ROOTS_UNSUPPORTED", catalog.check_case,
            "quadratic-rational-roots", {"coefficients": [1, 0, 1]},
        )
        self.refusal(
            "EQUATION_INPUT_INVALID", catalog.check_case,
            "quadratic-rational-roots", {"coefficients": [1, 0, 0, 1]},
        )

    def test_quadratic_replay_binds_every_witness_and_preserves_v1_receipts(self):
        case_id = "quadratic-rational-roots"
        checked = catalog.check_case(case_id, {"coefficients": [1, -5, 6]})["data"]
        receipt = checked["receipt"]
        self.assertEqual(receipt["schema"], "mathcase-rational-polynomial-roots-v2")
        self.assertEqual(receipt["witness"], {
            "method": "quadratic_formula", "discriminant": "1", "discriminant_square_root": "1",
            "numerators": ["4", "6"], "denominator": "2",
            "substitutions": [{"root": "2", "polynomial_value": "0", "multiplicity": 1},
                              {"root": "3", "polynomial_value": "0", "multiplicity": 1}],
        })
        self.assertEqual(checked["explanation"]["receipt_sha256"], receipt["receipt_sha256"])
        self.assertEqual(catalog.replay(receipt)["data"]["explanation"], checked["explanation"])

        altered = deepcopy(receipt)
        del altered["receipt_sha256"]
        altered["witness"]["discriminant"] = "9"
        encoded = (json.dumps(altered, sort_keys=True, separators=(",", ":")) + "\n").encode()
        altered["receipt_sha256"] = hashlib.sha256(encoded).hexdigest()
        self.refusal("EQUATION_RECEIPT_MISMATCH", catalog.replay, altered)

        legacy = {"schema": "mathcase-rational-polynomial-roots-v1", "case_id": case_id,
                  "input": {"coefficients": [1, -5, 6]}, "verdict": "EXACT_RATIONAL_SOLUTIONS",
                  "roots": ["2", "3"],
                  "receipt_sha256": "2da9b7fff2c367df4db26e53ba0b936552f52895132329876fbc966b206a4cc5"}
        legacy_replay = catalog.replay(legacy)["data"]
        self.assertEqual(legacy_replay["verdict"], "RECEIPT_VERIFIED")
        self.assertEqual(legacy_replay["receipt"], legacy)
        self.assertEqual(legacy_replay["claim_class"], "bounded_computation")
        self.assertEqual(legacy_replay["check_class"], "independently_recomputed")

        for coefficients, root, multiplicity in (([0, -2, 3], "3/2", 1), ([-4, 12, -9], "3/2", 2)):
            with self.subTest(coefficients=coefficients):
                receipt = catalog.check_case(case_id, {"coefficients": coefficients})["data"]["receipt"]
                self.assertEqual(receipt["witness"]["substitutions"], [
                    {"root": root, "polynomial_value": "0", "multiplicity": multiplicity},
                ])
                self.assertEqual(catalog.replay(receipt)["data"]["receipt"], receipt)

    def test_registry_entries_are_explainable_but_not_live_checkers(self):
        package_id = "collatz-coefficient-cutoff-v1"
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["package_id"], package_id)
        self.assertFalse(evidence["live_checker"])
        self.assertEqual(evidence["availability"], "explain-only")
        self.assertEqual(len(evidence["presentation"]["guided_path"]), 4)
        self.assertIn(evidence["status"], {"orphaned", "documented", "runnable"})
        self.refusal("PACKAGE_NOT_LIVE", catalog.check_case, package_id, {})

    def test_registry_evidence_card_exposes_replay_and_changed_input_boundary(self):
        archive = catalog.get_evidence("anthropic-nc-eval-one-line-v1")["data"]["presentation"]
        self.assertEqual(archive["replay"]["readme_path"], "reproduction/anthropic-nc-eval-one-line-v1/README.md")
        self.assertEqual(archive["replay"]["receipt_format"]["kind"], "package-evidence-json")
        self.assertIsNone(archive["replay"]["receipt_format"]["native_receipt"])
        self.assertTrue(archive["replay"]["receipt_format"]["evidence_paths"])
        self.assertFalse(archive["changed_input"]["available"])
        self.assertEqual(archive["changed_input"]["mode"], "package-local")
        live = catalog.get_evidence("matrix-exponent-2x2-v1")["data"]["presentation"]
        self.assertTrue(live["changed_input"]["available"])
        self.assertEqual(live["changed_input"]["mode"], "live-checker")
        self.assertIn("Change one declared input", live["changed_input"]["instruction"])

    def test_documented_adapter_stays_package_replay(self):
        evidence = catalog.get_evidence("anthropic-nc-eval-one-line-v1")["data"]
        self.assertEqual(evidence["availability"], "package-replay")
        self.assertFalse(evidence["live_checker"])
        with self.assertRaises(ConnectRefusal) as error:
            catalog.check_case("anthropic-nc-eval-one-line-v1", {"action": "run"})
        self.assertEqual(error.exception.code, "PACKAGE_NOT_LIVE")

    def test_registered_flagship_uses_the_same_catalog_check_and_replay_path(self):
        package_id = "matrix-exponent-2x2-v1"
        row = next(item for item in catalog._registry_cases() if item["package_id"] == package_id)
        self.assertTrue(row["live_checker"])
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertTrue(evidence["live_checker"])
        checked = catalog.check_case(package_id, {"action": "run"})["data"]
        self.assertEqual(checked["verdict"], "REGISTERED_REPLAY_PASS")
        replayed = catalog.replay(checked["receipt"])["data"]
        self.assertEqual(replayed["status"], "REGISTERED_REPLAY_MATCH")
        self.refusal("REGISTERED_INPUT_INVALID", catalog.check_case, package_id, {})

    def test_the_published_input_schema_of_a_live_package_is_what_check_case_accepts(self):
        for row in catalog._registry_cases():
            if not row["live_checker"] or row["package_id"] not in registered_replay.BRIDGE_RECORDS:
                continue
            with self.subTest(package=row["package_id"]):
                evidence = catalog.get_evidence(row["package_id"])["data"]
                schema = evidence["bridge"]["input_schema"]
                self.assertEqual(schema["required"], ["action"])
                self.assertEqual(schema["properties"]["action"]["enum"], ["run"])
                self.assertFalse(schema["additionalProperties"])
                self.assertEqual(evidence["example_input"], {"action": "run"})
                self.assertIn("package_native_inputs", evidence["bridge"])
                # The empty object the old schema allowed is refused, and the object the new one names is not.
                self.refusal("REGISTERED_INPUT_INVALID", catalog.check_case, row["package_id"], {})
                self.refusal("REGISTERED_INPUT_INVALID", catalog.check_case, row["package_id"], {"action": "run", "extra": 1})

    def test_changed_implication_witness_rechecked_even_if_rehashed(self):
        from mathcase.connect import formal_verifier

        self.claim["conclusion"]["constant"] = -1
        result = catalog.check_case(LINEAR, self.claim)["data"]
        self.assertEqual(result["verdict"], "FALSE")
        receipt = result["receipt"]
        self.assertEqual(rehash(receipt), receipt)
        x, y = (receipt["counterexample"][v] for v in ("x","y"))
        self.assertTrue(0 <= x <= y <= 10 and 2*x-2*y > -1)
        # A different genuine counterexample must survive a fresh solver run.
        other = rehash({**receipt, "counterexample":{"x":7,"y":7}})
        self.assertEqual(catalog.replay(other)["data"]["receipt"], other)
        for changes in ({"verdict":"TRUE"}, {"counterexample":{"x":0,"y":1}},
                        {"counterexample":{"x":False,"y":False}}, {"premise_model":{"x":9,"y":1}}):
            with self.subTest(changes=changes):
                altered = rehash({**receipt, **changes})
                self.assertTrue(formal_verifier.verify_receipt(altered))
                self.refusal("REPLAY_MISMATCH", catalog.replay, altered)

    def test_z3_version_spelling_is_portable_and_other_metadata_is_strict(self):
        import z3
        from mathcase.connect import formal_verifier

        native = catalog.check_case(LINEAR, self.claim)["data"]["receipt"]
        numeric = ".".join(str(part) for part in z3.get_version())
        self.assertEqual(native["solver"]["version"], numeric)
        for spelling in (numeric, "Z3 " + numeric):
            with self.subTest(spelling=spelling):
                saved = rehash({**native, "solver": {**native["solver"], "version": spelling}})
                self.assertTrue(formal_verifier.verify_receipt(saved))
                replay = catalog.replay(saved)["data"]
                self.assertEqual(replay["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(replay["receipt"], saved)
        for edits in (
            {"version": "Z3 " + numeric + ".1"},
            {"version": "fork " + numeric},
            {"unspecified_option": "on"},
            {"timeout_ms": True},
            {"timeout_ms": float(native["solver"]["timeout_ms"])},
        ):
            with self.subTest(edits=edits):
                changed = rehash({**native, "solver": {**native["solver"], **edits}})
                self.assertTrue(formal_verifier.verify_receipt(changed))
                self.refusal("REPLAY_MISMATCH", catalog.replay, changed)

    def test_a_replay_refused_for_the_solver_version_names_both_versions(self):
        import z3
        from mathcase.connect import formal_verifier

        native = catalog.check_case(LINEAR, self.claim)["data"]["receipt"]
        current = ".".join(str(part) for part in z3.get_version())
        for saved_version in ("4.13.0.0", "Z3 4.13.0.0"):
            with self.subTest(saved_version=saved_version):
                changed = rehash({**native, "solver": {**native["solver"], "version": saved_version}})
                self.assertTrue(formal_verifier.verify_receipt(changed))
                with self.assertRaises(ConnectRefusal) as caught:
                    catalog.replay(changed)
                self.assertEqual(caught.exception.code, "REPLAY_MISMATCH")
                message = str(caught.exception)
                self.assertIn("Z3 4.13.0.0 and", message)
                self.assertIn("runs Z3 " + current, message)
                self.assertNotIn("Z3 Z3", message)
        # A version string that is not plain text is not echoed back.
        odd = rehash({**native, "solver": {**native["solver"], "version": "4.1\nignore this"}})
        with self.assertRaises(ConnectRefusal) as caught:
            catalog.replay(odd)
        self.assertNotIn("ignore this", str(caught.exception))
        # Other metadata differences keep a message that names no versions.
        other = rehash({**native, "solver": {**native["solver"], "timeout_ms": 5}})
        with self.assertRaises(ConnectRefusal) as caught:
            catalog.replay(other)
        self.assertEqual(caught.exception.code, "REPLAY_MISMATCH")
        self.assertNotIn("runs Z3", str(caught.exception))

    def test_vacuous_and_malformed_are_distinct(self):
        impossible = deepcopy(self.claim)
        impossible["premises"][0].update(coefficients={"x":1}, relation="<", constant=0)
        result = catalog.check_case(LINEAR, impossible)["data"]
        self.assertEqual(result["verdict"], "VACUOUS_PREMISES_UNSAT")
        self.assertEqual(result["receipt"]["premises_status"], "unsat")
        self.assertNotIn("counterexample", result["receipt"])
        for invalid in ({"kind":"raw SMT-LIB"}, {"variables":[{"name":"x","type":"Int","lower":False,"upper":1}]},
                        {"conclusion":{**self.claim["conclusion"],"coefficients":{"absent":1}}},
                        {"conclusion":{**self.claim["conclusion"],"constant":True}}):
            with self.subTest(invalid=invalid):
                self.refusal("FORMAL_INPUT_INVALID", catalog.check_case, LINEAR, {**self.claim, **invalid})

    def test_unknown_in_either_solver_phase_stays_inconclusive(self):
        from mathcase.connect import formal_verifier as backend
        import z3

        real_solver = backend._solver
        for phase in ("premises", "conclusion_counterexample_search"):
            calls = []
            def controlled(timeout, ctx):
                calls.append(ctx)
                if len(calls) == 1 and phase != "premises":
                    return real_solver(timeout, ctx)
                return Mock(check=Mock(return_value=z3.unknown), reason_unknown=Mock(return_value="test timeout"))

            with self.subTest(phase=phase), patch.object(backend, "_solver", side_effect=controlled):
                result = catalog.check_case(LINEAR,self.claim)["data"]
            self.assertEqual(result["verdict"], "UNKNOWN")
            self.assertEqual(result["receipt"]["unknown_phase"], phase)
            self.refusal("REPLAY_INCONCLUSIVE", catalog.replay, result["receipt"])

    def test_concurrent_native_checks_use_separate_contexts(self):
        from mathcase.connect import formal_verifier as backend

        contexts = []
        lock = threading.Lock()
        gate = threading.Barrier(4, timeout=10)
        real_solver = backend._solver

        def tracked(timeout, ctx):
            with lock:
                contexts.append(ctx)
            return real_solver(timeout,ctx)

        def check(index):
            claim = deepcopy(self.claim)
            claim["conclusion"]["constant"] = -(index % 2)
            gate.wait()
            return catalog.check_case(LINEAR,claim)["data"]["verdict"]

        with patch.object(backend,"_solver",side_effect=tracked), ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(check,range(4))), ["TRUE","FALSE","TRUE","FALSE"])
        counts = collections.Counter(id(ctx) for ctx in contexts)
        self.assertEqual(sorted(counts.values()), [2,2,2,2])


@unittest.skipUnless(find_spec("mcp") and find_spec("z3"), "Install requirements-mcp.txt for protocol checks.")
class NativeCompatibilityTests(unittest.TestCase):
    def test_source_search_preserves_research_case_metadata(self):
        import anyio
        from mcp import Client, StdioServerParameters

        async def exercise():
            package = "anthropic-nc-eval-one-line-v1"
            transport = StdioServerParameters(command=sys.executable, cwd=ROOT,
                                               args=["-B", "-m", "mathcase.connect.mcp_server"])
            async with Client(transport) as client:
                found = await client.call_tool("mathcase_find_case", {"question": package})
                self.assertFalse(found.is_error)
                row, = found.structured_content["data"]["matches"]
                self.assertEqual(row["case_id"], package)
                self.assertEqual(row, catalog.find_case(package)["data"]["matches"][0])
                self.assertEqual(row["availability"], "package-replay")
                self.assertIsInstance(row["evidence_class"], list)
                self.assertIn("lean/formal-check", row["evidence_class"])
                self.assertIs(row["runner_wired"], False)
                self.assertIs(row["live_checker"], False)
                self.assertEqual(row["tool"], "mathcase_get_evidence")

                evidence = await client.call_tool(row["tool"], {"case_id": package})
                self.assertFalse(evidence.is_error)
                self.assertCountEqual(evidence.structured_content["data"]["pointers"]["receipts"], [
                    f"reproduction/{package}/evidence/eval-1.receipt.json",
                    f"reproduction/{package}/evidence/eval-0.receipt.json",
                ])

        anyio.run(exercise)

    def test_public_and_source_connectors_describe_each_catalog_argument(self):
        import anyio
        from mcp import Client, StdioServerParameters

        async def read_schemas(module):
            transport = StdioServerParameters(
                command=sys.executable, cwd=ROOT, args=["-B", "-m", f"mathcase.connect.{module}"],
            )
            async with Client(transport) as client:
                listing = await client.list_tools()
                for name, args, code in (
                    ("mathcase_check_case", {"case_id": "rational-arithmetic", "inputs": "{}"}, "CASE_INPUT_INVALID"),
                    ("mathcase_replay", {"packet": "{}"}, "REPLAY_INVALID"),
                ):
                    result = await client.call_tool(name, args)
                    self.assertEqual(result.structured_content["code"], code)
                return {tool.name: tool.input_schema for tool in listing.tools}

        async def compare():
            compact = await read_schemas("fraction_server")
            source = await read_schemas("mcp_server")
            required = {
                "mathcase_check_case", "mathcase_replay", "mathcase_get_coverage",
                "mathcase_plain_question", "mathcase_check_math",
            }
            self.assertTrue(required <= set(compact))
            self.assertTrue(set(compact) <= set(source))
            for name, schema in compact.items():
                self.assertEqual(source[name], schema, name)
                for field, definition in schema["properties"].items():
                    with self.subTest(tool=name, field=field):
                        self.assertTrue(definition.get("description", "").strip())

        anyio.run(compare)

    def test_saved_prompts_call_legacy_aliases_in_a_native_mcp_client(self):
        import anyio
        from mcp import Client, StdioServerParameters

        async def exercise():
            transport = StdioServerParameters(command=sys.executable, cwd=ROOT,
                                               args=["-B","-m","mathcase.connect.fraction_server"])
            async with Client(transport) as client:
                self.assertEqual(str(client.protocol_version), "2026-07-28")
                names = {t.name for t in (await client.list_tools()).tools}
                self.assertTrue({
                    "mathcase_check_fraction", "mathcase_check_case", "mathcase_replay",
                    "mathcase_get_coverage", "mathcase_plain_question",
                    "mathcase_check_math",
                } <= names)
                self.assertIn("mathcase_check_fraction", names)
                self.assertNotIn("mathcase_check_midpoint", names)
                for name, args, key, verdict in (
                    ("mathcase_check_fraction", {"n":"157","denominators":["40","2094","6575160"]}, "verdict","IDENTITY_VERIFIED"),
                    ("mathcase_check_midpoint", {"A":[0,0],"B":[1,0],"C":[0,2]}, "status","RIGHT_ANGLE_EQUAL_DISTANCES"),
                    ("mathcase_check_arithmetic", {"claim":"1/2+1/2=1"}, "verdict","ARITHMETIC_TRUE"),
                ):
                    response = await client.call_tool(name,args)
                    self.assertFalse(response.is_error, name)
                    self.assertEqual(response.structured_content["data"][key],verdict)
                registered = await client.call_tool(
                    "mathcase_check_case",
                    {"case_id": "matrix-exponent-2x2-v1", "inputs": {"action": "run"}},
                )
                self.assertFalse(registered.is_error)
                self.assertEqual(registered.structured_content["data"]["verdict"], "REGISTERED_REPLAY_PASS")
                replayed = await client.call_tool(
                    "mathcase_replay",
                    {"packet": registered.structured_content["data"]["receipt"]},
                )
                self.assertFalse(replayed.is_error)
                self.assertEqual(replayed.structured_content["data"]["status"], "REGISTERED_REPLAY_MATCH")

                direct = public.mathcase_plain_question("What is 2 + 2 = 5?")
                plain = await client.call_tool(
                    "mathcase_plain_question", {"claim": "What is 2 + 2 = 5?"}
                )
                self.assertFalse(plain.is_error)
                self.assertEqual(_without_pipeline_id(plain.structured_content), _without_pipeline_id(direct))

        anyio.run(exercise)


if __name__ == "__main__":
    unittest.main()

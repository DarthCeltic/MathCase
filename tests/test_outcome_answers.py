"""The Answer line says what happened; "did not certify" is kept for when nothing was verified or computed."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path
from unittest import mock

from mathcase.connect import fraction_server, registered_replay
from mathcase.connect.answer_printout import render_printout

ROOT = Path(__file__).resolve().parents[1]
NONE = "MathCase did not certify an answer."
COMPUTED = "Computed; no claimed value was compared. "
REPLAYED = "The receipt was replayed and matched. Recorded verdict: "
M127 = str(2**127 - 1)
CITED = (
    " Checked with exact arithmetic, resting on a cited result named in the answer. "
    "MathCase did not check that result itself. Not yet proved in Lean. Rests on: "
)
TRUE, FALSE, VERIFIED = "the claim was found true", "the claim was found false", "the claim was verified"


def answer(result: dict) -> str:
    lines = render_printout(result).splitlines()
    return next(line for line in lines if line.startswith("**Answer:** "))[12:]


def _concrete(operation, arguments, expected=None):
    return ("bounded-concrete-math", {"operation": operation, "arguments": arguments, "expected": expected})


def _ratio(a, b):
    return {"numerator": a, "denominator": b}


_DERIVATIVE = {"coefficients": [1, 0, 1], "x": _ratio(2, 1)}
_ORBIT = {"mu_m3_s2": "398600441800000", "radius_m": "7000000", "expected_numerator": "3986004418"}
_ODD = {"left_parity": "odd", "right_parity": "odd"}

# (label, (case_id, inputs), the Answer line of the check, the recorded verdict and words of its replay)
CASES = [
    ("derivative-true", ("polynomial-derivative", {**_DERIVATIVE, "expected": _ratio(4, 1)}),
     "Verified: the derivative at x = 2 is 4, as claimed.", ("DERIVATIVE_VERIFIED", VERIFIED)),
    ("derivative-false", ("polynomial-derivative", {**_DERIVATIVE, "expected": _ratio(5, 1)}),
     "False: the derivative at x = 2 is 4, not 5.", ("DERIVATIVE_FALSE", FALSE)),
    ("probability-true", ("finite-binomial-probability", {"n": 4, "k": 2, "expected_numerator": "3", "expected_denominator": "8"}),
     "Verified: the probability of exactly 2 successes in 4 fair trials is 3/8, as claimed.", ("PROBABILITY_VERIFIED", VERIFIED)),
    ("probability-false", ("finite-binomial-probability", {"n": 4, "k": 2, "expected_numerator": "1", "expected_denominator": "2"}),
     "False: the probability of exactly 2 successes in 4 fair trials is 3/8, not 1/2.", ("PROBABILITY_FALSE", FALSE)),
    ("kit-order", ("kit-order", {"target_kits": 120, "on_hand_kits": 9, "kits_per_pack": 18, "unusable_per_pack": 3,
                                 "loss_assumption": "fixed-per-pack"}),
     COMPUTED + "Minimum packs: 8. Total usable kits: 129. Surplus kits: 9.",
     ("KIT_ORDER_VERIFIED", "a value was computed")),
    ("orbital-true", ("orbital-escape-speed-squared", {**_ORBIT, "expected_denominator": "35"}),
     "Verified: in the stated point-mass model the escape speed squared is 3986004418/35 m^2/s^2, as claimed.",
     ("MODEL_RELATION_VERIFIED", VERIFIED)),
    ("orbital-false", ("orbital-escape-speed-squared", {**_ORBIT, "expected_denominator": "36"}),
     "False: in the stated point-mass model the escape speed squared is 3986004418/35 m^2/s^2, not 1993002209/18.",
     ("MODEL_RELATION_FALSE", FALSE)),
    ("composite", ("integer-primality-factorization", {"n": "360"}),
     COMPUTED + "360 = 2^3 × 3^2 × 5, so it is composite.", ("COMPOSITE", "the number was found composite")),
    ("prime", ("integer-primality-factorization", {"n": "97"}),
     COMPUTED + "97 is prime.", ("PRIME", "the number was found prime")),
    ("quadratic", ("quadratic-rational-roots", {"coefficients": [1, -5, 6]}),
     "x = 2, 3.", ("EXACT_RATIONAL_SOLUTIONS", "exact rational roots were found")),
    ("parity-true", ("odd-sum-parity", {**_ODD, "conclusion_parity": "even"}),
     "Verified: the sum of two odd integers is even.", ("PARITY_VERIFIED", VERIFIED)),
    ("parity-false", ("odd-sum-parity", {**_ODD, "conclusion_parity": "odd"}),
     "False: the sum of two odd integers is not odd; it is even (1 + 1 = 2).", ("PARITY_CLAIM_FALSE", FALSE)),
    ("descent-proved", ("diagonal-quadratic-modular-descent", {"coefficients": [-4, 5, -2], "prime": 5}),
     "Verified: the only integer solution of (-4)x^2 + (5)y^2 + (-2)z^2 = 0 is x = y = z = 0.",
     ("ONLY_ZERO_INTEGER_SOLUTION", "only the zero integer solution exists")),
    ("descent-inconclusive", ("diagonal-quadratic-modular-descent", {"coefficients": [1, 1, -2], "prime": 3}),
     "Undecided: this modular test leaves integer solutions of (1)x^2 + (1)y^2 + (-2)z^2 = 0 open.",
     ("INCONCLUSIVE_MODULUS", "the modular test did not decide the equation")),
    ("ising", ("ising-fixed-eight-by-eight-cut-counts", {"side": 8, "marked_sites": 32, "max_deficit": 12}),
     None, ("FINITE_COUNTS_VERIFIED", "a value was computed")),
    ("fraction-true", ("egyptian-fractions", {"n": "5", "denominators": ["2", "4", "20"]}),
     None, ("IDENTITY_VERIFIED", VERIFIED)),
    ("fraction-false", ("egyptian-fractions", {"n": "5", "denominators": ["2", "4", "21"]}),
     None, ("IDENTITY_FALSE", FALSE)),
    ("midpoint-right", ("right-triangle-midpoint", {"A": [0, 0], "B": [4, 0], "C": [0, 6]}),
     COMPUTED + "The vectors are perpendicular, and the midpoint is equally far from all three corners.",
     ("RIGHT_ANGLE_EQUAL_DISTANCES", "a right angle with equal distances")),
    ("midpoint-not-right", ("right-triangle-midpoint", {"A": [0, 0], "B": [4, 0], "C": [1, 1]}),
     COMPUTED + "The two vectors are not perpendicular, so the right-triangle theorem does not apply to this input.",
     ("NOT_RIGHT_ANGLE", "not a right angle, so the theorem does not apply")),
    ("arithmetic-true", ("rational-arithmetic", {"claim": "2 + 2 = 4"}), None, ("ARITHMETIC_TRUE", TRUE)),
    ("arithmetic-false", ("rational-arithmetic", {"claim": "2 + 2 = 5"}), None, ("ARITHMETIC_FALSE", FALSE)),
    ("concrete-computed", _concrete("gcd", {"a": 12, "b": 18}), COMPUTED + "gcd(12, 18) = 6.",
     ("CONCRETE_COMPUTED", "computed; no claimed value was compared")),
    ("concrete-true", _concrete("gcd", {"a": 12, "b": 18}, 6), "True — gcd(12, 18) = 6", ("CONCRETE_TRUE", TRUE)),
    ("concrete-false", _concrete("gcd", {"a": 12, "b": 18}, 5), "False — gcd(12, 18) = 6, not 5", ("CONCRETE_FALSE", FALSE)),
    ("not-prime-as-claimed", _concrete("is_prime", {"n": 91}, False), "True — 91 is not prime", ("CONCRETE_TRUE", TRUE)),
    ("not-prime-against-claim", _concrete("is_prime", {"n": 91}, True), "False — 91 is not prime", ("CONCRETE_FALSE", FALSE)),
]

STRUCTURED = [
    ("primality", "97", "prime"), ("primality", "91", "prime"), ("gcd", "12,18", "6"),
    ("primality", "1000000000039", "prime"), ("primality", M127, "composite"), ("prime_count", "10^20", "1"),
    ("prime_count", "10^30", "1"), ("idoneal", "1848", "idoneal"),
]

# Each rests on something MathCase did not check: (operation, arguments, rests_on)
CITED_REPLAYS = [
    ("is_prime", {"n": 1000000000039}, "proved theorem"),
    ("is_prime", {"n": M127}, "generalized Riemann hypothesis, proof reported by others"),
    ("prime_count", {"limit": "1" + "0" * 20, "inclusive": True}, "proved theorem"),
    ("prime_count", {"limit": "1" + "0" * 30, "inclusive": True}, "Riemann hypothesis, proof reported by others"),
]


def check(case_id, inputs):
    return fraction_server.mathcase_check_case(case_id, inputs)


def replay_of(result):
    data = result["data"]
    return fraction_server.mathcase_replay(data.get("case_packet") or data["receipt"])


def live_packages():
    rows = json.loads((ROOT / "reproduction" / "CASE_REGISTRY.json").read_text(encoding="utf-8"))["entries"]
    return [row["id"] for row in rows if row["status"] == "runnable" and registered_replay.is_live(row["id"])]


class CheckAnswerTests(unittest.TestCase):
    def test_every_verdict_of_a_registered_case_is_said(self):
        for label, case, expected, (verdict, _) in CASES:
            with self.subTest(label=label):
                result = check(*case)
                self.assertFalse(result.get("refused"), result)
                data = result["data"]
                self.assertEqual(data.get("verdict", data.get("status")), verdict)
                line = answer(result)
                self.assertNotEqual(line, NONE)
                if expected is not None:
                    self.assertEqual(line, expected)

    def test_a_linear_verdict_is_said_without_running_a_solver(self):
        for verdict, expected in (
            ("TRUE", "Verified: the conclusion follows from the premises for every integer within the stated bounds."),
            ("FALSE", "False: the conclusion does not follow from the premises; counterexample x = 1, y = 2."),
            ("VACUOUS_PREMISES_UNSAT", "No values within the bounds satisfy all premises, so the conclusion was not tested."),
        ):
            receipt = {"schema": "mathcase-formal-affine-int-v1", "verdict": verdict, "counterexample": {"x": 1, "y": 2}}
            with self.subTest(verdict=verdict):
                self.assertEqual(answer({"data": {"verdict": verdict, "receipt": receipt}}), expected)
        for verdict in ("UNKNOWN", "INVALID_INPUT", "SOMETHING_NEW"):
            receipt = {"schema": "mathcase-formal-affine-int-v1", "verdict": verdict}
            with self.subTest(verdict=verdict):
                self.assertEqual(answer({"data": {"verdict": verdict, "receipt": receipt}}), NONE)


class ReplayAnswerTests(unittest.TestCase):
    def test_a_replay_says_it_matched_and_repeats_the_recorded_verdict(self):
        for label, case, _, (verdict, words) in CASES:
            with self.subTest(label=label):
                line = answer(replay_of(check(*case)))
                self.assertTrue(line.startswith(f"{REPLAYED}{verdict} ({words})."), line)

    def test_a_replayed_computed_value_is_stated(self):
        line = answer(replay_of(check(*_concrete("gcd", {"a": 12, "b": 18}))))
        self.assertEqual(line, REPLAYED + "CONCRETE_COMPUTED (computed; no claimed value was compared). gcd(12, 18) = 6.")

    def test_structured_receipts_replay_with_their_verdict_and_basis(self):
        for kind, problem, claim in STRUCTURED:
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, claim)
                if result.get("refused"):
                    continue
                verdict = result["data"]["receipt"]["verdict"]
                line = answer(replay_of(result))
                self.assertTrue(line.startswith(f"{REPLAYED}{verdict} ("), line)
                rests = result["data"]["receipt"]["result"].get("rests_on") if isinstance(result["data"]["receipt"]["result"], dict) else None
                if rests not in (None, "exact computation"):
                    self.assertTrue(line.endswith(CITED + rests + "."), line)

    def test_a_replayed_cited_receipt_names_what_it_rests_on(self):
        for operation, arguments, rests in CITED_REPLAYS:
            with self.subTest(operation=operation, rests=rests):
                result = replay_of(check(*_concrete(operation, arguments)))
                line = answer(result)
                self.assertTrue(line.startswith(REPLAYED + "CONCRETE_COMPUTED"), line)
                self.assertTrue(line.endswith(CITED + rests + "."), line)
                self.assertIn("resting on a cited result", render_printout(result).split("**Not checked:**")[1])

    def test_a_replayed_idoneal_receipt_names_its_equivalence(self):
        line = answer(replay_of(check(*_concrete("is_idoneal", {"n": 1848}, True))))
        self.assertIn("Kani 2011, Remark 35(b)", line)

    def test_replays_that_recompute_nothing_say_so(self):
        saved = {"verdict": "RECEIPT_VERIFIED", "replay_mode": "saved-native-receipt",
                 "receipt": {"schema": "mathcase-public-prime-sqrt2-source-replay-v1", "status": "PASS"}}
        self.assertEqual(answer({"data": saved}),
                         "The saved receipt matched the pinned record; nothing was run again. Recorded status: PASS.")
        guided = {"verdict": "RECEIPT_VERIFIED", "status": "REPLAY_MATCH",
                  "receipt": {"schema": "mathcase-guided-receipt-v1"}}
        self.assertEqual(answer({"data": guided}),
                         "The receipt's fingerprint matches its contents; nothing was recomputed.")
        guided["receipt"]["schema"] = "mathcase-guided-receipt-v2"
        self.assertEqual(answer({"data": guided}), "The receipt was replayed and matched. It records no single verdict.")

    def test_an_older_superseded_receipt_does_not_present_its_verdict(self):
        data = {"verdict": "LEGACY_RECEIPT_SUPERSEDED", "legacy_receipt": {"verdict": "ARITHMETIC_TRUE"},
                "corrected_check": {"verdict": "ARITHMETIC_FALSE"}}
        self.assertEqual(answer({"data": data}),
                         "This receipt is superseded: the current checker reads the claim differently, so its recorded "
                         "verdict is not current. The current check gives ARITHMETIC_FALSE.")
        self.assertEqual(answer({"data": {"verdict": "LEGACY_RECEIPT_REVIEW_REQUIRED"}}), NONE)


class RegisteredPackageTests(unittest.TestCase):
    """Every runnable registered example, with the checker process replaced: no checker or Lean runs here."""

    def test_no_passed_package_check_prints_the_uncertified_sentence(self):
        packages = live_packages()
        self.assertEqual(len(packages), 23)
        for code, words in ((0, "passed"), (1, "failed")):
            completed = mock.Mock(returncode=code, stdout=b"", stderr=b"")
            with mock.patch.object(registered_replay.subprocess, "run", return_value=completed), \
                    mock.patch.object(registered_replay, "_resolve_pinned_lean", return_value=Path("lean")), \
                    mock.patch.object(registered_replay, "_stable_stdout_bytes", return_value=b""):
                for package in packages:
                    with self.subTest(package=package, code=code):
                        result = check(package, {"action": "run"})
                        title = registered_replay.BRIDGE_RECORDS[package]["title"] \
                            if package in registered_replay.BRIDGE_RECORDS else None
                        line = answer(result)
                        if title is not None:
                            self.assertNotEqual(line, NONE)
                            self.assertIn(words, line)
                            self.assertEqual(answer(replay_of(result)), "The receipt was replayed and matched. " + line)


class NothingCertifiedTests(unittest.TestCase):
    def test_every_refusal_code_keeps_the_sentence(self):
        codes = set()
        for path in (ROOT / "mathcase" / "connect").glob("*.py"):
            codes.update(re.findall(r'(?:ConnectRefusal|_refusal)\(\s*"([A-Z][A-Z0-9_]+)"', path.read_text(encoding="utf-8")))
        self.assertIn("RECEIPT_SUPERSEDED", codes)
        for code in sorted(codes):
            with self.subTest(code=code):
                self.assertEqual(answer({"refused": True, "code": code, "why": "No."}), NONE)

    def test_actual_refusals_keep_the_sentence(self):
        for label, result in (
            ("input", check("bounded-concrete-math", {})),
            ("unknown case", check("no-such-case", {})),
            ("replay", fraction_server.mathcase_replay({"schema": "no-such-schema"})),
            ("undecided", fraction_server.mathcase_check_math("prime_count", "10^30", "14692398897720000000000000000")),
        ):
            with self.subTest(label=label):
                self.assertTrue(result.get("refused"), result)
                self.assertEqual(answer(result), NONE)

    def test_unknown_and_unchecked_values_keep_the_sentence(self):
        for verdict in ("", "NOT_INTERPRETED", "NOT_CHECKED", "NOT_RUN", "SOMETHING_NEW"):
            for receipt in (None, {"schema": "unknown"}, {"schema": "unknown", "verdict": verdict}):
                data = {"verdict": verdict}
                if receipt is not None:
                    data["receipt"] = receipt
                with self.subTest(data=data):
                    self.assertEqual(answer({"data": data}), NONE)
        # A verdict the receipt does not record is not repeated.
        self.assertEqual(answer({"data": {"verdict": "PARITY_VERIFIED", "receipt": {"schema": "unknown"}}}), NONE)


if __name__ == "__main__":
    unittest.main()

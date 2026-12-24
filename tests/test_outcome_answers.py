"""The Answer line says what happened; "did not certify" is kept for when nothing was verified or computed."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

from mathcase.connect import concrete_math, fraction_server, guided_loop, integer_parity, number_theory, pipeline, registered_replay
from mathcase.connect.answer_printout import render_printout

ROOT = Path(__file__).resolve().parents[1]
NONE = "MathCase did not certify an answer."
COMPUTED = "Computed; no claimed value was compared. "
REPLAYED = "The receipt was replayed and matched. Recorded verdict: "
M127 = str(2**127 - 1)
CITED = (
    " Checked with exact arithmetic, resting on a cited result recorded in the receipt. "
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
        for verdict in ("INVALID_INPUT", "SOMETHING_NEW"):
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
                    self.assertTrue(line.endswith(cited_words(rests)), line)

    def test_a_replayed_cited_receipt_names_what_it_rests_on(self):
        for operation, arguments, rests in CITED_REPLAYS:
            with self.subTest(operation=operation, rests=rests):
                result = replay_of(check(*_concrete(operation, arguments)))
                line = answer(result)
                self.assertTrue(line.startswith(REPLAYED + "CONCRETE_COMPUTED"), line)
                self.assertTrue(line.endswith(cited_words(rests)), line)
                basis = GENERALIZED_BASIS if rests == number_theory.REST_GRH else "resting on a cited result"
                self.assertIn(basis, render_printout(result).split("**Not checked:**")[1])

    def test_a_replayed_idoneal_receipt_names_its_equivalence(self):
        line = answer(replay_of(check(*_concrete("is_idoneal", {"n": 1848}, True))))
        self.assertIn("Kani 2011, Remark 35(b)", line)

    def test_replays_that_recompute_nothing_say_so(self):
        saved = {"verdict": "RECEIPT_VERIFIED", "replay_mode": "saved-native-receipt",
                 "receipt": {"schema": "mathcase-public-prime-sqrt2-source-replay-v1", "status": "PASS"}}
        self.assertEqual(answer({"data": saved}),
                         "The saved record's fields were validated; nothing was run again. Recorded status: PASS.")
        guided = {"verdict": "RECEIPT_VERIFIED", "status": "REPLAY_MATCH",
                  "receipt": {"schema": "mathcase-guided-receipt-v1"}}
        self.assertEqual(answer({"data": guided}),
                         "The receipt's fingerprint matches its contents; nothing was recomputed.")
        guided["receipt"]["schema"] = "mathcase-guided-receipt-v2"
        self.assertEqual(answer({"data": guided}),
                         "The receipt's fingerprints match its contents. It links no check, so nothing was run again.")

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
                            self.assertIn("validated" if result["data"]["receipt"].get("replay_mode") else words, line)
                            if code == 0 and not result["data"]["receipt"].get("replay_mode"):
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


def _shown(result):
    """The lines that say what was done."""
    return " ".join(line for line in render_printout(result).splitlines()
                    if line.startswith(("**Answer:**", "- ", "**How MathCase checked it:**")))


FIXTURES = ROOT / "tests" / "fixtures"


def saved_receipts():
    return {f"{name}:{key}": receipt
            for name in ("receipts_before_rests_on.json", "receipts_before_attribution.json")
            for key, receipt in json.loads((FIXTURES / name).read_text(encoding="utf-8")).items()}


def legacy_cited():
    """Saved before "rests_on" existed, and resting on a hypothesis or a bound."""
    found = {}
    for name, receipt in saved_receipts().items():
        part = receipt.get("evidence") or receipt.get("result")
        if isinstance(part, dict) and "rests_on" not in part and (
                part.get("hypothesis") not in (None, "none") or part.get("exact") is False):
            found[name] = receipt
    return found


class NothingRunAgainTests(unittest.TestCase):
    """A replay claims a re-run only when a process ran."""

    def _no_process(self):
        return (mock.patch.object(registered_replay.subprocess, "run", side_effect=AssertionError("ran")),
                mock.patch.object(registered_replay.subprocess, "Popen", side_effect=AssertionError("ran")))

    def test_every_package_that_runs_no_process_says_nothing_was_run(self):
        saved = [p for p, row in registered_replay.FLAGSHIPS.items() if row.get("saved_native_receipt")]
        self.assertEqual(saved, ["prime-sqrt2-source-replay-v1"])
        run_patch, popen_patch = self._no_process()
        with run_patch, popen_patch:
            for package in saved:
                envelope = registered_replay.run(package)
                for label, result in (("run", {"data": {"status": envelope["status"], "receipt": envelope}}),
                                      ("replay", fraction_server.mathcase_replay(envelope))):
                    with self.subTest(package=package, label=label):
                        self.assertFalse(result.get("refused"), result)
                        text = _shown(result)
                        self.assertIn("fields", answer(result))
                        self.assertIn("nothing was run again", answer(result))
                        for claim in ("replayed", "passed", "Replay compares", "exit code"):
                            self.assertNotIn(claim, text)

    def test_every_other_package_claims_a_replay_only_after_a_process_ran(self):
        others = [p for p, row in registered_replay.FLAGSHIPS.items() if not row.get("saved_native_receipt")]
        self.assertEqual(len(others), 33)
        completed = mock.Mock(returncode=0, stdout=b"", stderr=b"")
        with mock.patch.object(registered_replay.subprocess, "run", return_value=completed) as process, \
                mock.patch.object(registered_replay, "_resolve_pinned_lean", return_value=Path("lean")), \
                mock.patch.object(registered_replay, "_stable_stdout_bytes", return_value=b""):
            for package in others:
                with self.subTest(package=package):
                    envelope = registered_replay.run(package)
                    before = process.call_count
                    result = fraction_server.mathcase_replay(envelope)
                    self.assertGreater(process.call_count, before)
                    self.assertTrue(answer(result).startswith("The receipt was replayed and matched. "), answer(result))


class RecordedFailureTests(unittest.TestCase):
    def test_a_replayed_failure_or_timeout_leads_with_the_outcome(self):
        package = "matrix-exponent-2x2-v1"
        title = registered_replay.BRIDGE_RECORDS[package]["title"]
        for label, outcome, expected in (
            ("fail", {"return_value": mock.Mock(returncode=1, stdout=b"", stderr=b"")},
             f"The recorded result is a failed check for {title}, and running the package checker again reproduced "
             "that failure. No result was verified."),
            ("timeout", {"side_effect": subprocess.TimeoutExpired("checker", 1)},
             f"The recorded result is a timed-out check for {title}, and running the package checker again timed out "
             "too. No result was verified."),
        ):
            with self.subTest(label=label), mock.patch.object(registered_replay.subprocess, "run", **outcome):
                envelope = registered_replay.run(package)
                self.assertEqual(answer(fraction_server.mathcase_replay(envelope)), expected)


GENERALIZED_BASIS = "resting on the generalized Riemann hypothesis for Dirichlet L-functions"


def cited_words(rests: str) -> str:
    if rests != number_theory.REST_GRH:
        return CITED + rests + "."
    return (f" Checked with exact arithmetic, {GENERALIZED_BASIS}. MathCase did not check that hypothesis. "
            f'Not yet proved in Lean. Recorded value: "{rests}". {number_theory.GRH_UNCHECKED}')


def current_reading_words(current: str) -> str:
    if current != number_theory.REST_GRH:
        return f" Current reading: {current}."
    return (" Current reading: the generalized Riemann hypothesis for Dirichlet L-functions. "
            f"{number_theory.GRH_UNCHECKED}")


class OlderReceiptTests(unittest.TestCase):
    def test_a_receipt_without_rests_on_names_what_it_records(self):
        saved = legacy_cited()
        self.assertEqual(len(saved), 6)
        for name, receipt in saved.items():
            with self.subTest(name=name):
                result = fraction_server.mathcase_replay(receipt)
                printout = render_printout(result)
                self.assertNotIn("named in the answer", printout)
                if "prime_count" in name:
                    named = "resting on a cited result (the receipt records that its bound needs the Riemann hypothesis)"
                    current = number_theory.REST_RIEMANN
                else:
                    named = GENERALIZED_BASIS
                    current = number_theory.REST_GRH
                self.assertIn(named, answer(result))
                self.assertTrue(answer(result).endswith(current_reading_words(current)), answer(result))
                self.assertIn(named, printout.split("**Not checked:**")[1])

    def test_a_cited_basis_the_receipt_does_not_name_is_said_to_be_unnamed(self):
        receipt = {"schema": "mathcase-number-theory-v1", "kind": "prime_count", "verdict": "NUMBER_FALSE",
                   "result": {"exact": False}}
        line = answer({"data": {"verdict": "RECEIPT_VERIFIED", "receipt": receipt}})
        self.assertIn("resting on a cited basis that the receipt records without naming it", line)
        self.assertNotIn("named in the answer", line)

    def test_a_replaced_label_is_shown_as_the_recorded_value_with_its_current_reading(self):
        older = {name: receipt for name, receipt in saved_receipts().items()
                 if number_theory.EARLIER_REST_RIEMANN in json.dumps(receipt.get("evidence") or receipt.get("result"))}
        self.assertTrue(older)
        for name, receipt in older.items():
            with self.subTest(name=name):
                line = answer(fraction_server.mathcase_replay(receipt))
                current = number_theory.REST_RIEMANN if "prime_count" in name else number_theory.REST_GRH
                self.assertNotIn("Rests on: certified", line)
                self.assertTrue(line.endswith(
                    ' Recorded value: "certified Riemann proof", an older label this version has replaced. '
                    + current_reading_words(current).lstrip()), line)

    @unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the board's script")
    def test_the_board_says_what_the_printout_says_about_saved_receipts(self):
        receipts = saved_receipts()
        receipts["idoneal"] = check(*_concrete("is_idoneal", {"n": 1848}, True))["data"]["receipt"]
        run = subprocess.run([shutil.which("node"), "scripts/test_board_checked_line.cjs", "--lines"], cwd=ROOT,
                             input=json.dumps(receipts), capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        board = json.loads(run.stdout)
        for name, receipt in receipts.items():
            with self.subTest(name=name):
                words = number_theory.rests_caveat(receipt)
                self.assertEqual(board[name], f"Checked: exact computation{words}. Not checked: a Lean kernel proof "
                                              "for this statement yet.")


class SmallLineTests(unittest.TestCase):
    def test_a_solver_that_did_not_decide_says_undecided(self):
        receipt = {"schema": "mathcase-formal-affine-int-v1", "verdict": "UNKNOWN"}
        self.assertEqual(answer({"data": {"verdict": "UNKNOWN", "receipt": receipt}}),
                         "Undecided: the solver ran and did not decide whether the conclusion follows from the premises.")

    def test_no_line_prints_none(self):
        for data in ({"verdict": "LEGACY_RECEIPT_SUPERSEDED"},
                     {"verdict": "LEGACY_RECEIPT_SUPERSEDED", "corrected_check": {"status": "NOT_RUN"}}):
            with self.subTest(data=data):
                line = answer({"data": data})
                self.assertNotIn("None", line)
                self.assertTrue(line.endswith("No current verdict is recorded."), line)
        saved = {"verdict": "RECEIPT_VERIFIED", "replay_mode": "saved-native-receipt", "receipt": {"schema": "x"}}
        self.assertNotIn("None", answer({"data": saved}))

    def test_an_unknown_recorded_verdict_says_it_is_unknown(self):
        data = {"verdict": "RECEIPT_VERIFIED", "receipt": {"schema": "x", "verdict": "SOMETHING_NEW"}}
        self.assertEqual(answer({"data": data}), REPLAYED + "SOMETHING_NEW (not a verdict this version recognises).")

    def test_a_replay_still_shows_what_the_receipt_holds(self):
        for label, result, tail in (
            ("roots", check("quadratic-rational-roots", {"coefficients": [1, -5, 6]}), " x = 2, 3."),
            ("derivative", check("polynomial-derivative", {"coefficients": [1, 0, 3]}), None),
            ("power", fraction_server.mathcase_check_math("power", '{"base": "2", "exponent": 10}', "1024"), None),
        ):
            with self.subTest(label=label):
                self.assertFalse(result.get("refused"), result)
                line = answer(replay_of(result))
                self.assertTrue(line.startswith(REPLAYED), line)
                if label == "derivative":
                    tail = " is " + result["data"]["receipt"]["computed_polynomial"] + "."
                    self.assertIn("The derivative of ", line)
                if label == "power":
                    tail = "2 × 2 × 2 × 2 × 2 × 2 × 2 × 2 × 2 × 2 = 1024." if "×" in line else "2^10 = 1024."
                self.assertTrue(line.endswith(tail), line)


class PlainValueTests(unittest.TestCase):
    CASES = (
        ("percent", {"percent": 50, "amount": 24}, "12"),
        ("unit_convert", {"value": 1, "from_unit": "km", "to_unit": "m"}, "1000"),
        ("mean", {"values": ["1", "2"]}, "3/2"),
        ("circle_area", {"radius": 2}, "4π"),
        ("rectangle_area", {"width": 3, "height": 4}, "12"),
        ("rectangle_perimeter", {"width": 3, "height": 4}, "14"),
        ("triangle_area", {"base": 3, "height": 4}, "6"),
        ("ratio_simplify", {"a": 4, "b": 6}, "2:3"),
        ("unit_rate", {"amount": 10, "count": 4}, "5/2"),
    )

    def test_values_print_plainly_in_every_answer_line(self):
        for operation, arguments, value in self.CASES:
            computed = check(*_concrete(operation, arguments))
            result = computed["data"]["result"]
            for label, outcome, start in (
                ("computed", computed, COMPUTED),
                ("true", check(*_concrete(operation, arguments, result)), f"True — {operation} = {value}"),
                ("false", check(*_concrete(operation, arguments, 999)), f"False — {operation} = {value}, not 999"),
                ("replay", replay_of(computed), REPLAYED),
            ):
                with self.subTest(operation=operation, label=label):
                    line = answer(outcome)
                    self.assertTrue(line.startswith(start), line)
                    self.assertIn(value, line)
                    self.assertNotIn("{", render_printout(outcome).split("**Board:**")[0].split("**Working:**")[0]
                                     .split("**Answer:**")[1])
                    self.assertNotIn("numerator", render_printout(outcome))

    def test_an_equal_number_written_differently_is_explained(self):
        result = check(*_concrete("percent", {"percent": 50, "amount": 24}, 12))
        self.assertEqual(result["data"]["verdict"], "CONCRETE_FALSE")
        self.assertEqual(answer(result),
                         "False — percent = 12" + SAME)


SAME = (". The claimed value is the same value written another way; this check compares the written form, "
        "so it is marked false.")
SAVED_PACKAGE = "prime-sqrt2-source-replay-v1"
OPENING = "The receipt's fingerprints match its contents."
NOT_RUN = " Linked checks whose fingerprint or fields were checked only, not run again: "


def _note(**values):
    return json.dumps(values, sort_keys=True)


def guided(*receipts):
    """A finished guided receipt linking every given receipt twice: as witnesses and at the check step.

    It drives the guided engine that the pipeline calls; the pipeline's own note limit is too short for a
    receipt that carries another guided receipt.
    """
    session = None
    for step, note in (
        ("pose", _note(assumptions=["Declared scope."], case_id="rational-arithmetic")),
        ("try_small_cases", _note(cases=[{"n": 1, "result": 1}])),
        ("conjecture", _note(statement="The identity holds.")),
        ("attack", _note(witness_receipts=list(receipts), witness=None, refutes=False)),
        ("choose_method", _note(methods=[
            {"name": name, "best_for": "small instances", "tradeoff": "bounded"} for name in ("direct", "structural")])),
        ("check", _note(receipts=list(receipts))),
        ("write_up", _note(text="The wording is not proved.", not_proved="The wording.", next_question="What next?")),
    ):
        session, _ = guided_loop.apply_step(session, "Is 1+3+5+...+(2n-1)=n^2 for every n?", step, note)
    return session["receipt"]


def _signed(schema, core):
    return {"schema": schema, **core, "receipt_sha256": guided_loop._sha(core)}


class GuidedCountTests(unittest.TestCase):
    """The printed counts are what a replay of the linked receipts really ran."""

    def test_a_digest_only_link_made_through_the_pipeline_is_not_run_again(self):
        digest_only = _signed(guided_loop.LEGACY_RECEIPT_SCHEMA, {"case_id": "rational-arithmetic", "claim": "2 + 2 = 5"})
        pid = pipeline.start_pipeline("Is 1+3+5+...+(2n-1)=n^2 for every n?")["data"]["pipeline"]["pipeline_id"]
        pipeline.guided_step(pid, "pose", _note(assumptions=["Declared scope."], case_id="rational-arithmetic"))
        pipeline.guided_step(pid, "try_small_cases", _note(cases=[{"n": 1, "result": 1}]))
        pipeline.guided_step(pid, "conjecture", _note(statement="The identity holds."))
        pipeline.guided_step(pid, "attack", _note(witness_receipts=[digest_only], witness=None, refutes=False))
        pipeline.guided_step(pid, "choose_method", _note(methods=[
            {"name": name, "best_for": "small instances", "tradeoff": "bounded"} for name in ("direct", "structural")]))
        pipeline.guided_step(pid, "check", _note(receipts=[digest_only]))
        done = pipeline.guided_step(pid, "write_up", _note(
            text="The wording is not proved.", not_proved="The wording.", next_question="What next?"))
        self._expect(done["data"]["pipeline"]["guided_session"]["receipt"], 0, 2)

    def _replay(self, packet):
        ran = []

        def counted(function):
            def call(*args, **kwargs):
                ran.append(function.__name__)
                return function(*args, **kwargs)
            return call

        def process(*args, **kwargs):
            ran.append("process")
            return mock.Mock(returncode=0, stdout=b"", stderr=b"")

        with mock.patch.object(concrete_math, "_evaluate", counted(concrete_math._evaluate)), \
                mock.patch.object(integer_parity, "replay", counted(integer_parity.replay)), \
                mock.patch.object(registered_replay.subprocess, "run", process), \
                mock.patch.object(registered_replay.subprocess, "Popen", side_effect=AssertionError("Popen")), \
                mock.patch.object(registered_replay, "_stable_stdout_bytes", return_value=b""):
            result = fraction_server.mathcase_replay(packet)
        self.assertFalse(result.get("refused"), result)
        return answer(result), len(ran)

    @classmethod
    def setUpClass(cls):
        cls.gcd = check(*_concrete("gcd", {"a": 12, "b": 18}))["data"]["receipt"]
        cls.parity = check("odd-sum-parity", {"left_parity": "odd", "right_parity": "odd",
                                             "conclusion_parity": "even"})["data"]["receipt"]
        cls.saved = registered_replay.run(SAVED_PACKAGE)
        cls.digest_only = _signed(guided_loop.LEGACY_RECEIPT_SCHEMA,
                                  {"case_id": "rational-arithmetic", "claim": "2 + 2 = 5"})
        real = guided(cls.gcd)
        core = {key: value for key, value in real.items() if key not in {"schema", "receipt_sha256"}}
        cls.unlinked = _signed(guided_loop.RECEIPT_SCHEMA, {**core, "linked_receipts": [], "linked_receipt_sha256": []})

    def _expect(self, packet, recomputed, not_run):
        line, ran = self._replay(packet)
        self.assertEqual(ran, recomputed)
        expected = OPENING
        if recomputed:
            expected += f" Linked checks recomputed: {recomputed}."
        if not_run:
            expected += f"{NOT_RUN}{not_run}."
        if not recomputed and not not_run:
            expected += " No linked check was run again."
        self.assertEqual(line, expected)

    def test_each_kind_of_link(self):
        for label, links, recomputed, not_run in (
            ("recomputed", (self.gcd, self.parity), 4, 0),
            ("digest only", (self.digest_only,), 0, 2),
            ("saved record", (self.saved,), 0, 2),
            ("mixed", (self.gcd, self.saved, self.digest_only), 2, 4),
        ):
            with self.subTest(label=label):
                self._expect(guided(*links), recomputed, not_run)

    def test_nested_guided_receipts_count_their_own_links(self):
        for label, inner, recomputed, not_run in (
            ("no links", self.unlinked, 0, 0),
            ("saved record only", guided(self.saved), 0, 4),
            ("digest only", guided(self.digest_only), 0, 4),
            ("recomputed and not", guided(self.gcd, self.saved), 4, 4),
        ):
            with self.subTest(label=label):
                self._expect(guided(inner), recomputed, not_run)

    def test_a_linked_package_counts_as_recomputed_when_its_process_starts(self):
        with mock.patch.object(registered_replay.subprocess, "run",
                               return_value=mock.Mock(returncode=0, stdout=b"", stderr=b"")), \
                mock.patch.object(registered_replay, "_stable_stdout_bytes", return_value=b""):
            envelope = registered_replay.run("matrix-exponent-2x2-v1")
            packet = guided(envelope)
        self._expect(packet, 2, 0)


def _value(recorded):
    """The test's own exact reading of a recorded or printed value; None when it has no exact value."""
    if isinstance(recorded, bool):
        return ("truth", recorded)
    if isinstance(recorded, int):
        return ("number", Fraction(recorded))
    if isinstance(recorded, str):
        text = recorded.replace(" ", "")
        if text.lower() in ("true", "false"):
            return ("truth", text.lower() == "true")
        if re.fullmatch(r"\d+:\d+", text):
            return ("ratio", *map(int, text.split(":")))
        found = re.fullmatch(r"(-?\d+(?:/\d+|\.\d+)?)(π|pi|[a-z]+)?", text)
        if not found:
            return None
        number, symbol = Fraction(found[1]), found[2]
        return ("symbol", "π" if symbol == "pi" else symbol, number) if symbol else ("number", number)
    if isinstance(recorded, dict):
        if set(recorded) == {"numerator", "denominator"}:
            return ("number", Fraction(int(recorded["numerator"]), int(recorded["denominator"])))
        if set(recorded) == {"a", "b"}:
            return ("ratio", int(recorded["a"]), int(recorded["b"]))
        if set(recorded) == {"coefficient", "symbol"}:
            coefficient = _value(recorded["coefficient"])
            symbol = "π" if recorded["symbol"] == "pi" else recorded["symbol"]
            return ("symbol", symbol, coefficient[1])
    return None


def _claim_forms(result):
    value = _value(result)
    forms = ["nonsense", 999, {"unexpected": 1}]
    if value[0] == "truth":
        return forms + [str(value[1]), str(value[1]).lower(), int(value[1]), str(not value[1])]
    if value[0] == "ratio":
        a, b = value[1:]
        return forms + [f"{a}:{b}", f"{2 * a}:{2 * b}", f"{b}:{a}", {"a": a, "b": b + 1}, {"a": str(a), "b": str(b)},
                        {"a": a}, {"a": a, "b": b, "c": 1}]
    number = value[-1]
    top, bottom = number.numerator, number.denominator
    plain = str(number)
    fraction = {"numerator": str(top), "denominator": str(bottom)}
    near = {"numerator": str(top + 1), "denominator": str(bottom)}
    doubled = {"numerator": str(2 * top), "denominator": str(2 * bottom)}
    forms += [plain, f"{2 * top}/{2 * bottom}", str(number + 1)] + ([top] if bottom == 1 else [])
    if value[0] == "number":
        return forms + [{"numerator": top, "denominator": bottom}, near, doubled, {"numerator": str(top)}]
    return forms + [plain + "π", plain + "pi", plain + "e", {"coefficient": fraction, "symbol": "pi"},
                    {"coefficient": fraction, "symbol": "π"}, {"coefficient": fraction, "symbol": "e"},
                    {"coefficient": top, "symbol": "e"}, {"coefficient": fraction}, {"coefficient": near, "symbol": "pi"},
                    {"coefficient": doubled, "symbol": "pi"}]


class FalseLineTests(unittest.TestCase):
    CASES = PlainValueTests.CASES + (
        ("is_prime", {"n": 97}, "True"),
        ("is_composite", {"n": 97}, "False"),
        ("is_divisible", {"a": 12, "b": 3}, "True"),
    )

    def test_the_reported_claims(self):
        four = {"numerator": "4", "denominator": "1"}
        for operation, arguments, claimed, expected in (
            ("ratio_simplify", {"a": 8, "b": 6}, "4:3", "False — ratio_simplify = 4:3" + SAME),
            ("ratio_simplify", {"a": 4, "b": 6}, "2:3", "False — ratio_simplify = 2:3" + SAME),
            ("circle_area", {"radius": 2}, "4π", "False — circle_area = 4π" + SAME),
            ("circle_area", {"radius": 2}, {"coefficient": four, "symbol": "e"}, "False — circle_area = 4π, not 4e"),
            ("circle_area", {"radius": 2}, {"coefficient": four},
             'False — circle_area = 4π, not {"coefficient": {"denominator": "1", "numerator": "4"}}'),
            ("is_prime", {"n": 97}, "True", "False — is_prime = True" + SAME),
        ):
            with self.subTest(operation=operation, claimed=claimed):
                self.assertEqual(answer(check(*_concrete(operation, arguments, claimed))), expected)

    def test_no_claim_form_prints_x_not_x(self):
        for operation, arguments, _ in self.CASES:
            result = check(*_concrete(operation, arguments))["data"]["result"]
            for claimed in _claim_forms(result):
                outcome = check(*_concrete(operation, arguments, claimed))
                if outcome["data"]["verdict"] != "CONCRETE_FALSE":
                    continue
                line = answer(outcome)
                with self.subTest(operation=operation, claimed=claimed, line=line):
                    self.assertTrue(line.startswith(f"False — {operation}"), line)
                    body = line.replace(SAME, "")
                    equal = _value(result) is not None and _value(result) == _value(claimed)
                    self.assertEqual(SAME in line, equal)
                    literal = re.fullmatch(r"False — \w+: the result is recorded as (.+), and the claim as (.+)\.", body)
                    if literal:
                        self.assertEqual([json.loads(literal[1]), json.loads(literal[2])], [result, claimed])
                        continue
                    shown, _, printed = body[len(f"False — {operation} = "):].partition(", not ")
                    self.assertEqual(_value(shown), _value(result))
                    if not printed:
                        self.assertTrue(equal)
                        continue
                    self.assertNotEqual(shown, printed)
                    if printed != str(claimed):
                        if printed.startswith(("{", "[", '"')):
                            self.assertEqual(json.loads(printed), claimed)
                        else:
                            self.assertEqual(_value(printed), _value(claimed))
                            self.assertIsNotNone(_value(claimed))


class ReplayWordingTests(unittest.TestCase):
    def test_a_replay_says_the_cited_result_is_recorded_in_the_receipt(self):
        for name, receipt in saved_receipts().items():
            if number_theory.rests_basis(receipt) != "cited":
                continue
            with self.subTest(name=name):
                printout = render_printout(fraction_server.mathcase_replay(receipt))
                self.assertNotIn("named in the answer", printout)
                if number_theory.stored_rests_on(receipt) not in (None, number_theory.EARLIER_REST_RIEMANN):
                    basis = (GENERALIZED_BASIS if number_theory.stored_rests_on(receipt) == number_theory.REST_GRH
                             else "resting on a cited result recorded in the receipt")
                    self.assertIn(basis + ". ", printout)
                    stored = number_theory.stored_rests_on(receipt)
                    self.assertIn(f'Recorded value: "{stored}".' if stored == number_theory.REST_GRH else f"Rests on: {stored}.", printout)

    def test_a_replayed_power_of_a_negative_base_keeps_its_brackets(self):
        checked = fraction_server.mathcase_check_math("power", '{"base": "-2", "exponent": 2}', "4")
        replayed = render_printout(replay_of(checked))
        self.assertIn("(-2)^2 = 4", answer(checked))
        self.assertIn("(-2)^2 = 4.", replayed)
        self.assertIn("- (-2) × (-2) = 4.", replayed)

    def test_an_idoneal_answer_line_names_its_basis(self):
        for claimed in (None, True, False):
            result = check(*_concrete("is_idoneal", {"n": 1848}, claimed))
            with self.subTest(claimed=claimed):
                for outcome in (result, replay_of(result)):
                    self.assertEqual(answer(outcome).count("Kani 2011"), 1, answer(outcome))


if __name__ == "__main__":
    unittest.main()

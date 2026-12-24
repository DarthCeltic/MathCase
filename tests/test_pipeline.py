import base64
from copy import deepcopy
from fractions import Fraction
import json
import random
import re
import subprocess
import sys
import unittest
from unittest import mock
from pathlib import Path

from mathcase.connect import calculus_structured, catalog, concrete_math, decimal_arithmetic, pipeline, projection, records, structured_math
from mathcase.connect.answer_printout import render_printout
from mathcase.connect import fraction_server


GENERALIZED_RIEMANN_OPENING = (
    "Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann "
    "hypothesis on November 20, 2026. The Lean FRO and the Mathlib Initiative published a joint statement on "
    "November 21, 2026 that the formal statement and the Lean proof are correct."
)
def _not_checked_words(question: str) -> str:
    generalized = pipeline._riemann_scope(question) == "generalized"
    return "MathCase has not checked that hypothesis" if generalized else "MathCase did not prove or replay it"


RECORDS_ONLY = (
    "The source audit records the release as treating the Riemann hypothesis and its generalization to Dirichlet "
    "L-functions; it records nothing about "
)


class MotionPipelineTests(unittest.TestCase):
    OWNER_QUESTION = (
        "A train leaves city A at 60 km/h and another leaves city B at 40 km/h; "
        "they are 120 km apart. When do they meet?"
    )

    def state(self, question):
        return pipeline.start_pipeline(question)["data"]["pipeline"]

    def test_owner_sentence_answers_through_plain_question_and_replays(self):
        answer = fraction_server.mathcase_plain_question(self.OWNER_QUESTION)["data"]
        receipt = answer["receipt"]
        self.assertEqual(answer["status"], "NATIVE_CHECKED")
        self.assertEqual(
            answer["answer_sentence"],
            "They meet after 6/5 hours (1.2 hours, or 1 h 12 min). The first traveler covers 72 km "
            "and the second covers 48 km. They meet 72 km from the first traveler's start.",
        )
        self.assertIn("Assumption: Both travelers start at the same time", answer["how_worked"][0])
        self.assertIn("move toward each other", answer["how_worked"][1])
        state = self.state(self.OWNER_QUESTION)
        formalization = state["formalization"]
        self.assertIn("I read this as both travelers starting at the same time", formalization["teaching"])
        self.assertEqual(formalization["formal_target"], "(60 : ℚ) * (6 / 5) + 40 * (6 / 5) = 120")
        self.assertIn(formalization["formal_target"], formalization["lean_source"])
        self.assertEqual(formalization["native_receipt"], receipt)
        self.assertEqual(receipt["result"], {
            "closing_speed": "100", "time": "6/5", "first_distance": "72", "second_distance": "48",
        })
        replayed = fraction_server.mathcase_replay(receipt)["data"]
        self.assertEqual(replayed["verdict"], "RECEIPT_VERIFIED")
        self.assertEqual(replayed["receipt"], receipt)

    def test_rephrasings_keep_the_two_distances_and_meeting_time(self):
        questions = (
            "Two trains are 120 km apart and travel toward each other at 60 km/h and 40 km/h. When do they meet?",
            "Trains A and B start 120 km apart. They move towards one another at 60 km/h and 40 km/h. Where do they meet?",
            "Two cyclists set out together, 120 km apart, heading toward each other at 60 kph and 40 kph. How long until they meet?",
            "Two cars 120 kilometres apart drive toward each other. One drives at 60 kilometres per hour, the other at 40 kilometres per hour. When do they meet?",
            "Two buses start at different stations 120 km apart. They head toward each other at 60 km/hr and 40 km/hr. When will they meet?",
            "Two runners start at the same time, 120 km apart and moving toward one another at 60 kmh and 40 kmh. Where will they meet?",
            "Boat A goes 60 km/h and Boat B goes 40 km/h. They are 120 km apart and moving toward each other. When do they meet?",
            "At 60 km/h and 40 km/h, two travelers start 120 km apart and move toward each other. After how long do they meet?",
            "One train departs from station A at 60 km/h and another departs from station B at 40 km/h. The stations are 120 km apart. When do they meet?",
            "Two trucks facing head-on begin 120 km apart at 60 km/h and 40 km/h. Where and when will they meet?",
        )
        for question in questions:
            with self.subTest(question=question):
                f = self.state(question)["formalization"]
                self.assertEqual(f["deterministic_verdict"], "MOTION_COMPUTED", f["teaching"])
                self.assertEqual(f["native_result"]["time"], "6/5")
                self.assertEqual(f["native_result"]["first_distance"], "72")
                self.assertEqual(f["native_result"]["second_distance"], "48")

    def test_underspecified_changed_or_out_of_scope_models_decline(self):
        questions = (
            ("A train leaves at 60 km/h and another leaves later at 40 km/h, 120 km apart. When do they meet?", "start times"),
            ("A train leaves at 60 km/h; after the other starts at 40 km/h they are 120 km apart. When do they meet?", "start times"),
            ("Two trains 120 km apart travel at 60 km/h and 40 km/h. When do they meet?", "direction"),
            ("Two trains travel toward each other at 60 mph and 40 km/h, 120 km apart. When do they meet?", "different units"),
            ("Three trains are 120 km apart, at 60 km/h and 40 km/h. When do they meet?", "exactly two travelers"),
            ("Two trains 120 km apart travel toward each other and one goes 60 km/h. When do they meet?", "exactly two speeds"),
            ("Two trains travel toward each other at 60 km/h and 40 km/h. When do they meet?", "one stated starting gap"),
            ("Two trains on routes that intersect are 120 km apart and travel at 60 km/h and 40 km/h. When do they collide?", "Crossing routes"),
            ("Two trains move toward each other at about 60 km/h and 40 km/h, 120 km apart. When do they meet?", "exact"),
            ("Two trains move toward each other at 60 km/h and 40 km/h and are -120 km apart. When do they meet?", "positive"),
            ("Two trains move toward each other at 60 km/h and 40 km/h and are 1200000000000000000 km apart. When do they meet?", "18 digits"),
        )
        for question, detail in questions:
            with self.subTest(question=question):
                answer = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(answer["status"], "NEEDS_FORMALIZATION_REVIEW", answer["answer_sentence"])
                self.assertIsNone(answer["receipt"])
                self.assertIn(detail, answer["answer_sentence"])

    def test_catch_up_uses_the_actual_trailing_traveler(self):
        cases = (
            ("A car going 90 km/h catches up with a bus going 60 km/h that is 45 km ahead of it. When does it catch up?",
             "3/2", True, "first traveler covers 135 km"),
            ("Two cyclists ride in the same direction at 5 m/s and 15 m/s, 30 m apart. When do they meet?",
             None, None, "Which traveler starts behind?"),
            ("Two cyclists ride in the same direction at 15 m/s and 15 m/s, 30 m apart. When do they meet?",
             None, None, "Which traveler starts behind?"),
            ("Train A goes 60 mph and Train B goes 40 mph in the same direction. Train B is 120 miles behind Train A. Will they meet?",
             None, False, "traveler behind is slower"),
        )
        for question, time, first_trails, fact in cases:
            with self.subTest(question=question):
                f = self.state(question)["formalization"]
                if time is None and first_trails is None:
                    self.assertEqual(f["deterministic_verdict"], "NOT_INTERPRETED")
                    self.assertIn(fact, f["teaching"])
                    continue
                self.assertEqual(f["deterministic_verdict"], "MOTION_COMPUTED" if time else "MOTION_NO_MEETING")
                self.assertEqual(f["native_result"]["time"], time)
                self.assertEqual(f["native_inputs"]["first_trails"], first_trails)
                self.assertIn(fact.replace("first traveler", "car").replace("second traveler", "bus"), f["plain_answer"])
                self.assertIn("same direction", f["assumptions"][1])
                self.assertEqual(fraction_server.mathcase_replay(f["native_receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_position_words_and_named_walkers_bind_the_motion_model(self):
        cases = (
            (
                "A cyclist 6 km ahead rides at 15 km/h; a second cyclist behind her follows at 18 km/h in the same direction. When does the second catch up?",
                "2", "30", "36",
            ),
            (
                "A car is 30 km behind a truck on the same road. The car drives 90 km/h and the truck 60 km/h. How long until the car catches up?",
                "1", "90", "60",
            ),
            (
                "Two runners on a 10 km straight path start at opposite ends at the same moment, one at 8 km/h and one at 12 km/h. After how many minutes do they meet?",
                "1/2", "4", "6",
            ),
            (
                "Ann and Ben walk toward each other from 7 km apart, Ann at 3 km/h and Ben at 4 km/h. When do they meet?",
                "1", "3", "4",
            ),
        )
        for question, time, first_distance, second_distance in cases:
            with self.subTest(question=question):
                formalization = self.state(question)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], "MOTION_COMPUTED")
                self.assertEqual(formalization["native_result"]["time"], time)
                self.assertEqual(formalization["native_result"]["first_distance"], first_distance)
                self.assertEqual(formalization["native_result"]["second_distance"], second_distance)
                self.assertEqual(fraction_server.mathcase_replay(formalization["native_receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_pronoun_position_phrases_bind_the_named_subject(self):
        cases = (
            (
                "A truck drives 60 km/h, and 30 km behind it a car drives 90 km/h in the same direction. When does the car catch the truck?",
                "1", "60", "90",
            ),
            (
                "A car goes 90 km/h and, 30 km ahead of it, a truck goes 60 km/h in the same direction. When does the car catch the truck?",
                "1", "90", "60",
            ),
            (
                "A car drives 90 km/h and 30 km ahead of it is a truck that drives 60 km/h in the same direction. When does the car catch the truck?",
                "1", "90", "60",
            ),
            # Mirror forms: swap the named travelers while preserving the
            # stated leading/trailing roles.
            (
                "A car drives 60 km/h, and 30 km behind it a truck drives 90 km/h in the same direction. When does the truck catch the car?",
                "1", "60", "90",
            ),
            (
                "A truck goes 90 km/h and, 30 km ahead of it, a car goes 60 km/h in the same direction. When does the truck catch the car?",
                "1", "90", "60",
            ),
            (
                "A truck drives 90 km/h and 30 km ahead of it is a car that drives 60 km/h in the same direction. When does the truck catch the car?",
                "1", "90", "60",
            ),
        )
        for question, time, first_distance, second_distance in cases:
            with self.subTest(question=question):
                formalization = self.state(question)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], "MOTION_COMPUTED")
                self.assertEqual(formalization["native_result"]["time"], time)
                self.assertEqual(formalization["native_result"]["first_distance"], first_distance)
                self.assertEqual(formalization["native_result"]["second_distance"], second_distance)

    def test_motion_round_two_wording_families_and_mirrors(self):
        cases = (
            (
                "A ferry 9 km behind it sails at 60 km/h while a truck drives 30 km/h in the same direction. When does the ferry catch the truck?",
                "3/10", "18", "9", "ferry", "truck",
            ),
            (
                "A taxi goes 90 km/h and, 30 km ahead of it, a barge goes 60 km/h in the same way. When does the taxi catch the barge?",
                "1", "90", "60", "taxi", "barge",
            ),
            (
                "Alice is 5 km ahead of Bob. Alice walks at 2 km/h and Bob walks at 4 km/h in the same direction. When does Bob catch Alice?",
                "5/2", "5", "10", "Alice", "Bob",
            ),
            (
                "Behind the van, 5 km back, a car drives 30 km/h while the van drives 20 km/h in the same direction. When does the car catch the van?",
                "1/2", "15", "10", "car", "van",
            ),
            (
                "A runner 10 m behind a jogger runs at 6 m/s while the jogger runs at 4 m/s in the same direction. When does the runner catch the jogger?",
                "5", "30", "20", "runner", "jogger",
            ),
            (
                "A lorry 5 km behind a motorbike drives at 30 km/h while the motorbike drives at 20 km/h in the same way. When does the lorry catch the motorbike?",
                "1/2", "15", "10", "lorry", "motorbike",
            ),
        )
        for question, time, first_distance, second_distance, first_label, second_label in cases:
            with self.subTest(question=question):
                formalization = self.state(question)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], "MOTION_COMPUTED")
                result = formalization["native_result"]
                self.assertEqual((result["time"], result["first_distance"], result["second_distance"]), (time, first_distance, second_distance))
                self.assertNotIn("1 hours", formalization["plain_answer"])
                self.assertIn(f"{first_label} covers", formalization["plain_answer"])
                self.assertIn(f"{second_label} covers", formalization["plain_answer"])

        mirrors = (
            "A truck 9 km behind a ferry drives at 60 km/h while the ferry drives at 30 km/h in the same direction. When does the truck catch the ferry?",
            "Bob is 5 km behind Alice. Alice walks at 2 km/h and Bob walks at 4 km/h in the same direction. When does Bob catch Alice?",
            "Behind the car, 5 km back, a van drives 30 km/h while the car drives 20 km/h in the same direction. When does the van catch the car?",
        )
        for question in mirrors:
            with self.subTest(mirror=question):
                formalization = self.state(question)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], "MOTION_COMPUTED")

    def test_motion_unclear_pronoun_still_declines(self):
        for question in (
            "A car is 30 km behind it and a truck drives 60 km/h. When do they meet?",
            "Two cyclists ride in the same direction at 5 m/s and 15 m/s, 30 m apart. When do they meet?",
        ):
            with self.subTest(question=question):
                formalization = self.state(question)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")
                self.assertTrue(formalization["motion_review"])
                self.assertNotEqual(formalization["deterministic_verdict"], "MOTION_COMPUTED")

    def test_relative_clause_speed_binds_to_object_and_declines_unbound_travelers(self):
        cases = (
            (
                "A car, which is 30 km behind a truck that drives 60 km/h, drives 90 km/h. When does the car catch the truck?",
                "MOTION_COMPUTED", "1", "truck covers 60 km", "car covers 90 km",
            ),
            (
                "A car 30 km behind a truck that drives 60 km/h drives 90 km/h. When does the car catch the truck?",
                "MOTION_COMPUTED", "1", "truck covers 60 km", "car covers 90 km",
            ),
            (
                "A car 30 km behind a truck that goes 60 km/h goes 90 km/h. When does the car catch the truck?",
                "MOTION_COMPUTED", "1", "truck covers 60 km", "car covers 90 km",
            ),
            (
                "A car, which is 30 km behind a truck that drives 90 km/h, drives 60 km/h. When does the car catch the truck?",
                "MOTION_NO_MEETING", None, "never meet", "traveler behind is slower",
            ),
        )
        for question, verdict, time, first_fact, second_fact in cases:
            with self.subTest(question=question):
                formalization = self.state(question)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], verdict)
                if time:
                    self.assertEqual(formalization["native_result"]["time"], time)
                self.assertIn(first_fact, formalization["plain_answer"])
                self.assertIn(second_fact, formalization["plain_answer"])

        unbound = self.state(
            "A car is 30 km behind a truck. The car drives 90 km/h and a second car drives 60 km/h. When does it catch up?"
        )["formalization"]
        self.assertEqual(unbound["deterministic_verdict"], "NOT_INTERPRETED")
        self.assertIn("exactly two travelers", unbound["teaching"])

    def test_motion_does_not_turn_articles_or_ordinary_catch_into_travelers(self):
        named = self.state(
            "The car drives 90 km/h and the truck drives 60 km/h. The car is 30 km behind the truck. When does the car catch up?"
        )["formalization"]
        self.assertEqual(named["deterministic_verdict"], "MOTION_COMPUTED")
        self.assertNotIn("The covers", named["plain_answer"])
        self.assertNotIn("The's", named["plain_answer"])

        ordinary = self.state(
            "A van 30 km behind a truck drives 90 km/h and the truck drives 60 km/h. Does the van catch a cold?"
        )["formalization"]
        self.assertEqual(ordinary["deterministic_verdict"], "NOT_INTERPRETED")
        self.assertTrue(ordinary["motion_review"])
        self.assertIn("ordinary use", ordinary["teaching"])

    def test_participle_speed_clauses_bind_object_and_mirrors(self):
        participles = ("going", "driving", "riding", "sailing", "moving", "travelling")
        for participle in participles:
            question = (
                f"A van that is 12 km behind a lorry {participle} 40 km/h is {participle} 64 km/h. "
                "When does the van catch the lorry?"
            )
            with self.subTest(participle=participle, mirror=False):
                formalization = self.state(question)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], "MOTION_COMPUTED")
                self.assertEqual(formalization["native_result"]["time"], "1/2")
                self.assertEqual(formalization["native_result"]["first_distance"], "20")
                self.assertEqual(formalization["native_result"]["second_distance"], "32")

            mirror = (
                f"A van that is 12 km behind a lorry {participle} 64 km/h is {participle} 40 km/h. "
                "When does the van catch the lorry?"
            )
            with self.subTest(participle=participle, mirror=True):
                formalization = self.state(mirror)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], "MOTION_NO_MEETING")
                self.assertIn("never meet", formalization["plain_answer"])

    def test_leader_catch_question_does_not_drop_direction_premise(self):
        formalization = self.state(
            "The car drives 90 km/h and the truck drives 60 km/h. The car is 30 km behind the truck. "
            "When does the truck catch the car?"
        )["formalization"]
        self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")
        self.assertIn("starts ahead", formalization["teaching"])

    def test_motion_participle_object_speeds_bind_or_decline(self):
        cases = (
            (
                "A car 30 km behind a truck driving 60 km/h drives 90 km/h. When does the car catch the truck?",
                "MOTION_COMPUTED", "1",
            ),
            (
                "A car 30 km behind a truck going 60 km/h goes 90 km/h. When does the car catch the truck?",
                "MOTION_COMPUTED", "1",
            ),
            (
                "A car 30 km behind a truck riding at 60 km/h rides at 90 km/h. When does the car catch the truck?",
                "MOTION_COMPUTED", "1",
            ),
            (
                "A boat 30 km behind a ferry sailing at 60 km/h sails at 90 km/h. When does the boat catch the ferry?",
                "MOTION_COMPUTED", "1",
            ),
            (
                "A car 30 km behind a truck moving at 60 km/h moves at 90 km/h. When does the car catch the truck?",
                "MOTION_COMPUTED", "1",
            ),
            (
                "A car 30 km behind a truck travelling at 60 km/h travels at 90 km/h. When does the car catch the truck?",
                "MOTION_COMPUTED", "1",
            ),
        )
        for question, verdict, time in cases:
            with self.subTest(question=question):
                formalization = self.state(question)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], verdict)
                self.assertEqual(formalization["native_result"]["time"], time)

        mirrors = (
            "A car 30 km behind a truck driving 90 km/h drives 60 km/h. When does the car catch the truck?",
            "A car 30 km behind a truck going 90 km/h goes 60 km/h. When does the car catch the truck?",
            "A car 30 km behind a truck riding at 90 km/h rides at 60 km/h. When does the car catch the truck?",
            "A boat 30 km behind a ferry sailing at 90 km/h sails at 60 km/h. When does the boat catch the ferry?",
            "A car 30 km behind a truck moving at 90 km/h moves at 60 km/h. When does the car catch the truck?",
            "A car 30 km behind a truck travelling at 90 km/h travels at 60 km/h. When does the car catch the truck?",
        )
        for question in mirrors:
            with self.subTest(mirror=question):
                formalization = self.state(question)["formalization"]
                self.assertEqual(formalization["deterministic_verdict"], "MOTION_NO_MEETING")

    def test_motion_object_speed_binding_uses_clause_order_not_word_list(self):
        inserted_words = (
            "traveling", "heading", "cruising", "flying", "rolling", "speeding", "doing", "at",
            "zorping", "blarking", "flittering", "snorping", "glidingly", "wobbling", "skipping",
            "drifting", "scooting", "whirring", "plodding", "zooming", "meandering", "trundling",
            "looping", "shuffling", "racing", "ambling", "whooshing", "crawling",
        )

        def assert_correct_or_declined(question, verdict, object_speed, subject_speed, meeting_time):
            formalization = self.state(question)["formalization"]
            if formalization.get("motion_review"):
                return
            self.assertEqual(formalization["deterministic_verdict"], verdict)
            inputs = formalization["native_inputs"]
            self.assertEqual(inputs["speed_first"], object_speed)
            self.assertEqual(inputs["speed_second"], subject_speed)
            self.assertEqual(formalization["native_result"]["time"], meeting_time)

        for word in inserted_words:
            for object_speed, subject_speed, verdict, meeting_time in (
                ("40", "64", "MOTION_COMPUTED", "1/2"),
                ("64", "40", "MOTION_NO_MEETING", None),
            ):
                question = (
                    f"A van that is 12 km behind a lorry {word} {object_speed} km/h is driving {subject_speed} km/h. "
                    "When does the van catch the lorry?"
                )
                with self.subTest(word=word, object_speed=object_speed):
                    assert_correct_or_declined(
                        question, verdict, object_speed, subject_speed, meeting_time,
                    )

    def test_leader_catch_question_declines_instead_of_reversing_the_premise(self):
        formalization = self.state(
            "The car is 30 km behind the truck. The car drives 90 km/h and the truck drives 60 km/h. When does the truck catch the car?"
        )["formalization"]
        self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")
        self.assertIn("starts ahead", formalization["teaching"])

    def test_restore_retries_legacy_profile_after_current_action_refusal(self):
        state = pipeline._initial_state(
            "00000000-0000-0000-0000-000000000003", self.OWNER_QUESTION,
            "Motion legacy retry", legacy_motion=True,
        )
        pipeline._apply_action(
            state,
            "reuse_checked_step",
            note=json.dumps({
                "source_case": "legacy-motion",
                "step_id": "old-check",
                "source_receipt_sha256": "a" * 64,
            }),
            legacy_reuse=True,
        )
        packet = pipeline._checkpoint(state)
        original_apply = pipeline._apply_action
        calls = []

        def refuse_first_pass(*args, **kwargs):
            calls.append(kwargs.get("legacy_reuse"))
            if len(calls) == 1:
                raise projection.ConnectRefusal("LEGACY_RETRY", "current interpretation refused")
            return original_apply(*args, **kwargs)

        with mock.patch.object(pipeline, "_apply_action", side_effect=refuse_first_pass):
            replayed = pipeline._restore(packet)
        self.assertEqual(replayed["pipeline_id"], state["pipeline_id"])
        self.assertGreaterEqual(len(calls), 2)

    def test_non_motion_people_persons_and_ships_do_not_enter_motion_solver(self):
        for question in (
            "How many people meet the train at 60 km/h?",
            "How many persons are on two ships 10 km apart?",
            "What is the cargo capacity of two ships traveling at 20 km/h?",
        ):
            with self.subTest(question=question):
                formalization = self.state(question)["formalization"]
                self.assertNotEqual(formalization.get("native_case_id"), "two-traveler-motion")
                self.assertNotEqual(formalization.get("deterministic_verdict"), "MOTION_COMPUTED")

    def test_exact_decimal_sizes_and_repeating_times(self):
        cases = (
            ("Two cars are 100 miles apart and drive toward each other at 40 mph and 35 mph. Where do they meet?",
             "4/3", "160/3", "140/3"),
            ("Two trains travel toward each other at .5 km/h and 1.5 km/h, 7.5 km apart. When do they meet?",
             "15/4", "15/8", "45/8"),
            ("Two runners travel toward each other at 999999999999999999 m/s and 1 m/s, 10 m apart. When do they meet?",
             "1/100000000000000000", "999999999999999999/100000000000000000", "1/100000000000000000"),
        )
        for question, time, first, second in cases:
            with self.subTest(question=question):
                result = self.state(question)["formalization"]["native_result"]
                self.assertEqual((result["time"], result["first_distance"], result["second_distance"]), (time, first, second))

    def test_seeded_meeting_positions_agree_under_both_distance_equations(self):
        rng = random.Random(562020)
        for _ in range(60):
            first, second, gap = [rng.randint(1, 10**18 - 1) for _ in range(3)]
            result = self.state(
                f"Two travelers move toward each other at {first} km/h and {second} km/h, {gap} km apart. When do they meet?"
            )["formalization"]["native_result"]
            meeting_from_first = Fraction(gap, 1 + Fraction(second, first))
            meeting_from_second = gap - meeting_from_first
            self.assertEqual(Fraction(result["first_distance"]), meeting_from_first)
            self.assertEqual(Fraction(result["second_distance"]), meeting_from_second)
            self.assertEqual(Fraction(result["time"]), meeting_from_second / second)

    def test_tampered_fields_and_rehashed_false_result_are_refused(self):
        receipt = self.state(self.OWNER_QUESTION)["formalization"]["native_receipt"]
        for key in receipt:
            with self.subTest(key=key):
                changed = deepcopy(receipt)
                changed[key] = "changed"
                self.assertTrue(fraction_server.mathcase_replay(changed)["refused"])
        changed = deepcopy(receipt)
        changed["result"]["first_distance"] = "71"
        changed["receipt_sha256"] = pipeline._sha({k: v for k, v in changed.items() if k != "receipt_sha256"})
        self.assertEqual(fraction_server.mathcase_replay(changed)["code"], "REPLAY_MISMATCH")
        changed_question = self.OWNER_QUESTION.replace("120 km", "125 km")
        fresh = self.state(changed_question)["formalization"]["native_receipt"]
        self.assertEqual(fresh["result"]["time"], "5/4")
        self.assertNotEqual(fresh["receipt_sha256"], receipt["receipt_sha256"])
        changed = {**receipt, "question": changed_question}
        self.assertEqual(fraction_server.mathcase_replay(changed)["code"], "REPLAY_MISMATCH")

    def test_old_unmatched_motion_checkpoint_remains_readable(self):
        # Captured on d6c9eb7d, before the motion solver existed.
        packet = {
            "schema": "mathcase-pipeline-checkpoint-v1",
            "pipeline_id": "00000000-0000-0000-0000-000000000001",
            "title": "Motion legacy control",
            "original_claim": self.OWNER_QUESTION,
            "actions": [],
            "state_sha256": "c28111253c44faba495a2571fe6e779038c0028e4987ff27e7e180f7fd4efbda",
            "checkpoint_sha256": "1cdd461aeeea103f04fcb09675ea19b9512995b30e100ad1c01211a165bdea63",
        }
        replayed = pipeline.pipeline_status(checkpoint=packet)["data"]
        self.assertEqual(replayed["checkpoint"], packet)
        self.assertEqual(replayed["pipeline"]["status"], "NEEDS_FORMALIZATION_REVIEW")
        self.assertNotIn("native_receipt", replayed["pipeline"]["formalization"])
        fresh = pipeline.start_pipeline(self.OWNER_QUESTION)["data"]
        self.assertEqual(pipeline.pipeline_status(checkpoint=fresh["checkpoint"])["data"], fresh)

    def test_legacy_motion_checkpoint_with_action_replays(self):
        state = pipeline._initial_state(
            "00000000-0000-0000-0000-000000000002", self.OWNER_QUESTION,
            "Motion legacy action", legacy_motion=True,
        )
        pipeline._apply_action(
            state,
            "reuse_checked_step",
            note=json.dumps({
                "source_case": "legacy-motion",
                "step_id": "old-check",
                "source_receipt_sha256": "a" * 64,
            }),
            legacy_reuse=True,
        )
        packet = pipeline._checkpoint(state)
        replayed = pipeline.pipeline_status(checkpoint=packet)["data"]
        self.assertEqual(replayed["checkpoint"], packet)
        self.assertEqual(replayed["pipeline"]["status"], "STEP_REUSED")


class PipelineTests(unittest.TestCase):
    def test_statement_check_is_separate_and_has_true_and_changed_false_controls(self):
        result = pipeline.start_pipeline("What is 2 + 2?")["data"]
        state = result["pipeline"]
        record = state["formalization"]["statement_check"]
        self.assertEqual(record["schema"], "mathcase-statement-check-v1")
        self.assertEqual(record["status"], "MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING")
        self.assertEqual(record["control_status"], "PASS_TRUE_AND_FALSE")
        self.assertEqual(record["original_words"], "What is 2 + 2?")
        self.assertEqual(record["formal_statement"], "(2 + 2 : Nat) = 4")
        self.assertEqual(record["review"]["human"], "PENDING")
        self.assertEqual(record["controls"]["positive"]["verdict"], "ARITHMETIC_TRUE")
        self.assertEqual(record["controls"]["changed"]["verdict"], "ARITHMETIC_FALSE")
        self.assertEqual(len(record["record_sha256"]), 64)
        self.assertNotIn("statement_check", state["receipt"])
        node = next(item for item in result["claim_tree"] if item["kind"] == "statement-check")
        self.assertEqual(node["status"], record["status"])
        restored = pipeline.pipeline_status(checkpoint=result["checkpoint"])["data"]
        self.assertEqual(restored, result)

    def test_native_statement_check_controls_are_real_and_unsupported_routes_decline(self):
        probability = pipeline.start_pipeline(
            "What is the probability of exactly two heads in three coin flips?"
        )["data"]["pipeline"]["formalization"]["statement_check"]
        self.assertEqual(probability["control_status"], "PASS_TRUE_AND_FALSE")
        self.assertEqual(probability["controls"]["positive"]["verdict"], "PROBABILITY_VERIFIED")
        self.assertEqual(probability["controls"]["changed"]["verdict"], "PROBABILITY_FALSE")
        factors = pipeline.start_pipeline("Factor 1001")["data"]["pipeline"]["formalization"]["statement_check"]
        self.assertEqual(factors["control_status"], "PASS_TRUE_AND_FALSE")
        self.assertEqual(factors["status"], "MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING")
        self.assertEqual(factors["controls"]["positive"]["control_verdict"], "TYPED_RESULT_TRUE")
        self.assertEqual(factors["controls"]["changed"]["control_verdict"], "TYPED_RESULT_FALSE")
        self.assertEqual(factors["controls"]["changed"]["inputs"], {"n": "1002"})
        self.assertNotEqual(
            factors["controls"]["positive"]["comparison"]["expected"],
            factors["controls"]["changed"]["comparison"]["actual"],
        )
        roots = pipeline.start_pipeline("Solve x^2 - 5x + 6 = 0")["data"]["pipeline"]["formalization"]["statement_check"]
        self.assertEqual(roots["control_status"], "PASS_TRUE_AND_FALSE")
        self.assertEqual(roots["status"], "MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING")
        self.assertEqual(roots["controls"]["positive"]["control_verdict"], "TYPED_RESULT_TRUE")
        self.assertEqual(roots["controls"]["changed"]["control_verdict"], "TYPED_RESULT_FALSE")
        self.assertEqual(roots["controls"]["changed"]["inputs"], {"coefficients": [1, -6, 5]})

    def test_clarification_removes_stale_statement_check_and_replaces_it_with_pending_record(self):
        started = pipeline.start_pipeline("What is 2 + 2?")["data"]
        clarification = json.dumps({
            "meaning": "Treat the proposed equality as a claim to review.",
            "domain": "natural-number arithmetic",
            "assumptions": ["The exact target is supplied by the user."],
            "exact_target": "2 + 2 = 5",
        }, sort_keys=True)
        result = pipeline.continue_pipeline(
            started["pipeline"]["pipeline_id"], "clarify_claim", note=clarification,
        )["data"]
        formalization = result["pipeline"]["formalization"]
        self.assertNotIn("native_receipt", formalization)
        self.assertNotIn("native_case_id", formalization)
        self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")
        self.assertEqual(formalization["statement_check"]["status"], "MEANING_REVIEW_REQUIRED")
        self.assertEqual(formalization["statement_check"]["formal_statement"], "2 + 2 = 5")
        self.assertEqual(result["pipeline"]["receipt"]["evidence_status"], "INVALIDATED")

    def test_true_arithmetic_generates_candidate_and_no_provider_cost(self):
        result = pipeline.start_pipeline("What is 2 + 2 = 4?")
        data = result["data"]
        state = data["pipeline"]
        self.assertEqual(state["status"], "READY_FOR_LEAN_CHECK")
        self.assertEqual(state["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_TRUE")
        self.assertEqual(state["formalization"]["formal_target"], "(2 + 2 : Nat) = 4")
        self.assertIn("norm_num", state["formalization"]["lean_source"])
        self.assertEqual(state["formalization"]["problem_category"], "arithmetic")
        self.assertEqual(state["formalization"]["domain"], "Nat")
        self.assertFalse(state["formalization"]["clarification_required"])
        self.assertEqual(state["formalization"]["exact_target"], state["formalization"]["formal_target"])
        self.assertEqual(data["claim_tree"][0]["status"], "CAPTURED")
        self.assertEqual(state["formalization"]["breakdown"], [
            "Read the question and preserved the original wording",
            "Parsed the typed inputs for rational-arithmetic",
            "Ran the exact bounded checker",
            f"Attached receipt {state['formalization']['native_receipt']['receipt_sha256']}",
        ])
        self.assertIn("must_preserve", state["formalization"]["ai_guidance"])
        self.assertEqual(data["cost_policy"]["paid_credits_used"], 0)
        self.assertEqual(data["cost_policy"]["provider_calls"], 0)
        self.assertEqual(len(state["receipt"]["receipt_sha256"]), 64)

    def test_versioned_decimal_pipeline_keeps_punctuation_out_of_the_expression(self):
        true_claim = pipeline.start_pipeline(".5 * 2 = 1")["data"]["pipeline"]
        self.assertEqual(true_claim["status"], "NATIVE_CHECKED")
        self.assertEqual(true_claim["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_TRUE")
        self.assertEqual(true_claim["formalization"]["native_receipt"]["schema"], "mathcase-decimal-rational-equality-v2")
        self.assertEqual(true_claim["formalization"]["native_receipt"]["left"], "1")
        false_claim = pipeline.start_pipeline(".5 * 2 = 10")["data"]["pipeline"]
        self.assertEqual(false_claim["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_FALSE")
        for unsupported in ("3 = 3!", "1 = 0.999..."):
            state = pipeline.start_pipeline(unsupported)["data"]["pipeline"]
            self.assertEqual(state["status"], "NEEDS_FORMALIZATION_REVIEW")
            self.assertEqual(state["formalization"]["deterministic_verdict"], "NOT_INTERPRETED")

    def test_role_contracts_and_checker_outcomes_are_bound_to_events(self):
        started = pipeline.start_pipeline("Is 91 prime?")["data"]
        self.assertNotIn("ai_roles", started)
        self.assertNotIn("sharing", started)
        contract = pipeline.session_contract()["data"]
        self.assertEqual(set(contract["ai_roles"]), {"proposer", "formalizer", "critic", "explainer"})
        self.assertEqual(contract["ai_guidance"], started["pipeline"]["formalization"]["ai_guidance"])
        self.assertIn("data.checkpoint", contract["sharing"])
        self.assertEqual(set(started["role_event_summary"]), {"user"})
        self.assertEqual(started["role_event_summary"]["user"]["events"], 1)
        checked = pipeline.continue_pipeline(
            started["pipeline"]["pipeline_id"], "run_check", role="formalizer",
        )["data"]
        event = checked["pipeline"]["events"][-1]
        self.assertEqual(event["role"], "formalizer")
        self.assertEqual(event["checker_verdict"], "CONCRETE_COMPUTED")
        self.assertEqual(checked["role_event_summary"]["formalizer"]["accepted"], 1)
        self.assertEqual(checked["checkpoint"]["actions"][-1]["role"], "formalizer")
        restored = pipeline.pipeline_status(checkpoint=checked["checkpoint"])["data"]
        self.assertEqual(restored, checked)

    def test_role_label_is_fail_closed(self):
        started = pipeline.start_pipeline("2 + 2 = 4")["data"]["pipeline"]
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.continue_pipeline(started["pipeline_id"], "add_result", note="x", role="oracle")
        self.assertEqual(refused.exception.code, "PIPELINE_ROLE_INVALID")

    def test_false_arithmetic_is_explained_and_not_claimed(self):
        state = pipeline.start_pipeline("2 + 2 equals 5")["data"]["pipeline"]
        self.assertEqual(state["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_FALSE")
        self.assertIn("reject", state["formalization"]["lean_source"])

    def test_worded_arithmetic_routes_to_exact_receipts_and_rejects_zero_division(self):
        cases = {
            "What is 6 times 7?": "6 × 7 = 42",
            "12 plus 30": "12 + 30 = 42",
            "100 minus 58": "100 - 58 = 42",
            "144 divided by 12": "144 / 12 = 12",
            "2.5 times 4": "2.5 × 4 = 10",
            "half of 50": "half of 50 = 25",
            "1/3 of 90": "1/3 of 90 = 30",
        }
        for question, answer in cases.items():
            with self.subTest(question=question):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                self.assertEqual(state["status"], "NATIVE_CHECKED")
                self.assertEqual(state["formalization"]["plain_answer"], answer)
                self.assertEqual(state["formalization"]["native_receipt"]["schema"], "mathcase-decimal-rational-equality-v2")
        refused = pipeline.start_pipeline("144 divided by 0?")["data"]["pipeline"]
        self.assertEqual(refused["status"], "NEEDS_FORMALIZATION_REVIEW")
        self.assertEqual(refused["formalization"]["plain_answer"], "Division by zero is undefined.")
        decimal_divisors = {
            "What is 1 / 0.5?": "1 / 0.5 = 2",
            "What is 1/0.5?": "1/0.5 = 2",
            "What is 10 / 0.25?": "10 / 0.25 = 40",
            "What is 5 / 0.05?": "5 / 0.05 = 100",
            "What is 0.5 / 0.25?": "0.5 / 0.25 = 2",
            "Is 1 / 0.5 = 2?": "True — 1 / 0.5 = 2",
            "What is 3/4 / 0.5?": "3/4 / 0.5 = 3/2 = 1.5",
        }
        for question, answer in decimal_divisors.items():
            with self.subTest(question=question):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                self.assertEqual(state["status"], "NATIVE_CHECKED")
                self.assertEqual(state["formalization"]["plain_answer"], answer)
        for question in ("What is 1/0?", "What is 1 / 0.0?", "What is 1 / -0?", "What is 1 / 0/1?"):
            with self.subTest(question=question):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                self.assertEqual(state["status"], "NEEDS_FORMALIZATION_REVIEW")
                self.assertEqual(state["formalization"]["plain_answer"], "Division by zero is undefined.")
        evaluated_denominators = {
            "What is 1/(0+1)?": "1/(0 + 1) = 1",
            "What is 6/(0+3)?": "6/(0 + 3) = 2",
            "What is 8/(0*3+4)?": "8/(0 × 3 + 4) = 2",
            "What is 1/(0.0+2)?": "1/(0.0 + 2) = 1/2 = 0.5",
        }
        for question, answer in evaluated_denominators.items():
            with self.subTest(question=question):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                self.assertEqual(state["status"], "NATIVE_CHECKED")
                self.assertEqual(state["formalization"]["plain_answer"], answer)
        for question in ("What is 1/(2-2)?", "What is 5/(3-3)?", "What is 4/(0+0)?", "Is 1/(2-2) = 0?"):
            with self.subTest(question=question):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                self.assertEqual(state["status"], "NEEDS_FORMALIZATION_REVIEW")
                self.assertEqual(state["formalization"]["plain_answer"], "Division by zero is undefined.")

    def test_front_door_accepts_bare_leadins_magnitudes_and_named_sqrt_decline(self):
        cases = {
            "2+2": "2 + 2 = 4",
            "2 + 2": "2 + 2 = 4",
            "7*8": "7 × 8 = 56",
            "3 x 4": "3 × 4 = 12",
            "12/4": "12 / 4 = 3",
            "5^2": "5^2 = 25",
            "1/2 + 1/3": "1/2 + 1/3 = 5/6",
            "what's 7 times 8?": "7 × 8 = 56",
            "whats 2+2": "2 + 2 = 4",
            "how much is 15% of 200": "15% of 200 = 30",
            "What is 20% of 4.86 billion?": "20% of 4860000000 = 972000000",
            "What is 4.26B divided by 10066?": "4260000000 / 10066 = 2130000000/5033",
            "What is 15 / 4?": "15 / 4 = 15/4 = 3.75",
            "What is 100 / 8?": "100 / 8 = 25/2 = 12.5",
            "1000000 × 1.1^12": "1000000 × 1.1^12 = 3138428.376721",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                self.assertEqual(state["status"], "NATIVE_CHECKED")
                self.assertEqual(state["formalization"]["plain_answer"], expected)
                self.assertEqual(
                    state["formalization"]["native_receipt"]["verdict"],
                    "ARITHMETIC_TRUE" if state["formalization"]["native_case_id"] == "rational-arithmetic" else "CONCRETE_COMPUTED",
                )
        sqrt_two = pipeline.start_pipeline("sqrt(2)")["data"]["pipeline"]["formalization"]
        self.assertEqual(sqrt_two["deterministic_verdict"], "NOT_INTERPRETED")
        self.assertIn("irrational", sqrt_two["plain_answer"])
        self.assertIn("prime-sqrt2-source-replay-v1", {row["case_id"] for row in sqrt_two["case_suggestions"]})
        percent_off = pipeline.start_pipeline("What is 25% off $80?")["data"]["pipeline"]["formalization"]
        self.assertEqual(percent_off["deterministic_verdict"], "NOT_INTERPRETED")

    def test_bare_expression_questions_are_value_first_and_never_print_unit_fractions(self):
        cases = {
            "(4+6)*3": "(4 + 6) × 3 = 30",
            "7k - 2k": "7000 - 2000 = 5000",
            "2.5k": "2500 = 2500",
            "6 million / 3 thousand": "6000000 / 3000 = 2000",
            "-3k + 1000": "-3000 + 1000 = -2000",
            "0.002k": "2 = 2",
            "10 thousand / 4": "10000 / 4 = 2500",
            "3M": "3000000 = 3000000",
            "what is 2 million": "2000000 = 2000000",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["plain_answer"], expected)
                self.assertNotIn("True —", formalization["plain_answer"])
                self.assertNotIn("/1", formalization["plain_answer"])

    def test_division_sentences_preserve_chains_and_match_chat_printouts(self):
        cases = {
            "Is 64/8/4/2 = 1?": "True — 64/8/4/2 = 1",
            "Is 360/6/5/3 = 4?": "True — 360/6/5/3 = 4",
            "Is 90/3/5/2 = 3?": "True — 90/3/5/2 = 3",
            "What is 96/4/3/2?": "96/4/3/2 = 4",
            "Is 100 - 20/5/2/1 = 92?": "False — 100 - 20/5/2/1 = 98, not 92",
            "What is 3/4 + 1/6?": "3/4 + 1/6 = 11/12",
            "100 / 3": "100 / 3 = 100/3",
            "1/3": "1/3 = 1/3",
            "What is 2/3 / 4?": "2/3 / 4 = 1/6",
            "Is 2*3 = 3*2?": "True — 2 × 3 = 3 × 2",
            "0.0005k": "0.5 = 0.5",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["plain_answer"], expected)
                printed = render_printout(fraction_server.mathcase_plain_question(question))
                answer_line = next(line for line in printed.splitlines() if line.startswith("**Answer:**"))
                self.assertEqual(answer_line, f"**Answer:** {expected}")

    def test_front_door_normalizes_all_line_break_spellings(self):
        for newline in ("\n", "\r", "\r\n"):
            with self.subTest(newline=repr(newline)):
                state = pipeline.start_pipeline(f"What is{newline}17 * 23?")["data"]["pipeline"]
                self.assertEqual(state["claim"], "What is 17 * 23?")
                self.assertEqual(state["formalization"]["plain_answer"], "17 × 23 = 391")

    def test_magnitude_expansion_is_limited_to_arithmetic_routes(self):
        answered = {
            "What is 5k + 3k?": "5000 + 3000 = 8000",
            "What is 5K + 3K?": "5000 + 3000 = 8000",
            "What is 2M + 1M?": "2000000 + 1000000 = 3000000",
            "What is 2 million plus 1 million?": "2000000 + 1000000 = 3000000",
        }
        for question, expected in answered.items():
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["plain_answer"], expected)
        for question in (
            "What is 2m + 1m?",
            "What is the area of a rectangle with length 3 m and width 4 m?",
            "What is the area of a rectangle 3m by 4m?",
            "What is the area of a circle with radius 2 m?",
            "What is the area of a triangle with base 6 m and height 4 m?",
            "What is the perimeter of a rectangle with length 3 m and width 4 m?",
            "What is the mean of 2 m, 4 m and 6 m?",
            "What is 15% of 3 m?",
            "What is the gcd of 12 m and 18 m?",
            "What is 5 m times 3 m?",
            "Is 5 m divisible by 5?",
            "Is 97 m prime?",
            "Is 2 m equal to 2000000?",
            "Factor 12 m",
            "What is the square root of 4 m?",
            "What is 3 m squared?",
            "What is half of 12 m?",
            "What is 1/2 of 8 m?",
        ):
            with self.subTest(question=question):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                self.assertNotEqual(state["status"], "NATIVE_CHECKED")
                self.assertNotIn("000000", state["formalization"].get("plain_answer", ""))

    def test_bare_expression_boundary_inputs_decline_without_guessing(self):
        for question in ("hello", "What is 25% off $80?", "What is 0x10 + 1?", "What is 1 000 + 1?"):
            with self.subTest(question=question):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                self.assertEqual(state["status"], "NEEDS_FORMALIZATION_REVIEW")
                self.assertIsNone(state["formalization"].get("native_receipt"))
                self.assertTrue(state["formalization"].get("questions"))

    def test_outside_set_front_door_routes_specific_kinds_and_never_uses_rounded_equals(self):
        expression = pipeline.start_pipeline("What is (12 + 8) * 3?")["data"]["pipeline"]["formalization"]
        self.assertEqual(expression["plain_answer"], "(12 + 8) × 3 = 60")
        choose = pipeline.start_pipeline("How many ways can I choose 3 items from 10?")["data"]["pipeline"]["formalization"]
        self.assertEqual(choose["plain_answer"], "Choices: 120")
        unit = pipeline.start_pipeline("10 kilometers = 6.21371 miles")["data"]["pipeline"]["formalization"]
        self.assertIn("78125/12573 miles", unit["plain_answer"])
        self.assertIn("≈ 6.21371 miles, rounded", unit["plain_answer"])
        self.assertNotIn("= 6.21371 miles", unit["plain_answer"])
        factor = pipeline.start_pipeline("Factor 97")["data"]["pipeline"]["formalization"]
        self.assertEqual(factor["plain_answer"], "97 is prime")
        ambiguous = pipeline.start_pipeline("Area: 1/4π")["data"]["pipeline"]["formalization"]
        self.assertIn("π/4", ambiguous["plain_answer"])
        self.assertIn("confirm", ambiguous["plain_answer"])

    def test_geometry_and_ratio_rate_front_door_routes_with_v2_receipts(self):
        cases = {
            "What is the area of a rectangle with width 5 and height 3?": ("rectangle_area", "Area of rectangle 5 × 3 = 15"),
            "A rectangle is 5 by 3. What is its perimeter?": ("rectangle_perimeter", "Perimeter of a 5 by 3 rectangle = 2 × (5 + 3) = 16"),
            "What is the area of a triangle with base 6 and height 4?": ("triangle_area", "Area of triangle with base 6 and height 4 = 12"),
            "What is the ratio of 12 to 18?": ("ratio_simplify", "Ratio 12:18 = 2:3"),
            "Simplify the ratio 12:18": ("ratio_simplify", "Ratio 12:18 = 2:3"),
            "What is the unit rate for 120 miles in 3 hours?": ("unit_rate", "Unit rate: 40 miles per hour"),
        }
        for question, (operation, answer) in cases.items():
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["formalization_status"], "NATIVE_CHECKED")
                self.assertEqual(formalization["native_receipt"]["schema"], concrete_math.SCHEMA_V2)
                self.assertEqual(formalization["native_receipt"]["operation"], operation)
                self.assertEqual(formalization["plain_answer"], answer)

    def test_geometry_and_rate_boundary_inputs_decline(self):
        for question in (
            "What is the area of a rectangle with width -5 and height 3?",
            "What is the area of a triangle with base 6 and height x?",
            "What is the ratio of 0 to 18?",
            "What is the unit rate for 120 miles in 0 hours?",
            "What is the area of a rectangle?",
        ):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["formalization_status"], "NEEDS_REVIEW")
                self.assertTrue(formalization.get("questions"))

    def test_a_plain_derivative_question_uses_the_same_symbolic_checker_as_the_structured_door(self):
        for question, expected in (
            ("What is the derivative of sin(x^2)?", "2 * cos(x^2) * x"),
            ("What is the derivative of ln(x)?", "1 / x"),
            ("What is the derivative of e^x?", "exp(x)"),
            ("Differentiate cos(x)", "-1 * sin(x)"),
            ("What is the derivative of tan(x^2)?", "(2 * x) / cos(x^2)^2"),
            ("What is the derivative of sqrt(x)?", "1 / (2 * sqrt(x))"),
            ("Differentiate sqrt(x)", "1 / (2 * sqrt(x))"),
            ("d/dx sqrt(x)", "1 / (2 * sqrt(x))"),
            ("What is the derivative of 1/x?", "-1 / x^2"),
        ):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["formalization_status"], "NATIVE_CHECKED")
                self.assertEqual(formalization["native_case_id"], "structured-calculus")
                receipt = formalization["native_receipt"]
                self.assertEqual((receipt["verdict"], receipt["computed"]), ("CALCULUS_TRUE", expected))
                self.assertTrue(formalization["plain_answer"].endswith(f"= {expected}"))
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                structured = calculus_structured.check_calculus("derivative", receipt["problem"], expected)["data"]["receipt"]
                self.assertEqual(structured["receipt_sha256"], receipt["receipt_sha256"])

    def test_a_question_that_is_not_a_derivative_never_gets_derivative_or_polynomial_only_wording(self):
        for question in ("Is sigma(5040) < e^gamma * 5040 * ln ln 5040?", "What is sin(1)?", "What is the integral of sin(x)?",
                         "What is the derivative of ln(0)?"):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                text = " ".join([formalization.get("plain_answer") or "", formalization.get("teaching", ""), *formalization.get("questions", [])])
                self.assertNotIn("polynomials in x only", text)
                self.assertNotIn("polynomials only", text)
                self.assertNotIn("polynomial derivatives only", text)
                if "derivative" not in question:
                    self.assertNotIn("differentiate", text.casefold().replace("derivative such as", ""))

    def test_a_plus_zero_is_read_and_a_known_kind_asks_only_for_the_missing_numbers(self):
        for question, expected in (("Is 2^127 - 1 + 0 prime?", "is prime"), ("Is 91 + 0 prime?", "91 is not prime"), ("Is 100 - 3 prime?", "is prime")):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["formalization_status"], "NATIVE_CHECKED")
                self.assertIn(expected, formalization["plain_answer"])
        self.assertEqual(pipeline._exact_integer_from_text("2^127 - 1 + 0"), 2**127 - 1)
        formalization = pipeline.start_pipeline("Is 97 prime and also odd?")["data"]["pipeline"]["formalization"]
        text = " ".join([formalization["teaching"], *formalization["questions"]])
        self.assertIn("prime-number check", text)
        self.assertNotIn("Which kind is this", text)
        self.assertNotIn("geometry", text)

    def test_recognized_declines_name_a_reason_and_next_step(self):
        for question, reason in {
            "What is 1/0?": "Division by zero is undefined",
            "What is the derivative of ln(0)?": "could not read or differentiate",
            "What is the area of a rectangle?": "geometry question",
        }.items():
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                text = " ".join([formalization.get("teaching", ""), *formalization.get("questions", [])])
                self.assertIn(reason, text)
                self.assertTrue(formalization["questions"])

    def test_open_questions_and_unsupported_calculus_have_named_next_steps(self):
        goldbach = pipeline.start_pipeline("Is every even number greater than 2 the sum of two primes?")["data"]["pipeline"]["formalization"]
        largest = pipeline.start_pipeline("Is there a largest prime number?")["data"]["pipeline"]["formalization"]
        for formalization in (goldbach, largest):
            self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")
            self.assertEqual(formalization["explore_url"], "https://darthceltic.github.io/mathcase/explore-archive.html")
            self.assertTrue(any("Explore" in question for question in formalization["questions"]))
        for question in ("What is the derivative of ln(0)?", "What is the derivative of tan(pi/2)?", "What is the derivative of sin(x, 2)?"):
            formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
            self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")
            self.assertIn("could not read or differentiate", formalization["teaching"])

    def test_named_open_problems_are_explicit_explore_routes_without_structured_followups(self):
        questions = (
            "Prove Collatz",
            "Does the Collatz sequence always reach 1?",
            "Is the Collatz conjecture true?",
            "Is every even number greater than 2 the sum of two primes?",
            "Prove Goldbach",
            "Are there infinitely many twin primes?",
            "Does P equal NP?",
        )
        for question in questions:
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["problem_category"], "open problem")
                self.assertIsNone(formalization.get("structured_kind_hint"))
                self.assertEqual(formalization["explore_url"], "https://darthceltic.github.io/mathcase/explore-archive.html")
                self.assertIn("bounded", formalization["teaching"])
                self.assertFalse(any("structured form" in item for item in formalization["questions"]))

        for question in (
            "Is 37 a Collatz number that reaches 1?",
            "Is 73 the sum of two primes?",
        ):
            with self.subTest(not_open=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertNotEqual(formalization["problem_category"], "open problem")

    def test_riemann_hypothesis_is_routed_to_its_source_audit_not_the_open_list(self):
        sentence = (
            "Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann "
            "hypothesis on November 20, 2026. On November 21, 2026 the Lean FRO and the Mathlib Initiative published a "
            "joint statement that the formal statement and the Lean proof are correct. The release also treats the "
            "generalized Riemann hypothesis for Dirichlet L-functions, which the joint statement does not name. What is "
            "reported is a machine check of a formal proof, not peer review: the announcement, the joint statement and "
            "the verification page do not mention peer review. "
            "MathCase did not prove or replay it; it checks the four pinned source files (riemann-source-audit-v1)."
        )
        for question in (
            "Is the Riemann hypothesis true?",
            "Prove the Riemann hypothesis",
            "Is the Riemann hypothesis proven?",
            "Has the Riemann hypothesis been proved?",
            "Is RH solved?",
            "Is RH still open?",
            # The same sentence is true whatever the wording asks.
            "Did MathCase prove the Riemann hypothesis?",
            "Was the Riemann hypothesis proved by Claude?",
            "Is the Riemann hypothesis false?",
        ):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["plain_answer"], sentence)
                self.assertNotEqual(formalization["problem_category"], "open problem")
                self.assertNotIn("remains open", json.dumps(formalization))
                self.assertIsNone(formalization.get("explore_url"))
                self.assertIsNone(formalization.get("native_receipt"))
                self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")
                route = formalization["case_suggestions"][0]
                self.assertEqual(route["case_id"], "riemann-source-audit-v1")
                self.assertEqual(route["availability"], "package-replay")
                # Nothing here says MathCase proved, replayed or verified the proof.
                text = json.dumps(formalization, ensure_ascii=False)
                for forbidden in ("MathCase proved", "MathCase replayed", "MathCase verified", "verified by MathCase", "proved by MathCase"):
                    self.assertNotIn(forbidden, text)

    def test_no_riemann_reply_opens_with_a_bare_yes_or_proved(self):
        for question in (
            "Is the Riemann hypothesis true?",
            "Did MathCase prove the Riemann hypothesis?",
            "Was the Riemann hypothesis proved by Claude?",
            "Is the Riemann hypothesis false?",
            "Is the generalized Riemann hypothesis true?",
            "Is GRH false?",
            "Is the extended Riemann hypothesis true?",
        ):
            with self.subTest(question=question):
                answer = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]["plain_answer"]
                self.assertFalse(re.match(r"\s*(?:Proved|Yes)(?![A-Za-z])", answer), answer)
                if "extended" not in question:
                    self.assertIn("Claude-assisted", answer)
                    self.assertIn(_not_checked_words(question), answer)

    def test_riemann_replies_report_who_said_it_and_never_assert_the_result(self):
        contract = json.loads((Path(__file__).resolve().parents[1] / "config" / "plain_question_contract.json").read_text(encoding="utf-8"))
        questions = [row["question"] for row in contract["questions"] if pipeline._riemann_scope(row["question"]) is not None]
        questions += [
            "Is the Riemann hypothesis proven?", "Is GRH true?", "Is GRH false?", "Prove the Generalized Riemann Hypothesis",
            "Is the Riemann hypothesis true over Q?", "Is the Riemann hypothesis true for all Dirichlet characters?",
            "Was the Riemann hypothesis proven in Lean?", "Is the Riemann hypothesis for motives proved?",
            "Is the Weil Riemann hypothesis proved?",
        ]
        scopes = set()
        for question in questions:
            with self.subTest(question=question):
                scope = pipeline._riemann_scope(question)
                scopes.add(scope)
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                answer = formalization["plain_answer"]
                self.assertIn("The announcement, the joint statement and the verification page do not mention peer review.", formalization["model_note"])
                everything = json.dumps(formalization, ensure_ascii=False).casefold()
                for forbidden in ("has been proved", "been solved", "is true", "is false", "not an open problem", "was proved in"):
                    self.assertNotIn(forbidden, everything)
                if scope in {"riemann", "generalized"}:
                    self.assertTrue(answer.startswith("Reported by others, not checked by MathCase:"), answer)
                    self.assertNotIn("is proved", everything)
                    self.assertIn("do not mention peer review", answer)
                    self.assertIn(
                        "MathCase has not checked that hypothesis" if scope == "generalized" else "MathCase did not prove or replay it",
                        answer)
        self.assertEqual(scopes, {"riemann", "generalized", "extended", "finite_field", "other_family"})

    def test_answers_that_rest_on_the_riemann_hypothesis_attribute_the_proof(self):
        for question in ("Is 2^127 - 1 + 0 prime?", "How many primes are below a googol?", "Does Robin's inequality hold for 10080?"):
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                text = " ".join([data["answer_sentence"], *data["how_worked"]])
                self.assertIn("Reported by others, not checked by MathCase:", data["answer_sentence"])
                self.assertIn("do not mention peer review", data["answer_sentence"])
                for forbidden in ("is proved (", "hypothesis is proved", "is now a theorem", "which is now a theorem", "hypothesis is certified"):
                    self.assertNotIn(forbidden, text)
        for question in ("How many primes are below a googol?", "Does Robin's inequality hold for 10080?"):
            with self.subTest(assumptions=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                text = json.dumps(formalization, ensure_ascii=False)
                self.assertNotIn("hypothesis is proved", text)
                self.assertNotIn("which is proved", text)

    def test_riemann_headline_says_the_joint_statement_does_not_name_the_generalized_one(self):
        answer = fraction_server.mathcase_plain_question("Is the Riemann hypothesis true?")["data"]["answer_sentence"]
        self.assertIn("generalized Riemann hypothesis for Dirichlet L-functions, which the joint statement does not name", answer)

    def test_millennium_wording_is_the_riemann_hypothesis_not_another_object(self):
        for question in (
            "Is the Riemann hypothesis one of the open millennium problems?",
            "Is the Riemann hypothesis one of the Millennium Prize Problems?",
        ):
            with self.subTest(question=question):
                self.assertEqual(pipeline._riemann_scope(question), "riemann")
        self.assertEqual(pipeline._riemann_scope("Is the Riemann hypothesis for elliptic curves one of the millennium problems?"), "other_family")

    def test_no_answer_or_printout_that_leans_on_the_proof_claims_certification_of_grh(self):
        large = ("Is 2^127 - 1 + 0 prime?", "Is 170141183460469231731687303715884105727 prime?")
        questions = large + (
            "Is the Riemann hypothesis true?", "Is the generalized Riemann hypothesis true?",
            "Is the extended Riemann hypothesis true?", "Is the Riemann hypothesis for elliptic curves true?",
            "How many primes are below a googol?", "Does Robin's inequality hold for 10080?",
        )
        results = [(question, fraction_server.mathcase_plain_question(question)) for question in questions]
        results += [
            ("check primality", fraction_server.mathcase_check_math("primality", str(2**127 - 1), "prime")),
            ("check prime_count", fraction_server.mathcase_check_math("prime_count", "10^30", "1")),
            ("check robin", fraction_server.mathcase_check_math("robin", "10080", "holds")),
        ]
        results += [("replayed " + question, catalog.replay(fraction_server.mathcase_plain_question(question)["data"]["receipt"])) for question in large]
        for label, result in results:
            with self.subTest(label=label):
                data = result["data"]
                shown = " ".join([
                    str(data.get("answer_sentence", "")), " ".join(map(str, data.get("how_worked", []))),
                    str(data.get("not_checked", "")), render_printout(result),
                ])
                self.assertNotRegex(shown, r"(?:GRH|generalized Riemann hypothesis)[^.]* is proved")
                for forbidden in (
                    "certified Dirichlet", "upstream-certified", "is now a theorem", "certified Riemann proof",
                    "released Lean proof covers both",
                ):
                    self.assertNotIn(forbidden, shown)

    def test_follow_ups_do_not_say_the_proof_covers_both_without_saying_who_says_so(self):
        for question in ("Is the extended Riemann hypothesis true?", "Is the Riemann hypothesis for elliptic curves true?"):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertNotIn("proof covers both", json.dumps(formalization))

    def test_record_method_text_attributes_the_riemann_hypothesis(self):
        text = records.method_text("prime_count", "10^30", "1", {"rests_on": "certified Riemann proof"})
        self.assertEqual(text, "prime count bounds resting on the Riemann hypothesis, reported proved by others and not checked by MathCase")

    def test_generalized_riemann_hypothesis_is_scoped_to_dirichlet_l_functions(self):
        for question in (
            "Is the generalized Riemann hypothesis true?",
            "Prove the Generalized Riemann Hypothesis",
            "Is GRH true?",
        ):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                answer = formalization["plain_answer"]
                self.assertTrue(answer.startswith(GENERALIZED_RIEMANN_OPENING))
                self.assertIn("MathCase has not checked that hypothesis", answer)
                self.assertIn(RECORDS_ONLY + "Dedekind zeta functions or Hecke L-functions.", answer)
                self.assertEqual(formalization["case_suggestions"][0]["case_id"], "riemann-source-audit-v1")
        extended = pipeline.start_pipeline("Is the extended Riemann hypothesis true?")["data"]["pipeline"]["formalization"]
        self.assertTrue(extended["plain_answer"].startswith(RECORDS_ONLY + "the extended hypothesis."))
        self.assertNotIn("Proved", extended["plain_answer"])
        self.assertNotIn("case_suggestions", extended)
        # A numeric instance, and the grand hypothesis, are not answered as the whole statement.
        for question in ("Is the first zeta zero on the Riemann hypothesis line, 14.13?", "Is the grand Riemann hypothesis true?"):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                answer = formalization.get("plain_answer") or formalization.get("teaching", "")
                self.assertNotIn("Proved", answer)
                self.assertNotIn("remains open", answer)

    def test_a_character_mod_n_and_primes_in_progressions_get_the_generalized_sentence_and_zeta_of_q_is_the_zeta_function(self):
        for question in (
            "Is the Riemann hypothesis true for the character mod 7?",
            "Does the Riemann hypothesis hold for the nontrivial character mod 7?",
            "Is the generalized Riemann hypothesis true for the character mod 7?",
            "Is the Riemann hypothesis true for primes in arithmetic progressions?",
            "Does the generalized Riemann hypothesis hold for primes in arithmetic progressions?",
        ):
            with self.subTest(question=question):
                self.assertEqual(pipeline._riemann_scope(question), "generalized")
                answer = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]["plain_answer"]
                self.assertTrue(answer.startswith(GENERALIZED_RIEMANN_OPENING))
        for question in (
            "Is the Riemann hypothesis true for the zeta function of Q?",
            "Is the Riemann hypothesis true for the zeta function of the rational numbers?",
            "Is the Riemann hypothesis true for zeta of Q?",
        ):
            with self.subTest(question=question):
                self.assertEqual(pipeline._riemann_scope(question), "riemann")
                answer = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]["plain_answer"]
                self.assertTrue(answer.startswith(
                    "Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the "
                    "Riemann hypothesis on November 20, 2026. On November 21, 2026"))
                self.assertNotIn("different object", answer)
        # A zeta function of any other field is still a different object, and a numeric instance is still not the whole statement.
        for question in ("Is the Riemann hypothesis true for the zeta function of Q(i)?",):
            with self.subTest(question=question):
                self.assertEqual(pipeline._riemann_scope(question), "other_family")
        self.assertIsNone(pipeline._riemann_scope("Is the first zeta zero on the Riemann hypothesis line, 14.13?"))
        # A bare modulus is never the proof's statement: mod 7 stays declined, and mod p is the finite-field version.
        self.assertIsNone(pipeline._riemann_scope("Is the Riemann hypothesis true mod 7?"))
        self.assertIsNone(pipeline._riemann_scope("Is the Riemann hypothesis true modulo 5?"))
        for question in ("Is the Riemann hypothesis true mod p?", "Is the Riemann hypothesis true modulo p?",
                         "Is the Riemann hypothesis true mod q?"):
            self.assertEqual(pipeline._riemann_scope(question), "finite_field", question)
        self.assertEqual(pipeline._riemann_scope("Is the Riemann hypothesis true for the character of conductor q = 7?"), "generalized")
        for question in ("Is the Riemann hypothesis true mod 7?", "Is the Riemann hypothesis true mod p?", "Is the Riemann hypothesis true mod q?"):
            answer = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"].get("plain_answer", "")
            self.assertNotIn("has been proved: Levent", answer)

    def test_riemann_hypothesis_in_another_setting_never_gets_the_proof_sentence(self):
        weil = (
            "Is the Riemann hypothesis for curves over finite fields true?",
            "Was the Riemann hypothesis for function fields proved?",
            "Is the Weil Riemann hypothesis proved?",
        )
        other = (
            "Is the Riemann hypothesis for elliptic curves true?",
            "Is the generalized Riemann hypothesis for Dedekind zeta functions proved?",
            "Is the Riemann hypothesis for Hecke L-functions true?",
            "Is the generalized Riemann hypothesis for number fields proved?",
        )
        for question in weil + other:
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                answer = formalization["plain_answer"]
                self.assertNotIn("Alpöge", answer)
                for attribution in ("released a Lean proof", "Lean release", "Lean FRO", "certif"):
                    self.assertNotIn(attribution, answer)
                self.assertNotIn("has been proved", answer)
                self.assertNotIn("case_suggestions", formalization)
                self.assertEqual(
                    answer.startswith("That is a different statement from the Riemann hypothesis for the zeta function"),
                    question in weil,
                )
                self.assertEqual(answer.startswith(RECORDS_ONLY + "the object this question names"), question in other)
        weil_answer = pipeline.start_pipeline(weil[0])["data"]["pipeline"]["formalization"]["plain_answer"]
        self.assertIn("a theorem of Weil (1948)", weil_answer)
        self.assertIn("Deligne", weil_answer)
        self.assertIn("MathCase has not checked it", weil_answer)
        # Any other named object is a different statement: the proof sentence is only for the zeta
        # function, Dirichlet L-functions or characters, or no qualifier at all.
        for question in (
            "Is the Riemann hypothesis for motives proved?",
            "Is the Riemann hypothesis for elliptic curves over Q true?",
            "Has the Riemann hypothesis been proved for abelian varieties?",
            "Is the Riemann hypothesis true for Galois representations?",
            "Is the generalized Riemann hypothesis proved for symmetric powers?",
            "Is the Riemann hypothesis proved for L-functions?",
            "Is the Riemann hypothesis proved for quaternions?",
        ):
            with self.subTest(question=question):
                self.assertEqual(pipeline._riemann_scope(question), "other_family")
                answer = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]["plain_answer"]
                self.assertTrue(answer.startswith(RECORDS_ONLY + "the object this question names"), question)
                self.assertNotIn("has been proved", answer)
                self.assertNotIn("Alpöge", answer)
        self.assertEqual(pipeline._riemann_scope("Is the generalized Riemann hypothesis true for Dirichlet L-functions of real characters?"), "generalized")
        # Wording about the primes or the rationals is the ordinary hypothesis; wording about characters is the generalized one.
        ordinary = (
            "Is the Riemann hypothesis about prime numbers true?",
            "Is the Riemann hypothesis true for the primes?",
            "Has the Riemann hypothesis about the distribution of primes been proved?",
            "Is the Riemann hypothesis true over Q?",
            "Is the Riemann hypothesis true over the rationals?",
        )
        characters = (
            "Is the Riemann hypothesis for quadratic characters proved?",
            "Is the Riemann hypothesis for Dirichlet L-functions of real characters true?",
            "Is the Riemann hypothesis true for all Dirichlet characters?",
            "Is the Riemann hypothesis true for primitive characters mod q?",
        )
        for question in ordinary:
            with self.subTest(question=question):
                self.assertEqual(pipeline._riemann_scope(question), "riemann")
                answer = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]["plain_answer"]
                self.assertNotIn("different object", answer)
                self.assertFalse(answer.startswith("The source audit records"), answer)
        for question in characters:
            with self.subTest(question=question):
                self.assertEqual(pipeline._riemann_scope(question), "generalized")
                answer = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]["plain_answer"]
                self.assertTrue(answer.startswith(GENERALIZED_RIEMANN_OPENING), answer)
        for question in ("Is the Riemann hypothesis proved for the Riemann zeta function?", "Is there a proof of the Riemann hypothesis?", "Was the Riemann hypothesis proven in Lean?"):
            self.assertEqual(pipeline._riemann_scope(question), "riemann", question)
        # Questions that mention a graph, a curve or a field without asking the hypothesis are not touched.
        for question in ("Explain this graph claim", "Is every elliptic curve over the rationals modular?"):
            self.assertIsNone(pipeline._riemann_scope(question), question)
        # The settings the proof does cover are unchanged.
        for question in ("Is the Riemann hypothesis for Dirichlet L-functions true?", "Is the generalized Riemann hypothesis true?"):
            answer = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]["plain_answer"]
            self.assertTrue(answer.startswith(GENERALIZED_RIEMANN_OPENING), question)

    def test_named_problem_spellings_share_open_routes_and_settled_prime_rows_do_not(self):
        open_questions = (
            "Prove the Collatz conjecture",
            "Is Goldbach's conjecture true?",
            "Is P = NP?",
            "Is the twin prime conjecture proven?",
        )
        for question in open_questions:
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["problem_category"], "open problem")
                self.assertIsNone(formalization.get("structured_kind_hint"))
                self.assertEqual(formalization["explore_url"], "https://darthceltic.github.io/mathcase/explore-archive.html")
        for question in ("Are there infinitely many primes?", "Is there a largest prime number?"):
            with self.subTest(settled=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertNotEqual(formalization["problem_category"], "open problem")
                self.assertIn("prime", formalization.get("plain_answer", "").lower())
        bounded_questions = (
            "Does 37 reach 1 under the Collatz map?",
            "Is 59 a twin prime?",
            "Is 73 a Collatz number that reaches 1?",
            "Is 89 the sum of two primes?",
        )
        for question in bounded_questions:
            with self.subTest(bounded=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertNotEqual(formalization["problem_category"], "open problem")
    def test_recognised_power_decline_keeps_kind_and_no_structured_question(self):
        formalization = pipeline.start_pipeline("What is 0 to the power of -2?")["data"]["pipeline"]["formalization"]
        self.assertEqual(formalization["problem_category"], "powers")
        self.assertEqual(formalization["structured_kind_hint"], "power")
        self.assertIn("divides by zero", formalization["teaching"])
        self.assertFalse(any("structured form for powers" in q for q in formalization["questions"]))

    def test_unmatched_sentences_have_no_structured_kind_hint(self):
        for question in (
            "hello",
            "asdf qwer",
            "What is the meaning of life?",
            "I need 3 kits of 12 pens for my class, how many pens?",
            "I counted 1 2 3 ... sheep",
            "The pattern keeps repeating, is 2+2=4?",
        ):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["problem_category"], "unmatched question")
                self.assertIsNone(formalization["structured_kind_hint"])

    def test_recognised_declines_use_their_kind_label(self):
        for question, label in (
            ("What is -3 squared?", "powers"),
            ("What is sin(60 degrees)?", "trigonometry"),
            ("Is the square root of 2 rational?", "whole-number square roots"),
            ("Is 0.999... equal to 1?", "exact rational arithmetic"),
            ("I need 37 kits and packs come in 6, how many packs?", "pack and kit order"),
        ):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["problem_category"], label)
                if label in {"exact rational arithmetic", "pack and kit order"}:
                    self.assertIsNone(formalization["structured_kind_hint"])
                else:
                    self.assertIsNotNone(formalization["structured_kind_hint"])

    def test_every_plain_decline_hint_is_a_supported_structured_kind(self):
        from scripts.plain_question_scoreboard import QUESTIONS

        questions = [item.question for item in QUESTIONS] + [
            "What is sin(60 degrees)?",
            "What is cos(0)?",
            "What is tan(1)?",
            "Is 0.999... equal to 1?",
            "I need 37 kits and packs come in 6, how many packs?",
        ]
        hints = set()
        for question in questions:
            hints.add(pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"].get("structured_kind_hint"))
        for hint in sorted(value for value in hints if value):
            with self.subTest(hint=hint):
                try:
                    structured_math.check_math(hint, "1", "1")
                except projection.ConnectRefusal as refused:
                    self.assertNotEqual(refused.code, "STRUCTURED_KIND_UNSUPPORTED")

    def test_no_contract_decline_is_unmatched_when_it_names_a_checker(self):
        from scripts.plain_question_scoreboard import QUESTIONS

        for question in QUESTIONS:
            with self.subTest(question=question.question):
                formalization = pipeline.start_pipeline(question.question)["data"]["pipeline"]["formalization"]
                teaching = " ".join([formalization.get("teaching", ""), *formalization.get("questions", [])]).casefold()
                names_checker = any(token in teaching for token in ("checker", "check", "exact-rational", "polynomial", "prime-number"))
                if names_checker:
                        self.assertNotEqual(formalization["problem_category"], "unmatched question")

    def test_general_sentence_stays_reviewable(self):
        state = pipeline.start_pipeline("Every prime divides a square")["data"]["pipeline"]
        self.assertEqual(state["status"], "NEEDS_FORMALIZATION_REVIEW")
        self.assertEqual(state["formalization"]["formal_target"], "")
        self.assertEqual(state["formalization"]["problem_category"], "number theory")
        self.assertTrue(state["formalization"]["clarification_required"])
        self.assertEqual(state["formalization"]["domain"], "unspecified")
        self.assertIn("ask clarifying questions", state["formalization"]["ai_guidance"]["may_do"])
        self.assertTrue(state["formalization"]["questions"])

    def test_structured_clarification_is_portable_but_not_a_proof(self):
        started = pipeline.start_pipeline("A triangle has a special angle")['data']
        clarification = json.dumps({
            "meaning": "A Euclidean triangle has one right angle.",
            "domain": "Euclidean plane geometry",
            "assumptions": ["The triangle is nondegenerate.", "Angles are measured in degrees."],
            "exact_target": "There exists an angle equal to 90 degrees.",
        }, sort_keys=True)
        result = pipeline.continue_pipeline(
            started["pipeline"]["pipeline_id"], "clarify_claim", note=clarification,
        )["data"]
        state = result["pipeline"]
        self.assertEqual(state["status"], "FORMALIZATION_PROPOSED")
        self.assertEqual(state["formalization"]["domain"], "Euclidean plane geometry")
        self.assertEqual(state["formalization"]["assumptions"][0], "The triangle is nondegenerate.")
        self.assertEqual(state["formalization"]["exact_target"], "There exists an angle equal to 90 degrees.")
        self.assertEqual(state["formalization"]["formalization_status"], "PROPOSED_TARGET_REVIEW")
        self.assertEqual(state["formalization"]["lean_source"], "")
        self.assertIn("has not proved", state["formalization"]["teaching"])
        self.assertEqual(result["claim_tree"][1]["status"], "CLARIFIED")
        self.assertTrue(result["pipeline"]["receipt"].get("clarification_sha256"))
        restored = pipeline.pipeline_status(checkpoint=result["checkpoint"])["data"]
        self.assertEqual(restored, result)

    def test_clarification_invalidates_old_arithmetic_verdict_and_selected_case(self):
        started = pipeline.start_pipeline("What is 2 + 2?")["data"]
        selected = pipeline.continue_pipeline(
            started["pipeline"]["pipeline_id"], "select_case", note="matrix-exponent-2x2-v1",
        )["data"]
        attached = pipeline.continue_pipeline(
            selected["pipeline"]["pipeline_id"], "add_result", note="The original arithmetic target was checked.",
        )["data"]
        clarification = json.dumps({
            "meaning": "Treat the proposed result as a claim to review, not as the original calculation.",
            "domain": "natural-number arithmetic",
            "assumptions": ["The exact target is supplied by the user."],
            "exact_target": "2 + 2 = 5",
        }, sort_keys=True)
        result = pipeline.continue_pipeline(
            attached["pipeline"]["pipeline_id"], "clarify_claim", note=clarification,
        )["data"]
        state = result["pipeline"]
        self.assertEqual(state["formalization"]["exact_target"], "2 + 2 = 5")
        self.assertEqual(state["formalization"]["formal_target"], "")
        self.assertEqual(state["formalization"]["lean_source"], "")
        self.assertEqual(state["formalization"]["deterministic_verdict"], "NOT_INTERPRETED")
        self.assertEqual(state["formalization"]["evidence_status"], "INVALIDATED")
        self.assertIsNone(state["selected_case"])
        self.assertEqual(result["pipeline"]["receipt"]["evidence_status"], "INVALIDATED")
        token = result["board_url"].split("#pipeline=", 1)[1]
        board = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        self.assertEqual(board["formalization"]["formal_target"], "")
        self.assertEqual(board["formalization"]["deterministic_verdict"], "NOT_INTERPRETED")
        self.assertEqual(board["formalization"]["evidence_status"], "INVALIDATED")
        observation = next(item for item in result["claim_tree"] if item["kind"] == "observation")
        self.assertEqual(observation["status"], "STALE_AFTER_CLARIFICATION")
        self.assertEqual(observation["evidence"]["evidence_status"], "INVALIDATED")
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.continue_pipeline(
                checkpoint=result["checkpoint"], action="run_check",
            )
        self.assertEqual(refused.exception.code, "PIPELINE_FORMALIZATION_UNAVAILABLE")

    def test_clarification_requires_structured_choices(self):
        state = pipeline.start_pipeline("Explain this graph claim")['data']["pipeline"]
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.continue_pipeline(
                state["pipeline_id"], "clarify_claim", note=json.dumps({"meaning": "x"}),
            )
        self.assertEqual(refused.exception.code, "PIPELINE_CLARIFICATION_INVALID")

    def test_clarification_proposes_bounded_cases_without_selecting_or_running(self):
        started = pipeline.start_pipeline("Can the midpoint of this triangle be checked?")['data']
        clarification = json.dumps({
            "meaning": "Check the midpoint relation for one supplied right triangle.",
            "domain": "integer-coordinate Euclidean geometry",
            "assumptions": ["The input coordinates are integers.", "The triangle is right-angled."],
            "exact_target": "The midpoint relation holds for the supplied coordinates.",
        }, sort_keys=True)
        result = pipeline.continue_pipeline(
            started["pipeline"]["pipeline_id"], "clarify_claim", note=clarification,
        )["data"]
        state = result["pipeline"]
        suggestions = state["formalization"]["case_suggestions"]
        self.assertTrue(any(item["case_id"] == "right-triangle-midpoint" for item in suggestions))
        self.assertIsNone(state["selected_case"])
        self.assertEqual(state["status"], "FORMALIZATION_PROPOSED")
        self.assertIn("bounded catalog suggestion", state["formalization"]["teaching"])
        suggestion_node = next(item for item in result["claim_tree"] if item["kind"] == "case-suggestions")
        self.assertEqual(suggestion_node["status"], "CASE_OPTIONS_PROPOSED")
        self.assertIn("case_suggestions_sha256", state["receipt"])

    def test_clarification_explains_a_bounded_catalog_no_match(self):
        started = pipeline.start_pipeline("Study a new knot invariant")['data']
        clarification = json.dumps({
            "meaning": "Determine whether a bespoke knot invariant is unchanged by Reidemeister moves.",
            "domain": "knot theory",
            "assumptions": ["The invariant is defined for oriented knots."],
            "exact_target": "The invariant is unchanged under every Reidemeister move.",
        }, sort_keys=True)
        result = pipeline.continue_pipeline(
            started["pipeline"]["pipeline_id"], "clarify_claim", note=clarification,
        )["data"]
        state = result["pipeline"]
        self.assertEqual(state["formalization"]["case_suggestion_status"], "NO_MATCH")
        self.assertIn("No committed MathCase case matched", state["formalization"]["case_suggestion_explanation"])
        self.assertIn("No checker ran", state["formalization"]["teaching"])
        node = next(item for item in result["claim_tree"] if item["kind"] == "case-suggestions")
        self.assertEqual(node["status"], "CASE_OPTIONS_EMPTY")
        self.assertEqual(result["checkpoint"]["schema"], pipeline.CHECKPOINT_SCHEMA)
        restored = pipeline.pipeline_status(checkpoint=result["checkpoint"])["data"]
        self.assertEqual(restored, result)

    def test_open_research_claims_retain_scope_on_the_board(self):
        claims = (
            ("An algorithm for integral and module lattice problems", "lattice mathematics"),
            ("All nontrivial zeros of the Riemann zeta function have real part 1/2", "number theory"),
            ("Evaluate the definite integral of sin(x)", "calculus"),
        )
        for claim, category in claims:
            with self.subTest(claim=claim):
                run = pipeline.start_pipeline(claim)["data"]["pipeline"]
                data = pipeline.continue_pipeline(run["pipeline_id"], "request_explanation")["data"]
                state = data["pipeline"]
                self.assertEqual(state["formalization"]["problem_category"], category)
                self.assertEqual(state["receipt"]["deterministic_verdict"], "NOT_INTERPRETED")
                self.assertEqual(state["status"], "EXPLANATION_READY")
                self.assertEqual(data["explanation_evidence"]["status"], "NO_CHECKED_EVIDENCE")
                self.assertEqual(data["explanation_evidence"]["evidence"], [])
                token = data["board_url"].split("#pipeline=", 1)[1]
                board = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
                self.assertLess(len(data["board_url"]), 1500)
                self.assertEqual(board["claim"], claim)
                self.assertEqual(board["pipeline_id"], state["pipeline_id"])
                self.assertEqual(board["formalization"]["formal_target"], "")
                self.assertEqual(board["formalization"]["questions"], state["formalization"]["questions"])

    def test_no_checked_evidence_never_claims_a_checked_verdict(self):
        claims = (
            "Explain this graph claim",
            "All nontrivial zeros of the Riemann zeta function have real part 1/2",
            "Study a new knot invariant",
            "What is 2 + 2?",
        )
        for claim in claims:
            with self.subTest(claim=claim):
                started = pipeline.start_pipeline(claim)["data"]
                explained = pipeline.continue_pipeline(
                    started["pipeline"]["pipeline_id"], "request_explanation",
                    checkpoint=started["checkpoint"],
                )["data"]
                evidence = explained["explanation_evidence"]
                status_words = " ".join(
                    str(value)
                    for value in (
                        explained["pipeline"].get("status"),
                        explained["pipeline"]["formalization"].get("deterministic_verdict"),
                        explained["pipeline"]["receipt"].get("status"),
                    )
                )
                if evidence["status"] == "NO_CHECKED_EVIDENCE":
                    self.assertNotIn("CHECKED_TRUE", status_words)
                    self.assertNotIn("CHECKED_FALSE", status_words)

    def test_explanation_points_to_current_checker_receipt(self):
        started = pipeline.start_pipeline("Is 0.1 + 0.2 = 0.3?")["data"]
        explained = pipeline.continue_pipeline(
            started["pipeline"]["pipeline_id"], "request_explanation",
            checkpoint=started["checkpoint"],
        )["data"]
        explanation = explained["explanation_evidence"]
        self.assertEqual(explanation["status"], "CHECKED_EVIDENCE_AVAILABLE")
        receipt = explained["bounded_check"]["receipt"]
        self.assertEqual(explanation["evidence"][0]["receipt_sha256"], receipt["receipt_sha256"])
        self.assertEqual(explanation["evidence"][0]["receipt_field"], "data.bounded_check.receipt")
        restored = pipeline.pipeline_status(checkpoint=explained["checkpoint"])["data"]
        self.assertEqual(restored, explained)

    def test_continuation_records_results_issues_and_revision(self):
        state = pipeline.start_pipeline("2 + 2 = 4")["data"]["pipeline"]
        pid = state["pipeline_id"]
        result = pipeline.continue_pipeline(pid, "add_result", note="A person checked the arithmetic.")
        self.assertEqual(result["data"]["pipeline"]["status"], "USER_RESULT_ATTACHED")
        result = pipeline.continue_pipeline(pid, "report_issue", note="Explain the Nat assumption.")
        self.assertEqual(result["data"]["pipeline"]["status"], "DEBUG_REVIEW")
        result = pipeline.continue_pipeline(pid, "revise_claim", revision="3 * 3 = 9")
        revised = result["data"]["pipeline"]
        self.assertEqual(revised["iteration"], 1)
        self.assertEqual(revised["formalization"]["formal_target"], "")
        self.assertEqual(revised["formalization"]["native_case_id"], "rational-arithmetic")
        self.assertEqual(len(revised["events"]), 4)

    def test_checked_step_can_be_reused_in_a_second_case_and_survives_checkpoint(self):
        first = pipeline.start_pipeline("2 + 2 = 4")["data"]
        first_receipt = first["pipeline"]["formalization"]["native_receipt"]
        first_target = first["pipeline"]["formalization"]["native_inputs"]["claim"]
        second = pipeline.start_pipeline("3 * 3 = 9")["data"]["pipeline"]
        note = json.dumps({
            "source_case": first["pipeline"]["pipeline_id"],
            "step_id": "arithmetic-result",
            "source_receipt_sha256": first_receipt["receipt_sha256"],
            "source_receipt": first_receipt,
            "source_target": first_target,
            "source_target_sha256": pipeline._sha(first_target),
        }, sort_keys=True)
        result = pipeline.continue_pipeline(second["pipeline_id"], "reuse_checked_step", note=note)
        data = result["data"]
        self.assertEqual(data["pipeline"]["status"], "STEP_REUSED")
        reused = [node for node in data["claim_tree"] if node["kind"] == "reused-step"]
        self.assertEqual(reused[0]["status"], "REUSED_CHECKED_RECEIPT")
        self.assertEqual(reused[0]["evidence"]["source_receipt_sha256"], first_receipt["receipt_sha256"])
        self.assertEqual(reused[0]["evidence"]["source_target"], first_target)
        restored = pipeline.pipeline_status(checkpoint=data["checkpoint"])["data"]
        self.assertEqual(restored["pipeline"]["status"], "STEP_REUSED")
        self.assertEqual(restored["claim_tree"], data["claim_tree"])

    def test_digest_only_reuse_is_reference_only_and_fake_digest_is_refused(self):
        first = pipeline.start_pipeline("2 + 2 = 4")["data"]
        second = pipeline.start_pipeline("3 * 3 = 9")["data"]["pipeline"]
        known_digest = first["pipeline"]["formalization"]["native_receipt"]["receipt_sha256"]
        reference = pipeline.continue_pipeline(
            second["pipeline_id"], "reuse_checked_step", note=json.dumps({
                "source_case": first["pipeline"]["pipeline_id"],
                "step_id": "arithmetic-result",
                "source_receipt_sha256": known_digest,
            }, sort_keys=True),
        )["data"]
        self.assertEqual(reference["pipeline"]["status"], "STEP_REFERENCE_ONLY")
        self.assertEqual(reference["claim_tree"][-1]["status"], "REFERENCE_ONLY_NOT_REPLAYED")
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.continue_pipeline(
                second["pipeline_id"], "reuse_checked_step", note=json.dumps({
                    "source_case": first["pipeline"]["pipeline_id"],
                    "step_id": "arithmetic-result",
                    "source_receipt_sha256": "0" * 64,
                }, sort_keys=True),
            )
        self.assertEqual(refused.exception.code, "PIPELINE_REUSE_RECEIPT_MISMATCH")
        with self.assertRaises(projection.ConnectRefusal) as unavailable:
            pipeline.continue_pipeline(
                second["pipeline_id"], "reuse_checked_step", note=json.dumps({
                    "source_case": "00000000-0000-4000-8000-000000000000",
                    "step_id": "arithmetic-result",
                    "source_receipt_sha256": known_digest,
                }, sort_keys=True),
            )
        self.assertEqual(unavailable.exception.code, "PIPELINE_REUSE_SOURCE_UNAVAILABLE")

    def test_verified_reuse_rejects_receipt_bound_to_wrong_target(self):
        first = pipeline.start_pipeline("2 + 2 = 4")["data"]
        second = pipeline.start_pipeline("3 * 3 = 9")["data"]["pipeline"]
        receipt = first["pipeline"]["formalization"]["native_receipt"]
        wrong_target = "2 + 2 = 5"
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.continue_pipeline(
                second["pipeline_id"], "reuse_checked_step", note=json.dumps({
                    "source_case": first["pipeline"]["pipeline_id"],
                    "step_id": "arithmetic-result",
                    "source_receipt_sha256": receipt["receipt_sha256"],
                    "source_receipt": receipt,
                    "source_target": wrong_target,
                    "source_target_sha256": pipeline._sha(wrong_target),
                }, sort_keys=True),
            )
        self.assertEqual(refused.exception.code, "PIPELINE_REUSE_TARGET_MISMATCH")

    def test_reuse_rejects_legacy_arithmetic_receipt_superseded_by_v2(self):
        source = pipeline.start_pipeline(".5 * 2 = 10")["data"]
        target = pipeline.start_pipeline("3 * 3 = 9")["data"]["pipeline"]
        legacy_receipt = decimal_arithmetic.check_arithmetic(".5 * 2 = 10")["data"]["receipt"]
        note = json.dumps({
            "source_case": source["pipeline"]["pipeline_id"],
            "step_id": "arithmetic-result",
            "source_receipt_sha256": legacy_receipt["receipt_sha256"],
            "source_receipt": legacy_receipt,
            "source_target": ".5 * 2 = 10",
            "source_target_sha256": pipeline._sha(".5 * 2 = 10"),
        }, sort_keys=True)
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.continue_pipeline(target["pipeline_id"], "reuse_checked_step", note=note)
        self.assertEqual(refused.exception.code, "PIPELINE_REUSE_RECEIPT_SUPERSEDED")

    def test_pipeline_can_select_a_registry_case_without_faking_a_run(self):
        state = pipeline.start_pipeline("Can the archived polynomial theorem record be replayed?")["data"]["pipeline"]
        selected = pipeline.continue_pipeline(
            state["pipeline_id"], "select_case", note="anthropic-nc-eval-one-line-v1"
        )["data"]
        current = selected["pipeline"]
        self.assertEqual(current["status"], "CASE_SELECTED_REVIEW")
        self.assertEqual(current["selected_case"]["availability"], "package-replay")
        self.assertFalse(current["selected_case"]["case_id"] in {""})
        self.assertEqual(current["receipt"]["selected_case_id"], "anthropic-nc-eval-one-line-v1")
        self.assertEqual(current["receipt"]["selected_case_availability"], "package-replay")
        node = next(item for item in selected["claim_tree"] if item["kind"] == "case-selection")
        self.assertEqual(node["evidence"]["case_id"], "anthropic-nc-eval-one-line-v1")
        restored = pipeline.pipeline_status(checkpoint=selected["checkpoint"])["data"]
        self.assertEqual(restored["pipeline"]["selected_case"], current["selected_case"])
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.continue_pipeline(current["pipeline_id"], "select_case", note="not-a-case")
        self.assertEqual(refused.exception.code, "PIPELINE_CASE_UNKNOWN")

        live = pipeline.continue_pipeline(
            current["pipeline_id"], "select_case", note="matrix-exponent-2x2-v1"
        )["data"]["pipeline"]["selected_case"]
        self.assertEqual(live["availability"], "live")
        self.assertIn("mathcase_check_case", live["next_action"])

    def test_accept_case_binds_the_sole_reviewed_suggestion(self):
        started = pipeline.start_pipeline("Can the midpoint of this triangle be checked?")["data"]["pipeline"]
        clarification = json.dumps({
            "meaning": "Check the right-triangle midpoint relation for one supplied coordinate triangle.",
            "domain": "integer-coordinate Euclidean geometry",
            "assumptions": ["The triangle is right-angled."],
        }, sort_keys=True)
        clarified = pipeline.continue_pipeline(
            started["pipeline_id"], "clarify_claim", note=clarification,
        )["data"]
        suggestions = clarified["pipeline"]["formalization"]["case_suggestions"]
        self.assertEqual([item["case_id"] for item in suggestions], ["right-triangle-midpoint"])
        accepted = pipeline.continue_pipeline(
            checkpoint=clarified["checkpoint"], action="accept_case",
        )["data"]
        self.assertEqual(accepted["pipeline"]["status"], "CASE_ACCEPTED_LIVE")
        self.assertEqual(accepted["pipeline"]["selected_case"]["case_id"], "right-triangle-midpoint")
        node = next(item for item in accepted["claim_tree"] if item["kind"] == "case-selection")
        self.assertEqual(node["status"], "CASE_ACCEPTED")
        self.assertEqual(accepted["checkpoint"]["actions"][-1], {"action": "accept_case"})

    def test_accept_case_never_accepts_an_unlisted_or_ambiguous_case(self):
        started = pipeline.start_pipeline("A graph claim with no catalog match")["data"]["pipeline"]
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.continue_pipeline(started["pipeline_id"], "accept_case")
        self.assertEqual(refused.exception.code, "PIPELINE_CASE_SUGGESTIONS_REQUIRED")
        clarification = json.dumps({
            "meaning": "Check one supplied midpoint relation.",
            "domain": "integer-coordinate geometry",
            "assumptions": ["The triangle is right-angled."],
        }, sort_keys=True)
        clarified = pipeline.continue_pipeline(
            started["pipeline_id"], "clarify_claim", note=clarification,
        )
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.continue_pipeline(
                checkpoint=clarified["data"]["checkpoint"], action="accept_case", note="matrix-exponent-2x2-v1"
            )
        self.assertEqual(refused.exception.code, "PIPELINE_CASE_NOT_SUGGESTED")

    def test_board_share_preserves_selected_case_identity(self):
        state = pipeline.start_pipeline("Can the archived polynomial theorem record be replayed?")["data"]["pipeline"]
        selected = pipeline.continue_pipeline(
            state["pipeline_id"], "select_case", note="anthropic-nc-eval-one-line-v1"
        )["data"]
        token = selected["board_url"].split("#pipeline=", 1)[1]
        board = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        self.assertEqual(
            board["selected_case"],
            {"case_id": "anthropic-nc-eval-one-line-v1", "availability": "package-replay"},
        )
        self.assertNotIn("selected_case", board["formalization"])

    def test_limits_and_unknown_session_are_fail_closed(self):
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.start_pipeline("x" * 4001)
        self.assertEqual(refused.exception.code, "PIPELINE_INPUT_INVALID")
        with self.assertRaises(projection.ConnectRefusal) as refused:
            pipeline.pipeline_status("00000000-0000-0000-0000-000000000000")
        self.assertEqual(refused.exception.code, "PIPELINE_NOT_FOUND")

    def test_cli_start_and_output_collision(self):
        root = Path(__file__).resolve().parents[1]
        first = subprocess.run(
            [sys.executable, "-B", "-m", "mathcase.connect.pipeline_cli", "start", "2 + 2 = 4"],
            cwd=root, capture_output=True, text=True, check=False,
        )
        self.assertEqual(first.returncode, 0)
        payload = json.loads(first.stdout)
        self.assertEqual(payload["data"]["pipeline"]["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_TRUE")


class PlainArithmeticQuestionTypingTests(unittest.TestCase):
    """What the board shows for plain arithmetic: the statement it read, the typed Lean target, the verdict."""

    CASES = (
        # question, verdict, typed Lean target ("" = answered by the exact checker only), status
        ("What is 2 + 2?", "DETERMINISTIC_CHECKED_TRUE", "(2 + 2 : Nat) = 4", "READY_FOR_LEAN_CHECK"),
        ("What is 2 + 2 * 3?", "DETERMINISTIC_CHECKED_TRUE", "(2 + 2 * 3 : Nat) = 8", "READY_FOR_LEAN_CHECK"),
        ("2 + 2 = 5", "DETERMINISTIC_CHECKED_FALSE", "", "NATIVE_CHECKED"),
        ("Calculate 3 * 4", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("compute 2 ^ 10", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("What is -2 ^ 2?", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("What is 10 - 3?", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("What is 7/2?", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("(7/2)*2 = 7", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("3 - 5 + 4 = 2", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        (".5 * 2 = 1", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("2^-1 = 1/2", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("2^(1-3+3) = 2", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("1 = 0.999...", "NOT_INTERPRETED", "", "NEEDS_FORMALIZATION_REVIEW"),
        ("what is 2+2", "DETERMINISTIC_CHECKED_TRUE", "(2 + 2 : Nat) = 4", "READY_FOR_LEAN_CHECK"),
        ("What is 2 + 2 =5", "DETERMINISTIC_CHECKED_FALSE", "(2 + 2 : Nat) = 5", "READY_FOR_LEAN_CHECK"),
        ("What is 2 ^ 100?", "DETERMINISTIC_CHECKED_TRUE", "(2 ^ 100 : Nat) = 1267650600228229401496703205376", "READY_FOR_LEAN_CHECK"),
        ("What is (2 + 3) * 4?", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
        ("Is 2 + 2 = 5?", "DETERMINISTIC_CHECKED_FALSE", "", "NATIVE_CHECKED"),
        ("What is 7 - 2?", "DETERMINISTIC_CHECKED_TRUE", "", "NATIVE_CHECKED"),
    )

    def test_verdict_target_and_status_for_plain_arithmetic(self):
        for question, verdict, target, status in self.CASES:
            with self.subTest(question=question):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                formal = state["formalization"]
                self.assertEqual(formal["deterministic_verdict"], verdict)
                self.assertEqual(formal["formal_target"], target)
                self.assertEqual(state["status"], status)
                if target:
                    self.assertIn(f"theorem mathcase_pipeline_claim : {target} :=", formal["lean_source"])
                    self.assertEqual(formal["statement_check"]["formal_statement"], target)
                    self.assertEqual(formal["statement_check"]["domain"], "Nat")
                    # A target that restates only the value would prove nothing about the typed expression.
                    self.assertNotEqual(target, f"({target.rsplit('= ', 1)[1]}) = {target.rsplit('= ', 1)[1]}")
                else:
                    self.assertEqual(formal["lean_source"], "")

    def test_run_check_records_a_local_step_and_starts_no_process(self):
        state = pipeline.start_pipeline("What is 2 + 2?")["data"]["pipeline"]
        with mock.patch("subprocess.run", side_effect=AssertionError("run_check must not start a process")), \
                mock.patch("subprocess.Popen", side_effect=AssertionError("run_check must not start a process")):
            result = pipeline.continue_pipeline(state["pipeline_id"], "run_check")
        after = result["data"]["pipeline"]
        self.assertEqual(after["status"], "CHECK_READY_LOCAL_ONLY")
        self.assertEqual(after["formalization"]["formal_target"], "(2 + 2 : Nat) = 4")
        self.assertNotIn("lean_receipt", json.dumps(after))

    def test_no_nat_target_is_issued_where_lean_would_truncate(self):
        for question in ("What is 10 - 3?", "What is 7/2?", "(7/2)*2 = 7", "3 - 5 + 4 = 2", "2^-1 = 1/2", "2^(1-3+3) = 2"):
            with self.subTest(question=question):
                formal = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formal["formal_target"], "")


if __name__ == "__main__":
    unittest.main()


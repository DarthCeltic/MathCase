import copy
import hashlib
import json
import unittest

from mathcase.connect import modular_descent as descent
from mathcase.connect import projection


TARGET = {"coefficients": [-4, 5, -2], "prime": 5}


def rehash(receipt):
    core = {key: value for key, value in receipt.items() if key != "receipt_sha256"}
    payload = (json.dumps(core, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    receipt["receipt_sha256"] = hashlib.sha256(payload).hexdigest()


class ModularDescentTests(unittest.TestCase):
    def test_target_and_replay(self):
        self.assertEqual(descent.evidence()["data"]["example_input"], TARGET)
        response = descent.check(TARGET)
        self.assertEqual(response["contract"], projection.CONTRACT)
        receipt = response["data"]["receipt"]
        self.assertEqual(response["data"]["verdict"], "ONLY_ZERO_INTEGER_SOLUTION")
        self.assertEqual(receipt["input"], TARGET)
        self.assertEqual(receipt["modulus"], 25)
        self.assertEqual(receipt["residue_triples_checked"], 15625)
        self.assertEqual(receipt["solution_residues"], 125)
        self.assertEqual(receipt["primitive_solution_residues"], 0)
        self.assertIsNone(receipt["primitive_residue"])
        duplicate = copy.deepcopy(receipt)
        rehash(duplicate)
        self.assertEqual(duplicate, receipt)
        replay = descent.replay(json.loads(json.dumps(receipt)))["data"]
        self.assertEqual(replay["verdict"], "RECEIPT_VERIFIED")
        self.assertEqual(replay["receipt"], receipt)

    def test_positive_definite_form_can_be_inconclusive_locally(self):
        data = descent.check({"coefficients": [1, 1, 1], "prime": 3})["data"]
        self.assertEqual(data["verdict"], "INCONCLUSIVE_MODULUS")
        receipt = data["receipt"]
        witness = receipt["primitive_residue"]
        self.assertEqual(len(witness), 3)
        self.assertTrue(all(0 <= value < 9 for value in witness))
        self.assertTrue(any(value % 3 for value in witness))
        value = sum(x * x for x in witness)
        self.assertGreater(value, 0)
        self.assertEqual(value % 9, 0)
        self.assertGreater(receipt["primitive_solution_residues"], 0)
        self.assertNotIn("counterexample", receipt)
        self.assertEqual(descent.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_complete_counts_at_every_supported_prime(self):
        # x^2 = 0 mod p^2 iff p divides x. Both other coordinates are free.
        for p in (2, 3, 5, 7):
            with self.subTest(prime=p):
                r = descent.check({"coefficients": [1, 0, 0], "prime": p})["data"]["receipt"]
                self.assertEqual(r["residue_triples_checked"], p**6)
                self.assertEqual(r["solution_residues"], p**5)
                self.assertEqual(r["primitive_solution_residues"], p**5 - p**3)
                self.assertEqual(r["verdict"], "INCONCLUSIVE_MODULUS")

    def test_only_the_stated_integer_claim_matches(self):
        for text in (
            "5y^2 - 4x^2 = 2z^2 has no nonzero integer solutions",
            "Prove that the equation 5y² − 4x² = 2z² has no non-zero integer solutions.",
            "Does 5y^2 - 4x^2 = 2z^2 have a nonzero integer solution?",
        ):
            with self.subTest(text=text):
                self.assertEqual(descent.parse_question(text), TARGET)
        for text in (
            "5y^2 - 4x^2 = 2z^2",
            "Does 5y^2 - 4x^2 = 2z^2 have a nonzero real solution?",
            "6y^2 - 4x^2 = 2z^2 has no nonzero integer solutions",
            "Is it false that 5y^2 - 4x^2 = 2z^2 has no nonzero integer solutions?",
            None,
        ):
            with self.subTest(text=text):
                self.assertIsNone(descent.parse_question(text))

    def test_invalid_inputs(self):
        for inputs in [
            None, {}, {"coefficients": [1, 2, 3]}, {**TARGET, "wrong": True},
            *[{"coefficients": v, "prime": 3} for v in (
                [0, 0, 0], [1, 2], [1, 2, 3, 4], (1, 2, 3), [0, True, 1],
                [0, "2", 1], [0, 2.0, 1], [0, -(descent.MAX_COEFFICIENT + 1), 1],
            )],
            *[{**TARGET, "prime": v} for v in (True, 2.0, "5", 1, 4, 11)],
        ]:
            with self.subTest(inputs=inputs), self.assertRaises(projection.ConnectRefusal) as exc:
                descent.check(inputs)
            self.assertEqual(exc.exception.code, "DESCENT_INPUT_INVALID")

    def test_changed_rehashed_receipts_are_refused(self):
        genuine = descent.check(TARGET)["data"]["receipt"]
        changed = []
        for key, value in (
            ("verdict", "INCONCLUSIVE_MODULUS"), ("solution_residues", 126),
            ("input", {"coefficients": [-4, 5, -2], "prime": 3}), ("extra", True),
        ):
            forged = {**genuine, key: value}
            rehash(forged)
            changed.append(forged)
        incomplete = dict(genuine)
        del incomplete["primitive_residue"]
        rehash(incomplete)
        changed.extend([incomplete, {**genuine, "schema": "other"}, {**genuine, "receipt_sha256": "0" * 64}])
        # bool == int in Python. A shape change must fail even with the authentic digest.
        changed.append({**genuine, "primitive_solution_residues": False})
        survived = descent.check({"coefficients": [1, 0, 0], "prime": 2})["data"]["receipt"]
        forged_witness = copy.deepcopy(survived)
        forged_witness["primitive_residue"][0] = False
        changed.append(forged_witness)
        for packet in changed:
            with self.subTest(packet=packet), self.assertRaises(projection.ConnectRefusal) as exc:
                descent.replay(packet)
            self.assertEqual(exc.exception.code, "DESCENT_REPLAY_MISMATCH")


if __name__ == "__main__":
    unittest.main()

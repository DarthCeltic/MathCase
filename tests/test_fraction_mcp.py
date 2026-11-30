import base64
from fractions import Fraction
import hashlib
import json
import unittest
from urllib.parse import urlsplit

from mathcase.connect import fractions, projection


class FractionMCPTests(unittest.TestCase):
    def test_witness_link_contains_replayable_receipt(self):
        output = fractions.check_fraction("157", ["6575160", "40", "2094"])["data"]
        self.assertEqual(output["verdict"], "IDENTITY_VERIFIED")
        self.assertEqual(output["cross_products"]["left"], output["cross_products"]["right"])
        route = urlsplit(output["board_url"])
        self.assertEqual(route.hostname, "darthceltic.github.io")
        self.assertEqual(route.path, "/mathcase/visitor/")
        self.assertEqual(route.query, "")
        tag, token = route.fragment.split("=", 1)
        self.assertEqual(tag, "fraction-receipt")
        receipt = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        self.assertEqual(receipt, output["receipt"])
        self.assertEqual(receipt["denominators"], ["40", "2094", "6575160"])
        self.assertEqual(Fraction(4, int(receipt["n"])),
                         sum(Fraction(1, int(value)) for value in receipt["denominators"]))
        digest = receipt.pop("receipt_sha256")
        self.assertEqual(digest, hashlib.sha256(json.dumps(receipt, separators=(",", ":")).encode()).hexdigest())

    def test_false_claim_has_a_distinct_receipt(self):
        correct = fractions.check_fraction("157", ["40", "2094", "6575160"])["data"]
        wrong = fractions.check_fraction("157", ["40", "2094", "6575161"])["data"]
        self.assertEqual(wrong["receipt"]["verdict"], "IDENTITY_FALSE")
        self.assertNotEqual(wrong["cross_products"]["left"], wrong["cross_products"]["right"])
        self.assertNotEqual(correct["receipt"]["receipt_sha256"], wrong["receipt"]["receipt_sha256"])

    def test_noncanonical_or_unsupported_input_is_refused(self):
        invalid = [
            ("1", ["2", "3", "4"]),
            ("157\n", ["40", "2094", "6575160"]),
            ("157", ["40", "40", "41"]),
            ("157", ["0", "1", "2"]),
            ("157", ["2", "3"]),
            ("157", ["2", "3", "1" * 81]),
        ]
        for n, denominators in invalid:
            with self.subTest(n=n, denominators=denominators):
                with self.assertRaises(projection.ConnectRefusal) as refused:
                    fractions.check_fraction(n, denominators)
                self.assertEqual(refused.exception.code, "FRACTION_INPUT_INVALID")

    def test_catalog_discovery_and_scope(self):
        result = fractions.find_case("Verify 4 / 157 with three unit fractions")
        case_id = result["data"]["matches"][0]["case_id"]
        evidence = fractions.get_evidence(case_id)
        self.assertEqual(evidence["data"]["status"], "partially-answered")
        self.assertIn("one supplied identity", evidence["data"]["scope"])
        self.assertEqual(fractions.find_case("What is a prime graph coloring?")["data"]["matches"], [])
        self.assertEqual(fractions.check_fraction(**evidence["data"]["example_input"])["data"]["verdict"],
                         "IDENTITY_VERIFIED")
        with self.assertRaises(projection.ConnectRefusal):
            fractions.get_evidence("unlisted-case")

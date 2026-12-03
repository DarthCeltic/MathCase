import copy
import json
from pathlib import Path
import unittest

from mathcase.connect import catalog
from mathcase.connect.projection import ConnectRefusal


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reproduction" / "prime-sqrt2-source-replay-v1"
RECEIPTS = (
    PACKAGE / "prime-sqrt2-anonymous-replay-2026-11-23.json",
    PACKAGE / "prime-sqrt2-replay-2026-11-23.json",
)


class PrimeSqrtTwoReceiptTests(unittest.TestCase):
    def test_saved_native_receipts_use_generic_replay_without_live_claim(self):
        for path in RECEIPTS:
            with self.subTest(path=path.name):
                receipt = json.loads(path.read_text(encoding="utf-8"))
                result = catalog.replay(receipt)["data"]
                self.assertEqual(result["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(result["replay_mode"], "saved-native-receipt")
                self.assertIn("no fresh Lean/Mathlib compile", result["claim_boundary"])

    def test_saved_receipt_tampering_is_rejected(self):
        receipt = json.loads(RECEIPTS[0].read_text(encoding="utf-8"))
        for label, change in (
            ("status", lambda item: item.update(status="FAIL")),
            ("source", lambda item: item["modules"]["MathCaseCandidate"].update(source_sha256="0" * 64)),
            ("compiled", lambda item: item["modules"]["MathCaseSqrtTwoInfiniteDescent"].update(compiled_sha256="0" * 64)),
            ("axioms", lambda item: item["exact_target_axioms"]["exactParent"].append("sorryAx")),
            ("extra", lambda item: item.update(extra=True)),
        ):
            with self.subTest(label=label):
                damaged = copy.deepcopy(receipt)
                change(damaged)
                with self.assertRaises(ConnectRefusal) as error:
                    catalog.replay(damaged)
                self.assertEqual(error.exception.code, "REPLAY_MISMATCH")

    def test_prime_case_stays_package_replay_in_catalog(self):
        evidence = catalog.get_evidence("prime-sqrt2-source-replay-v1")["data"]
        self.assertEqual(evidence["availability"], "package-replay")
        self.assertFalse(evidence["live_checker"])
        self.assertEqual(evidence["presentation"]["replay"]["receipt_format"]["kind"], "package-native")
        with self.assertRaises(ConnectRefusal) as error:
            catalog.check_case("prime-sqrt2-source-replay-v1", {"action": "run"})
        self.assertEqual(error.exception.code, "PACKAGE_NOT_LIVE")

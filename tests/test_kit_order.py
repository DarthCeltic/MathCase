import base64
from copy import deepcopy
import hashlib
import json
import unittest

from mathcase.connect import catalog, kit_order
from mathcase.connect.projection import ConnectRefusal


class KitOrderTests(unittest.TestCase):
    def test_example_change_and_share_round_trip(self):
        for target, packs, prior, shortfall, digest in (
            (120, 8, 114, 6, "0d9c82da3f4963409dab08f9aad1869525be14a833e4e9f62418883cac3707c9"),
            (130, 9, 129, 1, "b1bc780cb0c169148679b23364e1df42b1d2b882d9842d07f663cce05de5ddf8"),
            (9, 0, None, None, "65703de20a1d67e02782a3c4a55ef6f32e82ad288a747ec079048a5ab1557581"),
        ):
            with self.subTest(target=target):
                out = catalog.check_case(kit_order.CASE_ID, {**kit_order.EXAMPLE, "target_kits": target})["data"]
                saved = out["receipt"]
                result = saved["result"]
                self.assertEqual(result["minimum_packs"], packs)
                self.assertEqual(result["one_fewer_total_usable_kits"], prior)
                self.assertEqual(result["one_fewer_shortfall_kits"], shortfall)
                self.assertEqual(saved["receipt_sha256"], digest)
                token = out["board_url"].removeprefix(kit_order.BOARD)
                decoded = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
                self.assertEqual(decoded, saved)
                self.assertEqual(catalog.replay(decoded)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_requires_assumption_and_typed_counts(self):
        for edits, code in (
            ({"loss_assumption": "historical-average"}, "KIT_ORDER_ASSUMPTION_REQUIRED"),
            ({"target_kits": True}, "KIT_ORDER_INPUT_INVALID"),
            ({"target_kits": 120.0}, "KIT_ORDER_INPUT_INVALID"),
            ({"target_kits": "120 people"}, "KIT_ORDER_INPUT_INVALID"),
            ({"target_people": 120}, "KIT_ORDER_INPUT_INVALID"),
            ({"unusable_per_pack": 18}, "KIT_ORDER_INPUT_INVALID"),
            ({"target_kits": 10**9 + 1}, "KIT_ORDER_INPUT_INVALID"),
        ):
            with self.subTest(edits=edits), self.assertRaises(ConnectRefusal) as error:
                catalog.check_case(kit_order.CASE_ID, {**kit_order.EXAMPLE, **edits})
            self.assertEqual(error.exception.code, code)

    def test_replay_rejects_rehashed_wrong_result_and_changed_claim(self):
        saved = catalog.check_case(kit_order.CASE_ID, kit_order.EXAMPLE)["data"]["receipt"]
        for field, key, value in (
            ("result", "minimum_packs", 7),
            ("result", "minimum_packs", 8.0),
            ("inputs", "target_kits", 130),
        ):
            with self.subTest(key=key, value=value):
                damaged = deepcopy(saved)
                del damaged["receipt_sha256"]
                damaged[field][key] = value
                canonical = json.dumps(damaged, sort_keys=True, separators=(",", ":")).encode("utf-8")
                damaged["receipt_sha256"] = hashlib.sha256(canonical).hexdigest()
                with self.assertRaisesRegex(ConnectRefusal, "differs from exact recomputation"):
                    catalog.replay(damaged)


if __name__ == "__main__":
    unittest.main()

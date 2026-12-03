import hashlib
import json
import unittest
from copy import deepcopy

from mathcase.connect import catalog, kit_order
from mathcase.connect.projection import ConnectRefusal


def digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def packet_for(inputs):
    result = catalog.check_case(kit_order.CASE_ID, inputs)
    receipt = result["data"]["receipt"]
    return {
        "schema": "mathcase-receipt-adapter-v1",
        "adapter_version": "1.0.0",
        "case_id": kit_order.CASE_ID,
        "case_version": kit_order.SCHEMA,
        "checker_id": "mathcase.connect.kit_order.check",
        "input": deepcopy(inputs),
        "legacy": {"schema": kit_order.SCHEMA, "payload": deepcopy(receipt), "payload_sha256": digest(receipt)},
        "native": {
            "receipt": deepcopy(receipt),
            "verdict": result["data"]["verdict"],
            "board_url": result["data"]["board_url"],
            "sources": result["sources"],
        },
        "provenance": {
            "source_commit": "d1a00267a5808e759f9895021b7cda6c55a8e454",
            "checker_sources": [{"path": kit_order.SOURCE, "sha256": "132adc885de98c5bb4fd4ca5f69ce56ae414c57b5d7feee390a753778be679be"}],
            "source_urls": [kit_order.SOURCE],
            "comparison_mode": "exact",
        },
    }


class KitOrderAdapterTests(unittest.TestCase):
    INPUT = {
        "target_kits": 120,
        "on_hand_kits": 9,
        "kits_per_pack": 18,
        "unusable_per_pack": 3,
        "loss_assumption": "fixed-per-pack",
    }

    def test_old_native_receipt_replays_through_shared_adapter(self):
        packet = packet_for(self.INPUT)
        result = catalog.replay(packet)["data"]
        self.assertEqual(result["status"], "ADAPTER_REPLAY_MATCH")
        self.assertEqual(result["verdict"], "KIT_ORDER_VERIFIED")
        self.assertTrue(result["legacy_preserved"])

    def test_changed_input_gets_a_new_native_receipt_and_replays(self):
        changed = dict(self.INPUT, target_kits=130)
        packet = packet_for(changed)
        result = catalog.replay(packet)["data"]
        self.assertEqual(result["status"], "ADAPTER_REPLAY_MATCH")
        self.assertEqual(result["receipt"]["result"]["minimum_packs"], 9)

    def test_rehashed_changed_result_is_rejected(self):
        packet = packet_for(self.INPUT)
        packet["native"]["receipt"]["result"]["minimum_packs"] += 1
        packet["native"]["receipt"]["receipt_sha256"] = hashlib.sha256(
            json.dumps(
                {key: value for key, value in packet["native"]["receipt"].items() if key != "receipt_sha256"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(ConnectRefusal) as error:
            catalog.replay(packet)
        self.assertEqual(error.exception.code, "ADAPTER_NATIVE_MISMATCH")


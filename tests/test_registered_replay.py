import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from mathcase.connect import catalog, registered_replay
from mathcase.connect.projection import ConnectRefusal


class RegisteredReplayTests(unittest.TestCase):
    def test_ten_flagships_are_real_registry_entries(self):
        rows = registered_replay.describe()
        self.assertEqual(len(rows), 10)
        self.assertEqual({row["package_id"] for row in rows}, set(registered_replay.FLAGSHIPS))
        for row in rows:
            self.assertTrue((registered_replay.ROOT / row["registry"]["path"]).is_dir())
            self.assertTrue(row["claim_boundary"])
        self.assertEqual(len(registered_replay.summary()), 10)

    def test_matrix_replay_creates_and_replays_shared_envelope(self):
        packet = registered_replay.run("matrix-exponent-2x2-v1")
        self.assertEqual(packet["status"], "PASS")
        self.assertEqual(catalog.replay(packet)["data"]["status"], "REGISTERED_REPLAY_MATCH")

    def test_rehashed_changed_result_is_rejected(self):
        packet = registered_replay.run("matrix-exponent-2x2-v1")
        changed = deepcopy(packet)
        changed["status"] = "FAIL"
        changed["receipt_sha256"] = registered_replay._digest(
            registered_replay._canonical({key: value for key, value in changed.items() if key != "receipt_sha256"})
        )
        with self.assertRaises(ConnectRefusal) as error:
            catalog.replay(changed)
        self.assertEqual(error.exception.code, "REGISTERED_REPLAY_MISMATCH")

    def test_runner_refuses_unknown_receipt_without_running_code(self):
        with self.assertRaises(ConnectRefusal) as error:
            registered_replay.verify({"schema": registered_replay.SCHEMA, "package_id": "nope"})
        self.assertEqual(error.exception.code, "REGISTERED_REPLAY_MISMATCH")

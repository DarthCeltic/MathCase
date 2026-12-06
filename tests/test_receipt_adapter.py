import hashlib
import json
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mathcase.connect import catalog, receipt_adapter
from mathcase.connect.projection import ConnectRefusal


EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "receipt-adapter-v1"
NEGATIVE_INPUTS = {
    "egyptian-fractions": {"n": "157", "denominators": ["40", "2094", "6575161"]},
    "right-triangle-midpoint": {"A": [0, 0], "B": [1, 0], "C": [1, 2]},
    "rational-arithmetic": {"claim": "(7/12 + 5/18) * 36 = 32"},
}


def fixture(case_id):
    return json.loads((EXAMPLES / f"{case_id}.json").read_text(encoding="utf-8"))


def digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def packet_with_inputs(case_id, inputs):
    packet = fixture(case_id)
    result = catalog.check_case(case_id, inputs)
    receipt = result["data"]["receipt"]
    packet["input"] = inputs
    packet["legacy"].update(payload=receipt, payload_sha256=digest(receipt))
    packet["native"].update(
        receipt=deepcopy(receipt),
        verdict=result["data"].get("verdict", result["data"].get("status")),
        board_url=result["data"].get("board_url"),
        sources=result["sources"],
    )
    return packet


def rehash_solver(receipt):
    receipt["receipt_sha256"] = digest({key: value for key, value in receipt.items() if key != "receipt_sha256"})


class ReceiptAdapterTests(unittest.TestCase):
    def refused(self, expected, packet):
        with self.assertRaises(ConnectRefusal) as error:
            catalog.replay(packet)
        self.assertEqual(error.exception.code, expected)

    def test_historical_adapter_examples_and_native_receipts_replay(self):
        for path in sorted(EXAMPLES.glob("*.json")):
            case_id = path.stem
            if case_id == catalog.LINEAR and not find_spec("z3"):
                continue
            with self.subTest(case_id=case_id):
                packet = fixture(case_id)
                original = deepcopy(packet)
                result = catalog.replay(packet)["data"]
                self.assertEqual(result["status"], "ADAPTER_REPLAY_MATCH")
                self.assertTrue(result["legacy_preserved"])
                self.assertEqual(result["verdict"], packet["native"]["verdict"])
                self.assertEqual(result["receipt"], packet["legacy"]["payload"])
                self.assertEqual(result["board_url"], packet["native"]["board_url"])
                self.assertEqual(packet, original)
                legacy = catalog.replay(packet["legacy"]["payload"])["data"]
                self.assertEqual(legacy["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(legacy["receipt"], result["receipt"])

    def test_genuine_negative_results_replay(self):
        for case_id, inputs in NEGATIVE_INPUTS.items():
            with self.subTest(case_id=case_id):
                packet = packet_with_inputs(case_id, inputs)
                result = catalog.replay(packet)["data"]
                self.assertEqual(result["status"], "ADAPTER_REPLAY_MATCH")
                self.assertEqual(result["verdict"], packet["native"]["verdict"])
                self.assertNotEqual(result["verdict"], fixture(case_id)["native"]["verdict"])

    def test_target_provenance_and_native_controls(self):
        case_id = "egyptian-fractions"
        for field, value, code in (
            ("adapter_version", "2.0.0", "ADAPTER_VERSION_UNSUPPORTED"),
            ("case_id", [], "ADAPTER_TARGET_MISMATCH"),
            ("checker_id", "another.checker", "ADAPTER_TARGET_MISMATCH"),
            ("provenance", {}, "ADAPTER_PROVENANCE_MISMATCH"),
            ("input", NEGATIVE_INPUTS[case_id], "ADAPTER_INPUT_MISMATCH"),
            ("native", {"receipt": {}}, "ADAPTER_PACKET_INVALID"),
        ):
            with self.subTest(field=field):
                packet = fixture(case_id)
                packet[field] = value
                self.refused(code, packet)
        packet = fixture(case_id)
        packet["native"]["board_url"] = "https://example.org/changed"
        self.refused("ADAPTER_NATIVE_MISMATCH", packet)
        packet = fixture(case_id)
        packet["legacy"]["payload_sha256"] = "0" * 64
        self.refused("ADAPTER_LEGACY_MISMATCH", packet)
        with patch.object(receipt_adapter, "REPO_ROOT", EXAMPLES):
            self.refused("ADAPTER_CHECKER_UNAVAILABLE", fixture(case_id))

    def test_changed_midpoint_json_type_does_not_compare_as_equal(self):
        packet = fixture("right-triangle-midpoint")
        packet["native"]["receipt"]["computed"]["equal_squared_distances"] = 1
        self.refused("ADAPTER_NATIVE_MISMATCH", packet)

    def test_historical_rational_receipt_source_blob_stays_pinned(self):
        packet = fixture("rational-arithmetic")
        source = packet["provenance"]["checker_sources"][0]
        self.assertEqual(source["path"], "mathcase/connect/receipt_tools.py")
        self.assertEqual(source["sha256"], "0ea1129a7a9ed0c01f81b8f307a9ab3128702821b335a7e4675c025c2c9dc639")
        self.assertEqual(packet["native"]["receipt"]["schema"], "mathcase-rational-equality-v1")
        with tempfile.TemporaryDirectory() as directory, patch.object(receipt_adapter, "REPO_ROOT", Path(directory)):
            source_path = Path(directory) / source["path"]
            source_path.parent.mkdir(parents=True, exist_ok=True)
            source_path.write_bytes((EXAMPLES.parents[1] / source["path"]).read_bytes())
            self.assertEqual(catalog.replay(packet)["data"]["status"], "ADAPTER_REPLAY_MATCH")
            source_path.write_bytes(source_path.read_bytes() + b"# unexpected checker change")
            self.refused("ADAPTER_CHECKER_MISMATCH", packet)

    @unittest.skipUnless(find_spec("z3"), "Install requirements-mcp.txt for Z3.")
    def test_git_and_original_windows_checker_bytes_are_registered(self):
        packet = fixture(catalog.LINEAR)
        with tempfile.TemporaryDirectory() as directory, patch.object(receipt_adapter, "REPO_ROOT", Path(directory)):
            for newline in (b"\n", b"\r\n"):
                for source in packet["provenance"]["checker_sources"]:
                    relative = source["path"]
                    path = Path(directory) / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    text = (EXAMPLES.parents[1] / relative).read_bytes().replace(b"\r\n", b"\n")
                    path.write_bytes(text.replace(b"\n", newline))
                self.assertEqual(catalog.replay(packet)["data"]["status"], "ADAPTER_REPLAY_MATCH")
            path.write_bytes(path.read_bytes() + b"# unexpected changes")
            self.refused("ADAPTER_CHECKER_MISMATCH", packet)

    @unittest.skipUnless(find_spec("z3"), "Install requirements-mcp.txt for Z3.")
    def test_valid_alternate_and_historical_solver_witnesses(self):
        inputs = catalog.get_evidence(catalog.LINEAR)["data"]["example_input"]
        inputs["conclusion"]["constant"] = -1
        packet = packet_with_inputs(catalog.LINEAR, inputs)
        archived = packet["legacy"]["payload"]
        archived["solver"]["version"] = "Z3 " + archived["solver"]["version"]
        rehash_solver(archived)
        packet["legacy"]["payload_sha256"] = digest(archived)
        native = packet["native"]["receipt"]
        native["counterexample"] = {"x": 7, "y": 7}
        rehash_solver(native)
        result = catalog.replay(packet)["data"]
        self.assertEqual(result["receipt"], archived)
        self.assertEqual(result["verdict"], "FALSE")

    @unittest.skipUnless(find_spec("z3"), "Install requirements-mcp.txt for Z3.")
    def test_rehashed_solver_controls_rejected(self):
        inputs = catalog.get_evidence(catalog.LINEAR)["data"]["example_input"]
        inputs["conclusion"]["constant"] = -1
        for changed in ("counterexample", "premise_model", "wrong_witness", "float_timeout"):
            with self.subTest(changed=changed):
                packet = packet_with_inputs(catalog.LINEAR, inputs)
                native = packet["native"]["receipt"]
                if changed == "wrong_witness":
                    native["counterexample"] = {"x": -1, "y": -1}
                elif changed == "float_timeout":
                    native["solver"]["timeout_ms"] = float(native["solver"]["timeout_ms"])
                else:
                    native.pop(changed)
                rehash_solver(native)
                self.refused("REPLAY_MISMATCH", packet)

    @unittest.skipUnless(find_spec("mcp"), "Install requirements-mcp.txt for protocol checks.")
    def test_mcp_replay_route(self):
        from mathcase.connect.fraction_server import mathcase_replay

        packet = fixture("egyptian-fractions")
        response = mathcase_replay(packet)
        self.assertEqual(response["data"]["status"], "ADAPTER_REPLAY_MATCH")
        self.assertEqual(response["data"]["receipt"], packet["legacy"]["payload"])

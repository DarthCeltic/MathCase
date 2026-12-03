import collections
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import Mock, patch

from mathcase.connect import catalog
from mathcase.connect.projection import ConnectRefusal


ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "egyptian-fractions": ("unit fractions", "IDENTITY_VERIFIED"),
    "right-triangle-midpoint": ("right triangle midpoint", "RIGHT_ANGLE_EQUAL_DISTANCES"),
    "rational-arithmetic": ("exact rational equality", "ARITHMETIC_TRUE"),
    "linear-integer-implication": ("linear implication", "TRUE"),
    "kit-order": ("how many packs of kits", "KIT_ORDER_VERIFIED"),
    "finite-binomial-probability": ("probability of exactly two heads", "PROBABILITY_VERIFIED"),
    "polynomial-derivative": ("differentiate a polynomial", "DERIVATIVE_VERIFIED"),
    "orbital-escape-speed-squared": ("orbital escape velocity", "MODEL_RELATION_VERIFIED"),
}
LINEAR = "linear-integer-implication"


def rehash(receipt):
    body = {key: value for key, value in receipt.items() if key != "receipt_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")) + "\n"
    return {**body, "receipt_sha256": hashlib.sha256(canonical.encode()).hexdigest()}


class OverviewTests(unittest.TestCase):
    def test_family_lists_and_checkpoint_guidance_match_available_tools(self):
        from mathcase.application import MathCaseApplication

        overview = MathCaseApplication().overview()["data"]
        cases = {row["case_id"] for row in catalog.find_case()["data"]["matches"]}
        for field in ("local_tool_families", "hosted_tool_families"):
            self.assertCountEqual(overview[field], cases | {"plain-text-pipeline", "exact-case-replay"})
        guidance = overview["action_limits"]["pipeline_session"]
        self.assertIn("data.checkpoint", guidance)
        self.assertIn("data.pipeline.receipt", guidance)

    def test_question_search_surfaces_registry_status_without_promoting_archives(self):
        result = catalog.find_case("Paley R(6,6) graph")["data"]
        self.assertEqual([row["case_id"] for row in result["registry_matches"]], ["ramsey-r66-paley101-v1"])
        row = result["registry_matches"][0]
        self.assertEqual(row["availability"], "live")
        self.assertTrue(row["live_checker"])
        self.assertEqual(row["tool"], "mathcase_check_case")
        self.assertEqual(result["matches"][0]["case_id"], "ramsey-r66-paley101-v1")
        self.assertEqual(catalog.check_case(row["case_id"], {"action": "run"})["data"]["status"], "PASS")

        archive = catalog.get_evidence("anthropic-nc-eval-one-line-v1")["data"]
        self.assertEqual(archive["availability"], "package-replay")
        self.assertFalse(archive["live_checker"])
        with self.assertRaises(ConnectRefusal) as error:
            catalog.check_case("anthropic-nc-eval-one-line-v1", {"action": "run"})
        self.assertEqual(error.exception.code, "PACKAGE_NOT_LIVE")

    def test_discovery_projection_stays_bounded_and_defers_full_pointers(self):
        payload = catalog.find_case()
        self.assertLess(len(json.dumps(payload, ensure_ascii=False)), 128 * 1024)
        rows = payload["data"]["registry_cases"]
        self.assertTrue(rows)
        self.assertNotIn("pointers", rows[0])
        self.assertTrue(rows[0]["replay_command"] or rows[0]["availability"] == "explain-only")


@unittest.skipUnless(find_spec("z3"), "Install requirements-mcp.txt for Z3.")
class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.claim = catalog.get_evidence(LINEAR)["data"]["example_input"]

    def refusal(self, code, fn, *args):
        with self.assertRaises(ConnectRefusal) as error:
            fn(*args)
        self.assertEqual(error.exception.code, code)

    def test_cases_discover_run_replay_and_cite_their_sources(self):
        rows = catalog.find_case()["data"]["matches"]
        self.assertCountEqual([r["case_id"] for r in rows], CASES)
        self.assertEqual({r["tool"] for r in rows}, {"mathcase_check_case"})
        for case_id, (query, verdict) in CASES.items():
            with self.subTest(case_id=case_id):
                self.assertIn(case_id, [row["case_id"] for row in catalog.find_case(query)["data"]["matches"]])
                evidence = catalog.get_evidence(case_id)
                self.assertEqual(evidence["data"]["case_id"], case_id)
                result = catalog.check_case(case_id, evidence["data"]["example_input"])
                self.assertTrue(set(result["sources"]) & set(evidence["sources"]))
                data = result["data"]
                self.assertEqual(data.get("verdict", data.get("status")), verdict)
                receipt = data["receipt"]
                replay = catalog.replay(receipt)
                self.assertEqual(replay["data"]["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(replay["data"]["receipt"], receipt)
                self.assertTrue(set(result["sources"]) & set(replay["sources"]))
                for src in evidence["sources"]:
                    if not src.startswith("https://"):
                        self.assertTrue((ROOT / src).is_file(), src)
        self.assertEqual(catalog.find_case("unicorn choreography")["data"]["matches"], [])
        self.refusal("CASE_UNSUPPORTED", catalog.get_evidence, "made-up")
        self.refusal("REPLAY_UNSUPPORTED", catalog.replay, {"schema":"made-up"})

    def test_extended_cases_reject_changed_inputs_and_receipt_bytes(self):
        examples = {
            "finite-binomial-probability": {
                "n": 4, "k": 2, "expected_numerator": "3", "expected_denominator": "8",
            },
            "polynomial-derivative": {
                "coefficients": [1, 0, 1], "x": {"numerator": 2, "denominator": 1},
                "expected": {"numerator": 4, "denominator": 1},
            },
            "orbital-escape-speed-squared": {
                "mu_m3_s2": "398600441800000", "radius_m": "7000000",
                "expected_numerator": "3986004418", "expected_denominator": "35",
            },
        }
        for case_id, inputs in examples.items():
            with self.subTest(case_id=case_id):
                receipt = catalog.check_case(case_id, inputs)["data"]["receipt"]
                damaged = deepcopy(receipt)
                if case_id == "finite-binomial-probability":
                    damaged["input"]["k"] = 1
                elif case_id == "polynomial-derivative":
                    damaged["input"]["coefficients"][0] = 2
                else:
                    damaged["input"]["radius_m"] = "7000001"
                self.refusal("REPLAY_MISMATCH", catalog.replay, damaged)
                self.refusal("REPLAY_MISMATCH", catalog.replay, {**receipt, "receipt_sha256": "0" * 64})

    def test_registry_entries_are_explainable_but_not_live_checkers(self):
        package_id = "collatz-coefficient-cutoff-v1"
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertEqual(evidence["package_id"], package_id)
        self.assertFalse(evidence["live_checker"])
        self.assertEqual(evidence["availability"], "explain-only")
        self.assertEqual(len(evidence["presentation"]["guided_path"]), 4)
        self.assertIn(evidence["status"], {"orphaned", "documented", "runnable"})
        self.refusal("PACKAGE_NOT_LIVE", catalog.check_case, package_id, {})

    def test_registry_evidence_card_exposes_replay_and_changed_input_boundary(self):
        archive = catalog.get_evidence("anthropic-nc-eval-one-line-v1")["data"]["presentation"]
        self.assertEqual(archive["replay"]["readme_path"], "reproduction/anthropic-nc-eval-one-line-v1/README.md")
        self.assertEqual(archive["replay"]["receipt_format"]["kind"], "package-evidence-json")
        self.assertIsNone(archive["replay"]["receipt_format"]["native_receipt"])
        self.assertTrue(archive["replay"]["receipt_format"]["evidence_paths"])
        self.assertFalse(archive["changed_input"]["available"])
        self.assertEqual(archive["changed_input"]["mode"], "package-local")
        live = catalog.get_evidence("matrix-exponent-2x2-v1")["data"]["presentation"]
        self.assertTrue(live["changed_input"]["available"])
        self.assertEqual(live["changed_input"]["mode"], "live-checker")
        self.assertIn("Change one declared input", live["changed_input"]["instruction"])

    def test_documented_adapter_stays_package_replay(self):
        evidence = catalog.get_evidence("anthropic-nc-eval-one-line-v1")["data"]
        self.assertEqual(evidence["availability"], "package-replay")
        self.assertFalse(evidence["live_checker"])
        with self.assertRaises(ConnectRefusal) as error:
            catalog.check_case("anthropic-nc-eval-one-line-v1", {"action": "run"})
        self.assertEqual(error.exception.code, "PACKAGE_NOT_LIVE")

    def test_registered_flagship_uses_the_same_catalog_check_and_replay_path(self):
        package_id = "matrix-exponent-2x2-v1"
        rows = catalog.find_case()["data"]["registry_cases"]
        row = next(item for item in rows if item["package_id"] == package_id)
        self.assertTrue(row["live_checker"])
        evidence = catalog.get_evidence(package_id)["data"]
        self.assertTrue(evidence["live_checker"])
        checked = catalog.check_case(package_id, {"action": "run"})["data"]
        self.assertEqual(checked["verdict"], "REGISTERED_REPLAY_PASS")
        replayed = catalog.replay(checked["receipt"])["data"]
        self.assertEqual(replayed["status"], "REGISTERED_REPLAY_MATCH")
        self.refusal("REGISTERED_INPUT_INVALID", catalog.check_case, package_id, {})

    def test_changed_implication_witness_rechecked_even_if_rehashed(self):
        from mathcase.connect import formal_verifier

        self.claim["conclusion"]["constant"] = -1
        result = catalog.check_case(LINEAR, self.claim)["data"]
        self.assertEqual(result["verdict"], "FALSE")
        receipt = result["receipt"]
        self.assertEqual(rehash(receipt), receipt)
        x, y = (receipt["counterexample"][v] for v in ("x","y"))
        self.assertTrue(0 <= x <= y <= 10 and 2*x-2*y > -1)
        # A different genuine counterexample must survive a fresh solver run.
        other = rehash({**receipt, "counterexample":{"x":7,"y":7}})
        self.assertEqual(catalog.replay(other)["data"]["receipt"], other)
        for changes in ({"verdict":"TRUE"}, {"counterexample":{"x":0,"y":1}},
                        {"counterexample":{"x":False,"y":False}}, {"premise_model":{"x":9,"y":1}}):
            with self.subTest(changes=changes):
                altered = rehash({**receipt, **changes})
                self.assertTrue(formal_verifier.verify_receipt(altered))
                self.refusal("REPLAY_MISMATCH", catalog.replay, altered)

    def test_z3_version_spelling_is_portable_and_other_metadata_is_strict(self):
        import z3
        from mathcase.connect import formal_verifier

        native = catalog.check_case(LINEAR, self.claim)["data"]["receipt"]
        numeric = ".".join(str(part) for part in z3.get_version())
        self.assertEqual(native["solver"]["version"], numeric)
        for spelling in (numeric, "Z3 " + numeric):
            with self.subTest(spelling=spelling):
                saved = rehash({**native, "solver": {**native["solver"], "version": spelling}})
                self.assertTrue(formal_verifier.verify_receipt(saved))
                replay = catalog.replay(saved)["data"]
                self.assertEqual(replay["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(replay["receipt"], saved)
        for edits in (
            {"version": "Z3 " + numeric + ".1"},
            {"version": "fork " + numeric},
            {"unspecified_option": "on"},
            {"timeout_ms": True},
            {"timeout_ms": float(native["solver"]["timeout_ms"])},
        ):
            with self.subTest(edits=edits):
                changed = rehash({**native, "solver": {**native["solver"], **edits}})
                self.assertTrue(formal_verifier.verify_receipt(changed))
                self.refusal("REPLAY_MISMATCH", catalog.replay, changed)

    def test_vacuous_and_malformed_are_distinct(self):
        impossible = deepcopy(self.claim)
        impossible["premises"][0].update(coefficients={"x":1}, relation="<", constant=0)
        result = catalog.check_case(LINEAR, impossible)["data"]
        self.assertEqual(result["verdict"], "VACUOUS_PREMISES_UNSAT")
        self.assertEqual(result["receipt"]["premises_status"], "unsat")
        self.assertNotIn("counterexample", result["receipt"])
        for invalid in ({"kind":"raw SMT-LIB"}, {"variables":[{"name":"x","type":"Int","lower":False,"upper":1}]},
                        {"conclusion":{**self.claim["conclusion"],"coefficients":{"absent":1}}},
                        {"conclusion":{**self.claim["conclusion"],"constant":True}}):
            with self.subTest(invalid=invalid):
                self.refusal("FORMAL_INPUT_INVALID", catalog.check_case, LINEAR, {**self.claim, **invalid})

    def test_unknown_in_either_solver_phase_stays_inconclusive(self):
        from mathcase.connect import formal_verifier as backend
        import z3

        real_solver = backend._solver
        for phase in ("premises", "conclusion_counterexample_search"):
            calls = []
            def controlled(timeout, ctx):
                calls.append(ctx)
                if len(calls) == 1 and phase != "premises":
                    return real_solver(timeout, ctx)
                return Mock(check=Mock(return_value=z3.unknown), reason_unknown=Mock(return_value="test timeout"))

            with self.subTest(phase=phase), patch.object(backend, "_solver", side_effect=controlled):
                result = catalog.check_case(LINEAR,self.claim)["data"]
            self.assertEqual(result["verdict"], "UNKNOWN")
            self.assertEqual(result["receipt"]["unknown_phase"], phase)
            self.refusal("REPLAY_INCONCLUSIVE", catalog.replay, result["receipt"])

    def test_concurrent_native_checks_use_separate_contexts(self):
        from mathcase.connect import formal_verifier as backend

        contexts = []
        lock = threading.Lock()
        gate = threading.Barrier(4, timeout=10)
        real_solver = backend._solver

        def tracked(timeout, ctx):
            with lock:
                contexts.append(ctx)
            return real_solver(timeout,ctx)

        def check(index):
            claim = deepcopy(self.claim)
            claim["conclusion"]["constant"] = -(index % 2)
            gate.wait()
            return catalog.check_case(LINEAR,claim)["data"]["verdict"]

        with patch.object(backend,"_solver",side_effect=tracked), ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(check,range(4))), ["TRUE","FALSE","TRUE","FALSE"])
        counts = collections.Counter(id(ctx) for ctx in contexts)
        self.assertEqual(sorted(counts.values()), [2,2,2,2])


@unittest.skipUnless(find_spec("mcp") and find_spec("z3"), "Install requirements-mcp.txt for protocol checks.")
class NativeCompatibilityTests(unittest.TestCase):
    def test_source_search_preserves_research_case_metadata(self):
        import anyio
        from mcp import Client, StdioServerParameters

        async def exercise():
            package = "anthropic-nc-eval-one-line-v1"
            transport = StdioServerParameters(command=sys.executable, cwd=ROOT,
                                               args=["-B", "-m", "mathcase.connect.mcp_server"])
            async with Client(transport) as client:
                found = await client.call_tool("mathcase_find_case", {"question": package})
                self.assertFalse(found.is_error)
                row, = found.structured_content["data"]["matches"]
                self.assertEqual(row["case_id"], package)
                self.assertEqual(row, catalog.find_case(package)["data"]["matches"][0])
                self.assertEqual(row["availability"], "package-replay")
                self.assertIsInstance(row["evidence_class"], list)
                self.assertIn("lean/formal-check", row["evidence_class"])
                self.assertIs(row["runner_wired"], False)
                self.assertIs(row["live_checker"], False)
                self.assertEqual(row["tool"], "mathcase_get_evidence")

                evidence = await client.call_tool(row["tool"], {"case_id": package})
                self.assertFalse(evidence.is_error)
                self.assertCountEqual(evidence.structured_content["data"]["pointers"]["receipts"], [
                    f"reproduction/{package}/evidence/eval-1.receipt.json",
                    f"reproduction/{package}/evidence/eval-0.receipt.json",
                ])

        anyio.run(exercise)

    def test_public_and_source_connectors_describe_each_catalog_argument(self):
        import anyio
        from mcp import Client, StdioServerParameters

        async def read_schemas(module):
            transport = StdioServerParameters(
                command=sys.executable, cwd=ROOT, args=["-B", "-m", f"mathcase.connect.{module}"],
            )
            async with Client(transport) as client:
                listing = await client.list_tools()
                for name, args, code in (
                    ("mathcase_check_case", {"case_id": "rational-arithmetic", "inputs": "{}"}, "CASE_INPUT_INVALID"),
                    ("mathcase_replay", {"packet": "{}"}, "REPLAY_INVALID"),
                ):
                    result = await client.call_tool(name, args)
                    self.assertEqual(result.structured_content["code"], code)
                return {tool.name: tool.input_schema for tool in listing.tools}

        async def compare():
            compact = await read_schemas("fraction_server")
            source = await read_schemas("mcp_server")
            self.assertEqual(len(compact), 8)
            self.assertEqual(sum(len(schema["properties"]) for schema in compact.values()), 16)
            for name, schema in compact.items():
                self.assertEqual(source[name], schema, name)
                for field, definition in schema["properties"].items():
                    with self.subTest(tool=name, field=field):
                        self.assertTrue(definition.get("description", "").strip())

        anyio.run(compare)

    def test_saved_prompts_call_legacy_aliases_in_a_native_mcp_client(self):
        import anyio
        from mcp import Client, StdioServerParameters

        async def exercise():
            transport = StdioServerParameters(command=sys.executable, cwd=ROOT,
                                               args=["-B","-m","mathcase.connect.fraction_server"])
            async with Client(transport) as client:
                self.assertEqual(str(client.protocol_version), "2026-07-28")
                names = {t.name for t in (await client.list_tools()).tools}
                self.assertEqual(len(names), 8)
                self.assertIn("mathcase_check_fraction", names)
                self.assertNotIn("mathcase_check_midpoint", names)
                for name, args, key, verdict in (
                    ("mathcase_check_fraction", {"n":"157","denominators":["40","2094","6575160"]}, "verdict","IDENTITY_VERIFIED"),
                    ("mathcase_check_midpoint", {"A":[0,0],"B":[1,0],"C":[0,2]}, "status","RIGHT_ANGLE_EQUAL_DISTANCES"),
                    ("mathcase_check_arithmetic", {"claim":"1/2+1/2=1"}, "verdict","ARITHMETIC_TRUE"),
                ):
                    response = await client.call_tool(name,args)
                    self.assertFalse(response.is_error, name)
                    self.assertEqual(response.structured_content["data"][key],verdict)
                registered = await client.call_tool(
                    "mathcase_check_case",
                    {"case_id": "matrix-exponent-2x2-v1", "inputs": {"action": "run"}},
                )
                self.assertFalse(registered.is_error)
                self.assertEqual(registered.structured_content["data"]["verdict"], "REGISTERED_REPLAY_PASS")
                replayed = await client.call_tool(
                    "mathcase_replay",
                    {"packet": registered.structured_content["data"]["receipt"]},
                )
                self.assertFalse(replayed.is_error)
                self.assertEqual(replayed.structured_content["data"]["status"], "REGISTERED_REPLAY_MATCH")

        anyio.run(exercise)


if __name__ == "__main__":
    unittest.main()

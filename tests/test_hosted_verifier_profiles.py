"""Pin catalog discovery to the release or source build chosen by the caller."""

import contextlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import module_from_spec, spec_from_file_location
import io
import json
from pathlib import Path
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlsplit


SCRIPT = Path(__file__).resolve().parents[1] / "deploy/mcp-http/verify_hosted.py"
spec = spec_from_file_location("hosted_verifier", SCRIPT)
verifier = module_from_spec(spec)
spec.loader.exec_module(verifier)

STANDARD = {"egyptian-fractions", "right-triangle-midpoint", "rational-arithmetic", "linear-integer-implication"}
RELEASED = STANDARD | {"kit-order"}
INTEGRATED = RELEASED | {"finite-binomial-probability", "polynomial-derivative", "orbital-escape-speed-squared"}


class HostedVerifierProfiles(unittest.TestCase):
    def check_ids(self, ids, release, profile):
        tool = Mock(return_value={"data": {"matches": [{"case_id": case_id} for case_id in ids]}})
        discovered, replayed = verifier.check_catalog(tool, release, profile)
        tool.assert_called_once_with("find_case")
        self.assertEqual(discovered, sorted(ids))
        if release == verifier.CURRENT_RELEASE:
            self.assertIsNone(replayed)
        else:
            self.assertEqual(set(replayed), set(ids))

    def test_profiles_depend_on_target_and_requested_version(self):
        for requested, version, loopback, expected in [
            (None, verifier.CURRENT_RELEASE, True, "integrated"),
            ("integrated", verifier.CURRENT_RELEASE, False, "integrated"),
            ("candidate", verifier.CURRENT_RELEASE, True, "candidate"),
            (None, "1.4.0", False, "released"),
            (None, "1.4.0", True, "integrated"),
            ("integrated", "1.4.0", False, "integrated"),
            ("released", "1.4.0", True, "released"),
            (None, "1.3.2", True, "released"),
            ("legacy", "1.4.0", True, "legacy"),
            ("candidate", "1.4.0", True, "candidate"),
        ]:
            with self.subTest(requested=requested, version=version, loopback=loopback):
                self.assertEqual(verifier.verification_profile(requested, version, loopback), expected)
        with self.assertRaisesRegex(ValueError, "Unsupported verification profile"):
            verifier.verification_profile("integrated", "1.3.2", True)
        with self.assertRaisesRegex(ValueError, "Unsupported verification version"):
            verifier.verification_profile(None, "0.0.0", False)
        with self.assertRaisesRegex(ValueError, "loopback-only"):
            verifier.verification_profile("candidate", "1.4.0", False)
        with self.assertRaisesRegex(ValueError, "Unsupported verification profile"):
            verifier.verification_profile("candidate", "1.3.2", True)

    def test_each_catalog_requires_its_exact_case_ids(self):
        for version, profile, ids in [
            ("1.3.2", "released", STANDARD),
        ]:
            with self.subTest(version=version, profile=profile):
                self.check_ids(ids, version, profile)
                for missing in ids:
                    with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "catalog case IDs"):
                        self.check_ids(ids - {missing}, version, profile)
                for invalid in [ids | {"unexpected"}, [*ids, "egyptian-fractions"]]:
                    with self.assertRaisesRegex(ValueError, "catalog case IDs"):
                        self.check_ids(invalid, version, profile)

    def test_current_catalog_is_record_driven_and_rejects_duplicates(self):
        self.check_ids(RELEASED, verifier.CURRENT_RELEASE, "released")
        duplicate_tool = Mock(return_value={"data": {"matches": [
            {"case_id": "egyptian-fractions"},
            {"case_id": "egyptian-fractions"},
        ]}})
        with self.assertRaisesRegex(ValueError, "unique non-empty"):
            verifier.check_catalog(duplicate_tool, verifier.CURRENT_RELEASE, "released")

    def test_health_and_discovery_must_give_the_same_named_counts(self):
        counts = {"typed_cases": 2, "registry_packages": 86}
        tool = Mock(return_value={"data": {"matches": [], "counts": dict(counts)}})
        self.assertEqual(verifier.check_catalog_counts(tool, {"catalog": dict(counts)}, ["a", "b"]), counts)
        tool.assert_called_once_with("find_case")
        with self.assertRaises(ValueError):
            verifier.check_catalog_counts(tool, {"catalog": {**counts, "registry_packages": 50}}, ["a", "b"])
        with self.assertRaises(ValueError):
            verifier.check_catalog_counts(tool, {"catalog": dict(counts)}, ["a", "b", "c"])

    def test_saved_associativity_must_return_the_pinned_goals_and_controls(self):
        from copy import deepcopy
        from mathcase.connect import recorded_lean

        case_id = "r0b-nat-add-assoc-v1"
        evidence = recorded_lean.get_evidence()

        def verify(reply):
            def tool(name, **args):
                if name == "find_case":
                    return {"data": {"matches": [{"case_id": case_id}]}}
                self.assertEqual((name, args), ("get_evidence", {"case_id": case_id}))
                return reply

            results, _ = verifier.catalog_replays(tool, verifier.CURRENT_RELEASE, "released")
            return results[case_id]

        result = verify(evidence)
        self.assertEqual(result["checkpoints"], 3)
        self.assertEqual(result["lean_status"], "NOT_RUN_ON_HOST")
        self.assertEqual(result["receipt_sha256"], recorded_lean.RECEIPT_SHA256)
        for bad in ({"refused": True, "code": "LEAN_TRACE_UNAVAILABLE"}, {"data": {"case_id": case_id}}):
            with self.subTest(reply=bad), self.assertRaises(ValueError):
                verify(bad)
        for change in ("missing", "altered", "reordered", "host", "control"):
            with self.subTest(change=change):
                mutated = deepcopy(evidence)
                data = mutated["data"]
                goals = data["trace_receipt"]["runs"]["R0bTrace.lean"]["checkpoints"]
                if change == "missing":
                    goals.pop()
                elif change == "altered":
                    goals[0]["goal_text"] = "wrong"
                elif change == "reordered":
                    goals.reverse()
                elif change == "host":
                    data["lean_status"] = "FRESH_PASS"
                else:
                    del data["verified_controls"]["broken_control"]
                with self.assertRaises(ValueError):
                    verify(mutated)

    def test_decimal_probe_report_is_candidate_only(self):
        from mathcase.connect import catalog

        ids = sorted(set(verifier.BASE_VERDICTS) | {"kit-order"})

        def tool(name, **arguments):
            if name == "find_case":
                return {"data": {"matches": [{"case_id": case_id} for case_id in ids]}}
            if name == "get_evidence":
                return catalog.get_evidence(arguments["case_id"])
            if name == "check_case":
                return catalog.check_case(arguments["case_id"], arguments["inputs"])
            if name == "replay":
                try:
                    return catalog.replay(arguments["packet"])
                except Exception as error:
                    if hasattr(error, "as_dict"):
                        return error.as_dict()
                    raise
            raise AssertionError(name)

        released, _ = verifier.catalog_replays(tool, verifier.CURRENT_RELEASE, "released")
        self.assertNotIn("exact_decimal_probes", released[verifier.ARITHMETIC])
        ids[:] = sorted(set(verifier.BASE_VERDICTS) | set(verifier.INTEGRATED_VERDICTS)
                        | set(verifier.CANDIDATE_VERDICTS) | {"kit-order"})
        candidate, candidate_ids = verifier.catalog_replays(tool, verifier.CURRENT_RELEASE, "candidate")
        self.assertEqual(
            set(candidate_ids),
            set(verifier.BASE_VERDICTS) | set(verifier.INTEGRATED_VERDICTS)
            | set(verifier.CANDIDATE_VERDICTS) | {"kit-order"},
        )
        self.assertEqual(len(candidate[verifier.ARITHMETIC]["exact_decimal_probes"]), 3)
        self.assertEqual(
            [row["verdict"] for row in candidate[verifier.ARITHMETIC]["exact_decimal_probes"]],
            ["ARITHMETIC_TRUE", "ARITHMETIC_TRUE", "ARITHMETIC_FALSE"],
        )

    def test_public_verifier_rejects_legacy_discovery_on_the_current_release(self):
        def response(payload):
            return 200, json.dumps(payload).encode(), None

        legacy_tools = [{"name": "mathcase_" + name} for name in verifier.TOOLS]
        replies = [
            response({"status": "ok", "version": "1.23.0", "commit": ""}),
            response({"id": 1, "result": {"protocolVersion": verifier.PROTOCOL, "serverInfo": {"version": verifier.CURRENT_RELEASE}}}),
            (202, b"", None),
            response({"id": 2, "result": {"tools": legacy_tools}}),
        ]
        receipt = {"requests": []}
        with patch.object(verifier, "request", side_effect=replies), self.assertRaisesRegex(ValueError, "complete discovery"):
            verifier.verify("https://mathcase-mcp.onrender.com/mcp", receipt, False)
        self.assertEqual(receipt["verification_profile"], "released")

    def test_current_surface_reads_version_from_source_and_includes_plain_contract_tools(self):
        from mathcase.connect.fraction_server import VERSION

        self.assertEqual(verifier.CURRENT_RELEASE, VERSION)
        self.assertIn("get_coverage", verifier.CATALOG_SURFACE)
        self.assertIn("plain_question", verifier.CATALOG_SURFACE)
        self.assertIn("check_fraction", verifier.CATALOG_SURFACE)
        self.assertIn("check_math", verifier.CATALOG_SURFACE)


class SlowReplyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(0.3)
        body = b"slow but whole"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


class HostedVerifierRetries(unittest.TestCase):
    def run_plain_probe(self, statuses):
        class ProbeDone(Exception):
            pass

        def reply(payload):
            return 200, json.dumps(payload).encode(), None

        replies = [
            reply({"status": "ok", "version": verifier.CURRENT_RELEASE, "commit": ""}),
            reply({"id": 1, "result": {"protocolVersion": verifier.PROTOCOL,
                                       "serverInfo": {"version": verifier.CURRENT_RELEASE}}}),
            (202, b"", None),
            reply({"id": 2, "result": {"tools": [
                {"name": "mathcase_" + name, "outputSchema": {"type": "object"}} for name in verifier.CATALOG_SURFACE
            ]}}),
        ]
        replies += [(status, b"unavailable", None) for status in statuses if status != 200]
        if statuses[-1] == 200:
            replies.append(reply({"id": 3, "result": {"structuredContent": {"data": {}}}}))

        def check_contract(tool, _path):
            tool("plain_question", claim="1 + 1")
            raise ProbeDone()

        receipt = {"requests": []}
        with patch.object(verifier, "request", side_effect=replies) as request, \
                patch.object(verifier, "sleep") as sleep, \
                patch.object(verifier, "check_question_contract", side_effect=check_contract):
            try:
                verifier.verify("https://mathcase-mcp.onrender.com/mcp", receipt, False,
                                question_contract="unused")
            except (ProbeDone, ValueError) as exc:
                return type(exc).__name__, receipt, request.call_count, sleep.call_count
        self.fail("probe did not finish")

    def test_transient_plain_question_retries_are_recorded(self):
        outcome, receipt, calls, sleeps = self.run_plain_probe([503, 200])
        self.assertEqual((outcome, calls, sleeps), ("ProbeDone", 6, 1))
        self.assertEqual([r["http"] for r in receipt["requests"][-2:]], [503, 200])

    def test_permanent_error_and_exhausted_retries_fail(self):
        self.assertEqual(self.run_plain_probe([400])[0::2], ("ValueError", 5))
        outcome, receipt, calls, sleeps = self.run_plain_probe([503, 503, 503])
        self.assertEqual((outcome, calls, sleeps), ("ValueError", 7, 2))
        self.assertEqual([r["http"] for r in receipt["requests"][-3:]], [503, 503, 503])


class HostedVerifierTiming(unittest.TestCase):
    """A slow call must say whether the time went to connecting, waiting or reading."""

    def test_request_records_the_address_and_each_phase(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), SlowReplyHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = urlsplit(f"http://127.0.0.1:{server.server_address[1]}")
            status, payload, _ = verifier.request(url, "GET", "/")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
        timing = dict(verifier.LAST_TIMING)
        self.assertEqual((status, payload), (200, b"slow but whole"))
        self.assertEqual(set(timing), {"peer", "connect_ms", "wait_ms", "read_ms"})
        self.assertEqual(timing["peer"], "127.0.0.1")
        self.assertGreaterEqual(timing["wait_ms"], 250)
        self.assertLess(timing["connect_ms"], timing["wait_ms"])

    def test_note_names_each_phase_and_stays_silent_without_data(self):
        timing = {"peer": "216.24.57.18", "connect_ms": 100, "wait_ms": 19700, "read_ms": 40}
        self.assertEqual(verifier.timing_note(timing),
                         " (connect 0.1 s to 216.24.57.18, reply 19.7 s, body 0.0 s)")
        self.assertEqual(verifier.timing_note({}), "")
        self.assertEqual(verifier.timing_note({"peer": "216.24.57.18", "connect_ms": 100}), "")

    def test_over_budget_call_reports_where_the_time_went(self):
        def reply(payload):
            return 200, json.dumps(payload).encode(), None

        calls = []

        def fake_request(*_args, **_kwargs):
            calls.append(1)
            if len(calls) == 1:
                return reply({"status": "ok", "version": "1.23.0", "commit": ""})
            verifier.LAST_TIMING.clear()
            verifier.LAST_TIMING.update(peer="216.24.57.18", connect_ms=100, wait_ms=19700, read_ms=40)
            return reply({"id": 1, "result": {"protocolVersion": verifier.PROTOCOL,
                                              "serverInfo": {"version": verifier.CURRENT_RELEASE}}})

        receipt = {"requests": []}
        with patch.object(verifier, "request", side_effect=fake_request), \
                patch.object(verifier, "monotonic", side_effect=[0.0, 19.9]), \
                self.assertRaisesRegex(ValueError, r"took 19\.9 s; the limit is 5 s "
                                                   r"\(connect 0\.1 s to 216\.24\.57\.18, reply 19\.7 s"):
            verifier.verify("https://mathcase-mcp.onrender.com/mcp", receipt, False)
        row = receipt["requests"][0]
        self.assertEqual((row["peer"], row["connect_ms"], row["wait_ms"], row["read_ms"]),
                         ("216.24.57.18", 100, 19700, 40))
        self.assertEqual(row["elapsed_ms"], 19900)

    def test_failed_run_keeps_the_phase_of_the_request_it_died_in(self):
        def die(*_args, **_kwargs):
            verifier.LAST_TIMING.clear()
            verifier.LAST_TIMING.update(peer="216.24.57.16", connect_ms=21000)
            raise OSError("connection timed out")

        output = io.StringIO()
        with patch.object(verifier, "verify", side_effect=die), \
                patch.object(sys, "argv", ["verify_hosted.py", "https://mathcase-mcp.onrender.com"]), \
                contextlib.redirect_stdout(output):
            code = verifier.main()
        printed = json.loads(output.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual(printed["last_request_timing"], {"peer": "216.24.57.16", "connect_ms": 21000})


class HostedPointerChecks(unittest.TestCase):
    """An answer must never point a visitor to a case that does not run on the hosted service."""

    def test_case_ids_named_in_a_sentence_are_found(self):
        sentence = "Checked against Lean; see riemann-source-audit-v1 and the receipt. Not a case: version-1, v2."
        self.assertEqual(verifier.named_case_ids(sentence), {"riemann-source-audit-v1"})
        self.assertEqual(verifier.named_case_ids(None), set())

    def test_the_four_flagship_questions_are_asked(self):
        self.assertEqual(len(verifier.FLAGSHIP_QUESTIONS), 4)
        self.assertIn("Is 2^127 - 1 prime?", verifier.FLAGSHIP_QUESTIONS)
        self.assertIn("How many primes are below 10^100?", verifier.FLAGSHIP_QUESTIONS)

    def test_every_package_the_deployment_declares_live_is_listed_from_all_pages(self):
        pages = {
            0: {"rows": [{"package_id": "a", "availability": "live"}, {"package_id": "b", "availability": "package-replay"}], "total": 3, "next_offset": 2},
            2: {"rows": [{"package_id": "c", "availability": "live"}], "total": 3, "next_offset": None},
        }
        tool = Mock(side_effect=lambda name, **args: {"data": pages[args["offset"]]})
        self.assertEqual(verifier.live_package_ids(tool), ["a", "c"])

    def test_a_declared_live_package_that_does_not_pass_fails_the_verifier(self):
        def tool(name, **args):
            if name == "get_coverage":
                return {"data": {"rows": [{"package_id": "riemann-source-audit-v1", "availability": "live"}], "total": 1, "next_offset": None}}
            if name == "plain_question":
                return {"data": {"status": "NATIVE_CHECKED", "answer_sentence": "x", "receipt": {"receipt_sha256": "0"}}}
            if name == "get_evidence":
                return {"data": {"example_input": {"action": "run"}}}
            if name == "check_case":
                return {"refused": True, "code": "PACKAGE_NOT_LIVE"}
            return {"data": {"verdict": "RECEIPT_VERIFIED"}}
        with self.assertRaises(ValueError):
            verifier.check_hosted_pointers(tool, [])

    def test_a_named_case_that_fails_to_run_fails_the_verifier(self):
        def tool(name, **args):
            if name == "get_evidence":
                return {"data": {"example_input": {"action": "run"}}}
            return {"refused": True, "code": "REGISTERED_REPLAY_INVALID"}
        with self.assertRaises(ValueError):
            verifier.check_named_case_runs(tool, "riemann-source-audit-v1")

    def test_a_named_case_that_passes_and_replays_is_accepted(self):
        def tool(name, **args):
            if name == "get_evidence":
                return {"data": {"example_input": {"action": "run"}}}
            if name == "check_case":
                return {"data": {"status": "PASS", "verdict": "REGISTERED_REPLAY_PASS", "receipt": {"x": 1}}}
            return {"data": {"verdict": "REGISTERED_REPLAY_MATCH"}}
        self.assertEqual(
            verifier.check_named_case_runs(tool, "riemann-source-audit-v1"),
            {"case_id": "riemann-source-audit-v1", "verdict": "REGISTERED_REPLAY_PASS"},
        )


if __name__ == "__main__":
    unittest.main()

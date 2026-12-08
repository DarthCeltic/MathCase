"""Pin catalog discovery to the release or source build chosen by the caller."""

from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch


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
            response({"status": "ok", "version": "1.20.0", "commit": ""}),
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


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import asyncio
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

from mathcase.connect import fraction_server, mcp_server


TOOL_INVALID_INPUTS = {
    "mathcase_check_fraction": lambda: fraction_server.mathcase_check_fraction("x", ["1", "2", "3"]),
    "mathcase_find_case": lambda: fraction_server.mathcase_find_case("x" * 501),
    "mathcase_get_evidence": lambda: fraction_server.mathcase_get_evidence("missing-case"),
    "mathcase_check_case": lambda: fraction_server.mathcase_check_case("missing-case", "{}"),
    "mathcase_replay": lambda: fraction_server.mathcase_replay({}),
    "mathcase_get_coverage": lambda: fraction_server.mathcase_get_coverage(unexpected=1),
    "mathcase_plain_question": lambda: fraction_server.mathcase_plain_question(""),
    "mathcase_check_math": lambda: fraction_server.mathcase_check_math("evaluate", "x", "1"),
    "mathcase_get_guided_prompt": lambda: fraction_server.mathcase_get_guided_prompt(unexpected=1),
    "mathcase_overview": lambda: mcp_server.mathcase_overview(unexpected=1),
    "mathcase_r0b_receipt": lambda: mcp_server.mathcase_r0b_receipt(unexpected=1),
    "mathcase_system_map": lambda: mcp_server.mathcase_system_map(unexpected=1),
    "mathcase_start_pipeline": lambda: mcp_server.mathcase_start_pipeline(""),
    "mathcase_continue_pipeline": lambda: mcp_server.mathcase_continue_pipeline(action=""),
    "mathcase_guided_step": lambda: mcp_server.mathcase_guided_step(step=""),
    "mathcase_pipeline_status": lambda: mcp_server.mathcase_pipeline_status(checkpoint={}),
    "mathcase_get_lean_revision_case": lambda: mcp_server.mathcase_get_lean_revision_case(unexpected=1),
    "mathcase_check_lean_revision": lambda: mcp_server.mathcase_check_lean_revision(""),
    "mathcase_replay_lean_revision": lambda: mcp_server.mathcase_replay_lean_revision({}),
}

SOURCE_INVALID_INPUTS = {
    "mathcase_find_fraction_case": lambda: fraction_server.mathcase_find_fraction_case(""),
    "mathcase_get_fraction_evidence": lambda: fraction_server.mathcase_get_fraction_evidence("missing-case"),
    "mathcase_find_midpoint_case": lambda: fraction_server.mathcase_find_midpoint_case(""),
    "mathcase_get_midpoint_evidence": lambda: fraction_server.mathcase_get_midpoint_evidence("missing-case"),
    "mathcase_check_midpoint": lambda: fraction_server.mathcase_check_midpoint([], [], []),
    "mathcase_check_arithmetic": lambda: fraction_server.mathcase_check_arithmetic(""),
    "mathcase_verify_arithmetic_receipt": lambda: fraction_server.mathcase_verify_arithmetic_receipt({}),
}


class McpDirectoryTests(unittest.TestCase):
    def test_every_registered_tool_has_directory_metadata(self):
        hosted_tools = asyncio.run(mcp_server.mcp.list_tools())
        self.assertEqual({tool.name for tool in hosted_tools}, set(TOOL_INVALID_INPUTS))
        self._assert_metadata(hosted_tools)

        for compact in (False, True):
            source_tools = asyncio.run(
                fraction_server.create_server(include_local=True, compact=compact).list_tools()
            )
            self._assert_metadata(source_tools)

    def _assert_metadata(self, tools):
        for tool in tools:
            with self.subTest(tool=tool.name):
                self.assertTrue(tool.title and tool.title.strip())
                annotations = tool.annotations
                self.assertTrue(annotations.read_only_hint or annotations.destructive_hint)
                self.assertNotRegex(tool.description or "", r"(?i)\bcall\s+mathcase_|\buse\s+mathcase_")
                self.assertNotRegex(tool.description or "", r"(?i)\bpromot(?:e|ion)\b")

    def test_server_instructions_describe_the_surface_without_client_routing(self):
        for instructions in (
            mcp_server.INSTRUCTIONS,
            fraction_server.create_server(include_local=True, compact=True).instructions,
        ):
            self.assertIn("bounded mathematical checks", instructions)
            self.assertIn("no provider calls", instructions)
            self.assertNotRegex(instructions, r"(?i)\bcall\s+mathcase_|\buse\s+mathcase_")
            self.assertNotRegex(instructions, r"(?i)\bpromot(?:e|ion)\b")

    def test_each_registered_tool_returns_a_structured_invalid_input(self):
        for name, invoke in TOOL_INVALID_INPUTS.items():
            with self.subTest(tool=name):
                result = invoke()
                self.assertIsInstance(result, dict)
                self.assertIn("code", result)
                self.assertNotEqual(result["code"], "INTERNAL_SERVER_ERROR")
                self.assertTrue(result.get("reason") or result.get("why"))

    def test_each_legacy_source_tool_returns_a_structured_invalid_input(self):
        for name, invoke in SOURCE_INVALID_INPUTS.items():
            with self.subTest(tool=name):
                result = invoke()
                self.assertIsInstance(result, dict)
                self.assertIn("code", result)
                self.assertNotEqual(result["code"], "INTERNAL_SERVER_ERROR")
                self.assertTrue(result.get("reason") or result.get("why"))

    @unittest.skipUnless(find_spec("mcp") is not None, "requires the pinned MCP SDK")
    def test_protocol_call_for_every_tool_returns_a_useful_invalid_input(self):
        """Exercise the advertised wire surface, not only Python wrappers."""
        invalid = {
            "mathcase_check_fraction": {"n": "not-an-integer", "denominators": []},
            "mathcase_find_case": {"question": 3},
            "mathcase_get_evidence": {"case_id": 3},
            "mathcase_check_case": {"case_id": 3, "inputs": []},
            "mathcase_replay": {"packet": "not-json"},
            "mathcase_get_coverage": {"unexpected": True},
            "mathcase_plain_question": {"claim": 3},
            "mathcase_check_math": {"kind": "evaluate", "problem": 3, "answer": "1"},
            "mathcase_get_guided_prompt": {"unexpected": True},
            "mathcase_overview": {"unexpected": True},
            "mathcase_r0b_receipt": {"unexpected": True},
            "mathcase_system_map": {"unexpected": True},
            "mathcase_start_pipeline": {"claim": 3},
            "mathcase_continue_pipeline": {"pipeline_id": 3, "action": 3},
            "mathcase_guided_step": {"pipeline_id": 3, "step": 3},
            "mathcase_pipeline_status": {"pipeline_id": 3},
            "mathcase_get_lean_revision_case": {"unexpected": True},
            "mathcase_check_lean_revision": {"source": 3},
            "mathcase_replay_lean_revision": {"receipt": "not-json"},
        }
        no_input_tools = {
            "mathcase_get_coverage", "mathcase_get_guided_prompt", "mathcase_overview",
            "mathcase_r0b_receipt", "mathcase_system_map", "mathcase_get_lean_revision_case",
        }

        async def exercise():
            import anyio
            from mcp import Client, StdioServerParameters

            params = StdioServerParameters(
                command=sys.executable,
                cwd=str(Path(__file__).resolve().parents[1]),
                args=["-B", "-m", "mathcase.connect.mcp_server"],
            )
            async with Client(params, read_timeout_seconds=10) as client:
                names = {tool.name for tool in (await client.list_tools()).tools}
                self.assertEqual(names, set(invalid))
                for name, arguments in invalid.items():
                    with self.subTest(tool=name):
                        try:
                            result = await client.call_tool(name, arguments)
                        except Exception as exc:  # SDK-side schema rejection is still a useful protocol error.
                            self.assertTrue(str(exc).strip())
                            continue
                        if result.is_error:
                            continue
                        content = result.structured_content or {}
                        if name in no_input_tools:
                            # These tools have no user input to validate; the wire
                            # call is intentionally a successful read-only call.
                            self.assertNotEqual(content.get("code"), "INTERNAL_SERVER_ERROR")
                            continue
                        self.assertIn("code", content)
                        self.assertNotEqual(content.get("code"), "INTERNAL_SERVER_ERROR")
                        self.assertTrue(content.get("reason") or content.get("why"))

            await anyio.sleep(0)

        asyncio.run(exercise())


class EveryToolAnswersThroughTheServerTests(unittest.TestCase):
    """What the engine returns must reach an MCP client exactly as the direct call gives it.

    The output models are strict (extra fields are forbidden), so a new field on a result or a refusal that the
    model does not know makes the server answer "Error executing tool" instead of the engine's answer.
    """

    TOOLSETS = (
        ("core", {}),
        ("local", {"include_local": True}),
        ("compact", {"include_local": True, "compact": True}),
    )

    @staticmethod
    def _normal(value):
        import json
        import re

        text = json.dumps(value, default=str)
        # a per-call identifier is transport only: it differs between two calls of the same tool
        text = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "<call-id>", text)
        return json.loads(text)

    @staticmethod
    def _structured(result):
        import json

        for name in ("structured_content", "structuredContent"):
            content = getattr(result, name, None)
            if content is not None:
                return content
        # a tool without structured output carries its JSON in the first text block
        return json.loads(result.content[0].text)

    @staticmethod
    def _is_error(result):
        return bool(getattr(result, "is_error", getattr(result, "isError", False)))

    @staticmethod
    def _packets():
        import copy
        import hashlib
        import json

        from mathcase.connect import catalog

        def digest(core):
            return hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()

        packets = {}
        saved = json.loads((Path(__file__).parent / "fixtures" / "superseded_refusal_inputs.json").read_text(encoding="utf-8"))
        for row in saved:
            packets["saved: " + row["name"]] = row["packet"]
        for label, kind, problem, answer in (
            ("true", "derivative", "x^2", "2*x"),
            ("restricted", "derivative", "x^2", "2*x+0/x"),
            ("one-sided limit", "limit", "0*sqrt(x); at=0", "0"),
            ("false", "derivative", "x^2", "2*x+1"),
            ("tangent", "tangent_line", "x^2; at=1", "2*x-1"),
        ):
            receipt = fraction_server.mathcase_check_math(kind, problem, answer)["data"]["receipt"]
            packets["verified: " + label] = receipt
            changed = copy.deepcopy(receipt)
            changed["answer"] = answer + " "
            packets["field changed, digest kept: " + label] = changed
            bad = copy.deepcopy(receipt)
            bad["receipt_sha256"] = "0" * 64
            packets["bad digest: " + label] = bad
            forged = copy.deepcopy(receipt)
            forged.pop("receipt_sha256")
            forged["verdict"] = "CALCULUS_FALSE" if receipt["verdict"] != "CALCULUS_FALSE" else "CALCULUS_TRUE"
            forged["receipt_sha256"] = digest(forged)
            packets["forged but consistent: " + label] = forged
        for key, value in (("side", "left"), ("witness", ["7"]), ("restriction", ["x != 1"])):
            for label, kind, problem, answer in (("restricted", "derivative", "x^2", "2*x+0/x"), ("one-sided limit", "limit", "0*sqrt(x); at=0", "0")):
                receipt = copy.deepcopy(fraction_server.mathcase_check_math(kind, problem, answer)["data"]["receipt"])
                if key not in receipt["details"]:
                    continue
                receipt["details"][key] = value
                core = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
                receipt["receipt_sha256"] = digest(core)
                packets[f"forged {key}, digest recomputed: {label}"] = receipt
        packets["not a receipt"] = {}
        packets["unknown schema"] = {"schema": "no-such-schema"}
        assert catalog.replay is not None
        return packets

    def _argument_sets(self):
        replay = self._packets()
        cases = {
            "mathcase_check_fraction": [{"n": "157", "denominators": ["40", "2094", "6575160"]}, {"n": "1", "denominators": ["2", "3", "4"]}],
            "mathcase_plain_question": [{"claim": "Is 2*x the derivative of x^2?"}, {"claim": "is 1/2 + 1/3 = 5/6"}, {"claim": ""}],
            "mathcase_check_case": [{"case_id": "missing-case", "inputs": "{}"}],
            "mathcase_find_fraction_case": [{"question": "4/n"}],
            "mathcase_get_fraction_evidence": [{"case_id": "missing"}],
            "mathcase_find_midpoint_case": [{"question": "midpoint"}],
            "mathcase_get_midpoint_evidence": [{"case_id": "missing"}],
            "mathcase_check_midpoint": [{"A": [0, 0], "B": [2, 0], "C": [1, 1]}, {"A": [0, 0], "B": [1, 0], "C": [5, 5]}],
            "mathcase_check_arithmetic": [{"claim": "1/2 + 1/3 = 5/6"}, {"claim": "1/2 + 1/3 = 1"}, {"claim": "x"}],
            "mathcase_find_case": [{"question": "collatz"}, {"question": ""}],
            "mathcase_get_evidence": [{"case_id": "missing"}],
            "mathcase_get_coverage": [{}, {"section": "nope"}],
            "mathcase_get_guided_prompt": [{}],
            "mathcase_check_math": [
                {"kind": kind, "problem": problem, "answer": answer}
                for kind, problem, answer in (
                    ("derivative", "x^2", "2*x"), ("derivative", "x^2", "2*x+0/x"), ("derivative", "x^2", "2*x+1"),
                    ("antiderivative", "1/x", "ln(abs(x))"), ("antiderivative", "1/x", "ln(x)"), ("antiderivative", "1/x", "2*ln(x)"),
                    ("limit", "0*sqrt(x); at=0", "0"), ("limit", "0*sqrt(x); at=0", "1"), ("limit", "0*sqrt(x)*sqrt(-x); at=0", "0"),
                    ("tangent_line", "0*sqrt(x); at=0", "0"), ("tangent_line", "0/x; at=0", "0"), ("tangent_line", "x^2; at=1", "2*x-1"),
                    ("definite_integral", "0*ln(abs(x)); a=-1; b=2", "0"), ("identity", "x/x", "1"), ("simplify", "(x+1)*(x-1)", "x^2-1"),
                    ("root", '{"index":2,"radicand":"1/2"}', "sqrt(2)/2"), ("evaluate", "x", "1"),
                )
            ],
        }
        return cases, replay

    def test_every_payload_the_engine_gives_reaches_the_client_unchanged(self):
        import asyncio

        cases, packets = self._argument_sets()

        async def exercise(label, options):
            server = fraction_server.create_server(**options)
            names = {tool.name for tool in await server.list_tools()}
            calls = []
            for name in sorted(names):
                if name == "mathcase_replay":
                    calls.extend((name, {"packet": packet}, label_) for label_, packet in packets.items())
                elif name == "mathcase_verify_case":
                    calls.extend((name, {"packet": packet}, label_) for label_, packet in packets.items())
                elif name == "mathcase_verify_arithmetic_receipt":
                    calls.extend((name, {"receipt": packet}, label_) for label_, packet in packets.items())
                else:
                    calls.extend((name, args, "") for args in cases.get(name, []))
            self.assertGreater(len(calls), 20, label)
            seen = set()
            for name, args, packet_label in calls:
                if name in {"mathcase_start_pipeline", "mathcase_continue_pipeline", "mathcase_guided_step", "mathcase_pipeline_status"}:
                    continue
                direct = getattr(fraction_server, name)(**args)
                try:
                    result = await server.call_tool(name, args)
                except Exception as error:  # the SDK raises when the output does not fit the declared model
                    self.fail(f"{label}/{name} {packet_label} {args if not packet_label else ''}: the server rejected an answer the engine gives: {error!r} (direct: {str(direct)[:200]})")
                self.assertFalse(self._is_error(result), (label, name, packet_label, args))
                structured = self._structured(result)
                self.assertEqual(self._normal(structured), self._normal(direct), (label, name, packet_label, args))
                seen.add((name, "refused" if isinstance(direct, dict) and direct.get("refused") else "data"))
            return seen

        for label, options in self.TOOLSETS:
            with self.subTest(toolset=label):
                seen = asyncio.run(exercise(label, options))
                if label in {"compact", "local"}:
                    self.assertTrue(any(name.endswith(("replay", "verify_case")) and kind == "refused" for name, kind in seen), seen)

    def test_the_three_saved_superseded_packets_give_the_expected_refusal_through_the_server(self):
        import asyncio
        import json

        saved = json.loads((Path(__file__).parent / "fixtures" / "superseded_refusal_inputs.json").read_text(encoding="utf-8"))
        self.assertEqual(len(saved), 3)

        async def run():
            server = fraction_server.create_server(include_local=True, compact=True)
            for row in saved:
                result = await server.call_tool("mathcase_replay", {"packet": row["packet"]})
                self.assertFalse(self._is_error(result), row["name"])
                self.assertEqual(self._normal(self._structured(result)), row["expected_local_and_mcp"], row["name"])

        asyncio.run(run())

    def test_every_refusal_the_source_can_raise_fits_the_output_model(self):
        import ast

        from pydantic import TypeAdapter

        from mathcase.connect import tool_results

        root = Path(fraction_server.__file__).parent
        codes: dict[str, set[str]] = {}
        for path in sorted(root.glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not isinstance(node, ast.Call):
                    continue
                name = getattr(node.func, "attr", getattr(node.func, "id", ""))
                if name not in {"ConnectRefusal", "_refusal"} or not node.args:
                    continue
                first = node.args[0]
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    codes.setdefault(first.value, set()).update(keyword.arg for keyword in node.keywords if keyword.arg)
        self.assertGreater(len(codes), 100)
        adapter = TypeAdapter(tool_results.Result[tool_results.Payload])
        for code, fields in sorted(codes.items()):
            refusal = {"contract": "mathcase-connect-v1", "refused": True, "code": code, "why": "a reason", **{field: "x" for field in fields}}
            with self.subTest(code=code):
                adapter.validate_python(refusal)
        # an unknown field still fails loudly
        with self.assertRaises(Exception):
            adapter.validate_python({"contract": "mathcase-connect-v1", "refused": True, "code": "X", "why": "y", "surprise": "z"})


if __name__ == "__main__":
    unittest.main()

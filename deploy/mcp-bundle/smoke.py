"""Exercise a built MathCase MCPB in an empty directory over JSON-RPC stdio."""

import argparse
import asyncio
import base64
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile


FRACTION_DIGEST = "894e5a10a1ed91898bc6fd0f58e24e5449fc275e55a079f7039586ad68495b02"
ALTERED_FRACTION_DIGEST = "2fb1e2e1bf58a9444de7b98c7bd85d1eef50537a0413dd288581769f10bc516e"
MIDPOINT_DIGEST = "22b1ddfa8bea62d22b332ff8f33e6704816812a2a8463ca888f9afd467239bcf"
CATALOG_TOOLS = {"mathcase_" + name for name in (
    "find_case", "get_evidence", "check_case", "replay", "check_fraction",
    "start_pipeline", "continue_pipeline", "pipeline_status", "get_coverage",
    "plain_question", "check_math",
)}
COMPATIBILITY_TOOLS = {"mathcase_" + name for name in (
    "find_fraction_case", "get_fraction_evidence", "find_midpoint_case", "get_midpoint_evidence",
    "check_midpoint", "check_arithmetic", "verify_arithmetic_receipt", "verify_case",
)}
COMPACT_INPUTS = {
    "check_fraction": ("n", "denominators"),
    "plain_question": ("claim",),
    "check_math": ("kind", "problem", "answer"),
    "check_case": ("case_id", "inputs"),
    "find_case": ("question",),
    "get_evidence": ("case_id",),
    "replay": ("packet",),
    "get_coverage": ("section", "offset"),
    "start_pipeline": ("claim", "title"),
    "continue_pipeline": ("pipeline_id", "action", "note", "revision", "checkpoint", "role"),
    "pipeline_status": ("pipeline_id", "checkpoint"),
}
CATALOG_CASES = {
    "egyptian-fractions", "right-triangle-midpoint", "rational-arithmetic",
    "linear-integer-implication", "kit-order", "finite-binomial-probability",
    "polynomial-derivative", "orbital-escape-speed-squared",
    "integer-primality-factorization", "quadratic-rational-roots",
    "bounded-concrete-math", "odd-sum-parity", "diagonal-quadratic-modular-descent",
    "ising-fixed-eight-by-eight-cut-counts", "r0b-nat-add-assoc-v1",
    "ramsey-r66-paley101-v1", "prime-sqrt2-source-replay-v1",
    "ising-fixed-density-log-concavity-v1",
}


def match(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected!r}, received {actual!r}")


def check_board(data, route, digest):
    base, token = data["board_url"].split("=", 1)
    match("board destination", base, "https://darthceltic.github.io/mathcase/visitor/" + route)
    decoded = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    match("decoded board receipt", decoded, data["receipt"])
    match("known receipt", decoded["receipt_sha256"], digest)


async def exercise_catalog(tool, candidate):
    linear_id = "linear-integer-implication"
    kit_id = "kit-order"
    supported = (await tool("find_case"))["data"]["matches"]
    expected_cases = set(CATALOG_CASES)
    if candidate:
        candidate_checks = [
            ("rational-arithmetic", {"claim": "0.1 + 0.2 = 0.3"}, "ARITHMETIC_TRUE"),
            ("integer-primality-factorization", {"n": "91"}, "COMPOSITE"),
            ("quadratic-rational-roots", {"coefficients": [1, -5, 6]}, "EXACT_RATIONAL_SOLUTIONS"),
        ]
        expected_cases.update(case_id for case_id, _, _ in candidate_checks)
        expected_cases.update(("finite-binomial-probability", "polynomial-derivative", "orbital-escape-speed-squared"))
        for case_id, inputs, expected_verdict in candidate_checks:
            checked = (await tool("check_case", case_id=case_id, inputs=inputs))["data"]
            match(f"{case_id} candidate verdict", checked["verdict"], expected_verdict)
            verified = (await tool("replay", packet=checked["receipt"]))["data"]
            match(f"{case_id} candidate replay", verified["verdict"], "RECEIPT_VERIFIED")
    match("supported cases", {entry["case_id"] for entry in supported}, expected_cases)
    for entry in supported:
        case_id = entry["case_id"]
        info = (await tool("get_evidence", case_id=case_id))["data"]
        match("catalog evidence", info["case_id"], case_id)
    kit = (await tool("get_evidence", case_id=kit_id))["data"]["example_input"]
    order = (await tool("check_case", case_id=kit_id, inputs=kit))["data"]
    match("whole-pack minimum", order["receipt"]["result"]["minimum_packs"], 8)
    check_board(order, "kit-order.html#kit-order-receipt",
                "0d9c82da3f4963409dab08f9aad1869525be14a833e4e9f62418883cac3707c9")
    match("order replay", (await tool("replay", packet=order["receipt"]))["data"]["verdict"],
          "RECEIPT_VERIFIED")
    example = (await tool("get_evidence", case_id=linear_id))["data"]["example_input"]
    yes = (await tool("check_case", case_id=linear_id, inputs=example))["data"]
    match("integer implication", yes["verdict"], "TRUE")
    solver = yes["receipt"]["solver"]
    match("integer solver package", solver["package"], "z3-solver==4.15.4.0")
    match("integer solver replay", (await tool("replay", packet=yes["receipt"]))["data"]["verdict"],
          "RECEIPT_VERIFIED")

    stricter = {**example, "conclusion": {**example["conclusion"], "constant": -1}}
    no = (await tool("check_case", case_id=linear_id, inputs=stricter))["data"]
    match("refuted implication", no["verdict"], "FALSE")
    receipt = no["receipt"]
    witness = receipt["counterexample"]
    # The premise says x <= y and the strengthened conclusion says 2x - 2y <= -1.
    match("counterexample to the strengthened conclusion", 0 <= witness["x"] == witness["y"] <= 10, True)
    match("counterexample replay", (await tool("replay", packet=receipt))["data"]["verdict"],
          "RECEIPT_VERIFIED")

    damaged = {**receipt, "counterexample": {**witness, "x": 11}}
    del damaged["receipt_sha256"]
    encoded = json.dumps(damaged, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n"
    damaged["receipt_sha256"] = sha256(encoded.encode("utf-8")).hexdigest()
    refusal = await tool("replay", packet=damaged)
    match("damaged and rehashed counterexample", (refusal.get("refused"), refusal.get("code")),
          (True, "REPLAY_MISMATCH"))
    return {"engine": solver["engine"], "version": solver["version"], "true": yes["verdict"],
            "changed_conclusion": no["verdict"], "counterexample": witness,
            "rehashed_bad_witness": refusal["code"]}


async def probe(process, manifest, install, candidate):
    request_id = 0
    called = set()
    case_replays = []

    async def rpc(method, params, *, notification=False):
        nonlocal request_id
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            request_id += 1
            message["id"] = request_id
        process.stdin.write((json.dumps(message) + "\n").encode())
        await process.stdin.drain()
        if notification:
            return
        while line := await process.stdout.readline():
            reply = json.loads(line)
            if "id" not in reply and "method" in reply:
                continue
            match("RPC reply id", reply.get("id"), request_id)
            if "error" in reply:
                raise ValueError(f"{method}: {reply['error']}")
            return reply["result"]
        raise RuntimeError(f"server closed stdout during {method}; see server stderr")

    async def tool(name, **arguments):
        full_name = "mathcase_" + name
        result = await rpc("tools/call", {"name": full_name, "arguments": arguments})
        if result.get("isError"):
            raise ValueError(f"{full_name}: {result['content']}")
        called.add(full_name)
        return result["structuredContent"]

    initialized = await rpc("initialize", {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "mathcase-bundle-smoke", "version": "1"},
    })
    match("initialized package version", initialized["serverInfo"]["version"], manifest["version"])
    icon = initialized["serverInfo"]["icons"][0]
    match("stdio icon format", (icon["mimeType"], icon["sizes"]), ("image/png", ["64x64"]))
    source, encoded = icon["src"].split(",", 1)
    match("offline stdio icon", source, "data:image/png;base64")
    match("stdio icon artwork", base64.b64decode(encoded, validate=True),
          (install / "assets/mathcase-branding-kit/mathcase-icon-64.png").read_bytes())
    match("bundle icon artwork", sha256((install / manifest["icon"]).read_bytes()).hexdigest(),
          "70c288fd9f8cfeaf2b04584c7e4640532f97f8790f86e737c897633286e4f963")
    await rpc("notifications/initialized", {}, notification=True)
    listed = (await rpc("tools/list", {}))["tools"]
    names = [item["name"] for item in listed]
    match("manifest tools", sorted(names), sorted(item["name"] for item in manifest["tools"]))
    match("unique tool names", len(names), len(set(names)))

    async def read_evidence(family, question, expected_id):
        found = await tool(f"find_{family}_case", question=question)
        case_id = found["data"]["matches"][0]["case_id"]
        match(f"{family} discovery", case_id, expected_id)
        evidence = await tool(f"get_{family}_evidence", case_id=case_id)
        match(f"{family} evidence", evidence["data"]["case_id"], case_id)

    await read_evidence("fraction", "Is 4/157 a sum of three unit fractions?", "egyptian-fractions")
    for last, verdict, digest in (
        ("6575160", "IDENTITY_VERIFIED", FRACTION_DIGEST),
        ("6575161", "IDENTITY_FALSE", ALTERED_FRACTION_DIGEST),
    ):
        data = (await tool("check_fraction", n="157", denominators=["40", "2094", last]))["data"]
        match("fraction verdict", data["verdict"], verdict)
        check_board(data, "#fraction-receipt", digest)

    version = tuple(map(int, manifest["version"].split(".")))
    descriptions = {}
    if version >= (1, 3, 2):
        descriptions = {
            f"{entry['name']}.{arg}": field.get("description", "")
            for entry in listed for arg, field in entry["inputSchema"]["properties"].items()
        }
        if version >= (1, 23, 0):
            expected = sorted(f"mathcase_{tool_name}.{arg}"
                              for tool_name, args in COMPACT_INPUTS.items() for arg in args)
            match("compact tool argument names", sorted(descriptions), expected)
        else:
            match("described tool arguments", len(descriptions), 21)
        match("nonempty argument descriptions", all(text.strip() for text in descriptions.values()), True)
    if version >= (1, 1, 0):
        started = (await tool("start_pipeline", claim="2 + 2 = 4"))["data"]["pipeline"]
        match("pipeline precheck", started["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_TRUE")
        continued = await tool("continue_pipeline", pipeline_id=started["pipeline_id"], action="add_result", note="checked")
        match("continuation", continued["data"]["pipeline"]["status"], "USER_RESULT_ATTACHED")
        status = await tool("pipeline_status", pipeline_id=started["pipeline_id"])
        match("saved pipeline state", status, continued)
        if version >= (1, 3, 0):
            checkpoint = continued["data"]["checkpoint"]
            restored = await tool("pipeline_status", checkpoint=checkpoint)
            match("portable pipeline checkpoint", restored, continued)
            edited = {**checkpoint, "original_claim": "2 + 2 = 5"}
            refused = await tool("pipeline_status", checkpoint=edited)
            match("altered checkpoint", refused.get("code"), "PIPELINE_CHECKPOINT_MISMATCH")

    if version >= (1, 2, 0):
        for entry in listed:
            schema = entry.get("outputSchema", {})
            match(f"{entry['name']} output schema", schema.get("type"), "object")
        await read_evidence("midpoint", "Check a right triangle midpoint", "right-triangle-midpoint")
        right = (await tool("check_midpoint", A=[0, 0], B=[1, 0], C=[0, 2]))["data"]
        match("midpoint verdict", right["status"], "RIGHT_ANGLE_EQUAL_DISTANCES")
        check_board(right, "midpoint.html#midpoint-receipt", MIDPOINT_DIGEST)
        wrong = (await tool("check_midpoint", A=[0, 0], B=[1, 0], C=[1, 2]))["data"]
        match("changed angle", wrong["status"], "NOT_RIGHT_ANGLE")

        arithmetic = (await tool("check_arithmetic", claim="(7/12 + 5/18) * 36 = 31"))["data"]
        match("rational arithmetic", arithmetic["verdict"], "ARITHMETIC_TRUE")
        wrong = (await tool("check_arithmetic", claim="(7/12 + 5/18) * 36 = 32"))["data"]
        match("changed equality", wrong["verdict"], "ARITHMETIC_FALSE")
        negative = (await tool("check_arithmetic", claim="3 - 5 = -2"))["data"]
        match("negative integers", negative["verdict"], "ARITHMETIC_TRUE")
        undefined = await tool("check_arithmetic", claim="1/0 = 0")
        match("undefined division", undefined.get("code"), "ARITHMETIC_DIVISION_BY_ZERO")
        unsupported = await tool("check_arithmetic", claim="x = 5")
        match("out-of-scope equality", unsupported.get("code"), "ARITHMETIC_INPUT_INVALID")
        receipt = arithmetic["receipt"]
        verified = await tool("verify_arithmetic_receipt", receipt=receipt)
        match("arithmetic replay", verified["data"]["verdict"], "RECEIPT_VERIFIED")
        damaged = {**receipt, "verdict": "ARITHMETIC_FALSE"}
        rejected = await tool("verify_arithmetic_receipt", receipt=damaged)
        match("damaged receipt", rejected.get("code"), "ARITHMETIC_RECEIPT_MISMATCH")
        match("damaged receipt refusal", rejected.get("refused"), True)

        for filename in ("fraction-157-true.json", "midpoint-oblique.json"):
            packet = json.loads((install / "examples" / "exact-case-v1" / filename).read_bytes())
            result = (await tool("verify_case", packet=packet))["data"]
            expected = packet["expected"]
            match("packet replay", result["status"], "REPLAY_MATCH")
            match("packet case", result["case_id"], packet["case_id"])
            match("packet verdict", result["verdict"], expected["verdict"])
            match("packet checker", result["checker"]["sha256"], expected["checker_sha256"])
            match("packet receipt", result["receipt"]["receipt_sha256"], expected["receipt_sha256"])
            altered = {**packet, "expected": {**expected, "verdict": "WRONG_EXPECTATION"}}
            rejected = await tool("verify_case", packet=altered)
            match("altered packet", rejected.get("code"), "CASE_REPLAY_MISMATCH")
            match("altered packet refusal", rejected.get("refused"), True)
            case_replays.append({
                "case_id": result["case_id"], "case_sha256": result["case_sha256"],
                "verdict": result["verdict"], "receipt_sha256": result["receipt"]["receipt_sha256"],
                "changed_expected_code": rejected["code"],
            })

    coverage = await tool("get_coverage")
    match("coverage contract", coverage["contract"], "mathcase-connect-v1")
    match("coverage entries", isinstance(coverage["data"].get("entries"), list), True)
    plain = await tool("plain_question", claim="What is 2 + 2?")
    match("plain question answer", plain["data"]["answer_sentence"], "2 + 2 = 4")
    structured = await tool("check_math", kind="mean", problem="[1,2,3]", answer="2")
    match("structured mean", structured["data"]["verdict"], "STATISTICS_TRUE")

    compatibility = set()
    solver_result = None
    if version >= (1, 3, 0):
        match("compact discovery", set(names), CATALOG_TOOLS)
        compatibility = COMPATIBILITY_TOOLS
        solver_result = await exercise_catalog(tool, candidate)
    match("every tool exercised", called, set(names) | compatibility)
    return sorted(names), sorted(compatibility), case_replays, solver_result, descriptions


async def exercise(bundle, install, candidate):
    with ZipFile(bundle) as archive:
        archive.extractall(install)
    manifest = json.loads((install / "manifest.json").read_bytes())
    config = manifest["server"]["mcp_config"]
    command = [value.replace("${__dirname}", str(install)) for value in (config["command"], *config["args"])]
    process = await asyncio.create_subprocess_exec(
        *command, cwd=install.parent, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        # The current compact profile returns the full 18-entry catalog from
        # find_case({}); keep enough room for that JSON-RPC response even in
        # the ordinary (non-candidate) smoke path.
        limit=1_048_576,
    )
    try:
        tools, aliases, case_replays, solver_result, descriptions = await asyncio.wait_for(
            probe(process, manifest, install, candidate), timeout=180
        )
    finally:
        # Close the server's input before stopping its uv parent. Otherwise a
        # failed check can leave the child holding the install directory open.
        process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), timeout=10)
        except TimeoutError:
            process.kill()
            await process.wait()
    match("server exit", process.returncode, 0)
    print(json.dumps({
        "version": manifest["version"], "bundle_sha256": sha256(bundle.read_bytes()).hexdigest(),
        "tools_exercised": tools, "compatibility_tools_exercised": aliases, "case_replays": case_replays,
        "integer_solver": solver_result, "input_descriptions": descriptions, "status": "PASS_ARTIFACT_STDIO",
    }, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="built MathCase .mcpb")
    parser.add_argument("--candidate", action="store_true", help="verify the locally built expanded catalog")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="mathcase-bundle-check-") as temp:
        asyncio.run(exercise(args.bundle.resolve(), Path(temp) / "installed bundle", args.candidate))

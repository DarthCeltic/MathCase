"""Exercise the allowlisted Lean revision loop through two fresh MCP processes."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
import json
import sys

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "proofs" / "r0b" / "MathCaseR0b.lean"
TARGET = "(n m k : Nat), (n + m) + k = n + (m + k)"


def content(response):
    if response.is_error:
        raise RuntimeError(f"MCP tool error: {response}")
    value = response.structured_content
    if not isinstance(value, dict):
        raise RuntimeError("MCP response was not structured JSON")
    return value


async def first_process(source: str) -> dict:
    transport = StdioServerParameters(
        command=sys.executable,
        cwd=ROOT,
        args=["-B", "-m", "mathcase.connect.mcp_server"],
    )
    async with Client(transport) as client:
        tools = {item.name for item in (await client.list_tools()).tools}
        required = {"mathcase_get_lean_revision_case", "mathcase_check_lean_revision", "mathcase_replay_lean_revision"}
        if not required.issubset(tools):
            raise RuntimeError(f"MCP surface is missing the revision tools: {sorted(required - tools)}")
        case = content(await client.call_tool("mathcase_get_lean_revision_case", {}))
        flawed = source.replace("rw [ih]", "exact ih")
        rejected = content(await client.call_tool(
            "mathcase_check_lean_revision",
            {"source": flawed, "target": TARGET, "attempt_label": "flawed-induction-step"},
        ))
        accepted = content(await client.call_tool(
            "mathcase_check_lean_revision",
            {"source": source, "target": TARGET, "attempt_label": "corrected-induction-step"},
        ))
        changed = content(await client.call_tool(
            "mathcase_check_lean_revision",
            {"source": source, "target": TARGET.replace("m + k", "k + m"), "attempt_label": "changed-target"},
        ))
        first_replay = content(await client.call_tool("mathcase_replay_lean_revision", {"receipt": accepted}))
        if rejected.get("status") != "target_rejected" or "Type mismatch" not in rejected.get("diagnostics", ""):
            raise RuntimeError("The flawed source did not return the expected Lean diagnostic")
        if accepted.get("status") != "target_accepted":
            raise RuntimeError("The corrected source was not accepted by Lean")
        if changed.get("code") != "LEAN_REVISION_INVALID":
            raise RuntimeError("The changed target was not refused")
        if first_replay.get("status") != "REPLAY_MATCH":
            raise RuntimeError("The corrected receipt did not replay in the first process")
        return {"tools": sorted(tools), "case": case, "flawed": rejected, "corrected": accepted,
                "changed_target": changed, "first_process_replay": first_replay}


async def second_process(receipt: dict) -> dict:
    transport = StdioServerParameters(
        command=sys.executable,
        cwd=ROOT,
        args=["-B", "-m", "mathcase.connect.mcp_server"],
    )
    async with Client(transport) as client:
        replay = content(await client.call_tool("mathcase_replay_lean_revision", {"receipt": receipt}))
        if replay.get("status") != "REPLAY_MATCH":
            raise RuntimeError("The corrected receipt did not replay in a fresh MCP process")
        return replay


async def run(output: Path) -> None:
    source = SOURCE_PATH.read_text(encoding="utf-8")
    first = await first_process(source)
    fresh = await second_process(first["corrected"])
    packet = {
        "schema": "mathcase-lean-revision-mcp-replay-v1",
        "case_id": first["case"]["case_id"],
        "target": first["case"]["target"],
        "source_path": "proofs/r0b/MathCaseR0b.lean",
        "helper_lemmas": first["case"]["helper_lemmas"],
        "mcp_tools": first["tools"],
        "attempts": [first["flawed"], first["corrected"]],
        "changed_target": first["changed_target"],
        "first_process_replay": first["first_process_replay"],
        "fresh_process_replay": fresh,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "lean-revision-mcp-receipt.json").write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "PASS_LEAN_REVISION_MCP_REPLAY",
        "output": str(output / "lean-revision-mcp-receipt.json"),
        "attempts": [item["status"] for item in packet["attempts"]],
        "changed_target": packet["changed_target"].get("code"),
        "fresh_process_replay": fresh["status"],
    }, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(run(args.output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

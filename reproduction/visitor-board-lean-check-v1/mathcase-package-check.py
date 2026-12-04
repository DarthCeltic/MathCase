"""Check the saved visitor-board Lean packets without invoking Lean or a network."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest_file(name: str) -> str:
    return digest_bytes((ROOT / name).read_bytes())


def read_json(name: str) -> dict:
    value = json.loads((ROOT / name).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{name}: expected object")
    return value


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_manifest() -> None:
    lines = (ROOT / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
    require(lines, "SHA256SUMS.txt: empty")
    for line in lines:
        expected, name = line.split("  ", 1)
        require(digest_file(name) == expected, f"manifest mismatch: {name}")


def check_packet(packet_name: str, replay_name: str, expected_formal_target: str, expected_local_verdict: str, expected_status: str, expected_exit: int) -> dict:
    packet_bytes = (ROOT / packet_name).read_bytes()
    packet = json.loads(packet_bytes.decode("utf-8"))
    replay = read_json(replay_name)
    require(packet.get("schema_version") == "mathcase-visitor-case-v2", f"{packet_name}: schema")
    require(replay.get("schema_version") == "mathcase-visitor-lean-check-v2", f"{replay_name}: schema")
    local = packet.get("local_lean_check")
    require(isinstance(local, dict), f"{packet_name}: local check missing")
    require(local.get("verdict") == expected_local_verdict, f"{packet_name}: local verdict")
    require(packet.get("formal_target") == expected_formal_target, f"{packet_name}: formal target")
    require(replay.get("packet_name") == packet_name, f"{replay_name}: packet name")
    require(replay.get("packet_sha256") == digest_bytes(packet_bytes), f"{replay_name}: packet binding")
    require(replay.get("source_sha256") == local.get("source_sha256"), f"{replay_name}: source binding")
    require(replay.get("formal_target_sha256") == local.get("proposed_target_sha256") or replay.get("formal_target_sha256") == digest_bytes(expected_formal_target.encode("utf-8")), f"{replay_name}: target binding")
    require(replay.get("status") == expected_status and replay.get("exit_code") == expected_exit, f"{replay_name}: status")
    require(replay.get("lean_version", "").startswith("Lean (version 4.33.1"), f"{replay_name}: Lean pin")
    require(replay.get("axiom_audit_status") == "reported", f"{replay_name}: axiom audit")
    return {"packet": packet_name, "replay": replay_name, "status": expected_status}


def main() -> None:
    check_manifest()
    proved = check_packet(
        "proved.mathcase.json",
        "proved.replay.json",
        "(2 + 2 : Nat) = 4",
        "LEAN_PROVED",
        "target_accepted",
        0,
    )
    disproved = check_packet(
        "disproved.mathcase.json",
        "disproved.replay.json",
        "¬ ((2 + 3 : Nat) = 6)",
        "LEAN_DISPROVED",
        "target_accepted",
        0,
    )
    changed = check_packet(
        "changed-target.mathcase.json",
        "changed-target.replay.json",
        "(2 + 2 : Nat) = 5",
        "LEAN_PROVED",
        "target_rejected",
        1,
    )
    proved_packet = read_json("proved.mathcase.json")
    changed_packet = read_json("changed-target.mathcase.json")
    proved_replay = read_json("proved.replay.json")
    changed_replay = read_json("changed-target.replay.json")
    require(changed_packet["statement"] == proved_packet["statement"], "changed target: original wording changed")
    require(changed_packet["source"] == proved_packet["source"], "changed target: source changed")
    require(changed_replay["statement_sha256"] == proved_replay["statement_sha256"], "changed target: statement binding")
    require(changed_replay["formal_target_sha256"] != proved_replay["formal_target_sha256"], "changed target: target digest did not change")
    require("Type mismatch" in changed_replay.get("stdout", ""), "changed target: diagnostic missing")
    print(json.dumps({"status": "PASS_SAVED_VISITOR_LEAN_RECORD", "packets": [proved, disproved, changed]}, sort_keys=True))


if __name__ == "__main__":
    main()

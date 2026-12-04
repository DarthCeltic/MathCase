"""Validate the published, provider-free 90-question hosted audit.

This checker validates the saved 1.9.0 capture and its frozen MSC2020
question fixture.  It does not call the network and does not turn a saved
hosted response into a current-host claim.  For a fresh network run, use the
private-compatible runner documented in the README with an explicit endpoint
and record the endpoint version separately.
"""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from typing import Any


SCHEMA = "mathcase-mcp-breadth-audit-v1"
EXPECTED_VERSION = "1.9.0"
EXPECTED_QUESTIONS = 90


def _read(path: Path) -> tuple[bytes, Any]:
    raw = path.read_bytes()
    return raw, json.loads(raw.decode("utf-8"))


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def _replay_verdict(value: Any) -> str | None:
    if not isinstance(value, dict):
        return None
    data = value.get("data")
    return data.get("verdict") if isinstance(data, dict) else None


def check(fixture_path: Path, capture_path: Path) -> dict[str, Any]:
    fixture_raw, fixture = _read(fixture_path)
    capture_raw, capture = _read(capture_path)
    _require(isinstance(fixture, dict) and fixture.get("schema") == "mathcase-math-breadth-audit-v1",
             "wrong fixture schema")
    _require(isinstance(capture, dict) and capture.get("schema") == "mathcase-breadth-hosted-audit-v1",
             "wrong capture schema")
    fixture_sha = sha256(fixture_raw).hexdigest()
    capture_sha = sha256(capture_raw).hexdigest()
    _require(capture.get("fixture_sha256") == fixture_sha, "capture is not bound to fixture bytes")
    questions = fixture.get("cases")
    rows = capture.get("questions")
    _require(isinstance(questions, list) and len(questions) == EXPECTED_QUESTIONS,
             f"expected {EXPECTED_QUESTIONS} fixture questions")
    _require(isinstance(rows, list) and len(rows) == EXPECTED_QUESTIONS,
             f"expected {EXPECTED_QUESTIONS} captured rows")
    fixture_ids = [row.get("id") for row in questions]
    row_ids = [row.get("id") for row in rows]
    _require(all(isinstance(value, str) for value in fixture_ids), "fixture has an invalid id")
    _require(len(set(fixture_ids)) == EXPECTED_QUESTIONS, "fixture ids are not unique")
    _require(row_ids == fixture_ids, "capture row order or ids changed")
    server = capture.get("server", {})
    end_server = capture.get("end_server", {})
    _require(server.get("version") == EXPECTED_VERSION, "capture is not the pinned 1.9.0 run")
    _require(end_server == server, "server identity changed during capture")
    _require(capture.get("model_calls") == 0, "provider/model calls were recorded")

    plain = Counter(row.get("plain", "missing") for row in rows)
    routes = Counter(row.get("route", "missing") for row in rows)
    dispositions = Counter(row.get("disposition", "missing") for row in rows)
    typed = Counter(row.get("typed_outcome", "none") for row in rows)
    errors = [row["id"] for row in rows if "error" in row]
    _require(not errors, f"captured rows contain errors: {errors}")
    replayed = [row for row in rows if row.get("plain") == "receipt_replayed"]
    replay_failures = [row["id"] for row in rows if row.get("plain") == "receipt_replay_failed"]
    _require(not replay_failures, f"saved plain receipt replay failed: {replay_failures}")
    _require(all(row.get("plain_replays") and all(_replay_verdict(value) == "RECEIPT_VERIFIED"
                                                  for value in row["plain_replays"].values())
                 for row in replayed), "a saved plain receipt did not carry RECEIPT_VERIFIED")
    trace = capture.get("trace")
    _require(isinstance(trace, list) and trace and all(item.get("http") in (200, 202) for item in trace),
             "capture has a transport failure")
    summary = {
        "schema": SCHEMA,
        "fixture_sha256": fixture_sha,
        "capture_sha256": capture_sha,
        "capture_server_version": server.get("version"),
        "question_count": len(rows),
        "request_count": len(trace),
        "transport_errors": 0,
        "plain": dict(sorted(plain.items())),
        "route": dict(sorted(routes.items())),
        "disposition": dict(sorted(dispositions.items())),
        "typed": dict(sorted(typed.items())),
        "replayable_plain_rows": len(replayed),
        "plain_replay_failures": len(replay_failures),
        "model_calls": 0,
        "paid_credits_used": 0,
        "network_calls_during_validation": 0,
        "claim_boundary": (
            "Historical hosted audit of the pinned 1.9.0 endpoint; 20 saved plain "
            "receipts replayed, one deterministic pre-check, and 69 review/decline "
            "rows. It is not a current 1.9.1 deployment claim or an arbitrary-English benchmark."
        ),
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path,
                        default=Path(__file__).with_name("questions-msc2020.json"))
    parser.add_argument("--capture", type=Path,
                        default=Path(__file__).with_name("hosted-capture-1.9.0.json"))
    parser.add_argument("--json", type=Path, help="write a deterministic summary")
    args = parser.parse_args()
    summary = check(args.fixture, args.capture)
    if args.json:
        args.json.write_text(json.dumps(summary, ensure_ascii=True, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Local stdio interface for scoped receipt capture and replay.

Run with the existing MCP extra installed. Input to check is a JSON request
on stdin. The log and any candidate file must remain private.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys

from mathcase.client import CaseLog, ClientRefusal, ReceiptClient, formal_claim


def refusal(exc):
    # The SDK may wrap the actual refusal in nested async task groups.
    while isinstance(exc, ExceptionGroup) and len(exc.exceptions) == 1:
        exc = exc.exceptions[0]
    if isinstance(exc, ClientRefusal):
        return {"refused": True, "code": exc.code, "field": exc.field, "action": exc.action}
    return {"refused": True, "code": "CLIENT_ERROR",
            "action": "Inspect the local input and MCP installation."}


def review(args, log):
    from mathcase.review_queue import ReviewQueue

    queue = ReviewQueue(log)
    scope = {"project": args.project, "task": args.task}
    if args.command == "reviews":
        return {"requests": queue.requests(**scope, include_completed=args.all)}
    capture = log.resolve(args.reference, **scope)
    bound = {**scope, "reference": capture["reference"], "claim": capture["claim"],
             "candidate": args.candidate.read_bytes()}
    if args.command == "queue":
        return {"request_id": queue.queue(**bound), "state": "queued"}
    if args.command == "ack":
        queue.acknowledge_delivery(**bound, request_id=args.request_id, reviewer=args.reviewer)
        return {"request_id": args.request_id, "state": "delivered"}
    queue.complete(**bound, request_id=args.request_id, reviewer=args.reviewer, outcome=args.outcome)
    return {"request_id": args.request_id, "state": "completed", "outcome": args.outcome}


async def run(args):
    log = CaseLog(args.log)
    try:
        if args.command in {"reviews", "queue", "ack", "complete"}:
            return review(args, log)
        from mcp import Client, StdioServerParameters
        params = StdioServerParameters(command=sys.executable,
                                       args=["-B", "-m", "mathcase.connect.fraction_server"],
                                       env={"MATHCASE_PRIVATE_STDIO": "1"})
        async with Client(params) as sdk:
            client = ReceiptClient(sdk.call_tool, log, local=True)
            if args.command == "check":
                request = json.load(sys.stdin)
                if not isinstance(request, dict) or set(request) != {"name", "arguments"}:
                    raise ClientRefusal("INVALID_REQUEST", "Supply a name and arguments object.", "request")
                claim = formal_claim(request["name"], request["arguments"])
                candidate = args.candidate.read_bytes() if args.candidate else None
                return await client.check(project=args.project, task=args.task, claim=claim,
                                          tool=request["name"], arguments=request["arguments"], candidate=candidate)
            capture = log.resolve(args.reference, args.project, args.task)
            return await client.replay(reference=args.reference, project=args.project,
                                       task=args.task, claim=capture["claim"])
    finally:
        log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, required=True, help="private local SQLite case log")
    parser.add_argument("--project", required=True)
    parser.add_argument("--task", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check")
    check.add_argument("--candidate", type=Path)
    replay = sub.add_parser("replay")
    replay.add_argument("reference")
    reviews = sub.add_parser("reviews", help="List local review requests and wait times.")
    reviews.add_argument("--all", action="store_true", help="Include completed requests.")
    for command in ("queue", "ack", "complete"):
        stage = sub.add_parser(command)
        stage.add_argument("reference")
        stage.add_argument("--candidate", type=Path, required=True)
        if command != "queue":
            stage.add_argument("--request-id", required=True)
            stage.add_argument("--reviewer", required=True)
        if command == "complete":
            stage.add_argument("--outcome", choices=("accepted", "rejected", "inconclusive"), required=True)
    args = parser.parse_args()
    try:
        result = asyncio.run(run(args))
    except Exception as exc:
        # A path, SDK diagnostic or request can contain private data.
        result = refusal(exc)
    print(json.dumps(result, sort_keys=True))
    return 1 if result.get("refused") else 0


if __name__ == "__main__":
    raise SystemExit(main())

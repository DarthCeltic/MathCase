"""Local, scoped MCP receipt capture and replay.

The transport is an injected MCP SDK call_tool coroutine. Only the client sees
receipt objects. The model receives a reference and a bounded result summary.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import stat
from pathlib import Path
from typing import Any, Awaitable, Callable
from uuid import uuid4


class ClientRefusal(ValueError):
    """A fixed, safe error code and one action for the caller."""

    def __init__(self, code: str, action: str, field: str = ""):
        self.code, self.action, self.field = code, action, field
        super().__init__(f"{code}: {field + ' ' if field else ''}{action}")


def canonical(value: Any) -> bytes:
    """Preserve JSON types and spelling. Reject non-JSON values and NaN."""
    try:
        def validate(item):
            if isinstance(item, dict):
                if any(type(k) is not str for k in item):
                    raise ValueError()
                for v in item.values():
                    validate(v)
            elif isinstance(item, list):
                for v in item:
                    validate(v)
            elif type(item) not in (str, int, float, bool, type(None)):
                raise ValueError()
        validate(value)
        return json.dumps(value, sort_keys=True, ensure_ascii=True,
                          separators=(",", ":"), allow_nan=False).encode("ascii")
    except (ValueError, TypeError, RecursionError) as exc:
        raise ClientRefusal("INVALID_JSON", "Supply a finite JSON value.") from exc


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def snapshot(value: Any) -> Any:
    return json.loads(canonical(value))


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 4096:
        raise ClientRefusal("INVALID_CONTEXT", "Supply nonempty text.", field)
    return value


def private_database(path: Path) -> sqlite3.Connection:
    """Create a private file without changing permissions on an existing file."""
    path = Path(path)
    if path.is_symlink():
        raise ClientRefusal("LOG_UNSAFE", "Choose a private regular file.", "log")
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
    except FileExistsError:
        pass
    else:
        os.close(fd)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or (os.name != "nt" and stat.S_IMODE(info.st_mode) & 0o077):
        raise ClientRefusal("LOG_UNSAFE", "Choose a file accessible only to the owner.", "log")
    return sqlite3.connect(path, timeout=10)


class CaseLog:
    """An append-only local case log. The caller chooses a private file location."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.db = private_database(self.path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS captures (
                reference TEXT PRIMARY KEY, project TEXT NOT NULL, task TEXT NOT NULL,
                body BLOB NOT NULL, checksum TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                reference TEXT NOT NULL, body BLOB NOT NULL
            );
            CREATE TRIGGER IF NOT EXISTS capture_no_update BEFORE UPDATE ON captures
                BEGIN SELECT RAISE(ABORT, 'immutable capture'); END;
            CREATE TRIGGER IF NOT EXISTS capture_no_delete BEFORE DELETE ON captures
                BEGIN SELECT RAISE(ABORT, 'immutable capture'); END;
            CREATE TRIGGER IF NOT EXISTS event_no_update BEFORE UPDATE ON events
                BEGIN SELECT RAISE(ABORT, 'immutable event'); END;
            CREATE TRIGGER IF NOT EXISTS event_no_delete BEFORE DELETE ON events
                BEGIN SELECT RAISE(ABORT, 'immutable event'); END;
        """)

    def close(self):
        self.db.close()

    def verified(self, reference: str, project: str, task: str) -> dict:
        """Read the last recorded replay, bound to this exact immutable capture."""
        capture = self.resolve(reference, project, task)
        rows = self.db.execute("SELECT body FROM events WHERE reference=? ORDER BY sequence DESC",
                               (capture["reference"],)).fetchall()
        for (raw,) in rows:
            event = json.loads(raw)
            if event.get("kind") == "rejected":
                break
            if event.get("kind") == "replay":
                if (event.get("replay_outcome") == "match"
                        and event.get("receipt_sha256") == capture["receipt_sha256"]
                        and event.get("capture_sha256") == digest(capture)):
                    return {"capture": capture, "replay": event}
                break
        raise ClientRefusal("REPLAY_REQUIRED", "Replay the original local reference.", "reference")

    def capture(self, project: str, task: str, body: dict) -> str:
        reference = uuid4().hex
        raw = canonical({**body, "reference": reference, "project": project, "task": task})
        with self.db:
            self.db.execute("INSERT INTO captures VALUES (?, ?, ?, ?, ?)",
                            (reference, project, task, raw, hashlib.sha256(raw).hexdigest()))
        return reference

    def event(self, reference: str, body: dict):
        with self.db:
            self.db.execute("INSERT INTO events(reference, body) VALUES (?, ?)",
                            (reference, canonical(body)))

    def resolve(self, reference: str, project: str, task: str) -> dict:
        if not isinstance(reference, str) or not 12 <= len(reference) <= 32 or any(
            c not in "0123456789abcdef" for c in reference
        ):
            raise ClientRefusal("REFERENCE_INVALID", "Select the original local reference.", "reference")
        rows = self.db.execute(
            "SELECT body, checksum FROM captures WHERE project=? AND task=? AND reference LIKE ?",
            (project, task, reference + "%"),
        ).fetchall()
        if len(rows) != 1:
            raise ClientRefusal("REFERENCE_UNAVAILABLE", "Select a unique reference from this project and task.", "reference")
        raw, checksum = rows[0]
        if hashlib.sha256(raw).hexdigest() != checksum:
            raise ClientRefusal("CAPTURE_DAMAGED", "Restore the original case log.", "reference")
        return json.loads(raw)


def _structured(result: object) -> dict:
    # SDK CallToolResult and raw JSON-RPC result both carry structured content.
    if isinstance(result, dict):
        value = result.get("structuredContent")
        inner = result.get("result") if isinstance(result.get("result"), dict) else {}
        if value is None:
            value = inner.get("structuredContent")
        error = result.get("isError", False) or inner.get("isError", False) or "error" in result
    else:
        value = getattr(result, "structured_content", None)
        error = getattr(result, "is_error", False)
    if isinstance(value, dict) and value.get("refused") is True:
        code = value.get("code")
        grammar = {
            "ARITHMETIC_INPUT_INVALID": "Use one equality with integers, parentheses and + - * / ^.",
            "STRUCTURED_INPUT_INVALID": "Use formal expression strings for problem and answer.",
            "FINITE_INPUT_INVALID": "Use a domain such as x in range(0, 10).",
            "CASE_INPUT_INVALID": "Use the selected case's documented input object.",
            "FRACTION_INPUT_INVALID": "Use positive decimal strings for n and three distinct denominators.",
        }
        raise ClientRefusal("TOOL_REFUSED", grammar.get(code, "Correct the documented checking arguments."), "arguments")
    if error or not isinstance(value, dict) or not isinstance(value.get("data"), dict):
        raise ClientRefusal("TOOL_REFUSED", "Inspect the local tool connection and retry.", "response")
    return snapshot(value)


def formal_claim(tool: str, arguments: dict) -> str:
    """The exact claim label bound to the check request, with no English inference."""
    if not isinstance(arguments, dict):
        raise ClientRefusal("INVALID_REQUEST", "Supply a JSON object.", "arguments")
    if tool == "mathcase_check_math" and set(arguments) == {"kind", "problem", "answer"}:
        if all(isinstance(arguments[k], str) for k in arguments):
            return f"{arguments['kind']}: {arguments['problem']} = {arguments['answer']}"
    if tool == "mathcase_check_arithmetic" and set(arguments) == {"claim"} and isinstance(arguments["claim"], str):
        return arguments["claim"]
    if tool == "mathcase_check_case" and set(arguments) == {"case_id", "inputs"}:
        if arguments["case_id"] == "rational-arithmetic" and isinstance(arguments["inputs"], dict) and set(arguments["inputs"]) == {"claim"} and isinstance(arguments["inputs"]["claim"], str):
            return f"{arguments['case_id']}: {canonical(arguments['inputs']).decode('ascii')}"
    if tool == "mathcase_check_fraction" and set(arguments) == {"n", "denominators"}:
        n, ds = arguments["n"], arguments["denominators"]
        if isinstance(n, str) and isinstance(ds, list) and len(ds) == 3 and all(isinstance(x, str) for x in ds):
            return f"4/{n} = " + " + ".join(f"1/{x}" for x in ds)
    raise ClientRefusal("INVALID_REQUEST", "Use the exact documented checking arguments.", "arguments")


def _receipt_matches_request(request: dict, receipt: dict, data: dict) -> bool:
    tool, args = request["name"], request["arguments"]
    if tool == "mathcase_check_math":
        return all(receipt.get(k) == args[k] for k in ("kind", "problem", "answer"))
    if tool == "mathcase_check_arithmetic":
        return receipt.get("claim") == args["claim"]
    if tool == "mathcase_check_fraction":
        try:
            return receipt.get("n") == args["n"] and receipt.get("denominators") == sorted(args["denominators"], key=int)
        except (ValueError, TypeError):
            return False
    if tool == "mathcase_check_case":
        return (args["case_id"] == "rational-arithmetic" and set(args["inputs"]) == {"claim"}
                and receipt.get("schema") in {"mathcase-rational-equality-v1",
                    "mathcase-decimal-rational-equality-v1", "mathcase-decimal-rational-equality-v2"}
                and receipt.get("claim") == args["inputs"]["claim"])
    return False


_TRUE = {"ARITHMETIC_TRUE", "STRUCTURED_TRUE", "STRUCTURED_TRUE_ON_SMALLER_DOMAIN",
         "FINITE_TRUE", "IDENTITY_VERIFIED", "PARITY_VERIFIED", "DERIVATIVE_VERIFIED",
         "PROBABILITY_VERIFIED", "MODEL_RELATION_VERIFIED", "CALCULUS_TRUE_ON_SMALLER_DOMAIN",
         "NUMBER_TRUE", "ALGEBRA_TRUE", "CALCULUS_TRUE", "TRUE"}
_FALSE = {"ARITHMETIC_FALSE", "STRUCTURED_FALSE", "FINITE_FALSE", "IDENTITY_FALSE",
          "PARITY_CLAIM_FALSE", "DERIVATIVE_FALSE", "PROBABILITY_FALSE", "MODEL_RELATION_FALSE",
          "NUMBER_FALSE", "ALGEBRA_FALSE", "CALCULUS_FALSE", "FALSE"}


def claim_summary(receipt: dict, data: dict) -> dict:
    """Describe only the recorded claim, independently of replay success."""
    verdict = receipt.get("verdict", data.get("verdict", receipt.get("status")))
    truth = "true" if verdict in _TRUE else "false" if verdict in _FALSE else "undetermined"
    result = receipt.get("result")
    result = result if isinstance(result, dict) else {}
    exclusions = result.get("restriction", data.get("exclusions", []))
    restricted = verdict in {"STRUCTURED_TRUE_ON_SMALLER_DOMAIN", "CALCULUS_TRUE_ON_SMALLER_DOMAIN"}
    return {"claim_truth": truth, "verdict": verdict, "scope": receipt.get("scope", data.get("scope")),
            "exclusions": exclusions, "domain_argument_required": restricted}


class ReceiptClient:
    """Use an MCP call_tool coroutine through a privacy policy and a local log."""

    def __init__(self, call_tool: Callable[..., Awaitable], log: CaseLog, *,
                 local: bool = False, competitive: bool = True, allow_remote: bool = False):
        from mathcase.client_privacy import PrivacyTransport
        self._call_tool = PrivacyTransport(call_tool, local=local, competitive=competitive, allow_remote=allow_remote)
        self.log = log

    async def check(self, *, project: str, task: str, claim: str, tool: str,
                    arguments: dict, candidate: bytes | None = None) -> dict:
        project, task, claim = (_text(v, n) for v, n in
                                ((project, "project"), (task, "task"), (claim, "claim")))
        tool = _text(tool, "tool")
        if tool not in {"mathcase_check_math", "mathcase_check_case", "mathcase_check_arithmetic",
                         "mathcase_check_fraction"} or not isinstance(arguments, dict):
            raise ClientRefusal("INVALID_REQUEST", "Use a checking tool and JSON arguments.", "arguments")
        if candidate is not None and not isinstance(candidate, bytes):
            raise ClientRefusal("INVALID_CANDIDATE", "Supply the exact candidate bytes.", "candidate")
        if claim != formal_claim(tool, arguments):
            raise ClientRefusal("CLAIM_CHANGED", "Use the exact formal claim for this request.", "claim")
        request = snapshot({"name": tool, "arguments": arguments})
        response = _structured(await self._call_tool(tool, snapshot(arguments)))
        data = response["data"]
        receipt = data.get("receipt")
        if not isinstance(receipt, dict):
            raise ClientRefusal("RECEIPT_MISSING", "Run a supported checking tool.", "data.receipt")
        # A valid nested receipt cannot rescue a changed outer claim or scope.
        for field in ("case_id", "kind", "problem", "answer", "scope", "limits", "verdict",
                      "receipt_sha256", "canonical_problem", "canonical_answer"):
            if field in data and field in receipt and canonical(data[field]) != canonical(receipt[field]):
                raise ClientRefusal("RECEIPT_REQUEST_MISMATCH",
                                    "Retrieve the original structured response.", field)
        if not _receipt_matches_request(request, receipt, data):
            raise ClientRefusal("RECEIPT_REQUEST_MISMATCH", "Run the original check again.", "receipt")
        # Capture a byte-stable snapshot before any transport can mutate its arguments.
        body = {"schema": "mathcase-client-capture-v1", "claim": claim, "event": uuid4().hex,
                "engine_revision": data.get("engine_revision"), "candidate_sha256": hashlib.sha256(candidate).hexdigest()
                if candidate is not None else None, "request": request, "receipt": receipt,
                "receipt_sha256": digest(receipt), "summary": claim_summary(receipt, data)}
        reference = self.log.capture(project, task, body)
        replay = await self.replay(reference=reference, project=project, task=task, claim=claim)
        return {"reference": reference, **body["summary"], **replay}

    async def replay(self, *, reference: str, project: str, task: str, claim: str,
                     packet: dict | None = None) -> dict:
        capture = self.log.resolve(reference, project, task)
        full_reference = capture["reference"]
        try:
            if claim != capture["claim"]:
                raise ClientRefusal("CLAIM_CHANGED", "Select the original claim or run a new check.", "claim")
            if packet is not None and canonical(packet) != canonical(capture):
                raise ClientRefusal("CAPTURE_MISMATCH", "Retrieve the original local reference and replay it.", "packet")
            if digest(capture["receipt"]) != capture["receipt_sha256"]:
                raise ClientRefusal("CAPTURE_DAMAGED", "Restore the original case log.", "receipt")
            reply = _structured(await self._call_tool("mathcase_replay", {"packet": snapshot(capture["receipt"])}))
            data = reply["data"]
            if data.get("verdict") != "RECEIPT_VERIFIED" or canonical(data.get("receipt")) != canonical(capture["receipt"]):
                raise ClientRefusal("REPLAY_MISMATCH", "Retrieve the original local reference and replay it.", "receipt")
            report = data.get("replay_report")
            report = report if isinstance(report, dict) else {}
            outcome = {"replay_outcome": "match", "recomputed": report.get("recomputed"),
                       "engine_revision": report.get("engine_revision")}
            if capture["engine_revision"] and outcome["engine_revision"] != capture["engine_revision"]:
                raise ClientRefusal("ENGINE_CHANGED", "Run a new check with the current engine.", "engine_revision")
            self.log.event(full_reference, {"kind": "replay", "receipt_sha256": capture["receipt_sha256"],
                                            "capture_sha256": digest(capture), **outcome})
            return outcome
        except ClientRefusal as exc:
            # Preserve the supplied attempt locally. Never print or send it.
            self.log.event(full_reference, {"kind": "rejected", "code": exc.code, "field": exc.field,
                                            "claim": claim, "packet": packet})
            raise

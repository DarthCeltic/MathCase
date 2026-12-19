"""Append-only, hash-chained JSONL ledger.

One JSON object per line, in canonical form:

    {"id", "kind", "meta", "prev", "record", "seq"}

`prev` is the SHA-256 of the previous line's bytes (without its line end), or
64 zeros for the first line. `id` is the digest of {seq, prev, kind, record}.
`meta` is outside `id`, but it is inside the bytes that the next line's `prev`
covers, so changing it in any line but the last breaks the chain. The last
line's `meta` is protected only if the caller remembers `head()`.

The file is only ever opened for append. A damaged file is reported and never
repaired: appends are refused until a person has dealt with it. Writers take an
exclusive lock file; a lock left by a dead process is reported, never removed.

Standard library only.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
import re
import time
from typing import Any, Collection, Iterator, Mapping

from .contract import SCHEMA, DecisionKind, Status, canonical, digest
from . import records as _records

ZERO = "0" * 64
_KIND = re.compile(r"^[a-z][a-z_]*$")
_KEYS = frozenset({"seq", "prev", "kind", "record", "id", "meta"})


class LedgerError(Exception):
    """Base class for ledger faults."""


class LedgerCorrupt(LedgerError):
    """The file does not verify; nothing has been changed."""


class LedgerLocked(LedgerError):
    """Another writer holds the lock, or a stale lock file is present."""


_HEAD = re.compile(r"[0-9a-f]{64}")


def _line_digest(line: bytes) -> str:
    return hashlib.sha256(line).hexdigest()


def _no_constant(name: str) -> Any:
    raise ValueError("non-finite number in ledger: " + name)


def _loads(data: bytes) -> Any:
    return json.loads(data.decode("utf-8"), parse_constant=_no_constant)


def _parse(data: bytes) -> tuple[list[dict[str, Any]], list[str], str]:
    """Return (entries read so far, problems, digest of the last good line)."""
    entries: list[dict[str, Any]] = []
    problems: list[str] = []
    head = ZERO
    if not data:
        return entries, problems, head
    lines = data.split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    else:
        problems.append("the last line is truncated (it has no line end); nothing was repaired")
    complete = len(lines) - (0 if not problems else 1)
    for n, raw in enumerate(lines[:complete]):
        label = f"line {n + 1}"
        try:
            entry = _loads(raw)
        except (ValueError, UnicodeDecodeError):
            problems.append(f"{label} is not valid JSON")
            break
        if not isinstance(entry, dict) or set(entry) != _KEYS:
            problems.append(f"{label} does not have the ledger fields")
            break
        if entry["seq"] != n or isinstance(entry["seq"], bool):
            problems.append(f"{label} has the wrong sequence number")
            break
        if entry["prev"] != head:
            problems.append(f"{label} does not follow the previous line (chain broken)")
            break
        if not isinstance(entry["kind"], str) or not isinstance(entry["record"], dict) \
                or not isinstance(entry["meta"], dict):
            problems.append(f"{label} has fields of the wrong type")
            break
        body = {k: entry[k] for k in ("seq", "prev", "kind", "record")}
        if entry["id"] != digest(body):
            problems.append(f"{label} does not match its own id")
            break
        if canonical(entry) != raw:
            if raw.endswith(b"\r"):
                problems.append(f"{label} ends with a carriage return; a ledger is byte-exact "
                                "and must keep Unix line ends (was it converted?)")
            else:
                problems.append(f"{label} is not in canonical form")
            break
        entries.append(entry)
        head = _line_digest(raw)
    return entries, problems, head


def _pid_alive(pid: int) -> bool:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        handle = kernel.OpenProcess(0x1000, False, pid)  # query limited information
        if not handle:
            return ctypes.get_last_error() == 5          # access denied: it exists
        try:
            code = wintypes.DWORD()
            ok = kernel.GetExitCodeProcess(handle, ctypes.byref(code))
            return bool(ok) and code.value == 259         # still active
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class _View:
    """Read-only view over already verified entries, for record checks."""

    def __init__(self, entries: list[dict[str, Any]]) -> None:
        self._entries = entries

    def entries(self, kind: str | None = None) -> list[dict[str, Any]]:
        return [e for e in self._entries if kind is None or e["kind"] == kind]


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold()))


class FileLedger:
    """Implements the contract's Ledger over one file.

    `allowed_authorities` and `allow_promotion` configure what the ledger will
    take for decision and promotion records. With the defaults, neither is
    accepted: a decision comes from outside the loop.
    """

    def __init__(self, path: str | os.PathLike[str], *,
                 allowed_authorities: Collection[str] | None = None,
                 allow_promotion: bool = False) -> None:
        self.path = os.fspath(path)
        self.lock_path = self.path + ".lock"
        self.allowed_authorities = frozenset(allowed_authorities or ())
        self.allow_promotion = bool(allow_promotion)
        self._depth = 0

    # ---- reading

    def _read(self) -> bytes:
        try:
            with open(self.path, "rb") as handle:
                return handle.read()
        except FileNotFoundError:
            return b""

    def problems(self, expected_head: str | None = None) -> list[str]:
        """Plain sentences describing what is wrong; empty when the chain is intact.

        The chain alone cannot show that lines were cut off the end. Pass the head
        recorded earlier as `expected_head` to catch that.
        """
        if expected_head is not None and not (isinstance(expected_head, str) and _HEAD.fullmatch(expected_head)):
            raise ValueError("expected_head must be 64 lower-case hexadecimal characters")
        _, problems, head = _parse(self._read())
        if not problems and expected_head is not None and head != expected_head:
            problems.append("the ledger head does not match the recorded head; lines may have been "
                            "removed from the end, or added after the head was recorded")
        return problems

    def verify(self, expected_head: str | None = None) -> bool:
        return not self.problems(expected_head)

    def head(self) -> str:
        """Digest of the last line (64 zeros when empty). Remember it to detect later tampering."""
        entries, problems, head = _parse(self._read())
        if problems:
            raise LedgerCorrupt("; ".join(problems))
        return head

    def entries(self, kind: str | None = None) -> list[dict[str, Any]]:
        entries, problems, _ = _parse(self._read())
        if problems:
            raise LedgerCorrupt("; ".join(problems))
        return [copy.deepcopy(e) for e in entries if kind is None or e["kind"] == kind]

    def records(self, kind: str | None = None) -> list[dict[str, Any]]:
        return [e["record"] for e in self.entries(kind)]

    # ---- locking

    def _locked_error(self) -> LedgerLocked:
        try:
            with open(self.lock_path, "rb") as handle:
                pid = _loads(handle.read())["pid"]
            if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError):
            return LedgerLocked("the ledger lock file exists but cannot be read; nothing was changed; "
                                "find out who holds it before deleting " + self.lock_path)
        if _pid_alive(pid):
            return LedgerLocked(f"the ledger is being written by running process {pid}; "
                                "nothing was changed; try again when it has finished")
        return LedgerLocked(f"stale lock: process {pid} left the lock file and is no longer running; "
                            "nothing was changed or removed; check the ledger, then delete "
                            + self.lock_path + " yourself")

    @contextlib.contextmanager
    def exclusive(self) -> Iterator[None]:
        """Hold the writer lock for a block. Re-entrant within this object."""
        if self._depth == 0:
            try:
                fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except (FileExistsError, PermissionError):
                # On Windows a lock file that another process is reading or deleting
                # at this moment refuses the create with a permission error.
                raise self._locked_error() from None
            try:
                os.write(fd, canonical({"pid": os.getpid()}))
            except BaseException:
                os.close(fd)
                self._remove_lock()
                raise
            os.close(fd)
        self._depth += 1
        try:
            yield
        finally:
            self._depth -= 1
            if self._depth == 0:
                self._remove_lock()

    def _remove_lock(self) -> None:
        """Delete the lock file. Another process that is reading it to report who holds
        the lock can keep Windows from deleting it for a moment, so wait and retry."""
        for attempt in range(200):
            try:
                os.remove(self.lock_path)
                return
            except FileNotFoundError:
                return
            except PermissionError:
                if attempt == 199:
                    raise
                time.sleep(0.01)

    # ---- writing

    def append(self, kind: str, record: Mapping[str, Any], meta: Mapping[str, Any] | None = None) -> str:
        if not isinstance(kind, str) or not _KIND.match(kind):
            raise ValueError("kind must be lower-case letters and underscores")
        try:
            clean = _loads(canonical(record))
            clean_meta = _loads(canonical(meta or {}))
        except (TypeError, ValueError) as exc:
            raise ValueError("record and meta must be plain finite JSON data: " + str(exc)) from None
        if not isinstance(clean, dict) or not isinstance(clean_meta, dict):
            raise ValueError("record and meta must be mappings")
        with self.exclusive():
            entries, problems, head = _parse(self._read())
            if problems:
                raise LedgerCorrupt("refusing to append to a damaged ledger: " + "; ".join(problems))
            if kind in _records.SHAPES:
                _records.check_record(kind, clean, _View(entries),
                                      allowed_authorities=self.allowed_authorities,
                                      allow_promotion=self.allow_promotion)
            body = {"seq": len(entries), "prev": head, "kind": kind, "record": clean}
            entry_id = digest(body)
            line = canonical({**body, "id": entry_id, "meta": clean_meta})
            with open(self.path, "ab") as handle:
                handle.write(line + b"\n")
                handle.flush()
                os.fsync(handle.fileno())
            return entry_id

    # ---- queries

    def verified_neighbours(self, problem_id: str, text: str, k: int = 2) -> list[dict[str, Any]]:
        """Up to k earlier candidates of this problem whose latest decision is ACCEPT.

        Ranked by the number of tokens shared with `text`, then by ledger order.
        Candidates without an accepting latest decision are never returned.
        """
        if k <= 0:
            return []
        entries = self.entries()
        latest: dict[str, dict[str, Any]] = {}
        for e in entries:
            if e["kind"] == "decision":
                latest[e["record"]["candidate_id"]] = e
        want = _tokens(text)
        ranked: list[tuple[int, int, dict[str, Any]]] = []
        seen: set[str] = set()
        for e in entries:
            rec = e["record"]
            if e["kind"] != "candidate" or rec["problem_id"] != problem_id or rec["candidate_id"] in seen:
                continue
            decision = latest.get(rec["candidate_id"])
            if decision is None or decision["seq"] < e["seq"] \
                    or decision["record"]["decision_kind"] != DecisionKind.ACCEPT.value:
                continue
            seen.add(rec["candidate_id"])
            ranked.append((-len(want & _tokens(rec["body"])), e["seq"], rec))
        ranked.sort(key=lambda item: (item[0], item[1]))
        return [item[2] for item in ranked[:k]]

    def gap_report(self, problem_ids: Collection[str] | None = None) -> dict[str, Any]:
        """Per problem, every claim and candidate under exactly one status.

        A candidate is PROVED only through an accepting latest decision; a
        passing evaluation alone is CANDIDATE. Plain JSON data, deterministic.
        """
        entries = self.entries()
        wanted = None if problem_ids is None else set(problem_ids)
        cand_problem: dict[str, str] = {}
        for e in entries:
            if e["kind"] == "candidate":
                cand_problem.setdefault(e["record"]["candidate_id"], e["record"]["problem_id"])
        report: dict[str, dict[str, Any]] = {}

        def slot(pid: str) -> dict[str, Any] | None:
            if wanted is not None and pid not in wanted:
                return None
            return report.setdefault(pid, {"claims": [], "candidates": [], "counts": {}})

        for pid in sorted(wanted or ()):
            slot(pid)
        done: set[str] = set()
        for e in entries:
            rec = e["record"]
            if e["kind"] == "claim":
                target = slot(rec["problem_id"])
                if target is not None:
                    target["claims"].append({
                        "id": e["id"], "status": rec["status"], "statement": rec["statement"],
                        "evidence": [x for x in (rec["evidence_digest"], rec["decision_id"]) if x]})
            elif e["kind"] == "candidate" and rec["candidate_id"] not in done:
                done.add(rec["candidate_id"])
                target = slot(rec["problem_id"])
                if target is None:
                    continue
                cid = rec["candidate_id"]
                evals = [x for x in entries if x["kind"] == "evaluation_result"
                         and x["record"]["candidate_id"] == cid]
                critics = [x for x in entries if x["kind"] == "critic_report"
                           and x["record"]["candidate_id"] == cid]
                decisions = [x for x in entries if x["kind"] == "decision"
                             and x["record"]["candidate_id"] == cid]
                latest = decisions[-1] if decisions else None
                if latest is not None and latest["record"]["decision_kind"] == DecisionKind.ACCEPT.value:
                    status = Status.PROVED
                elif latest is not None and latest["record"]["decision_kind"] == DecisionKind.REJECT.value:
                    status = Status.OPEN
                elif not evals:
                    status = Status.UNCHECKED
                else:
                    outcome = evals[-1]["record"]["outcome"]
                    if outcome == "blocked_environment":
                        status = Status.BLOCKED
                    elif outcome == "pass_candidate" and not any(c["record"]["refuted"] for c in critics):
                        status = Status.CANDIDATE
                    elif outcome in ("fail", "invalid", "unproved_negative") \
                            or any(c["record"]["refuted"] for c in critics):
                        status = Status.OPEN
                    else:
                        status = Status.UNCHECKED
                target["candidates"].append({
                    "candidate_id": cid, "status": status.value,
                    "evidence": [x["id"] for x in evals + critics + decisions]})
        for pid in sorted(report):
            counts: dict[str, int] = {}
            for item in report[pid]["claims"] + report[pid]["candidates"]:
                counts[item["status"]] = counts.get(item["status"], 0) + 1
            report[pid]["counts"] = counts
        return {"schema": SCHEMA, "problems": {pid: report[pid] for pid in sorted(report)}}

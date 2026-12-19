"""Deterministic proposal sources and bounded population sampling."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

from .contract import MAX_SAMPLES_PER_ROUND, Proposal, digest


def _cost(value: float) -> float:
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError("cost must be finite and nonnegative")
    return value


class ScriptedProposer:
    cost_per_call = 0.0

    def __init__(self, proposer_id, script, cost_tier=0):
        self.proposer_id = proposer_id
        self.cost_tier = cost_tier
        self._script = script if callable(script) else tuple(script)
        self._index = 0

    def fresh(self):
        return ScriptedProposer(self.proposer_id, self._script, self.cost_tier)

    def propose(self, brief, temperature, seed, round):
        if callable(self._script):
            try:
                text = self._script(round, seed)
            except Exception as exc:
                return Proposal(self.proposer_id, round, temperature, seed,
                                error=type(exc).__name__)
        else:
            if self._index >= len(self._script):
                return Proposal(self.proposer_id, round, temperature, seed,
                                error="script exhausted")
            text = self._script[self._index]
            self._index += 1
        if not isinstance(text, str):
            return Proposal(self.proposer_id, round, temperature, seed,
                            error="TypeError")
        return Proposal(self.proposer_id, round, temperature, seed, text=text)


_PROPOSAL_FILE = re.compile(r"(\d+)-(\d+)\.proposal\.txt")
_MAX_NAMED_LATE = 3


class InboxProposer:
    """Reads one proposal file per slot, `<round>-<seed>.proposal.txt`, from a folder.

    When a slot is served the proposer records what it found in `<round>-<seed>.served`: that no
    proposal file existed, or the SHA-256 of the one it read. A proposal file for a round that is
    already closed (an earlier round of this run) that was not read as it now stands, whether it
    appeared after its slot was served, was never served, or changed since, is not used and not
    ignored: the next slot reports it as an error that names the files (at most three), and
    `late_files()` lists all of them."""

    cost_per_call = 0.0

    def __init__(self, proposer_id, inbox_dir, cost_tier):
        self.proposer_id = proposer_id
        self.cost_tier = cost_tier
        self.inbox_dir = Path(inbox_dir)
        self._reported = set()

    def late_files(self, round=None):
        """Names of proposal files that arrived or changed after their round was served."""
        late = []
        if not self.inbox_dir.is_dir():
            return late
        for path in sorted(self.inbox_dir.glob("*.proposal.txt"), key=lambda p: p.name):
            match = _PROPOSAL_FILE.fullmatch(path.name)
            if match is None or (round is not None and int(match.group(1)) >= round):
                continue
            marker = self.inbox_dir / f"{match.group(1)}-{match.group(2)}.served"
            try:
                actual = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                continue
            try:
                served = json.loads(marker.read_text(encoding="utf-8"))
                found = served["found"]
                recorded = served.get("sha256")
            except FileNotFoundError:
                if round is not None:
                    late.append(path.name)
                continue
            except (OSError, ValueError, KeyError, TypeError):
                late.append(path.name)
                continue
            if not found or recorded != actual:
                late.append(path.name)
        return late

    def _mark(self, stem, data):
        record = {"found": data is not None}
        if data is not None:
            record["sha256"] = hashlib.sha256(data).hexdigest()
        (self.inbox_dir / f"{stem}.served").write_text(
            json.dumps(record, sort_keys=True) + "\n", encoding="utf-8", newline="\n")

    def propose(self, brief, temperature, seed, round):
        try:
            self.inbox_dir.mkdir(parents=True, exist_ok=True)
            fresh = [name for name in self.late_files(round) if name not in self._reported]
            if fresh:
                self._reported.update(fresh)
                named = ", ".join(fresh[:_MAX_NAMED_LATE])
                more = f" and {len(fresh) - _MAX_NAMED_LATE} more" if len(fresh) > _MAX_NAMED_LATE else ""
                return Proposal(self.proposer_id, round, temperature, seed,
                                error=f"proposal file for a closed round: {named}{more}")
            stem = f"{round}-{seed}"
            (self.inbox_dir / f"{stem}.brief.md").write_text(
                brief, encoding="utf-8", newline="\n")
            try:
                data = (self.inbox_dir / f"{stem}.proposal.txt").read_bytes()
            except FileNotFoundError:
                self._mark(stem, None)
                return Proposal(self.proposer_id, round, temperature, seed,
                                error="no proposal")
            self._mark(stem, data)
            text = data.decode("utf-8")
            return Proposal(self.proposer_id, round, temperature, seed, text=text)
        except (OSError, UnicodeError) as exc:
            return Proposal(self.proposer_id, round, temperature, seed,
                            error=type(exc).__name__)


class CallableProposer:
    def __init__(self, proposer_id, fn, cost_tier, cost_per_call):
        self.proposer_id = proposer_id
        self.fn = fn
        self.cost_tier = cost_tier
        self.cost_per_call = _cost(cost_per_call)

    def propose(self, brief, temperature, seed, round):
        try:
            text = self.fn(brief, temperature, seed)
            if not isinstance(text, str):
                raise TypeError()
        except Exception as exc:
            return Proposal(self.proposer_id, round, temperature, seed,
                            error=type(exc).__name__, cost_units=self.cost_per_call)
        return Proposal(self.proposer_id, round, temperature, seed, text=text,
                        cost_units=self.cost_per_call)


def temperatures(k, floor=0.0, ceil=1.0, hot_only=False):
    if not isinstance(k, int) or k < 0:
        raise ValueError("k must be a nonnegative integer")
    if not math.isfinite(floor) or not math.isfinite(ceil) or floor > ceil:
        raise ValueError("invalid temperature range")
    if hot_only:
        floor = (floor + ceil) / 2
    if k == 0:
        return []
    if k == 1:
        return [float(floor)]
    return [float(floor + (ceil - floor) * i / (k - 1)) for i in range(k)]


class ProposalBatch(list):
    """Usable proposals, plus accounting for every attempted call."""

    def __init__(self):
        super().__init__()
        self.attempts = []
        self.duplicates = 0
        self.calls = 0


def _call(proposer, brief, temperature, seed, round):
    try:
        proposal = proposer.propose(brief, temperature, seed, round)
        if not isinstance(proposal, Proposal):
            raise TypeError()
        return proposal
    except Exception as exc:
        bound = getattr(proposer, "cost_per_call", None)
        charge = 0.0 if bound is None else _cost(bound)
        return Proposal(proposer.proposer_id, round, temperature, seed,
                        error=type(exc).__name__, cost_units=charge)


def _samples(proposers, brief, k, round, seen_digests, hot_only=False):
    if not isinstance(k, int) or k < 0:
        raise ValueError("k must be a nonnegative integer")
    proposers = tuple(proposers)
    if not proposers:
        return
    known = set(seen_digests)
    k = min(k, MAX_SAMPLES_PER_ROUND)
    for i, temperature in enumerate(temperatures(k, hot_only=hot_only)):
        proposer = proposers[i % len(proposers)]
        seed = round * MAX_SAMPLES_PER_ROUND + i
        proposal = _call(proposer, brief, temperature, seed, round)
        if proposal.error or not proposal.text:
            yield proposal, "error", None
            continue
        key = digest(proposal.text)
        if key in known:
            yield proposal, "duplicate", None
            continue
        known.add(key)
        yield proposal, "new", key


def sample_round(proposers, brief, k, round, seen_digests, hot_only=False):
    batch = ProposalBatch()
    new = set()
    for proposal, state, key in _samples(proposers, brief, k, round, seen_digests, hot_only):
        batch.calls += 1
        batch.attempts.append((proposal, state))
        if state == "duplicate":
            batch.duplicates += 1
        else:
            batch.append(proposal)
        if key is not None:
            new.add(key)
    return batch, new


def probe_sampler(proposer):
    replies = []
    for temperature in (0.0, 1.0):
        for seed in (0, 1):
            proposal = _call(proposer, "Return one short response.", temperature, seed, 0)
            if not proposal.error and proposal.text:
                replies.append(proposal.text)
    return len(set(replies)) > 1


class Ladder:
    """A stable ordering of proposer groups by their declared cost tier."""

    def __init__(self, tiers):
        flat = []
        for item in tiers:
            if hasattr(item, "proposer_id"):
                flat.append(item)
            else:
                flat.extend(item)
        groups = {}
        ids = set()
        for proposer in flat:
            if proposer.proposer_id in ids:
                raise ValueError("duplicate proposer id")
            ids.add(proposer.proposer_id)
            groups.setdefault(proposer.cost_tier, []).append(proposer)
        self._tiers = tuple((tier, tuple(groups[tier])) for tier in sorted(groups))
        self._index = 0
        self.history = []

    @property
    def current(self):
        return self._tiers[self._index][1] if self._tiers else ()

    @property
    def tier(self):
        return self._tiers[self._index][0] if self._tiers else None

    def escalate(self, reason="no_score"):
        if reason not in ("no_score", "plateau"):
            raise ValueError("unsupported escalation reason")
        if self._index + 1 >= len(self._tiers):
            return False
        old = self.tier
        self._index += 1
        self.history.append({"from": old, "to": self.tier, "reason": reason})
        return True

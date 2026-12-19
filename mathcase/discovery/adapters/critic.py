"""The Go falsifier (`mathcase falsify-local`) as a critic.

The critic asks the command to look for a counterexample to a candidate. Finding a
kernel-checked counterexample refutes the candidate. Finding none within the bounds
does not show the claim is true, and the report says so. When the command cannot give a
usable answer the critic raises, which the loop records as "critic unavailable" and
treats as a refutation, so nothing is promoted on a missing check.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Mapping, Sequence

from ..contract import Candidate, CriticReport, Verdict, canonical, digest

Runner = Callable[[Sequence[str], float], "tuple[int, bytes, bytes]"]
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class CriticUnavailable(RuntimeError):
    """The falsifier did not give a usable answer."""


def run_command(args: Sequence[str], timeout: float) -> "tuple[int, bytes, bytes]":
    done = subprocess.run(list(args), stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=timeout, creationflags=NO_WINDOW, check=False)
    return done.returncode, done.stdout, done.stderr


class FalsifyLocalCritic:
    def __init__(self, critic_id: str, command: Sequence[str],
                 proposal_for: Callable[[Candidate], Mapping[str, object]],
                 extra_args: Sequence[str] = (), timeout: float = 900.0,
                 runner: Runner = run_command) -> None:
        self.critic_id = critic_id
        self._command = tuple(command)
        self._proposal_for = proposal_for
        self._extra = tuple(extra_args)
        self._timeout = float(timeout)
        self._runner = runner

    def attack(self, candidate: Candidate, verdict: Verdict) -> CriticReport:
        with tempfile.TemporaryDirectory(prefix="mathcase-falsify-") as folder:
            path = Path(folder) / "proposal.json"
            path.write_bytes(canonical(dict(self._proposal_for(candidate))))
            args = [*self._command, "falsify-local", "--proposal", str(path), *self._extra]
            try:
                _, stdout, _ = self._runner(args, self._timeout)
            except (OSError, subprocess.SubprocessError) as exc:
                raise CriticUnavailable(type(exc).__name__) from None
        try:
            data = json.loads(stdout.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise CriticUnavailable("unreadable result") from None
        if not isinstance(data, dict):
            raise CriticUnavailable("unreadable result")
        evidence = {"falsify_result": digest(stdout)}
        status = data.get("status")
        checked = data.get("counterexample_verification")
        if status == "COUNTEREXAMPLE_PROVED" and data.get("counterexample_found") is True:
            ok = isinstance(checked, dict) and checked.get("kernel_passed") is True \
                and checked.get("axioms_passed") is True
            note = ("A counterexample was found and its kernel check passed."
                    if ok else "A counterexample was reported but its kernel check is not confirmed.")
            return CriticReport(self.critic_id, candidate.id, True, (note,), evidence)
        if status in ("NO_COUNTEREXAMPLE_FOUND", "SEARCH_BOUNDED"):
            return CriticReport(self.critic_id, candidate.id, False,
                                ("No counterexample was found within the search bounds; "
                                 "this does not show the claim is true.",), evidence)
        raise CriticUnavailable(str(status)[:60])

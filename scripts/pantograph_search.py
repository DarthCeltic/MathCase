"""Run a bounded local tactic search through the pinned Pantograph bridge."""

from __future__ import annotations

import asyncio
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import textwrap
import time

from pantograph.expr import Goal, GoalState, Site
from pantograph.message import ServerError, TacticFailure
from pantograph.server import Server
from pantograph.utils import get_event_loop as get_pantograph_event_loop

if __package__:
    from .local_runtime_identity import capture_runtime_identity
    from .lean_toolchain import LEAN_VERSION_PROBE_TIMEOUT_SECONDS, resolve_lean_bin_dir
else:
    from local_runtime_identity import capture_runtime_identity
    from lean_toolchain import LEAN_VERSION_PROBE_TIMEOUT_SECONDS, resolve_lean_bin_dir


ENGINE = "pantograph-local-bfs-v2"
MAX_REQUEST_BYTES = 128 * 1024
MAX_STATEMENT_CHARS = 64 * 1024
MAX_IMPORTS = 64
MAX_NODES = 128
MAX_DEPTH = 6
MAX_GOALS_PER_STATE = 16
MAX_CONTEXT_SPLITS_PER_GOAL = 4
LEAN_ENVIRONMENT_TIMEOUT_SECONDS = 25
INITIAL_GOAL_TIMEOUT_SECONDS = 25
SEARCH_TIMEOUT_SECONDS = 25
SERVER_TIMEOUT_SECONDS = 4
SERVER_STARTUP_TIMEOUT_SECONDS = 480
SERVER_SHUTDOWN_GRACE_SECONDS = 2
SERVER_SHUTDOWN_KILL_WAIT_SECONDS = 2
PYTHON_CLEANUP_GRACE_SECONDS = SERVER_SHUTDOWN_GRACE_SECONDS + SERVER_SHUTDOWN_KILL_WAIT_SECONDS
RUNTIME_IDENTITY_CAPTURE_SECONDS = 10
MAX_ENV_OUTPUT_BYTES = 256 * 1024
MAX_DIAGNOSTIC_EVENTS = 96
MIN_DIAGNOSTIC_EVENTS = 5
RESERVED_TERMINAL_EVENTS = 1
RESERVED_TEARDOWN_EVENTS = 2
RESERVED_TRUNCATION_EVENTS = 1
MAX_DIAGNOSTIC_DETAIL_CHARS = 240
MAX_NAT_INDUCTION_CANDIDATES = 3
TACTICS = (
    "assumption",
    "rfl",
    "simp",
    "simp_all",
    "intro",
    "intros",
    "decide",
    "trivial",
    # Lean's bounded library-search tactic can close goals using declarations
    # already imported by the exact request, without a caller-supplied hint.
    "exact?",
    "contradiction",
    "constructor",
    "left",
    "right",
)
_RUNTIME_IDENTITY: dict[str, object] | None = None
LOCAL_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_']*$")
LEAN_DECLARATION_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
ORDER_PATTERN = re.compile(r"(?:≤|≥|<|>)")
NAT_INT_CONTEXT_PATTERN = re.compile(r"\b(?:Nat|Int)\b|[ℕℤ]")
REAL_CONTEXT_PATTERN = re.compile(r"\b(?:Rat|Real)\b|[ℚℝ]")
POLYNOMIAL_PATTERN = re.compile(r"[+*^]|\s-\s")
NUMERAL_PATTERN = re.compile(r"\b[0-9]+\b")
CONSTRUCTOR_PATTERN = re.compile(r"(?:∧|∃|\b(?:And|Exists|Prod)\b)")
DISJUNCTION_PATTERN = re.compile(r"(?:∨|\bOr\b)")
DECOMPOSABLE_PATTERN = re.compile(r"(?:∧|∨|∃|\b(?:And|Or|Exists|Sum|Option)\b)")
IMPORT_PATTERN = re.compile(r"^[A-Z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*$")
EXISTS_BINDER_PATTERN = re.compile(
    r"^∃\s*([A-Za-z_][A-Za-z0-9_']*)(?:\s*:\s*[A-Za-z_][A-Za-z0-9_'.]*)?\s*,\s*(.+)$"
)
NAMED_FORALL_BINDER_PATTERN = re.compile(
    r"^(?:∀|forall)\s*(?:\(\s*([A-Za-z_][A-Za-z0-9_']*)\s*:\s*[^)]*\)|"
    r"([A-Za-z_][A-Za-z0-9_']*)\s*:\s*[^,]+),\s*(.+)$"
)
EVEN_WITNESS_TARGET_PATTERN = re.compile(
    r"^∃\s*([A-Za-z_][A-Za-z0-9_']*)(?:\s*:\s*(?:Nat|Int))?\s*,\s*"
    r"([A-Za-z_][A-Za-z0-9_']*)\s*\+\s*([A-Za-z_][A-Za-z0-9_']*)\s*=\s*2\s*\*\s*([A-Za-z_][A-Za-z0-9_']*)$"
)
EVEN_VALUE_PATTERN = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_']*)\s*=\s*2\s*\*\s*([A-Za-z_][A-Za-z0-9_']*)$"
)
EVEN_SQUARE_STATEMENT_PATTERN = re.compile(
    r"^(?:∀|forall)\s+n\s*:\s*(Int|Nat)\s*,\s*∃\s+k\s*:\s*(Int|Nat)\s*,\s*"
    r"n\s*=\s*2\s*\*\s*k\s*→\s*∃\s+m\s*:\s*(Int|Nat)\s*,\s*"
    r"n\s*\^\s*2\s*=\s*2\s*\*\s*m$"
)
ODD_INTEGER_WITNESS_TARGET_PATTERN = re.compile(
    r"^∃\s*([A-Za-z_][A-Za-z0-9_']*)(?:\s*:\s*Int)?\s*,\s*"
    r"([A-Za-z_][A-Za-z0-9_']*)\s*=\s*2\s*\*\s*([A-Za-z_][A-Za-z0-9_']*)\s*\+\s*1$"
)


def sanitize_diagnostic_detail(error: BaseException, *, statement: str = "", project_root: Path | None = None) -> str:
    detail = str(error)
    if statement:
        detail = detail.replace(statement, "<statement>")
    if project_root is not None:
        detail = detail.replace(str(project_root), "<lean-project>")
    try:
        home = str(Path.home())
    except OSError:
        home = ""
    if home:
        detail = detail.replace(home, "<home>")
    detail = re.sub(r"(?i)\b[A-Z]:[\\/][^\s\"']+", "<path>", detail)
    detail = re.sub(r"(?<![\w.])/(?:[^/\s]+/)*[^/\s,;)}\]]*", "<path>", detail)
    detail = re.sub(r"(?i)\b(api[_-]?key|token|password|secret)\s*[:=]\s*[^\s,;]+", r"\1=<redacted>", detail)
    printable = "".join(character for character in detail if character.isprintable())
    cleaned = " ".join(printable.split())
    if len(cleaned) > MAX_DIAGNOSTIC_DETAIL_CHARS:
        cleaned = cleaned[: MAX_DIAGNOSTIC_DETAIL_CHARS - 1] + "…"
    return cleaned


class PhaseDiagnostics:
    """Emit bounded, request-bound phase events to stderr for process receipts."""

    def __init__(self, request_sha256: str, *, stream=None, clock=None, max_events: int = MAX_DIAGNOSTIC_EVENTS):
        self.request_sha256 = request_sha256
        self.stream = sys.stderr if stream is None else stream
        self.clock = time.monotonic if clock is None else clock
        self.started_at = self.clock()
        self.max_events = max(MIN_DIAGNOSTIC_EVENTS, min(int(max_events), MAX_DIAGNOSTIC_EVENTS))
        self.regular_event_limit = self.max_events - (
            RESERVED_TERMINAL_EVENTS + RESERVED_TEARDOWN_EVENTS + RESERVED_TRUNCATION_EVENTS
        )
        self.events_written = 0
        self.regular_events_written = 0
        self.terminal_events_written = 0
        self.teardown_events_written = 0
        self.truncation_written = False
        self.last_failed_phase = ""
        self.statement = ""
        self.project_root: Path | None = None
        self.disabled = False

    def set_redactions(self, *, statement: str = "", project_root: Path | None = None) -> None:
        self.statement = statement
        self.project_root = project_root

    def _emit_record(self, record: dict[str, object]) -> None:
        if self.events_written >= self.max_events:
            return
        try:
            self.stream.write(json.dumps(record, ensure_ascii=True, separators=(",", ":")) + "\n")
            self.stream.flush()
            self.events_written += 1
        except (OSError, ValueError):
            self.disabled = True

    def _write(self, record: dict[str, object], *, priority: str = "regular") -> None:
        if self.disabled:
            return
        if priority == "terminal":
            if self.terminal_events_written >= RESERVED_TERMINAL_EVENTS:
                return
            self.terminal_events_written += 1
            self._emit_record(record)
            return
        if priority == "teardown":
            if self.teardown_events_written >= RESERVED_TEARDOWN_EVENTS:
                return
            self.teardown_events_written += 1
            self._emit_record(record)
            return
        if self.regular_events_written < self.regular_event_limit:
            self.regular_events_written += 1
            self._emit_record(record)
            return
        if self.truncation_written:
            return
        self.truncation_written = True
        self._emit_record({
            "schema_version": "mathcase-pantograph-phase-trace-v1",
            "request_sha256": self.request_sha256,
            "elapsed_since_start_ms": round(max(0.0, (self.clock() - self.started_at) * 1000), 3),
            "phase": "diagnostics",
            "event": "truncated",
            "reason": "event_limit",
            "max_events": self.max_events,
        })

    def event(self, phase: str, event: str, **details: object) -> None:
        now = self.clock()
        record = {
            "schema_version": "mathcase-pantograph-phase-trace-v1",
            "request_sha256": self.request_sha256,
            "elapsed_since_start_ms": round(max(0.0, (now - self.started_at) * 1000), 3),
            "phase": phase,
            "event": event,
            **details,
        }
        if phase == "pantograph_server_teardown":
            self._write(record, priority="teardown")
        elif event in {"failed", "expired", "refused", "cancelled"} or (
            phase == "bridge_error" and event == "emitted"
        ):
            self._write(record, priority="terminal")
        else:
            self._write(record)
        if event == "failed":
            self.last_failed_phase = phase

    def start(self, phase: str, **details: object) -> tuple[str, float, dict[str, object]]:
        started = self.clock()
        self.event(phase, "started", **details)
        return phase, started, details

    def finish(
        self,
        token: tuple[str, float, dict[str, object]],
        event: str = "completed",
        *,
        error: BaseException | None = None,
        **details: object,
    ) -> None:
        phase, started, original_details = token
        record = {
            **original_details,
            **details,
            "phase_elapsed_ms": round(max(0.0, (self.clock() - started) * 1000), 3),
        }
        if error is not None:
            record["exception_class"] = type(error).__name__
            record["exception_detail"] = sanitize_diagnostic_detail(
                error, statement=self.statement, project_root=self.project_root
            )
        self.event(phase, event, **record)

    @contextmanager
    def phase(self, phase: str, **details: object):
        token = self.start(phase, **details)
        try:
            yield
        except BaseException as error:
            self.finish(token, "failed", error=error)
            raise
        else:
            self.finish(token)


@contextmanager
def measured_context_manager(factory, diagnostics: PhaseDiagnostics, phase: str):
    """Measure context-manager construction/entry and exit without changing its semantics."""
    with diagnostics.phase(f"{phase}_startup"):
        context_manager = factory()
        value = context_manager.__enter__()
    try:
        yield value
    except BaseException:
        exception = sys.exc_info()
        with diagnostics.phase(f"{phase}_teardown"):
            suppressed = context_manager.__exit__(*exception)
        if not suppressed:
            raise
    else:
        with diagnostics.phase(f"{phase}_teardown"):
            context_manager.__exit__(None, None, None)


def wait_for_pantograph_process_exit(process) -> None:
    """Wait for Pantograph's child on the same loop used by its sync adapter."""
    if process is None or process.returncode is not None:
        return
    loop = get_pantograph_event_loop()
    if loop.is_running():
        raise RuntimeError("cannot synchronously wait for Pantograph child while its event loop is running")
    try:
        loop.run_until_complete(
            asyncio.wait_for(process.wait(), timeout=SERVER_SHUTDOWN_GRACE_SECONDS)
        )
    except asyncio.TimeoutError:
        process.kill()
        loop.run_until_complete(
            asyncio.wait_for(process.wait(), timeout=SERVER_SHUTDOWN_KILL_WAIT_SECONDS)
        )
    if process.returncode is None:
        raise RuntimeError("Pantograph child exit was not confirmed after cleanup")


def start_pantograph_server(server_factory, diagnostics: PhaseDiagnostics, **kwargs):
    """Start Pantograph under one deadline for spawn, ready, and option ack."""
    requested_options = kwargs.pop("options", None) or {}
    startup_timeout = float(kwargs.get("timeout", SERVER_STARTUP_TIMEOUT_SECONDS))
    startup_deadline = time.monotonic() + startup_timeout
    kwargs["options"] = {}
    server = server_factory(**kwargs, _sync_init=False)
    process = None
    try:
        loop = get_pantograph_event_loop()

        async def startup_handshake():
            nonlocal process
            remaining = startup_deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Pantograph startup deadline expired before launch")
            server.timeout = remaining
            await server.restart_async()
            process = getattr(server, "proc", None)
            if requested_options:
                remaining = startup_deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Pantograph startup deadline expired before options acknowledgement")
                server.timeout = remaining
                acknowledgement = await server.run_async("options.set", requested_options)
                if acknowledgement != {}:
                    raise RuntimeError("Pantograph rejected or malformed its startup options acknowledgement")

        remaining = startup_deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Pantograph startup deadline expired before launch")
        loop.run_until_complete(asyncio.wait_for(startup_handshake(), timeout=remaining))
        server.timeout = SERVER_TIMEOUT_SECONDS
    except BaseException as startup_error:
        try:
            process = process or getattr(server, "proc", None)
            with diagnostics.phase("pantograph_server_teardown"):
                server._close()
                wait_for_pantograph_process_exit(process)
        except BaseException as cleanup_error:
            if hasattr(startup_error, "add_note"):
                startup_error.add_note(
                    "Pantograph cleanup after startup failure also failed: "
                    + sanitize_diagnostic_detail(cleanup_error)
                )
        raise
    return server


def metrics(nodes: int, attempts: int, depth: int, reason: str) -> dict[str, object]:
    return {
        "engine": ENGINE,
        "nodes_expanded": nodes,
        "tactic_attempts": attempts,
        "max_depth": depth,
        "stop_reason": reason,
    }


def emit(status: str, search_metrics: dict[str, object], **extra: object) -> int:
    result = {"status": status, "metrics": search_metrics, **extra}
    if _RUNTIME_IDENTITY is not None:
        result["runtime_identity"] = _RUNTIME_IDENTITY
    print(json.dumps(result, separators=(",", ":")), flush=True)
    return 0


def goal_signature(state: GoalState) -> tuple[str, ...]:
    return tuple(str(goal) for goal in state.goals)


@dataclass(frozen=True)
class ProofBlock:
    """Tactics applied sequentially to one Lean goal."""

    actions: tuple[ProofAction, ...] = ()


@dataclass(frozen=True)
class ProofAction:
    """One tactic and, when it branches, one proof block per generated goal."""

    tactic: str
    branches: tuple[ProofBlock, ...] | None = None


def _proof_block_at(root: ProofBlock, path: tuple[tuple[int, int], ...]) -> ProofBlock:
    block = root
    for action_index, branch_index in path:
        branches = block.actions[action_index].branches
        if branches is None:
            raise ValueError("proof path refers to an action without branches")
        block = branches[branch_index]
    return block


def _append_proof_action(
    root: ProofBlock,
    path: tuple[tuple[int, int], ...],
    action: ProofAction,
) -> ProofBlock:
    if not path:
        return ProofBlock(root.actions + (action,))

    action_index, branch_index = path[0]
    parent_action = root.actions[action_index]
    if parent_action.branches is None:
        raise ValueError("proof path refers to an action without branches")
    branches = list(parent_action.branches)
    branches[branch_index] = _append_proof_action(branches[branch_index], path[1:], action)
    updated_action = ProofAction(parent_action.tactic, tuple(branches))
    actions = root.actions[:action_index] + (updated_action,) + root.actions[action_index + 1 :]
    return ProofBlock(actions)


def format_proof(block: ProofBlock) -> str:
    """Render the searched proof tree with Lean indentation and goal bullets."""
    lines = ["by"]

    def render(current: ProofBlock, indent: int) -> None:
        prefix = " " * indent
        for action in current.actions:
            tactic_lines = textwrap.indent(action.tactic, prefix, lambda line: True)
            lines.extend(tactic_lines.splitlines())
            if action.branches is not None:
                for branch in action.branches:
                    lines.append(prefix + "·")
                    render(branch, indent + 2)

    render(block, 2)
    return "\n".join(lines)


def _compact_expression(expression: str) -> str:
    return re.sub(r"\s+", " ", expression).strip()


def _fresh_local_name(preferred: str, used: set[str]) -> str:
    base = preferred if LOCAL_NAME_PATTERN.fullmatch(preferred) else "witness"
    candidate = base
    suffix = 0
    while candidate in used:
        suffix += 1
        candidate = f"{base}_{suffix}"
    used.add(candidate)
    return candidate


def _rename_inaccessible_locals_tactic(goal: Goal) -> str | None:
    """Give Pantograph's inaccessible pretty names stable Lean identifiers."""
    inaccessible = [
        variable.name
        for variable in goal.variables
        if isinstance(variable.name, str) and not LOCAL_NAME_PATTERN.fullmatch(variable.name)
    ]
    if not inaccessible:
        return None
    used = {
        variable.name
        for variable in goal.variables
        if isinstance(variable.name, str) and LOCAL_NAME_PATTERN.fullmatch(variable.name)
    }
    names: list[str] = []
    for index, inaccessible_name in enumerate(inaccessible, start=1):
        match = re.match(r"[A-Za-z_][A-Za-z0-9_']*", inaccessible_name)
        preferred = match.group(0) if match is not None else f"h{index}"
        names.append(_fresh_local_name(preferred, used))
    return "rename_i " + " ".join(names)


def _named_intros_tactic(goal: Goal) -> str | None:
    """Name a target's leading quantified variables and implication premises."""
    remaining = _compact_expression(goal.target)
    used: set[str] = set()
    names: list[str] = []
    while True:
        quantified = NAMED_FORALL_BINDER_PATTERN.fullmatch(remaining)
        if quantified is not None:
            preferred = quantified.group(1) or quantified.group(2)
            names.append(_fresh_local_name(preferred, used))
            remaining = quantified.group(3)
            continue

        depth = 0
        arrow_index = -1
        for index, character in enumerate(remaining):
            if character in "([{":
                depth += 1
            elif character in ")]}" and depth:
                depth -= 1
            elif character == "→" and depth == 0:
                arrow_index = index
                break
        if arrow_index < 0:
            break
        names.append(_fresh_local_name("h", used))
        remaining = remaining[arrow_index + 1 :].strip()

    if not names:
        return None
    return "intros " + " ".join(names)


def _existential_split_tactics(goal: Goal) -> tuple[str, ...]:
    """Build bounded rcases candidates for one-witness existential hypotheses."""
    variables = goal.variables
    used = {
        variable.name
        for variable in variables
        if isinstance(variable.name, str) and LOCAL_NAME_PATTERN.fullmatch(variable.name)
    }
    candidates: list[str] = []
    for variable in variables:
        name = variable.name
        if not isinstance(name, str) or not LOCAL_NAME_PATTERN.fullmatch(name):
            continue
        match = EXISTS_BINDER_PATTERN.fullmatch(_compact_expression(variable.t))
        if match is None:
            continue
        witness = _fresh_local_name(match.group(1), used)
        fact = _fresh_local_name(f"h_{name}", used)
        candidates.append(f"rcases {name} with ⟨{witness}, {fact}⟩")
        if len(candidates) >= MAX_CONTEXT_SPLITS_PER_GOAL:
            break
    return tuple(candidates)


def _disjunction_split_tactics(goal: Goal) -> tuple[str, ...]:
    """Build bounded rcases candidates for disjunctive local hypotheses."""
    variables = goal.variables
    used = {
        variable.name
        for variable in variables
        if isinstance(variable.name, str) and LOCAL_NAME_PATTERN.fullmatch(variable.name)
    }
    candidates: list[str] = []
    for variable in variables:
        name = variable.name
        if not isinstance(name, str) or not LOCAL_NAME_PATTERN.fullmatch(name):
            continue
        if not DISJUNCTION_PATTERN.search(_compact_expression(variable.t)):
            continue
        left = _fresh_local_name(f"h_{name}_left", used)
        right = _fresh_local_name(f"h_{name}_right", used)
        candidates.append(f"rcases {name} with {left} | {right}")
        if len(candidates) >= MAX_CONTEXT_SPLITS_PER_GOAL:
            break
    return tuple(candidates)


def _even_sum_witness_tactic(goal: Goal) -> str | None:
    """Choose the sum of two witnesses from local evenness equalities."""
    match = EVEN_WITNESS_TARGET_PATTERN.fullmatch(_compact_expression(goal.target))
    if match is None or match.group(1) != match.group(4):
        return None
    left_value, right_value = match.group(2), match.group(3)
    witnesses: dict[str, str] = {}
    for variable in goal.variables:
        name = variable.name
        if not isinstance(name, str) or not LOCAL_NAME_PATTERN.fullmatch(name):
            continue
        equality = EVEN_VALUE_PATTERN.fullmatch(_compact_expression(variable.t))
        if equality is not None:
            witnesses[equality.group(1)] = equality.group(2)
    if left_value not in witnesses or right_value not in witnesses:
        return None
    return f"use {witnesses[left_value]} + {witnesses[right_value]}"


def _parity_square_template(goal: Goal) -> str | None:
    """Construct a checked square-parity witness from an even/odd decomposition."""
    target = _compact_expression(goal.target).replace("(", "").replace(")", "")
    even_match = EVEN_SQUARE_STATEMENT_PATTERN.fullmatch(target)
    if even_match is not None and set(even_match.groups()) == {"Int"}:
        return (
            "intro n h\n"
            "cases h with\n"
            "| intro k hk =>\n"
            "  refine ⟨2 * k ^ 2, ?_⟩\n"
            "  rw [hk]\n"
            "  simp [Int.pow_succ, Int.mul_comm, Int.mul_left_comm, Int.mul_assoc]"
        )
    return None


def _odd_integer_witness_variable(goal: Goal) -> str | None:
    match = ODD_INTEGER_WITNESS_TARGET_PATTERN.fullmatch(_compact_expression(goal.target))
    if match is None or match.group(1) != match.group(3):
        return None
    value = match.group(2)
    if not any(
        variable.name == value and _compact_expression(variable.t) == "Int"
        for variable in goal.variables
    ):
        return None
    return value


def _integer_mod_two_split_tactic(goal: Goal) -> str | None:
    """Expose an integer's Euclidean remainder cases for an odd-witness goal."""
    value = _odd_integer_witness_variable(goal)
    if value is None:
        return None
    context_types = " ".join(_compact_expression(variable.t) for variable in goal.variables)
    if re.search(rf"(?<![A-Za-z0-9_']){re.escape(value)}\s*%\s*2", context_types):
        return None
    used = {
        variable.name
        for variable in goal.variables
        if isinstance(variable.name, str) and LOCAL_NAME_PATTERN.fullmatch(variable.name)
    }
    nonnegative = _fresh_local_name("h_mod2_nonnegative", used)
    upper_bound = _fresh_local_name("h_mod2_upper_bound", used)
    remainder_cases = _fresh_local_name("h_mod2_cases", used)
    quotient_identity = _fresh_local_name("h_mod2_quotient", used)
    return "\n".join(
        (
            f"have {nonnegative} : 0 ≤ {value} % 2 := Int.emod_nonneg {value} (by decide : (2 : Int) ≠ 0)",
            f"have {upper_bound} : {value} % 2 < 2 := Int.emod_lt_of_pos {value} (by decide : (0 : Int) < 2)",
            f"have {remainder_cases} : {value} % 2 = 0 ∨ {value} % 2 = 1 := by omega",
            f"have {quotient_identity} : {value} % 2 + 2 * ({value} / 2) = {value} := Int.emod_add_mul_ediv {value} 2",
        )
    )


def _odd_square_hypothesis(goal: Goal, value: str) -> str | None:
    """Find a local odd-square equation used to rule out the even residue."""
    equation_pattern = re.compile(
        rf"^{re.escape(value)}\s*\^\s*2\s*=\s*2\s*\*.+\+\s*1$"
    )
    for variable in goal.variables:
        if not isinstance(variable.name, str) or not LOCAL_NAME_PATTERN.fullmatch(variable.name):
            continue
        if equation_pattern.fullmatch(_compact_expression(variable.t)):
            return variable.name
    return None


def _integer_mod_two_followup_tactics(goal: Goal) -> tuple[str, ...]:
    """Normalize the two Euclidean branches and construct the odd quotient witness."""
    value = _odd_integer_witness_variable(goal)
    if value is None:
        return ()
    context_types = " ".join(_compact_expression(variable.t) for variable in goal.variables)
    if re.search(rf"(?<![A-Za-z0-9_']){re.escape(value)}\s*%\s*2\s*=\s*0", context_types):
        square_hypothesis = _odd_square_hypothesis(goal, value)
        if square_hypothesis is None:
            return ()
        used = {
            variable.name
            for variable in goal.variables
            if isinstance(variable.name, str) and LOCAL_NAME_PATTERN.fullmatch(variable.name)
        }
        even_representation = _fresh_local_name("h_even_representation", used)
        return (
            "\n".join(
                (
                    f"have {even_representation} : {value} = 2 * ({value} / 2) := by omega",
                    f"rw [{even_representation}] at {square_hypothesis}",
                    f"simp [Int.pow_succ, Int.mul_comm, Int.mul_left_comm, Int.mul_assoc] at {square_hypothesis}",
                    "omega",
                )
            ),
        )
    if re.search(rf"(?<![A-Za-z0-9_']){re.escape(value)}\s*%\s*2\s*=\s*1", context_types):
        return (
            f"refine ⟨{value} / 2, ?_⟩\n"
            "simp_all\n"
            "omega",
        )
    return ()


def _equality_rewrite_tactic(goal: Goal) -> str | None:
    """Rewrite at most four simple local equalities relevant to this goal."""
    target = _compact_expression(goal.target)
    names: list[str] = []
    for variable in goal.variables:
        name = variable.name
        if not isinstance(name, str) or not LOCAL_NAME_PATTERN.fullmatch(name):
            continue
        equation = _compact_expression(variable.t)
        if re.fullmatch(r"[^=]+\s=\s[^=]+", equation) and any(
            re.search(rf"(?<![A-Za-z0-9_']){re.escape(part)}(?![A-Za-z0-9_'])", target)
            for part in equation.split("=", 1)[0].strip().split()
            if LOCAL_NAME_PATTERN.fullmatch(part)
        ):
            names.append(name)
        if len(names) >= MAX_CONTEXT_SPLITS_PER_GOAL:
            break
    if names:
        return "rw [" + ", ".join(names) + "]"
    return None


def tactics_for_goal(
    goal: Goal,
    retrieval_hints: list[str] | tuple[str, ...] = (),
    source_declaration_hints: list[str] | tuple[str, ...] = (),
) -> tuple[str, ...]:
    """Order a bounded tactic set using the current target and local context."""
    target = _compact_expression(goal.target)
    variables = goal.variables
    context_types = " ".join(_compact_expression(variable.t) for variable in variables)
    has_nat_int_context = NAT_INT_CONTEXT_PATTERN.search(context_types) is not None
    has_real_context = REAL_CONTEXT_PATTERN.search(context_types) is not None
    candidates: list[str] = []

    def add(tactic: str) -> None:
        if tactic not in candidates:
            candidates.append(tactic)

    for theorem_name in source_declaration_hints:
        if LEAN_DECLARATION_PATTERN.fullmatch(theorem_name):
            add(f"exact {theorem_name}")
            add(f"apply {theorem_name}")

    parity_square = _parity_square_template(goal)
    if parity_square is not None:
        add(parity_square)
    named_intros = _named_intros_tactic(goal)
    if named_intros is not None:
        add(named_intros)
        return tuple(candidates)
    rename_inaccessible = _rename_inaccessible_locals_tactic(goal)
    if rename_inaccessible is not None:
        add(rename_inaccessible)

    odd_integer_witness = _odd_integer_witness_variable(goal)
    if odd_integer_witness is not None:
        for tactic in _existential_split_tactics(goal):
            add(tactic)
        integer_mod_two_split = _integer_mod_two_split_tactic(goal)
        if integer_mod_two_split is not None:
            add(integer_mod_two_split)
        for tactic in _integer_mod_two_followup_tactics(goal):
            add(tactic)
        for tactic in _disjunction_split_tactics(goal):
            add(tactic)
        return tuple(candidates)

    integer_mod_two_split = _integer_mod_two_split_tactic(goal)
    if integer_mod_two_split is not None:
        add(integer_mod_two_split)
    for tactic in _integer_mod_two_followup_tactics(goal):
        add(tactic)

    for theorem_name in retrieval_hints:
        if LEAN_DECLARATION_PATTERN.fullmatch(theorem_name):
            add(f"exact {theorem_name}")
            add(f"apply {theorem_name}")
            if re.search(r"\s=\s", target):
                # A retrieved declaration may be a rewrite rule rather than a
                # proof of the whole goal. Let the bounded search try it as a
                # local simp lemma as well as by exact/apply.
                add(f"simp [{theorem_name}]")

    if any(_compact_expression(variable.t) == target for variable in variables):
        add("assumption")
    for tactic in _existential_split_tactics(goal):
        add(tactic)
    for tactic in _disjunction_split_tactics(goal):
        add(tactic)
    even_sum_witness = _even_sum_witness_tactic(goal)
    if even_sum_witness is not None:
        add(even_sum_witness)
    equality_rewrite = _equality_rewrite_tactic(goal)
    if equality_rewrite is not None:
        add(equality_rewrite)
    if target == "True" or target.startswith("True "):
        add("trivial")
    if target == "False" or any(_compact_expression(variable.t) == "False" for variable in variables):
        add("contradiction")
    if re.search(r"\s=\s", target):
        add("rfl")
        if POLYNOMIAL_PATTERN.search(target):
            if has_nat_int_context and not re.search(r"[*^]", target):
                add("omega")
            add("ring")
    if NUMERAL_PATTERN.search(target):
        add("norm_num")
    if ORDER_PATTERN.search(target):
        if has_nat_int_context:
            add("omega")
        if has_real_context:
            add("linarith")
        if not variables and NUMERAL_PATTERN.search(target):
            add("norm_num")
    if "/" in target:
        # Expose the usual division definition before broad search.  This is a
        # reusable algebra-normalization step; it is deliberately independent
        # of any one theorem or witness template.
        add("simp [div_eq_mul_inv]")
    if re.search(r"\s=\s", target):
        add("simp")
    if CONSTRUCTOR_PATTERN.search(target):
        add("constructor")
    if DISJUNCTION_PATTERN.search(target):
        add("left")
        add("right")
    if "→" in target or "∀" in target or re.search(r"\bforall\b", target):
        add("intro")
        add("intros")

    split_count = 0
    for variable in variables:
        name = variable.name
        if (
            isinstance(name, str)
            and LOCAL_NAME_PATTERN.fullmatch(name)
            and DECOMPOSABLE_PATTERN.search(variable.t)
        ):
            add(f"cases {name}")
            split_count += 1
            if split_count >= MAX_CONTEXT_SPLITS_PER_GOAL:
                break

    # Bounded induction is needed for recursive Lean-core facts such as Nat.add_assoc.
    # Try later Nat binders first, since recursive definitions commonly recurse on
    # their final natural-number argument.
    induction_count = 0
    for variable in reversed(variables):
        name = variable.name
        if (
            isinstance(name, str)
            and LOCAL_NAME_PATTERN.fullmatch(name)
            and _compact_expression(variable.t) == "Nat"
        ):
            add(f"induction {name}")
            induction_count += 1
            if induction_count >= MAX_NAT_INDUCTION_CANDIDATES:
                break

    for tactic in TACTICS:
        add(tactic)
    return tuple(candidates)


PANTOGRAPH_RUNTIME_IMPORTS = ("Plausible",)


def resolve_lean_path(project_root: Path) -> tuple[str, tuple[tuple[str, Path, bool], ...]]:
    """Resolve the mounted cache and require Pantograph's compiled bootstrap imports."""
    project_root = project_root.resolve(strict=True)
    project_build = project_root / ".lake" / "build" / "lib" / "lean"
    cached_paths: list[str] = []
    if project_build.is_dir():
        cached_paths.append(str(project_build))

    manifest_path = project_root / "lake-manifest.json"
    packages_root = project_root / ".lake" / "packages"
    if not manifest_path.is_file():
        raise RuntimeError("selected Lean project has no Lake manifest for its mounted cache")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise RuntimeError("selected Lean project Lake manifest could not be read") from error
    if not isinstance(manifest, dict) or not isinstance(manifest.get("packages"), list):
        raise RuntimeError("selected Lean project Lake manifest has no package list")

    packages = manifest["packages"]
    if packages and not packages_root.is_dir():
        raise RuntimeError("selected Pantograph cache has no packages directory required by the Lake manifest")
    missing_package_roots: list[str] = []
    for package in packages:
        name = package.get("name") if isinstance(package, dict) else None
        if (
            not isinstance(name, str)
            or not name
            or name in {".", ".."}
            or "/" in name
            or "\\" in name
            or Path(name).name != name
        ):
            raise RuntimeError("selected Lean project Lake manifest contains an unsafe package name")
        build_path = packages_root / name / ".lake" / "build" / "lib" / "lean"
        if not build_path.is_dir():
            missing_package_roots.append(name)
            continue
        cached_paths.append(str(build_path))

    if cached_paths:
        # Lake's generated environment includes exactly these project and pinned
        # dependency build roots. Reusing them avoids compiling a large lakefile
        # in the network-disabled, read-only Pantograph container.
        lean_path = os.pathsep.join(dict.fromkeys(cached_paths))
    else:
        # Fall back to Lake only when this project has no existing compiled build paths.
        command = [
            "lake",
            "env",
            sys.executable,
            "-c",
            "import os; print(os.environ.get('LEAN_PATH', ''))",
        ]
        try:
            result = subprocess.run(
                command,
                cwd=project_root,
                env=os.environ.copy(),
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=LEAN_ENVIRONMENT_TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError("could not resolve the selected Lake environment") from error
        if result.returncode != 0 or len(result.stdout) > MAX_ENV_OUTPUT_BYTES or len(result.stderr) > MAX_ENV_OUTPUT_BYTES:
            raise RuntimeError("could not resolve the selected Lake environment")
        lean_path = result.stdout.strip()

    lean_roots = tuple(Path(item) for item in lean_path.split(os.pathsep) if item)
    runtime_artifacts: list[tuple[str, Path, bool]] = []
    for module in PANTOGRAPH_RUNTIME_IMPORTS:
        module_path = Path(*module.split(".")).with_suffix(".olean")
        artifact = next((root / module_path for root in lean_roots if (root / module_path).is_file()), None)
        if artifact is None:
            package_name = module.split(".", 1)[0].lower()
            if package_name in {name.lower() for name in missing_package_roots}:
                raise RuntimeError(
                    f"selected Pantograph cache is missing required package root {package_name!r} "
                    f"for runtime module {module!r}"
                )
            raise RuntimeError(f"selected Pantograph cache is missing runtime module {module!r}")
        runtime_artifacts.append(("pantograph_bootstrap_olean", artifact, True))
    return lean_path, tuple(runtime_artifacts)


def start_search_goal(server: Server, statement: str):
    """Bound initial elaboration separately from server startup and tactic calls."""
    server.timeout = INITIAL_GOAL_TIMEOUT_SECONDS
    try:
        return server.goal_start(statement)
    finally:
        server.timeout = SERVER_TIMEOUT_SECONDS


def phase_budget_contract() -> dict[str, int]:
    """Return phase ceilings; the per-tactic cap is nested within search_seconds."""
    return {
        "lean_toolchain_probe_seconds": LEAN_VERSION_PROBE_TIMEOUT_SECONDS,
        "lean_environment_resolution_seconds": LEAN_ENVIRONMENT_TIMEOUT_SECONDS,
        "pantograph_startup_seconds": SERVER_STARTUP_TIMEOUT_SECONDS,
        "initial_goal_seconds": INITIAL_GOAL_TIMEOUT_SECONDS,
        "search_seconds": SEARCH_TIMEOUT_SECONDS,
        "tactic_call_seconds": SERVER_TIMEOUT_SECONDS,
        "runtime_identity_capture_seconds": RUNTIME_IDENTITY_CAPTURE_SECONDS,
        "python_cleanup_grace_seconds": PYTHON_CLEANUP_GRACE_SECONDS,
    }


def valid_phase_budget_contract(value: object) -> bool:
    expected = phase_budget_contract()
    if not isinstance(value, dict) or set(value) != set(expected):
        return False
    return all(type(value[key]) is int and value[key] == seconds for key, seconds in expected.items())


def apply_tactic_to_search_goal(server: Server, state: GoalState, tactic: str) -> GoalState:
    """Focus the first goal while resuming sibling goals for truthful solved checks."""
    async_goal_tactic = getattr(server, "goal_tactic_async", None)
    site = Site(0, auto_resume=True)
    if async_goal_tactic is None:
        return server.goal_tactic(state, tactic, site=site)
    loop = get_pantograph_event_loop()
    remaining = getattr(server, "timeout", SERVER_TIMEOUT_SECONDS)
    return loop.run_until_complete(
        asyncio.wait_for(
            async_goal_tactic(state, tactic, site=site),
            timeout=remaining,
        )
    )


def main() -> int:
    global _RUNTIME_IDENTITY
    raw = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
    diagnostics = PhaseDiagnostics(hashlib.sha256(raw).hexdigest())
    diagnostics.event("request", "received", bytes=len(raw))
    if len(raw) > MAX_REQUEST_BYTES:
        diagnostics.event("request_validation", "refused", reason="request_size_limit")
        print("request exceeds the local search limit", file=sys.stderr)
        return 2
    try:
        with diagnostics.phase("request_json_decode"):
            request = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        print("request is not valid UTF-8 JSON", file=sys.stderr)
        return 2
    if not isinstance(request, dict) or set(request) != {
        "statement",
        "max_nodes",
        "max_depth",
        "lean_project_root",
        "imports",
        "phase_budgets",
        "retrieval_hints",
        "retrieval_output_sha256",
        "source_declaration_hints",
        "source_context_sha256",
    }:
        print("request fields are invalid", file=sys.stderr)
        return 2

    statement = request["statement"]
    diagnostics.set_redactions(statement=statement)
    max_nodes = request["max_nodes"]
    max_depth = request["max_depth"]
    lean_project_root = request["lean_project_root"]
    imports = request["imports"]
    retrieval_hints = request["retrieval_hints"]
    retrieval_output_sha256 = request["retrieval_output_sha256"]
    source_declaration_hints = request["source_declaration_hints"]
    source_context_sha256 = request["source_context_sha256"]
    phase_budgets = request["phase_budgets"]
    if (
        not isinstance(statement, str)
        or not statement.strip()
        or len(statement) > MAX_STATEMENT_CHARS
        or "\x00" in statement
    ):
        print("statement is missing or exceeds the local search limit", file=sys.stderr)
        return 2
    if type(max_nodes) is not int or not 1 <= max_nodes <= MAX_NODES:
        print("max_nodes is outside the local search limit", file=sys.stderr)
        return 2
    if type(max_depth) is not int or not 1 <= max_depth <= MAX_DEPTH:
        print("max_depth is outside the local search limit", file=sys.stderr)
        return 2
    if not isinstance(lean_project_root, str) or not lean_project_root.strip():
        print("selected Lean project root is missing", file=sys.stderr)
        return 2
    if (
        not isinstance(imports, list)
        or not 1 <= len(imports) <= MAX_IMPORTS
        or any(not isinstance(name, str) or not IMPORT_PATTERN.fullmatch(name) for name in imports)
    ):
        print("imports must contain 1 to 64 valid Lean module names", file=sys.stderr)
        return 2
    if (
        not isinstance(retrieval_hints, list)
        or len(retrieval_hints) > 8
        or any(not isinstance(name, str) or not LEAN_DECLARATION_PATTERN.fullmatch(name) for name in retrieval_hints)
        or len(set(retrieval_hints)) != len(retrieval_hints)
        or not isinstance(retrieval_output_sha256, str)
        or (retrieval_hints and not SHA256_PATTERN.fullmatch(retrieval_output_sha256))
        or (not retrieval_hints and retrieval_output_sha256 != "")
    ):
        diagnostics.event("request_validation", "refused", reason="retrieval_hint_contract_invalid")
        print("retrieval hints must be bounded, qualified Lean names bound to one exact retrieval output", file=sys.stderr)
        return 2
    if (
        not isinstance(source_declaration_hints, list)
        or len(source_declaration_hints) > 8
        or any(not isinstance(name, str) or not LEAN_DECLARATION_PATTERN.fullmatch(name) for name in source_declaration_hints)
        or len(set(source_declaration_hints)) != len(source_declaration_hints)
        or not isinstance(source_context_sha256, str)
        or (source_declaration_hints and not SHA256_PATTERN.fullmatch(source_context_sha256))
        or (not source_declaration_hints and source_context_sha256 != "")
    ):
        diagnostics.event("request_validation", "refused", reason="source_context_hint_contract_invalid")
        print("source declaration hints must be bounded names bound to one exact validated local context", file=sys.stderr)
        return 2
    if source_declaration_hints:
        diagnostics.event(
            "source_context_hints",
            "accepted",
            hint_count=len(source_declaration_hints),
            source_context_sha256=source_context_sha256,
        )
    if not valid_phase_budget_contract(phase_budgets):
        diagnostics.event("request_validation", "refused", reason="phase_budget_contract_mismatch")
        print("phase budget contract is missing or does not match the pinned runtime policy", file=sys.stderr)
        return 2
    diagnostics.event("phase_budget_contract", "accepted", **phase_budgets)

    try:
        proof_root = Path(lean_project_root).resolve(strict=True)
    except OSError:
        print("selected Lean project root is unavailable", file=sys.stderr)
        return 2
    if not proof_root.is_dir() or not (proof_root / "lean-toolchain").is_file():
        print("selected Lean project is missing its pinned toolchain", file=sys.stderr)
        return 2
    if not any((proof_root / name).is_file() for name in ("lakefile.toml", "lakefile.lean")):
        print("selected Lean project has no Lake configuration", file=sys.stderr)
        return 2
    try:
        toolchain = (proof_root / "lean-toolchain").read_text(encoding="utf-8").strip()
    except OSError:
        print("selected Lean toolchain is unavailable", file=sys.stderr)
        return 2
    try:
        with diagnostics.phase("lean_toolchain_resolution"):
            toolchain_dir = resolve_lean_bin_dir(
                toolchain,
                timeout_seconds=LEAN_VERSION_PROBE_TIMEOUT_SECONDS,
            )
    except (OSError, RuntimeError, ValueError):
        print("selected Lean toolchain is unavailable", file=sys.stderr)
        return 2
    diagnostics.set_redactions(statement=statement, project_root=proof_root)
    diagnostics.event(
        "request_validation",
        "completed",
        imports_count=len(imports),
        toolchain_sha256=hashlib.sha256(toolchain.encode("utf-8")).hexdigest(),
    )
    env_paths = [str(toolchain_dir), str(Path.home() / ".elan" / "bin")]
    os.environ["PATH"] = os.pathsep.join(env_paths + [os.environ.get("PATH", "")])

    nodes_expanded = 0
    tactic_attempts = 0
    max_depth_reached = 0
    depth_cutoff = False
    branch_cutoff = False
    try:
        with diagnostics.phase("lean_environment_resolution"):
            lean_path, runtime_import_artifacts = resolve_lean_path(proof_root)
        with diagnostics.phase(
            "runtime_identity_capture",
            budget_seconds=RUNTIME_IDENTITY_CAPTURE_SECONDS,
        ):
            pantograph_module = Path(__import__("pantograph").__file__).resolve().parent
            _RUNTIME_IDENTITY = capture_runtime_identity(
                "pantograph-search",
                timeout_seconds=RUNTIME_IDENTITY_CAPTURE_SECONDS,
                module_names=("pantograph",),
                project_root=proof_root,
                derived_values={"lean_path": lean_path},
                extra_files=(
                    ("pantograph_backend", pantograph_module / "pantograph-repl", True),
                    *runtime_import_artifacts,
                ),
            )
        with measured_context_manager(
            lambda: start_pantograph_server(
                Server,
                diagnostics,
                imports=imports,
                project_path=str(proof_root),
                lean_path=lean_path,
                timeout=SERVER_STARTUP_TIMEOUT_SECONDS,
                options={"automaticMode": False},
            ),
            diagnostics,
            "pantograph_server",
        ) as server:
            with diagnostics.phase("first_goal_creation"):
                root = start_search_goal(server, statement)
            deadline_started = time.monotonic()
            deadline = deadline_started + SEARCH_TIMEOUT_SECONDS
            search_deadline = deadline
            diagnostics.event("python_search_deadline", "armed", budget_ms=SEARCH_TIMEOUT_SECONDS * 1000, starts_after="first_goal_creation")
            initial_paths = tuple(() for _ in root.goals)
            frontier = deque([(root, 0, ProofBlock(), initial_paths)])
            visited = {goal_signature(root)}
            while frontier:
                if time.monotonic() >= deadline:
                    diagnostics.event("python_search_deadline", "expired", elapsed_ms=round((time.monotonic() - deadline_started) * 1000, 3), checkpoint="frontier")
                    return emit(
                        "unsolved",
                        metrics(nodes_expanded, tactic_attempts, max_depth_reached, "time_limit"),
                    )
                if nodes_expanded >= max_nodes:
                    return emit(
                        "unsolved",
                        metrics(nodes_expanded, tactic_attempts, max_depth_reached, "node_limit"),
                    )

                state, depth, proof_tree, open_paths = frontier.popleft()
                max_depth_reached = max(max_depth_reached, depth)
                if state.is_solved:
                    proof = format_proof(proof_tree)
                    return emit(
                        "solved",
                        metrics(nodes_expanded, tactic_attempts, max_depth_reached, "solved"),
                        proof=proof,
                    )
                if depth >= max_depth:
                    depth_cutoff = True
                    continue
                if not state.goals or len(open_paths) != len(state.goals):
                    continue

                nodes_expanded += 1
                for tactic in tactics_for_goal(state.goals[0], retrieval_hints, source_declaration_hints):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        diagnostics.event("python_search_deadline", "expired", elapsed_ms=round((time.monotonic() - deadline_started) * 1000, 3), checkpoint="tactic_loop")
                        return emit(
                            "unsolved",
                            metrics(nodes_expanded, tactic_attempts, max_depth_reached, "time_limit"),
                        )
                    tactic_attempts += 1
                    tactic_phase = diagnostics.start(
                        "first_tactic" if tactic_attempts == 1 else "tactic_call",
                        attempt=tactic_attempts,
                        tactic=tactic,
                        budget_seconds=min(SERVER_TIMEOUT_SECONDS, remaining),
                    )
                    tactic_process = getattr(server, "proc", None)
                    tactic_budget = min(float(SERVER_TIMEOUT_SECONDS), remaining)
                    server.timeout = tactic_budget
                    try:
                        next_state = apply_tactic_to_search_goal(server, state, tactic)
                    except TacticFailure:
                        diagnostics.finish(tactic_phase, "rejected")
                        if time.monotonic() >= deadline:
                            diagnostics.event("python_search_deadline", "expired", elapsed_ms=round((time.monotonic() - deadline_started) * 1000, 3), checkpoint="tactic_return")
                            return emit(
                                "unsolved",
                                metrics(nodes_expanded, tactic_attempts, max_depth_reached, "time_limit"),
                            )
                        continue
                    except asyncio.TimeoutError:
                        diagnostics.finish(tactic_phase, "timed_out")
                        if remaining <= SERVER_TIMEOUT_SECONDS or time.monotonic() >= deadline:
                            with diagnostics.phase("pantograph_server_teardown"):
                                server._close()
                                wait_for_pantograph_process_exit(tactic_process)
                            diagnostics.event("python_search_deadline", "expired", elapsed_ms=round((time.monotonic() - deadline_started) * 1000, 3), checkpoint="tactic_timeout")
                            return emit(
                                "unsolved",
                                metrics(nodes_expanded, tactic_attempts, max_depth_reached, "time_limit"),
                            )
                        raise
                    except Exception as error:
                        is_server_timeout = (
                            isinstance(error, ServerError)
                            and isinstance(error.__cause__, asyncio.TimeoutError)
                        )
                        if is_server_timeout and remaining <= SERVER_TIMEOUT_SECONDS:
                            diagnostics.finish(tactic_phase, "timed_out", error=error)
                            with diagnostics.phase("pantograph_server_teardown"):
                                server._close()
                                wait_for_pantograph_process_exit(tactic_process)
                            diagnostics.event("python_search_deadline", "expired", elapsed_ms=round((time.monotonic() - deadline_started) * 1000, 3), checkpoint="tactic_server_timeout")
                            return emit(
                                "unsolved",
                                metrics(nodes_expanded, tactic_attempts, max_depth_reached, "time_limit"),
                            )
                        diagnostics.finish(tactic_phase, "failed", error=error)
                        raise
                    finally:
                        server.timeout = SERVER_TIMEOUT_SECONDS
                    if time.monotonic() >= deadline:
                        diagnostics.finish(tactic_phase, "discarded_after_deadline", solved=next_state.is_solved)
                        diagnostics.event("python_search_deadline", "expired", elapsed_ms=round((time.monotonic() - deadline_started) * 1000, 3), checkpoint="tactic_return")
                        return emit(
                            "unsolved",
                            metrics(nodes_expanded, tactic_attempts, max_depth_reached, "time_limit"),
                        )
                    diagnostics.finish(
                        tactic_phase,
                        "returned",
                        solved=next_state.is_solved,
                        open_goals=len(next_state.goals),
                    )
                    next_depth = depth + 1
                    max_depth_reached = max(max_depth_reached, next_depth)
                    if not open_paths:
                        branch_cutoff = True
                        continue
                    current_path = open_paths[0]
                    current_block = _proof_block_at(proof_tree, current_path)
                    action_index = len(current_block.actions)
                    if next_state.is_solved:
                        proof_tree = _append_proof_action(
                            proof_tree,
                            current_path,
                            ProofAction(tactic),
                        )
                        proof = format_proof(proof_tree)
                        return emit(
                            "solved",
                            metrics(nodes_expanded, tactic_attempts, max_depth_reached, "solved"),
                            proof=proof,
                        )
                    if len(next_state.goals) > MAX_GOALS_PER_STATE:
                        branch_cutoff = True
                        continue
                    produced_goals = len(next_state.goals) - (len(state.goals) - 1)
                    if produced_goals < 0:
                        branch_cutoff = True
                        continue
                    branches = (
                        tuple(ProofBlock() for _ in range(produced_goals))
                        if produced_goals > 1
                        else None
                    )
                    next_proof_tree = _append_proof_action(
                        proof_tree,
                        current_path,
                        ProofAction(tactic, branches),
                    )
                    if produced_goals == 0:
                        next_open_paths = open_paths[1:]
                    elif produced_goals == 1:
                        next_open_paths = open_paths
                    else:
                        children = tuple(
                            current_path + ((action_index, branch_index),)
                            for branch_index in range(produced_goals)
                        )
                        next_open_paths = children + open_paths[1:]
                    if len(next_open_paths) != len(next_state.goals):
                        branch_cutoff = True
                        continue
                    signature = goal_signature(next_state)
                    if signature in visited:
                        continue
                    visited.add(signature)
                    frontier.append((next_state, next_depth, next_proof_tree, next_open_paths))

            if branch_cutoff:
                reason = "branch_limit"
            elif depth_cutoff:
                reason = "depth_limit"
            else:
                reason = "frontier_exhausted"
            return emit(
                "unsolved",
                metrics(nodes_expanded, tactic_attempts, max_depth_reached, reason),
            )
    except ServerError as error:
        if not diagnostics.last_failed_phase:
            diagnostics.event(
                "bridge_error",
                "emitted",
                failure_phase="unscoped",
                exception_class=type(error).__name__,
                exception_detail=sanitize_diagnostic_detail(error, statement=statement, project_root=proof_root),
            )
        return emit(
            "error",
            metrics(nodes_expanded, tactic_attempts, max_depth_reached, "server_error"),
            error_class=type(error).__name__,
        )
    except Exception as error:  # The caller receives only a stable class label.
        if not diagnostics.last_failed_phase:
            diagnostics.event(
                "bridge_error",
                "emitted",
                failure_phase="unscoped",
                exception_class=type(error).__name__,
                exception_detail=sanitize_diagnostic_detail(error, statement=statement, project_root=proof_root),
            )
        return emit(
            "error",
            metrics(nodes_expanded, tactic_attempts, max_depth_reached, "server_error"),
            error_class=type(error).__name__,
        )


if __name__ == "__main__":
    raise SystemExit(main())

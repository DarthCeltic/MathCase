"""Replay one bounded local tactic plan through Pantograph.

The process has no provider or network path. It only tests the submitted tactic
sequence; the Go solver cascade must still pass the returned proof to its
independent Lean verifier.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys

from pantograph.server import Server
from pantograph_search import resolve_lean_path

if __package__:
    from .local_runtime_identity import build_runtime_identity
    from .lean_toolchain import resolve_lean_bin_dir
else:
    from local_runtime_identity import build_runtime_identity
    from lean_toolchain import resolve_lean_bin_dir


MAX_REQUEST_BYTES = 128 * 1024
MAX_STATEMENT_CHARS = 64 * 1024
MAX_TACTICS = 64
MAX_TACTIC_CHARS = 512


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 2


def main() -> int:
    raw = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
    if len(raw) > MAX_REQUEST_BYTES:
        return fail("request exceeds the local replay limit")
    try:
        request = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return fail("request is not valid UTF-8 JSON")
    if not isinstance(request, dict) or set(request) != {"statement", "tactics"}:
        return fail("request must contain only statement and tactics")

    statement = request["statement"]
    tactics = request["tactics"]
    if not isinstance(statement, str) or not statement.strip() or len(statement) > MAX_STATEMENT_CHARS:
        return fail("statement is missing or exceeds the local replay limit")
    if not isinstance(tactics, list) or not 1 <= len(tactics) <= MAX_TACTICS:
        return fail("tactics must contain between 1 and 64 entries")
    if any(
        not isinstance(tactic, str)
        or not tactic.strip()
        or len(tactic) > MAX_TACTIC_CHARS
        or any(character in tactic for character in "\x00\r\n")
        for tactic in tactics
    ):
        return fail("each tactic must be nonempty, single-line text within the local limit")

    project_root = Path(__file__).resolve().parents[1]
    proof_root = project_root / "proofs" / "r0b"
    toolchain_file = proof_root / "lean-toolchain"
    try:
        toolchain = toolchain_file.read_text(encoding="utf-8").strip()
    except OSError:
        return fail("pinned R0b Lean toolchain is unavailable")
    try:
        toolchain_dir = resolve_lean_bin_dir(toolchain)
    except (OSError, RuntimeError, ValueError):
        return fail("pinned R0b Lean toolchain is unavailable")
    env_paths = [str(toolchain_dir), str(Path.home() / ".elan" / "bin")]
    os.environ["PATH"] = os.pathsep.join(env_paths + [os.environ.get("PATH", "")])

    pantograph_module = Path(__import__("pantograph").__file__).resolve().parent
    try:
        lean_path = resolve_lean_path(proof_root)
        runtime_identity = build_runtime_identity(
            "pantograph-replay",
            module_names=("pantograph",),
            project_root=proof_root,
            derived_values={"lean_path": lean_path},
            extra_files=(("pantograph_backend", pantograph_module / "pantograph-repl", True),),
        )
    except (OSError, RuntimeError, ValueError):
        return fail("Pantograph replay runtime identity could not be captured")

    server: Server | None = None
    try:
        server = Server(imports=["Init"], project_path=str(proof_root), timeout=60)
        state = server.goal_start(statement)
        for tactic in tactics:
            state = server.goal_tactic(state, tactic)
        response = {"status": "solved" if state.is_solved else "unsolved", "runtime_identity": runtime_identity}
        if state.is_solved:
            response["proof"] = "by\n" + "\n".join(f"  {tactic}" for tactic in tactics)
        print(json.dumps(response, separators=(",", ":")))
        return 0
    except Exception as error:  # The caller receives only a stable class label.
        print(json.dumps({"status": "unsolved", "error_class": type(error).__name__, "runtime_identity": runtime_identity}, separators=(",", ":")))
        return 0
    finally:
        if server is not None:
            server._close()


if __name__ == "__main__":
    raise SystemExit(main())

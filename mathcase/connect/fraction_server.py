"""The three public MathCase fraction tools shared by stdio and HTTP."""

from __future__ import annotations

from typing import Any

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from mathcase.connect import fractions, projection
from mathcase.connect.fraction_app import build_fraction_app


VERSION = "1.0.0"
READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


def create_server() -> MCPServer:
    """Expose the bounded exact checker and its public evidence."""
    def mathcase_find_fraction_case(question: str) -> dict[str, Any]:
        """Find the public unit-fractions case using a question of 1 to 500 characters."""
        try:
            return fractions.find_case(question)
        except projection.ConnectRefusal as refusal:
            return _refusal_result(refusal)

    def mathcase_get_fraction_evidence(case_id: str) -> dict[str, Any]:
        """Read the scope, sample input, and pinned citation for egyptian-fractions."""
        try:
            return fractions.get_evidence(case_id)
        except projection.ConnectRefusal as refusal:
            return _refusal_result(refusal)

    def mathcase_check_fraction(n: str, denominators: list[str]) -> dict[str, Any]:
        """Check 4/n against three distinct positive unit fractions.

        Pass decimal strings of at most 80 digits. For example use n="157"
        and denominators=["40", "2094", "6575160"]. The result includes the
        two cross-products, an exact receipt, and its board link.
        """
        try:
            return fractions.check_fraction(n, denominators)
        except projection.ConnectRefusal as refusal:
            return _refusal_result(refusal)

    mcp = MCPServer(
        name="mathcase-fractions",
        title="MathCase Fractions",
        version=VERSION,
        instructions=(
            "Find public unit-fraction evidence and check a supplied identity exactly. "
            "Report the verdict and source links. Offer board_url unchanged so the "
            "caller can open the same receipt on the MathCase board."
        ),
        extensions=[build_fraction_app(mathcase_check_fraction, annotations=READ_ONLY)],
    )

    mcp.tool(annotations=READ_ONLY)(mathcase_find_fraction_case)
    mcp.tool(annotations=READ_ONLY)(mathcase_get_fraction_evidence)

    return mcp


def _refusal_result(refusal: projection.ConnectRefusal) -> dict[str, Any]:
    return {"contract": projection.CONTRACT, **refusal.as_dict()}


if __name__ == "__main__":
    create_server().run("stdio")

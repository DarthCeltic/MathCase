"""Bounded local MCP transport for MathCase.

Adapted from ARGUS's MCP transport pattern in
``argus/connect/mcp_server.py`` at commit d93a68e1f. MathCase exposes
allowlisted evidence, deterministic fraction and coordinate-midpoint checks,
and a conservative plain-text pipeline with user-visible actions.

Run with ``python -m mathcase.connect.mcp_server`` from the repository root.
A self-hosted HTTP process may set ``MATHCASE_PIPELINE_STORE`` to a private
directory to retain current pipeline checkpoints by ID across restarts. The
default remains portable-checkpoint-only and does not create a store.
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from typing import Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import SkipValidation, WithJsonSchema

from mathcase.application import MathCaseApplication
from mathcase.connect import fraction_server as public
from mathcase.connect.fraction_app import build_fraction_app
from mathcase.connect.fraction_server import (
    CATALOG_TOOLS, VERSION, WEBSITE, CatalogServer, TOOL_TITLES, register_tool, server_icon,
)
from mathcase.connect.answer_printout import ANSWER_TOOL_NAMES, attach_answer_board_url
from mathcase.connect.fraction_server import mathcase_check_arithmetic, mathcase_verify_arithmetic_receipt, mathcase_verify_case
from mathcase.connect import fractions, midpoint, pipeline, lean_revision
from mathcase.connect import projection as P


INSTRUCTIONS = public.SERVER_INSTRUCTIONS

application = MathCaseApplication()
READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)
PIPELINE_ACTION = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=False,
)
LOGGER = logging.getLogger(__name__)

# The pinned MCP SDK pre-parses JSON-looking strings whenever an argument's
# annotation is not literally ``str``.  Keep the annotation's runtime shape
# as ``str`` for that one SDK decision, then use SkipValidation so the actual
# wire value reaches midpoint._point unchanged.  WithJsonSchema preserves the
# public contract as a two-item integer array; the checker performs the strict
# runtime validation and rejects strings, booleans, floats, and other shapes.
PointArgument = Annotated[
    str,
    SkipValidation(),
    WithJsonSchema(
        {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2}
    ),
]


def _guard(function: Callable[..., Any]) -> Callable[..., Any]:
    """Return policy refusals as structured tool results, not server crashes."""

    @functools.wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        try:
            return function(*args, **kwargs)
        except P.ConnectRefusal as refusal:
            return {"contract": P.CONTRACT, **refusal.as_dict()}
        except lean_revision.LeanRevisionError as refusal:
            return {"contract": P.CONTRACT, "code": "LEAN_REVISION_INVALID", "reason": str(refusal)}
        except (TypeError, ValueError, KeyError, IndexError) as invalid:
            return {
                "contract": P.CONTRACT,
                "code": "INVALID_INPUT",
                "reason": str(invalid) or "The supplied input is not valid for this tool.",
            }
        except Exception:
            LOGGER.exception("Unexpected exception in MathCase MCP tool %s", function.__name__)
            return {
                "contract": P.CONTRACT,
                "code": "INTERNAL_TOOL_ERROR",
                "reason": "The checker failed internally; no result was certified. Retry or report the tool name.",
            }

    return wrapped


@_guard
def mathcase_check_fraction(n: public.TargetDenominator, denominators: public.UnitDenominators) -> dict[str, Any]:
    """Check whether 4/n equals three supplied positive unit fractions exactly."""
    return attach_answer_board_url(fractions.check_fraction(n, denominators))


mcp = CatalogServer(
    name="mathcase",
    title="MathCase",
    website_url=WEBSITE,
    icons=[server_icon()],
    instructions=INSTRUCTIONS,
    version=VERSION,
    extensions=[build_fraction_app(
        mathcase_check_fraction,
        annotations=READ_ONLY,
        answer_tools=(public.mathcase_plain_question, public.mathcase_check_math, public.mathcase_check_case),
    )],
)

for catalog_tool in CATALOG_TOOLS:
    if catalog_tool.__name__ in ANSWER_TOOL_NAMES:
        continue
    register_tool(mcp, catalog_tool, READ_ONLY)

register_tool(mcp, mathcase_check_arithmetic, READ_ONLY)
register_tool(mcp, mathcase_verify_arithmetic_receipt, READ_ONLY)
register_tool(mcp, mathcase_verify_case, READ_ONLY)


@mcp.tool(title=TOOL_TITLES["mathcase_overview"], annotations=READ_ONLY)
@_guard
def mathcase_overview() -> dict[str, Any]:
    """Return the integrated MathCase scope and its fixed read-only surface."""
    return application.overview()


@mcp.tool(title=TOOL_TITLES["mathcase_r0b_receipt"], annotations=READ_ONLY)
@_guard
def mathcase_r0b_receipt() -> dict[str, Any]:
    """Read the allowlisted R0b gate receipt and its verification evidence."""
    return application.r0b_receipt()


@mcp.tool(title=TOOL_TITLES["mathcase_system_map"], annotations=READ_ONLY)
@_guard
def mathcase_system_map() -> dict[str, Any]:
    """Read the fixed M0-M8/V1-V7 map and current implementation boundary."""
    return application.system_map()


@mcp.tool(title=TOOL_TITLES["mathcase_find_fraction_case"], annotations=READ_ONLY)
@_guard
def mathcase_find_fraction_case(question: str) -> dict[str, Any]:
    """Find the public unit-fractions case for a question such as checking 4/157."""
    return fractions.find_case(question)


@mcp.tool(title=TOOL_TITLES["mathcase_get_fraction_evidence"], annotations=READ_ONLY)
@_guard
def mathcase_get_fraction_evidence(case_id: str) -> dict[str, Any]:
    """Read the claim, scope, example input, and pinned citation for egyptian-fractions."""
    return fractions.get_evidence(case_id)


@mcp.tool(title=TOOL_TITLES["mathcase_find_midpoint_case"], annotations=READ_ONLY)
@_guard
def mathcase_find_midpoint_case(question: str) -> dict[str, Any]:
    """Find the public right-triangle midpoint case for a short question."""
    return midpoint.find_case(question)


@mcp.tool(title=TOOL_TITLES["mathcase_get_midpoint_evidence"], annotations=READ_ONLY)
@_guard
def mathcase_get_midpoint_evidence(case_id: str) -> dict[str, Any]:
    """Read the midpoint claim, scope, example, and pinned theorem source."""
    return midpoint.get_evidence(case_id)


@mcp.tool(title=TOOL_TITLES["mathcase_check_midpoint"], annotations=READ_ONLY)
@_guard
def mathcase_check_midpoint(
    A: PointArgument,
    B: PointArgument,
    C: PointArgument,
) -> dict[str, Any]:
    """Check an integer-coordinate midpoint case exactly and return its board link.

    Pass three two-item integer lists, for example A=[0,0], B=[1,0], C=[0,2].
    Coordinates are limited to [-1000000, 1000000]. The tool checks the dot
    product and the three exact doubled-midpoint squared distances; it does not
    start Lean for an individual input.
    """
    return midpoint.check_midpoint(A, B, C)


@mcp.tool(title=TOOL_TITLES["mathcase_start_pipeline"], annotations=PIPELINE_ACTION)
@_guard
def mathcase_start_pipeline(claim: public.PipelineClaim, title: public.PipelineTitle = "") -> dict[str, Any]:
    """Create a local reviewable session from one plain-language claim.

    The session record includes any deterministic interpretation, review
    questions, candidate target, event log and portable checkpoint. It creates
    state but does not delete prior records or call a provider.
    """
    return pipeline.start_pipeline(claim, title)


@mcp.tool(title=TOOL_TITLES["mathcase_continue_pipeline"], annotations=PIPELINE_ACTION)
@_guard
def mathcase_continue_pipeline(
    pipeline_id: public.PipelineId = "",
    action: public.PipelineAction = "",
    note: public.PipelineNote = "",
    revision: public.PipelineRevision = "",
    checkpoint: public.PipelineCheckpoint = None,
    role: public.PipelineRole = "user",
) -> dict[str, Any]:
    """Append one validated action and producer role to a saved session."""
    return pipeline.continue_pipeline(pipeline_id, action, note, revision, checkpoint, role)


@mcp.tool(title=TOOL_TITLES["mathcase_guided_step"], annotations=PIPELINE_ACTION)
@_guard
def mathcase_guided_step(
    pipeline_id: public.PipelineId = "",
    step: public.GuidedStep = "",
    note: public.PipelineNote = "",
    checkpoint: public.PipelineCheckpoint = None,
    role: public.PipelineRole = "user",
) -> dict[str, Any]:
    """Append one ordered provider-free guided session step.

    The caller supplies the content; MathCase enforces ordering, bounded
    counterexample searches, receipts and unsupported-claim refusal.
    """
    return pipeline.guided_step(pipeline_id, step, note, checkpoint, role)


@mcp.tool(title=TOOL_TITLES["mathcase_pipeline_status"], annotations=READ_ONLY)
@_guard
def mathcase_pipeline_status(pipeline_id: public.PipelineId = "", checkpoint: public.PipelineCheckpoint = None) -> dict[str, Any]:
    """Read a portable checkpoint or current in-memory session status."""
    return pipeline.pipeline_status(pipeline_id, checkpoint)


@mcp.tool(title=TOOL_TITLES["mathcase_get_lean_revision_case"], annotations=READ_ONLY)
@_guard
def mathcase_get_lean_revision_case() -> dict[str, Any]:
    """Return the fixed local Lean target, assumptions, helper lemma and replay boundary."""
    return lean_revision.case_info()


@mcp.tool(title=TOOL_TITLES["mathcase_check_lean_revision"], annotations=READ_ONLY)
@_guard
def mathcase_check_lean_revision(source: str, target: str = lean_revision.TARGET, attempt_label: str = "") -> dict[str, Any]:
    """Compile one source revision against the frozen Lean-core target."""
    return lean_revision.check_lean_revision(source, target, attempt_label)


@mcp.tool(title=TOOL_TITLES["mathcase_replay_lean_revision"], annotations=READ_ONLY)
@_guard
def mathcase_replay_lean_revision(receipt: dict[str, Any]) -> dict[str, Any]:
    """Replay a saved Lean revision receipt against the pinned target."""
    return lean_revision.replay_lean_revision(receipt)


if __name__ == "__main__":
    mcp.run("stdio")

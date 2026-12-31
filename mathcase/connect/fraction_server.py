"""Public MCP tools shared by the stdio bundle, source connector and HTTP adapter."""

import base64
import functools
import logging
from collections.abc import Callable
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.types import Icon, ToolAnnotations
from pydantic import Field, SkipValidation, WithJsonSchema

from mathcase import case
from mathcase.connect import catalog, coverage, decimal_arithmetic_v2, fractions, midpoint, pipeline, projection as P, structured_math
from mathcase.connect.fraction_app import build_fraction_app
from mathcase.connect.answer_printout import (
    ANSWER_TOOL_NAMES, attach_answer_board_url, checked_line, compact_tool_result, wrap_answer_tool,
)
from mathcase.connect.tool_results import (
    ArithmeticCheck, CatalogMatches, Evidence, FractionCheck, Matches, MidpointCheck, Payload, PipelineState, ReceiptReplay, Result,
)


VERSION = "1.23.0"
READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

BRAND_DIR = P.PROJECT_ROOT / "assets" / "mathcase-branding-kit"
ICON_ROUTE = "/mathcase-icon.png"
WEBSITE = "https://darthceltic.github.io/mathcase/"
LOGGER = logging.getLogger(__name__)


def server_icon(public_origin: str = "") -> Icon:
    """Use a same-origin image on HTTPS and a compact offline image on stdio."""
    if public_origin:
        return Icon(src=public_origin + ICON_ROUTE, mime_type="image/png", sizes=["256x256"])
    image = (BRAND_DIR / "mathcase-icon-64.png").read_bytes()
    return Icon(src="data:image/png;base64," + base64.b64encode(image).decode("ascii"),
                mime_type="image/png", sizes=["64x64"])


PIPELINE_ACTION = ToolAnnotations(
    read_only_hint=False,
    # These actions create or update a portable saved session/checkpoint.  They
    # never delete receipts, but they are state-changing operations and must not
    # be presented to a directory as read-only lookups.
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=False,
)

TOOL_TITLES = {
    "mathcase_check_fraction": "Check a fraction identity",
    "mathcase_find_fraction_case": "Find a fraction case",
    "mathcase_get_fraction_evidence": "Read fraction evidence",
    "mathcase_find_case": "Find a MathCase case",
    "mathcase_get_evidence": "Read case evidence",
    "mathcase_check_case": "Run a registered math check",
    "mathcase_replay": "Replay a MathCase receipt",
    "mathcase_get_coverage": "View the math coverage map",
    "mathcase_plain_question": "Answer a plain math question",
    "mathcase_check_math": "Check a math result",
    "mathcase_get_guided_prompt": "Read the guided problem-solving prompt",
    "mathcase_start_pipeline": "Start a MathCase session",
    "mathcase_continue_pipeline": "Continue a MathCase session",
    "mathcase_guided_step": "Advance a guided math session",
    "mathcase_pipeline_status": "Read MathCase session status",
    "mathcase_find_midpoint_case": "Find a triangle midpoint case",
    "mathcase_get_midpoint_evidence": "Read midpoint evidence",
    "mathcase_check_midpoint": "Check a triangle midpoint",
    "mathcase_check_arithmetic": "Check exact arithmetic",
    "mathcase_verify_arithmetic_receipt": "Replay an arithmetic receipt",
    "mathcase_verify_case": "Replay an exact-case receipt",
    "mathcase_overview": "View the MathCase overview",
    "mathcase_r0b_receipt": "Read the R0b receipt",
    "mathcase_system_map": "View the MathCase system map",
}

SERVER_INSTRUCTIONS = (
    "MathCase exposes bounded mathematical checks, evidence and receipt replay, "
    "plain-language intake, and reviewable session records. Tool results include "
    "the stated scope, source metadata and a refusal code when an input is not "
    "supported. The connector does not call an AI service and does not spend paid "
    "credits. It makes no provider calls and does not call an AI service. Session actions create portable records and "
    "do not delete prior receipts. Forward the entire structuredContent.data.receipt object to "
    "mathcase_replay without editing or retyping it. Short hashes are display prefixes only. "
    "Select a locally captured reference when available. "
    "A matching replay does not make a false claim true. Show the first Markdown printout block from a tool result "
    "to the person as given; you may add context, but do not change its verdict or working."
)


def register_tool(server: MCPServer, function: Callable[..., Any], annotations: ToolAnnotations):
    """Register a tool with a stable directory title and policy hints."""
    try:
        title = TOOL_TITLES[function.__name__]
    except KeyError as exc:
        raise RuntimeError(f"Missing human-readable title for {function.__name__}") from exc
    registered = wrap_answer_tool(function) if function.__name__ in ANSWER_TOOL_NAMES else compact_tool_result(function)
    options = {"title": title, "annotations": annotations}
    if function.__name__ in ANSWER_TOOL_NAMES:
        options["structured_output"] = False
    return server.tool(**options)(registered)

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

TargetDenominator = Annotated[
    str, Field(description="Denominator n in 4/n, written as a decimal string of up to 80 digits. Use n >= 2."),
]
UnitDenominators = Annotated[
    list[str],
    Field(description="Three distinct denominators x, y, z in 1/x + 1/y + 1/z, in any order. "
                      "Use positive decimal strings of up to 80 digits each."),
]
CaseId = Annotated[str, Field(description="Case ID returned by mathcase_find_case, for example egyptian-fractions.")]
SearchQuestion = Annotated[
    str, Field(description="Search words or a question, up to 500 characters. Leave empty to list all cases."),
]
PipelineClaim = Annotated[str, Field(description="Mathematical claim or question in plain text, up to 4,000 characters.")]
CoverageSection = Annotated[str, Field(description="Leave empty for the coverage map, or registry, replays, session.")]
CoverageOffset = Annotated[int, Field(description="First row of a registry or replays page.")]
PipelineTitle = Annotated[str, Field(description="Optional display name for this run, up to 200 characters.")]
PipelineId = Annotated[
    str, Field(description="ID from data.pipeline.pipeline_id for a run in this server process. "
                           "You can omit it when supplying checkpoint."),
]
PipelineAction = Annotated[
    str, Field(description="Choose an action from data.next_actions in the last pipeline response, "
                           "for example clarify_claim, accept_case, select_case, request_explanation or reuse_checked_step. "
                           "accept_case accepts the sole bounded suggestion with an empty note; for several suggestions, "
                           "put one suggested registry case ID in note. select_case remains the explicit review path. "
                           "Guided actions are guided_pose, guided_try_small_cases, guided_conjecture, guided_attack, "
                           "guided_choose_method, guided_check and guided_write_up."),
]
GuidedStep = Annotated[
    str, Field(description="Ordered guided-loop step: pose, try_small_cases, conjecture, attack, choose_method, check or write_up."),
]
PipelineNote = Annotated[str, Field(description="Text to record for add_result or report_issue, up to 4,000 characters.")]
PipelineRevision = Annotated[str, Field(description="Replacement claim text for revise_claim, up to 4,000 characters.")]
PipelineRole = Annotated[
    str,
    Field(description="Producer label for this event: user, proposer, formalizer, critic, or explainer. Defaults to user."),
]
PipelineCheckpoint = Annotated[
    dict[str, Any] | None,
    Field(description="Complete data.checkpoint object from the previous pipeline response. "
                      "Supply it unchanged to resume on a different client or after a restart."),
]

StructuredKind = Annotated[
    Literal[
        "evaluate", "identity", "simplify", "roots", "factorization", "linear_system", "inequality",
        "gcd", "lcm", "modular", "modular_inverse", "congruences", "divisibility",
        "primality", "integer_factorization", "base_conversion", "factorial", "choose",
        "permutations", "sequence_sum", "sequence_term", "idoneal", "robin", "prime_count", "recurrence_term", "recurrence_sum", "derivative", "antiderivative",
        "definite_integral", "limit", "tangent_line", "matrix_sum", "matrix_product",
        "determinant", "matrix_inverse", "linear_solve", "matrix_rank", "eigenpair",
        "mean", "median", "mode", "range", "variance", "sample_variance", "standard_deviation", "sample_standard_deviation",
        "quartiles", "iqr", "five_number_summary", "outliers", "z_score", "binomial_probability",
        "circle_area", "circle_circumference", "rectangle_area", "rectangle_perimeter",
        "triangle_area", "cube_volume", "pythagoras", "distance", "slope", "midpoint",
        "line_through_points", "unit_conversion",
        "ratio_simplify", "ratio_equal", "proportion", "unit_rate", "percent_change", "simple_interest", "linear_systems",
        "power", "root", "log", "power_identity", "sin", "cos", "tan",
        "complex_add", "complex_subtract", "complex_multiply", "complex_divide",
        "complex_conjugate", "complex_modulus_squared", "finite_claim",
    ],
    Field(description="Formal exact kind: algebra, number theory, counting, sequence, calculus, matrix, statistics, geometry, ratios, rates, units, powers, roots, logarithms, trigonometry or rectangular complex arithmetic documented in the coverage map."),
]
StructuredExpression = Annotated[
    str,
    Field(description="Formal exact expression using integers, fractions, variables, parentheses and + - * / ^; no English."),
]


def _guard(function: Callable[..., Any]) -> Callable[..., Any]:
    """Return policy refusals as structured tool results, not server crashes."""

    @functools.wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        try:
            return function(*args, **kwargs)
        except P.ConnectRefusal as refusal:
            return {"contract": P.CONTRACT, **refusal.as_dict()}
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


def _plain_question_decline(claim: Any, refusal: P.ConnectRefusal) -> Result[Payload]:
    """Project front-door input refusals into the board's plain-question shape."""
    code = refusal.code
    if code == "PIPELINE_INPUT_INVALID":
        if isinstance(claim, str) and claim.strip():
            answer = "That question is too long or contains unsupported control characters, so I did not run a checker."
        else:
            answer = "I need a mathematical question before I can check anything."
        questions = [
            "What exact calculation or claim should I read?",
            "Which numbers, units, or assumptions should I use?",
        ]
    elif code == "ARITHMETIC_INPUT_INVALID":
        answer = "I could not read that as one supported exact arithmetic question, so I did not run a checker."
        questions = [
            "Can you rewrite it as one expression or equality with the numbers visible?",
            "Which operation and values should I check?",
        ]
    else:
        answer = f"I could not safely read that question ({code}), so I did not run a checker."
        questions = [
            "What exact mathematical claim should I check?",
            "Can you give one operation and its inputs?",
        ]
    result = P.envelope(
        {
            "schema": "mathcase-plain-question-v1",
            "question": claim if isinstance(claim, str) else "",
            "answer_sentence": answer,
            "how_worked": ["Preserved the original wording", "No supported checker ran"],
            "not_checked": "No checker ran; the wording needs one clarification before a safe result.",
            "status": "NEEDS_REVIEW",
            "questions": questions,
            "category": "plain-question-decline",
            "decline_code": code,
            "receipt": None,
            "receipt_sha256": None,
            "pipeline_id": None,
        },
        sources=["mathcase/connect/pipeline.py", "mathcase/connect/fraction_server.py"],
        untrusted=["question", "answer_sentence", "how_worked", "not_checked"],
    )
    # Keep the standard tool error code at the transport boundary as well as
    # the richer plain-question decline payload.
    result["code"] = code
    result["reason"] = answer
    return result


@_guard
def mathcase_find_fraction_case(question: str) -> Result[Matches]:
    """Find a catalog entry matching a unit-fraction question or expression."""
    return fractions.find_case(question)


@_guard
def mathcase_get_fraction_evidence(case_id: str) -> Result[Evidence]:
    """Return the scope, example input and citation for a unit-fraction case."""
    return fractions.get_evidence(case_id)


@_guard
def mathcase_check_fraction(n: TargetDenominator, denominators: UnitDenominators) -> Result[FractionCheck]:
    """Test a supplied equality 4/n = 1/x + 1/y + 1/z using exact integer cross-products.
    Example: n="157", denominators=["40","2094","6575160"]. Supply positive decimal strings,
    n >= 2, and three distinct denominators. Return the verdict and the board_url unchanged."""
    result = attach_answer_board_url(fractions.check_fraction(n, denominators))
    if P.private_session():
        result["data"]["engine_revision"] = P.ENGINE_REVISION
    return result


@_guard
def mathcase_start_pipeline(claim: PipelineClaim, title: PipelineTitle = "") -> Result[PipelineState]:
    """Create a reviewable session record from one plain-text claim.

    The operation creates a new saved checkpoint and does not delete or overwrite
    existing records. It records a bounded interpretation when available; it
    does not run Lean."""
    return pipeline.start_pipeline(claim, title)


@_guard
def mathcase_plain_question(claim: PipelineClaim) -> Result[Payload]:
    """Answer one plain-language question with the same projection as the board.

    The engine owns the answer sentence, worked-out steps, unchecked limit,
    status, and replayable receipt.  This tool never calls an AI service or runs
    Lean for an individual question.
    """
    try:
        envelope = pipeline.start_pipeline(claim)
    except P.ConnectRefusal as refusal:
        return _plain_question_decline(claim, refusal)
    state = envelope["data"]["pipeline"]
    formalization = state.get("formalization", {})
    receipt = formalization.get("native_receipt")
    if not isinstance(receipt, dict):
        receipt = None
    answer = formalization.get("plain_answer")
    if not isinstance(answer, str) or not answer:
        answer = formalization.get("teaching") or "I need your interpretation before I can check this safely."
    worked = formalization.get("breakdown")
    if not isinstance(worked, list) or not worked:
        worked = ["Preserved the question", "No supported checker ran"]
    not_checked = formalization.get("model_note")
    if not isinstance(not_checked, str) or not not_checked:
        not_checked = (
            checked_line(receipt)
            if receipt is not None
            else "No checker ran; the wording needs one clarification before a safe result."
        )
    return attach_answer_board_url(P.envelope(
        {
            "schema": "mathcase-plain-question-v1",
            "question": state.get("claim", claim),
            "answer_sentence": answer,
            "how_worked": worked,
            "not_checked": not_checked,
            "status": state.get("status"),
            "questions": formalization.get("questions", []),
            "category": formalization.get("problem_category"),
            "structured_kind_hint": formalization.get("structured_kind_hint"),
            "open_problem_name": formalization.get("open_problem_name"),
            "receipt": receipt,
            "receipt_sha256": receipt.get("receipt_sha256") if receipt else None,
            "pipeline_id": state.get("pipeline_id"),
        },
        sources=["mathcase/connect/pipeline.py", "mathcase/connect/fraction_server.py"],
        untrusted=["question", "answer_sentence", "how_worked", "not_checked"],
    ))


@_guard
def mathcase_check_math(
    kind: StructuredKind, problem: StructuredExpression, answer: StructuredExpression,
) -> Result[Payload]:
    """Check formal exact mathematics without interpreting English.

    ``evaluate`` compares closed rational expressions. ``identity`` and
    ``simplify`` compare polynomial or rational-function forms over rational
    variables. ``roots``, ``factorization``, ``linear_system`` and
    ``inequality`` use the Rung 2 exact algebra boundary; whole-number and
    counting kinds use the Rung 3 exact certificate boundary; calculus kinds
    use exact symbolic differentiation and rational polynomial calculus; matrix kinds
    use bounded exact rational linear algebra and exact 2x2/3x3 systems; power, root,
    log, trigonometric and rectangular complex kinds use exact rational/symbolic standard-domain checks. The result is
    bounded by the expression, token, variable, degree and witness limits
    returned in the receipt.
    """
    result = attach_answer_board_url(structured_math.check_math(kind, problem, answer))
    result["data"]["engine_revision"] = P.ENGINE_REVISION
    return result


@_guard
def mathcase_get_guided_prompt() -> Result[Payload]:
    """Return the ordered pose-to-write-up prompt and receipt claim rules."""
    return pipeline.guided_prompt()


@_guard
def mathcase_continue_pipeline(
    pipeline_id: PipelineId = "", action: PipelineAction = "", note: PipelineNote = "",
    revision: PipelineRevision = "", checkpoint: PipelineCheckpoint = None, role: PipelineRole = "user",
) -> Result[PipelineState]:
    """Append one validated action to a saved session record.

    The operation changes only that session's checkpoint; it does not delete
    prior receipts. Actions and notes are recorded as caller-supplied observations."""
    return pipeline.continue_pipeline(pipeline_id, action, note, revision, checkpoint, role)


@_guard
def mathcase_guided_step(
    pipeline_id: PipelineId = "", step: GuidedStep = "", note: PipelineNote = "",
    checkpoint: PipelineCheckpoint = None, role: PipelineRole = "user",
) -> Result[PipelineState]:
    """Append one ordered step to a provider-free guided session.

    The session records caller-supplied questions, observations, methods and
    prose while enforcing step order, bounded attacks, receipts and claim
    citations for the first-slice examples. It changes the session record only.
    """
    return pipeline.guided_step(pipeline_id, step, note, checkpoint, role)


@_guard
def mathcase_pipeline_status(pipeline_id: PipelineId = "", checkpoint: PipelineCheckpoint = None) -> Result[PipelineState]:
    """Replay data.checkpoint to recover its status and events, or read a live pipeline_id."""
    return pipeline.pipeline_status(pipeline_id, checkpoint)


@_guard
def mathcase_find_midpoint_case(question: str) -> Result[Matches]:
    """Find a catalog entry matching a right-triangle midpoint question."""
    return midpoint.find_case(question)


@_guard
def mathcase_get_midpoint_evidence(case_id: str) -> Result[Evidence]:
    """Return theorem source, coordinate example and scope for a midpoint case."""
    return midpoint.get_evidence(case_id)


@_guard
def mathcase_check_midpoint(A: PointArgument, B: PointArgument, C: PointArgument) -> Result[MidpointCheck]:
    """Check perpendicular vectors at A and three midpoint distances with exact integer arithmetic.
    Example: A=[0,0], B=[1,0], C=[0,2]. Supply coordinates in [-1000000,1000000].
    The result includes the exact verdict, receipt and board URL."""
    return midpoint.check_midpoint(A, B, C)


@_guard
def mathcase_check_arithmetic(claim: str) -> Result[ArithmeticCheck]:
    """Evaluate a closed exact equality and return a versioned arithmetic receipt.
    Finite decimals may have a leading dot (``.5``); recurring decimals and
    factorial notation are declined instead of being silently rewritten.
    This check does not run Lean."""
    result = decimal_arithmetic_v2.check_arithmetic(claim)
    if P.private_session():
        result["data"]["engine_revision"] = P.ENGINE_REVISION
    return result


@_guard
def mathcase_verify_arithmetic_receipt(receipt: dict[str, Any]) -> Result[ReceiptReplay]:
    """Replay a current arithmetic receipt or classify an affected legacy one.
    A changed claim, verdict or digest is refused; an old interpretation whose
    operands change is returned as superseded and cannot be reused as current evidence."""
    return decimal_arithmetic_v2.verify_arithmetic_receipt(receipt)


CasePacketArgument = Annotated[str, SkipValidation(), WithJsonSchema({"type": "object"})]
CaseInputs = Annotated[
    CasePacketArgument, Field(description="JSON object containing the selected case's arguments. "
                                          "Follow data.example_input from mathcase_get_evidence."),
]
ReplayPacket = Annotated[
    CasePacketArgument, Field(description="Complete saved receipt or exact-case packet as a JSON object, "
                                          "including its schema and digest."),
]


class CaseReplay(Payload):
    status: Literal["REPLAY_MATCH"]
    case_id: str
    case_sha256: str
    verdict: str
    scope: str
    checker: dict[str, str]
    receipt: dict[str, Any]
    board_url: str


@_guard
def mathcase_verify_case(packet: CasePacketArgument) -> Result[CaseReplay]:
    """Replay a versioned exact-case packet for a fraction or coordinate midpoint."""
    return case.verify_case(packet)


@_guard
def mathcase_find_case(question: SearchQuestion = "") -> Result[CatalogMatches]:
    """Search the registered check catalog by question text or search words. Shows at most 25 registry rows; mathcase_get_coverage section=registry pages the rest."""
    return catalog.find_case(question)


@_guard
def mathcase_get_evidence(case_id: CaseId) -> Result[Payload]:
    """Return a registered case's assumptions, source, evidence type and example input."""
    return catalog.get_evidence(case_id)


@_guard
def mathcase_check_case(case_id: CaseId, inputs: CaseInputs) -> Result[Payload]:
    """Run one registered checker against a JSON input object and return its receipt or refusal."""
    result = attach_answer_board_url(catalog.check_case(case_id, inputs))
    result["data"]["engine_revision"] = P.ENGINE_REVISION
    return result


@_guard
def mathcase_replay(packet: ReplayPacket) -> Result[Payload]:
    """Replay the unedited receipt object or exact-case packet."""
    report: dict[str, int] = {}
    result = catalog.replay(packet, report)
    if result["data"].get("verdict") != "RECEIPT_VERIFIED":
        # Standalone case packets retain their original wire contract.
        return result
    result["data"]["replay_report"] = {
        "outcome": "match",
        "recomputed": bool(report.get("recomputed", 0)),
        "engine_revision": P.ENGINE_REVISION,
        "linked_runs": {key: report[key] for key in ("recomputed", "checked_only") if key in report},
    }
    return result


@_guard
def mathcase_get_coverage(section: CoverageSection = "", offset: CoverageOffset = 0) -> Result[Payload]:
    """Return the engine-generated map of supported math kinds and boundaries.

    Optional section: registry or replays (10 rows a page, from offset) or session (role prompts)."""
    if not section:
        result = coverage.get_map()
        result["data"] = {**result["data"], "intake": catalog.intake_state()}
        return result
    if section == "session":
        return pipeline.session_contract()
    return catalog.inventory_page(section, offset)


CATALOG_TOOLS = (
    mathcase_find_case, mathcase_get_evidence, mathcase_check_case, mathcase_replay,
    mathcase_get_coverage, mathcase_plain_question, mathcase_check_math, mathcase_get_guided_prompt,
)


class CatalogServer(MCPServer):
    """Keep the 1.2 names callable for saved prompts while publishing the compact catalog."""

    compatibility_names = {
        "mathcase_find_fraction_case", "mathcase_get_fraction_evidence",
        "mathcase_find_midpoint_case", "mathcase_get_midpoint_evidence", "mathcase_check_midpoint",
        "mathcase_check_arithmetic", "mathcase_verify_arithmetic_receipt", "mathcase_verify_case",
    }

    async def list_tools(self):
        return [tool for tool in await super().list_tools() if tool.name not in self.compatibility_names]


def create_server(*, include_local: bool = False, name: str = "mathcase", version: str = VERSION,
                  public_origin: str = "", compact: bool = False) -> MCPServer:
    """Serve the legacy HTTP surface or the expanded local checks."""
    server_type = CatalogServer if compact else MCPServer
    server = server_type(
        name=name, title="MathCase", version=version, website_url=WEBSITE, icons=[server_icon(public_origin)],
        instructions=SERVER_INSTRUCTIONS,
        extensions=[build_fraction_app(
            mathcase_check_fraction,
            annotations=READ_ONLY,
            answer_tools=(mathcase_plain_question, mathcase_check_math, mathcase_check_case),
        )],
    )
    read_only = [mathcase_find_fraction_case, mathcase_get_fraction_evidence, mathcase_pipeline_status]
    if compact:
        if not include_local:
            raise ValueError("The compact catalog requires the full set of checkers.")
        # The directory release keeps guided sessions out of the hosted
        # extended toolset until the receipt-linking acceptance tests pass.
        read_only.extend(tool for tool in CATALOG_TOOLS if tool is not mathcase_get_guided_prompt)
    else:
        read_only.extend([mathcase_get_guided_prompt, mathcase_plain_question, mathcase_check_math])
    if include_local:
        read_only.extend([
            mathcase_find_midpoint_case, mathcase_get_midpoint_evidence, mathcase_check_midpoint,
            mathcase_check_arithmetic, mathcase_verify_arithmetic_receipt, mathcase_verify_case,
        ])
    for tool in read_only:
        if tool.__name__ in ANSWER_TOOL_NAMES:
            continue
        register_tool(server, tool, READ_ONLY)
    for tool in (mathcase_start_pipeline, mathcase_continue_pipeline):
        register_tool(server, tool, PIPELINE_ACTION)
    if not compact:
        register_tool(server, mathcase_guided_step, PIPELINE_ACTION)
    return server


if __name__ == "__main__":
    create_server(include_local=True, compact=True).run("stdio")

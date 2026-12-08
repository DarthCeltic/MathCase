"""MCP Apps resource for the existing fraction identity tool."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp.server.apps import Apps
from mcp.types import ToolAnnotations

from mathcase.connect.answer_printout import ANSWER_APP_HTML_PATH, ANSWER_APP_URI, wrap_answer_tool

URI = "ui://mathcase/fraction-identity-v1.html"
CHECK_TOOL = "mathcase_check_fraction"
HTML_PATH = Path(__file__).with_name("fraction_app.html")


def build_fraction_app(
    check_tool: Callable[[str, list[str]], dict[str, Any]], *, annotations: ToolAnnotations,
    answer_tools: tuple[Callable[..., Any], ...] = (),
) -> Apps:
    """Bind released checker tools to self-contained MCP Apps resources."""
    app = Apps()
    app.add_html_resource(
        URI,
        HTML_PATH.read_text(encoding="utf-8"),
        name="mathcase-fraction-identity",
        title="Check a fraction",
        description="An editable exact check of one supplied unit-fraction equality.",
        prefers_border=False,
    )
    app.tool(resource_uri=URI, name=CHECK_TOOL, title="Check a fraction identity", annotations=annotations)(wrap_answer_tool(check_tool))
    if answer_tools:
        app.add_html_resource(
            ANSWER_APP_URI,
            ANSWER_APP_HTML_PATH.read_text(encoding="utf-8"),
            name="mathcase-answer-printout",
            title="MathCase answer",
            description="A safe chalkboard printout of a checked answer and its receipt.",
            prefers_border=False,
        )
        for tool in answer_tools:
            # Import lazily to avoid the fraction_server -> fraction_app cycle.
            from mathcase.connect.fraction_server import TOOL_TITLES
            app.tool(
                resource_uri=ANSWER_APP_URI,
                name=tool.__name__,
                title=TOOL_TITLES[tool.__name__],
                annotations=annotations,
            )(wrap_answer_tool(tool))
    return app

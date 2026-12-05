"""MCP Apps resource for the existing fraction identity tool."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp.server.apps import Apps
from mcp.types import ToolAnnotations


URI = "ui://mathcase/fraction-identity-v1.html"
CHECK_TOOL = "mathcase_check_fraction"
HTML_PATH = Path(__file__).with_name("fraction_app.html")


def build_fraction_app(
    check_tool: Callable[[str, list[str]], dict[str, Any]], *, annotations: ToolAnnotations
) -> Apps:
    """Bind the released checker to a sandboxed, self-contained UI resource."""
    app = Apps()
    app.add_html_resource(
        URI,
        HTML_PATH.read_text(encoding="utf-8"),
        name="mathcase-fraction-identity",
        title="Check a fraction",
        description="An editable exact check of one supplied unit-fraction equality.",
        prefers_border=False,
    )
    app.tool(resource_uri=URI, name=CHECK_TOOL, title="Check a fraction identity", annotations=annotations)(check_tool)
    return app

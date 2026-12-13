import json
from typing import Any

from mcp.types import CallToolResult, TextContent


def error(message: str, stats: dict[str, Any] | None = None) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=message)],
        is_error=True,
        structured_content={"stats": stats} if stats is not None else None,
    )


def search_result(tools: list[dict[str, Any]], stats: dict[str, Any]) -> CallToolResult:
    visible = [
        {key: value for key, value in tool.items() if key != "score"} for tool in tools
    ]
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps({"tools": visible}))],
        structured_content={"tools": tools, "stats": stats},
    )

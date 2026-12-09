from mcp.types import Tool
from toolrouter.shared.catalog import ServerRecord, ToolRecord
from toolrouter.shared.ids import is_valid_tool_id, tool_id

from ..config.model import ServerConfig


def build_server(
    config: ServerConfig, tools: list[Tool]
) -> tuple[ServerRecord, list[str]]:
    records = []
    skipped = []
    seen = set()
    for tool in tools:
        identifier = tool_id(config.name, tool.name)
        if tool.name in config.disabled_tools:
            skipped.append(f"{tool.name}: disabled")
        elif not is_valid_tool_id(identifier):
            skipped.append(f"{tool.name}: invalid id")
        elif tool.name in seen:
            skipped.append(f"{tool.name}: duplicate")
        else:
            seen.add(tool.name)
            records.append(
                ToolRecord(
                    id=identifier,
                    server=config.name,
                    name=tool.name,
                    description=tool.description or "No description.",
                    input_schema=(
                        tool.input_schema
                        if tool.input_schema is not None
                        else {"type": "object", "properties": {}}
                    ),
                    read_only=tool.annotations.read_only_hint
                    if tool.annotations
                    else None,
                )
            )
    return ServerRecord(config.name, config.description, tuple(records)), skipped

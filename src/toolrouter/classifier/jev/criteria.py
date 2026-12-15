"""The option text Jev reads for a server and for a tool, and the catch-all texts."""

import re

from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.shared.catalog import ServerRecord, ToolRecord

NO_SERVER = "No listed service can do this task."
NO_TOOL = "None of these tools does this task."

_WHITESPACE = re.compile(r"\s+")


def tool_option(tool: ToolRecord, settings: JevSettings) -> str:
    """A tool's description, trimmed, with up to a few input parameter names."""
    text = _clip(_collapse(tool.description), settings.description_chars)
    names = _input_names(tool, settings.input_names)
    if names:
        text += f" Inputs: {', '.join(names)}."
    return text


def server_option(server: ServerRecord, settings: JevSettings) -> str:
    """A server's description, with up to a few of its tool names."""
    text = server.description
    names = [tool.name for tool in server.tools[: settings.server_tool_names]]
    if names:
        text += f" Tools: {', '.join(names)}."
    return text


def _collapse(text: str) -> str:
    return _WHITESPACE.sub(" ", text).strip()


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    head = text[:limit]
    space = head.rfind(" ")
    return head[:space] if space > 0 else head


def _input_names(tool: ToolRecord, limit: int) -> list[str]:
    properties = list(tool.input_schema.get("properties", {}))
    required = [name for name in tool.input_schema.get("required", []) if name in properties]
    chosen = required + [name for name in properties if name not in set(required)]
    return chosen[:limit]

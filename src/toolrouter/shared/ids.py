"""Tool ids: `<server>__<tool>`, for example `github__create_issue`."""

import re

SEPARATOR = "__"
SERVER_NAME = re.compile(r"^[a-z][a-z0-9]{0,19}$")
TOOL_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def tool_id(server: str, tool: str) -> str:
    """Join a server name and a tool name: "github", "create_issue" -> "github__create_issue"."""
    return f"{server}{SEPARATOR}{tool}"


def split_tool_id(value: str) -> tuple[str, str]:
    """Split an id at the first "__" into server and tool. Raises ValueError if there is no "__"."""
    server, separator, tool = value.partition(SEPARATOR)
    if not separator:
        raise ValueError(f"tool id {value!r} has no {SEPARATOR!r}")
    return server, tool


def is_valid_tool_id(value: str) -> bool:
    """True if the whole id is 1 to 64 letters, digits, "_" or "-"."""
    return TOOL_ID.fullmatch(value) is not None

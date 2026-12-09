"""Temporary test contract from PROJECT.md."""

import re

SERVER_NAME = re.compile(r"^[a-z][a-z0-9]{0,19}$")
TOOL_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def tool_id(server: str, tool: str) -> str:
    return f"{server}__{tool}"


def is_valid_tool_id(value: str) -> bool:
    return TOOL_ID.fullmatch(value) is not None

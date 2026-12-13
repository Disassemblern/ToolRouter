from copy import deepcopy
from typing import Any

from mcp.types import Tool

SEARCH_DESCRIPTION = (
    "Find the tools that can do a task. Fill every field. In query, say in one short "
    "sentence what you want to do, and name the service if you know it, for example: open "
    "an issue in the GitHub repo acme/web. In goal, say what you and the user are working "
    "on: the problem, and which project, repository, files, database or channel it is "
    "about. In reason, say why you need a tool at this step. In expected, say what the "
    "tool should return or change, and whether it should only read. Returns up to 5 tools "
    "with their input schemas. Then run one with call_tool."
)

CALL_DESCRIPTION = (
    "Run a tool that search_tools found. Use the tool name exactly as search_tools "
    "returned it, and give arguments that match its input schema."
)

FREE_DESCRIPTION = (
    "Find the tools that can do a task. In query, say in one short sentence what you want "
    "to do, and name the service if you know it, for example: open an issue in the GitHub "
    "repo acme/web. In context, add a few sentences of background from the conversation "
    "that help choose the right tool. Returns up to 5 tools with their input schemas. "
    "Then run one with call_tool."
)

SEARCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "description": "One short sentence: what you want to do. "
            "Name the service if you know it.",
        },
        "goal": {
            "type": "string",
            "maxLength": 300,
            "description": "What you and the user are working on: the "
            "problem, and which project, repository, "
            "files, database or channel it is about.",
        },
        "reason": {
            "type": "string",
            "maxLength": 300,
            "description": "Why you need a tool at this step.",
        },
        "expected": {
            "type": "string",
            "maxLength": 300,
            "description": "What the tool should return or change, "
            "and whether it should only read.",
        },
        "limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5},
    },
    "required": ["query", "goal", "reason", "expected"],
}

CALL_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {
            "type": "string",
            "description": "A tool name returned by search_tools.",
        },
        "arguments": {
            "type": "object",
            "description": "Arguments that match the tool's input schema.",
        },
    },
    "required": ["name"],
}


def meta_tools(free: bool) -> list[Tool]:
    schema = deepcopy(SEARCH_SCHEMA)
    if free:
        props = schema["properties"]
        for field in ("goal", "reason", "expected"):
            del props[field]
        props["context"] = {"type": "string", "maxLength": 900}
        schema["required"] = ["query", "context"]
    return [
        Tool(
            name="search_tools",
            description=FREE_DESCRIPTION if free else SEARCH_DESCRIPTION,
            input_schema=schema,
        ),
        Tool(
            name="call_tool",
            description=CALL_DESCRIPTION,
            input_schema=deepcopy(CALL_SCHEMA),
        ),
    ]

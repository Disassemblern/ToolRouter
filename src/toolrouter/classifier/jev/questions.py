"""Build the Jev request bodies: the questions, the size checks and the packing."""

import json
from typing import Any

from toolrouter.classifier.jev.criteria import NO_SERVER, NO_TOOL, server_option, tool_option
from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.classifier.jev.state import build_state
from toolrouter.shared.catalog import Catalog, ServerRecord
from toolrouter.shared.ranking import ClassifierError, SearchRequest

NONE_OF_THESE = "none_of_these"
_MAX_TOOLS = 254
_ONE_QUESTION_LIMIT = 30000  # the state plus one tool question
_BODY_LIMIT = 60000  # the state plus all of a body's questions

_ASSISTANT = (
    'An AI assistant wants to do the task in "task". When present, "goal" is what it and the user '
    'are working on, "reason" is why it needs a tool now, "expected" is what the tool should return '
    'or change, "context" is background from its conversation, and "environment" holds facts about its setup.'
)
_SERVER_INSTRUCTIONS = f"{_ASSISTANT} Which service should do the task?"
_CHANGES_INSTRUCTIONS = (
    'Does the task in "task" create, change, send or delete something, rather than only read, list '
    'or look something up? "expected", when present, says what the result should be.'
)


def build_requests(request: SearchRequest, catalog: Catalog, settings: JevSettings) -> list[dict[str, Any]]:
    """The request bodies for one search. Empty for an empty catalog. Raises on a server too big."""
    if not catalog.servers:
        return []
    state = build_state(request, settings)
    state_tokens = _tokens(state)
    header = {"server": _server_question(catalog, settings)}
    header_tokens = _tokens(header["server"])
    if settings.read_write_weight > 0:
        header["changes"] = _changes_question()
        header_tokens += _tokens(header["changes"])
    tool_questions = _tool_questions(catalog, settings, state_tokens)
    return _pack(settings.model, state, state_tokens, header, header_tokens, tool_questions)


def _tool_questions(
    catalog: Catalog, settings: JevSettings, state_tokens: int
) -> list[tuple[str, dict[str, Any], int]]:
    questions = []
    for server in catalog.servers:
        if len(server.tools) > _MAX_TOOLS:
            raise ClassifierError(f"too_many_tools:{server.name}")
        question = _tools_question(server, settings)
        tokens = _tokens(question)
        if state_tokens + tokens > _ONE_QUESTION_LIMIT:
            raise ClassifierError(f"too_many_tools:{server.name}")
        questions.append((f"tools_{server.name}", question, tokens))
    return questions


def _pack(
    model: str,
    state: dict[str, str],
    state_tokens: int,
    header: dict[str, Any],
    header_tokens: int,
    tool_questions: list[tuple[str, dict[str, Any], int]],
) -> list[dict[str, Any]]:
    bodies: list[dict[str, Any]] = []
    questions = dict(header)
    used = state_tokens + header_tokens
    in_body = 0
    for key, question, tokens in tool_questions:
        if in_body and used + tokens > _BODY_LIMIT:
            bodies.append(_body(model, state, questions))
            questions, used, in_body = {}, state_tokens, 0
        questions[key] = question
        used += tokens
        in_body += 1
    bodies.append(_body(model, state, questions))
    return bodies


def _server_question(catalog: Catalog, settings: JevSettings) -> dict[str, Any]:
    criteria = {server.name: server_option(server, settings) for server in catalog.servers}
    criteria[NONE_OF_THESE] = NO_SERVER
    return {"type": "choice", "instructions": _SERVER_INSTRUCTIONS, "criteria": criteria}


def _tools_question(server: ServerRecord, settings: JevSettings) -> dict[str, Any]:
    criteria = {tool.name: tool_option(tool, settings) for tool in server.tools}
    criteria[NONE_OF_THESE] = NO_TOOL
    instructions = f"{_ASSISTANT} If the {server.name} service does it, which of its tools should be used?"
    return {"type": "choice", "instructions": instructions, "criteria": criteria}


def _changes_question() -> dict[str, Any]:
    return {
        "type": "noul",
        "instructions": _CHANGES_INSTRUCTIONS,
        "criteria": {
            "true": "The task creates, changes, sends or deletes something.",
            "false": "The task only reads, lists or looks something up.",
        },
    }


def _body(model: str, state: dict[str, str], questions: dict[str, Any]) -> dict[str, Any]:
    return {"model": model, "state": state, "questions": questions}


def _tokens(value: Any) -> int:
    """A safe-side token estimate: characters divided by 3."""
    return len(json.dumps(value, ensure_ascii=False)) // 3

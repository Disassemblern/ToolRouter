from typing import Any

from toolrouter.classifier.jev.criteria import NO_SERVER, NO_TOOL, server_option, tool_option
from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.shared.catalog import ServerRecord, ToolRecord

S = JevSettings()


def tool(description: str, schema: dict[str, Any] | None = None) -> ToolRecord:
    return ToolRecord("srv__t", "srv", "t", description, schema or {"type": "object"})


def test_tool_option_collapses_whitespace() -> None:
    assert tool_option(tool("Create   an\n issue."), S) == "Create an issue."


def test_tool_option_clips_at_the_last_space_before_the_limit() -> None:
    assert tool_option(tool("one two three four"), JevSettings(description_chars=10)) == "one two"


def test_tool_option_hard_cuts_when_there_is_no_space() -> None:
    assert tool_option(tool("abcdefghij"), JevSettings(description_chars=5)) == "abcde"


def test_tool_option_adds_input_names_required_first() -> None:
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {"body": {}, "title": {}, "owner": {}},
        "required": ["owner", "title"],
    }
    assert tool_option(tool("Open an issue.", schema), S) == "Open an issue. Inputs: owner, title, body."


def test_tool_option_respects_the_input_names_limit() -> None:
    schema: dict[str, Any] = {"properties": {"a": {}, "b": {}, "c": {}}}
    assert tool_option(tool("Desc.", schema), JevSettings(input_names=2)) == "Desc. Inputs: a, b."


def test_tool_option_without_inputs_adds_nothing() -> None:
    assert tool_option(tool("Desc."), S) == "Desc."


def test_server_option_lists_tool_names() -> None:
    tools = (ToolRecord("git__a", "git", "a", "A", {}), ToolRecord("git__b", "git", "b", "B", {}))
    assert server_option(ServerRecord("git", "Local git.", tools), S) == "Local git. Tools: a, b."


def test_server_option_without_tools_adds_nothing() -> None:
    assert server_option(ServerRecord("x", "Empty.", ()), S) == "Empty."


def test_server_option_respects_the_tool_names_limit() -> None:
    tools = tuple(ToolRecord(f"g__t{i}", "g", f"t{i}", "d", {}) for i in range(3))
    assert server_option(ServerRecord("g", "G.", tools), JevSettings(server_tool_names=2)) == "G. Tools: t0, t1."


def test_catch_all_texts_exist() -> None:
    assert NO_SERVER == "No listed service can do this task."
    assert NO_TOOL == "None of these tools does this task."

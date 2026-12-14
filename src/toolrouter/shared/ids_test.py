import pytest

from toolrouter.shared.ids import SEPARATOR, SERVER_NAME, TOOL_ID, is_valid_tool_id, split_tool_id, tool_id


def test_tool_id_joins_server_and_tool() -> None:
    assert SEPARATOR == "__"
    assert tool_id("github", "create_issue") == "github__create_issue"


@pytest.mark.parametrize(
    ("value", "parts"),
    [
        ("github__create_issue", ("github", "create_issue")),
        ("git__git_log", ("git", "git_log")),
        ("github__get__file", ("github", "get__file")),
        ("a__b__c__d", ("a", "b__c__d")),
        ("time___now", ("time", "_now")),
    ],
)
def test_split_tool_id_splits_at_the_first_separator(value: str, parts: tuple[str, str]) -> None:
    assert split_tool_id(value) == parts


@pytest.mark.parametrize("value", ["git_log", "github", "", "_x_"])
def test_split_tool_id_without_separator_raises(value: str) -> None:
    with pytest.raises(ValueError, match="has no '__'"):
        split_tool_id(value)


def test_split_tool_id_round_trips() -> None:
    assert split_tool_id(tool_id("slack", "list_channels")) == ("slack", "list_channels")


@pytest.mark.parametrize(
    "value",
    ["github__create_issue", "a", "x" * 64, "fetch__fetch", "pw__browser-click", "A1_b-2"],
)
def test_valid_tool_ids(value: str) -> None:
    assert is_valid_tool_id(value)


@pytest.mark.parametrize(
    "value",
    ["", "x" * 65, "github__has.dot", "github__has space", "github__x\n", "github__é", "slack/post"],
)
def test_invalid_tool_ids(value: str) -> None:
    assert not is_valid_tool_id(value)


def test_tool_id_pattern_matches_the_rule() -> None:
    assert TOOL_ID.pattern == r"^[A-Za-z0-9_-]{1,64}$"


@pytest.mark.parametrize("name", ["github", "git", "s3", "a", "a" * 20, "everything"])
def test_valid_server_names(name: str) -> None:
    assert SERVER_NAME.fullmatch(name)


@pytest.mark.parametrize("name", ["", "GitHub", "my_server", "my-server", "2fa", "a" * 21, "git hub"])
def test_invalid_server_names(name: str) -> None:
    assert not SERVER_NAME.fullmatch(name)

import pytest

from toolrouter.classifier.jev import questions
from toolrouter.classifier.jev.questions import NONE_OF_THESE, build_requests
from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord
from toolrouter.shared.ranking import ClassifierError, SearchRequest

SCHEMA = {"type": "object"}


def catalog() -> Catalog:
    git = ServerRecord(
        "git",
        "Local git.",
        (
            ToolRecord("git__git_log", "git", "git_log", "History.", SCHEMA),
            ToolRecord("git__git_commit", "git", "git_commit", "Commit.", SCHEMA),
        ),
    )
    fs = ServerRecord("fs", "Files.", (ToolRecord("fs__read", "fs", "read", "Read a file.", SCHEMA),))
    return Catalog((git, fs))


def test_empty_catalog_builds_no_requests() -> None:
    assert build_requests(SearchRequest("q"), Catalog(()), JevSettings()) == []


def test_one_body_holds_server_changes_and_every_tool_question() -> None:
    bodies = build_requests(SearchRequest("q"), catalog(), JevSettings())
    assert len(bodies) == 1
    body = bodies[0]
    assert body["model"] == "jev-1.14.0"
    assert body["state"] == {"task": "q"}
    assert set(body["questions"]) == {"server", "changes", "tools_git", "tools_fs"}


def test_server_question_options_are_servers_plus_the_catch_all() -> None:
    body = build_requests(SearchRequest("q"), catalog(), JevSettings())[0]
    assert set(body["questions"]["server"]["criteria"]) == {"git", "fs", NONE_OF_THESE}


def test_tool_question_options_are_tool_names_plus_the_catch_all() -> None:
    body = build_requests(SearchRequest("q"), catalog(), JevSettings())[0]
    assert set(body["questions"]["tools_git"]["criteria"]) == {"git_log", "git_commit", NONE_OF_THESE}


def test_changes_is_a_noul_question() -> None:
    body = build_requests(SearchRequest("q"), catalog(), JevSettings())[0]
    assert body["questions"]["changes"]["type"] == "noul"
    assert set(body["questions"]["changes"]["criteria"]) == {"true", "false"}


def test_changes_is_absent_when_the_weight_is_zero() -> None:
    body = build_requests(SearchRequest("q"), catalog(), JevSettings(read_write_weight=0))[0]
    assert "changes" not in body["questions"]


def test_too_many_tools_by_count() -> None:
    tools = tuple(ToolRecord(f"big__t{i}", "big", f"t{i}", "d", SCHEMA) for i in range(255))
    big = Catalog((ServerRecord("big", "Big.", tools),))
    with pytest.raises(ClassifierError, match="too_many_tools:big"):
        build_requests(SearchRequest("q"), big, JevSettings())


def test_too_many_tools_by_size_with_a_long_state() -> None:
    with pytest.raises(ClassifierError, match="too_many_tools:git"):
        build_requests(SearchRequest("word " * 20000), catalog(), JevSettings())


def test_a_big_catalog_is_split_into_several_bodies(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(questions, "_BODY_LIMIT", 1)
    bodies = build_requests(SearchRequest("q"), catalog(), JevSettings())
    assert len(bodies) == 2
    assert "server" in bodies[0]["questions"]
    assert "server" not in bodies[1]["questions"]
    keys = set(bodies[0]["questions"]) | set(bodies[1]["questions"])
    assert {"tools_git", "tools_fs"} <= keys

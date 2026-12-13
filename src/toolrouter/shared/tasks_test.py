import json
from pathlib import Path
from typing import Any

import pytest

from toolrouter.shared.tasks import BenchTask, load_tasks

EASY: dict[str, Any] = {
    "id": "github-007",
    "prompt": "Open an issue in toolrouter-sandbox/web called 'Login button does nothing'.",
    "expected": ["github__issue_write"],
    "category": "github",
    "difficulty": "easy",
    "situation": "The user is testing the web app's login page in different browsers before a release.",
}

CONFUSABLE: dict[str, Any] = {
    "id": "git-001",
    "prompt": "Show me the last five commits.",
    "expected": ["git__git_log", "github__list_commits"],
    "category": "git",
    "difficulty": "confusable",
    "situation": "The user is about to push local changes and wants to check what they committed this morning.",
}


def changed(task: dict[str, Any], **changes: Any) -> str:
    return json.dumps({**task, **changes})


def without(task: dict[str, Any], field: str) -> str:
    return json.dumps({key: value for key, value in task.items() if key != field})


def write_lines(path: Path, *lines: str) -> Path:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_good_file(tmp_path: Path) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", json.dumps(EASY), "", json.dumps(CONFUSABLE))
    assert load_tasks(path) == (
        BenchTask(
            id="github-007",
            prompt=EASY["prompt"],
            expected=("github__issue_write",),
            category="github",
            difficulty="easy",
            situation=EASY["situation"],
        ),
        BenchTask(
            id="git-001",
            prompt="Show me the last five commits.",
            expected=("git__git_log", "github__list_commits"),
            category="git",
            difficulty="confusable",
            situation=CONFUSABLE["situation"],
        ),
    )


def test_missing_situation_becomes_empty(tmp_path: Path) -> None:
    (task,) = load_tasks(write_lines(tmp_path / "tasks.jsonl", without(EASY, "situation")))
    assert task.situation == ""
    assert (
        BenchTask("time-001", "What time is it in Tokyo?", ("time__get_current_time",), "time", "easy").situation == ""
    )


def test_empty_file_has_no_tasks(tmp_path: Path) -> None:
    path = tmp_path / "tasks.jsonl"
    path.write_text("", encoding="utf-8")
    assert load_tasks(path) == ()


def test_windows_line_endings_and_byte_order_mark(tmp_path: Path) -> None:
    path = tmp_path / "tasks.jsonl"
    path.write_bytes(("﻿" + json.dumps(EASY) + "\r\n" + json.dumps(CONFUSABLE) + "\r\n").encode("utf-8"))
    assert [task.id for task in load_tasks(path)] == ["github-007", "git-001"]


def test_same_id_twice_still_loads(tmp_path: Path) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", json.dumps(EASY), json.dumps(EASY))
    assert [task.id for task in load_tasks(path)] == ["github-007", "github-007"]


def test_bad_json_line_names_the_line_number(tmp_path: Path) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", json.dumps(EASY), '{"id": "git-002",')
    with pytest.raises(ValueError, match=r"tasks\.jsonl: line 2: not valid JSON: Expecting property name"):
        load_tasks(path)


def test_line_numbers_count_blank_lines(tmp_path: Path) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", "", json.dumps(EASY), "   ", "{broken")
    with pytest.raises(ValueError, match="line 4: not valid JSON"):
        load_tasks(path)


@pytest.mark.parametrize("field", ["id", "prompt", "expected", "category", "difficulty"])
def test_missing_field_names_the_line_number(tmp_path: Path, field: str) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", json.dumps(EASY), without(CONFUSABLE, field))
    with pytest.raises(ValueError, match=f"line 2: missing field '{field}'"):
        load_tasks(path)


def test_empty_expected_names_the_line_number(tmp_path: Path) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", json.dumps(EASY), changed(EASY, expected=[]))
    with pytest.raises(ValueError, match="line 2: 'expected' must name at least one tool"):
        load_tasks(path)


@pytest.mark.parametrize("difficulty", ["hard", "Easy", ""])
def test_wrong_difficulty_names_the_line_number(tmp_path: Path, difficulty: str) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", changed(EASY, difficulty=difficulty))
    with pytest.raises(ValueError, match=f"line 1: 'difficulty' must be 'easy' or 'confusable', not '{difficulty}'"):
        load_tasks(path)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"id": 7}, "'id' must be a string"),
        ({"prompt": None}, "'prompt' must be a string"),
        ({"category": ["github"]}, "'category' must be a string"),
        ({"situation": None}, "'situation' must be a string"),
        ({"difficulty": 1}, "'difficulty' must be a string"),
        ({"expected": "github__issue_write"}, "'expected' must be a list of tool ids"),
        ({"expected": ["github__issue_write", 3]}, "'expected' must be a list of tool ids"),
    ],
)
def test_wrong_types_name_the_line_number(tmp_path: Path, changes: dict[str, Any], message: str) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", json.dumps(EASY), json.dumps(EASY), changed(EASY, **changes))
    with pytest.raises(ValueError, match=f"line 3: {message}"):
        load_tasks(path)


def test_unknown_field_names_the_line_number(tmp_path: Path) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", changed(EASY, situaton="typo", zebra=1))
    with pytest.raises(ValueError, match="line 1: unknown field 'situaton'"):
        load_tasks(path)


@pytest.mark.parametrize("text", ["[]", '"github-007"', "null", "7"])
def test_a_line_must_hold_an_object(tmp_path: Path, text: str) -> None:
    path = write_lines(tmp_path / "tasks.jsonl", json.dumps(EASY), text)
    with pytest.raises(ValueError, match="line 2: a task must be a JSON object"):
        load_tasks(path)

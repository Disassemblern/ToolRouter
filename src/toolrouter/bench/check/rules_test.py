from dataclasses import replace
from typing import Any

import pytest

from toolrouter.bench.check.helpers_test import CATALOG, healthy, server, task
from toolrouter.bench.check.rules import find_errors, find_warnings, mentions, percent
from toolrouter.shared.catalog import Catalog


def test_a_good_task_has_no_errors() -> None:
    assert find_errors([task()], CATALOG) == []


def test_the_shortest_and_longest_prompt_and_situation_pass() -> None:
    tasks = [task(id="git-001", prompt="x" * 15), task(id="git-002", prompt="x" * 400, situation="y" * 400)]
    assert find_errors(tasks, CATALOG) == []


def test_a_repeated_id_is_one_error() -> None:
    assert find_errors([task(), task(), task(id="git-002")], CATALOG) == ["git-001: the id is used by 2 tasks"]


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"id": "Git-001"}, "Git-001: the id must look like <category>-NNN, for example git-007"),
        ({"id": "git-01"}, "git-01: the id must look like <category>-NNN"),
        ({"id": "git-0001"}, "git-0001: the id must look like <category>-NNN"),
        ({"id": "git_001"}, "git_001: the id must look like <category>-NNN"),
        ({"id": "git-001\n"}, "the id must look like <category>-NNN"),
        ({"id": ""}, "(no id): the id must look like <category>-NNN"),
        ({"id": "github-001"}, "github-001: the id must start with its category, 'git'"),
        ({"id": "slack-001", "category": "slack"}, "slack-001: the category 'slack' is not a server in the catalog"),
        ({"expected": ("git__git_log", "git__nope")}, "git-001: the expected tool 'git__nope' is not in the catalog"),
        ({"prompt": "Show commits."}, "git-001: the prompt has 13 characters; it needs 15 to 400"),
        ({"prompt": "x" * 401}, "git-001: the prompt has 401 characters; it needs 15 to 400"),
        ({"situation": "x" * 401}, "git-001: the situation has 401 characters; at most 400 are allowed"),
        ({"difficulty": "confusable", "situation": "  "}, "git-001: a confusable task needs a situation"),
        ({"prompt": "Run git_log on the sandbox repo."}, "git-001: the prompt names the expected tool 'git_log'"),
        ({"prompt": "Show me the GIT LOG of the repo."}, "git-001: the prompt names the expected tool 'git_log'"),
        ({"situation": "They want the git log."}, "git-001: the situation names the expected tool 'git_log'"),
    ],
)
def test_each_broken_rule_is_an_error(changes: dict[str, Any], error: str) -> None:
    errors = find_errors([task(**changes)], CATALOG)
    assert len(errors) == 1
    assert error in errors[0]


def test_one_task_can_break_many_rules_in_a_fixed_order() -> None:
    bad = task(
        id="x", category="slack", expected=("slack__post",), prompt="Short.", difficulty="confusable", situation=""
    )
    assert find_errors([bad], CATALOG) == [
        "x: the id must look like <category>-NNN, for example git-007",
        "x: the category 'slack' is not a server in the catalog",
        "x: the expected tool 'slack__post' is not in the catalog",
        "x: the prompt has 6 characters; it needs 15 to 400",
        "x: a confusable task needs a situation",
    ]


@pytest.mark.parametrize(
    ("text", "name", "expected"),
    [
        ("Please fetch the page.", "fetch", True),
        ("Get the page.", "fetch", False),
        ("Call get_current_time now.", "get_current_time", True),
        ("What is the Current Time in Izmir?", "current_time", True),
        ("What time is it?", "get_current_time", False),
    ],
)
def test_mentions(text: str, name: str, expected: bool) -> None:
    assert mentions(text, name) is expected


def test_a_healthy_set_has_no_warnings() -> None:
    assert find_warnings(healthy(), CATALOG, runnable_at_s=40) == []


def test_too_few_tasks_is_a_warning() -> None:
    assert find_warnings(healthy()[:99], CATALOG, runnable_at_s=40) == [
        "99 tasks; at least 100 are needed, and 120 is the aim"
    ]


def test_a_server_with_too_few_tasks_is_a_warning() -> None:
    catalog = Catalog((*CATALOG.servers, server("memory", "read_graph")))
    assert find_warnings(healthy(), catalog, runnable_at_s=40) == ["memory: 0 tasks; every server needs at least 8"]


def test_too_few_confusable_tasks_is_a_warning() -> None:
    tasks = [replace(item, difficulty="easy") for item in healthy()]
    assert find_warnings(tasks, CATALOG, runnable_at_s=40) == ["0% of the tasks are confusable; at least 30% should be"]
    tasks[:30] = [replace(item, difficulty="confusable") for item in tasks[:30]]
    assert find_warnings(tasks, CATALOG, runnable_at_s=40) == []


def test_size_s_is_a_warning_when_not_counted_or_too_small() -> None:
    assert find_warnings(healthy(), CATALOG, runnable_at_s=None) == [
        "size S was not counted: there is no catalog.S.json next to the catalog"
    ]
    assert find_warnings(healthy(), CATALOG, runnable_at_s=29) == ["29 tasks can run at size S; at least 30 are needed"]
    assert find_warnings(healthy(), CATALOG, runnable_at_s=30) == []


def test_more_than_half_of_the_easy_tasks_without_a_situation_is_a_warning() -> None:
    tasks = healthy()
    easy = [index for index, item in enumerate(tasks) if item.difficulty == "easy"]
    for index in easy[:33]:
        tasks[index] = replace(tasks[index], situation="")
    assert find_warnings(tasks, CATALOG, runnable_at_s=40) == []
    tasks[easy[33]] = replace(tasks[easy[33]], situation=" ")
    assert find_warnings(tasks, CATALOG, runnable_at_s=40) == [
        "34 of 66 easy tasks have no situation; at most half may have none"
    ]


def test_no_tasks_gives_the_warnings_that_make_sense() -> None:
    assert find_warnings([], CATALOG, runnable_at_s=0) == [
        "0 tasks; at least 100 are needed, and 120 is the aim",
        "git: 0 tasks; every server needs at least 8",
        "github: 0 tasks; every server needs at least 8",
        "time: 0 tasks; every server needs at least 8",
        "0 tasks can run at size S; at least 30 are needed",
    ]


@pytest.mark.parametrize(("part", "whole", "expected"), [(1, 3, "33%"), (2, 2, "100%"), (0, 0, "0%"), (1, 8, "12%")])
def test_percent(part: int, whole: int, expected: str) -> None:
    assert percent(part, whole) == expected

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from toolrouter.bench.sandbox.seed import load_seed


def good_seed() -> dict[str, Any]:
    first = {
        "branch": "main",
        "author": "Ann Lee <ann@example.com>",
        "date": "2026-03-02T09:12:00+03:00",
        "message": "First",
        "write": {"README.md": ["# Web"]},
    }
    second = {
        "branch": "feature/form",
        "author": "Bo Kim <bo@example.com>",
        "date": "2026-03-03T10:00:00-05:30",
        "message": "Add the form",
        "write": {"form.html": ["<form></form>"]},
    }
    return {
        "files": {"notes/a.md": ["# A", "", "Text."], "empty.txt": []},
        "repo": {"commits": [first, second], "checkout": "main", "staged": {"README.md": ["# Web", "staged"]}},
    }


def write_seed(tmp_path: Path, data: object) -> Path:
    path = tmp_path / "sandbox.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_a_good_seed_loads(tmp_path: Path) -> None:
    seed = load_seed(write_seed(tmp_path, good_seed()))
    assert seed.files == {"notes/a.md": "# A\n\nText.\n", "empty.txt": ""}
    first, second = seed.repo.commits
    assert (first.branch, first.name, first.email, first.message) == ("main", "Ann Lee", "ann@example.com", "First")
    assert first.write == {"README.md": "# Web\n"}
    assert second.branch == "feature/form"
    assert seed.repo.checkout == "main"
    assert seed.repo.staged == {"README.md": "# Web\nstaged\n"}
    assert seed.repo.unstaged == {}
    assert seed.repo.untracked == {}


@pytest.mark.parametrize(
    ("date", "expected"),
    [
        ("2026-03-02T09:12:00+03:00", "@1772431920 +0300"),
        ("2026-03-03T10:00:00-05:30", "@1772551800 -0530"),
        ("2026-03-02T06:12:00+00:00", "@1772431920 +0000"),
    ],
)
def test_dates_turn_into_the_git_format(tmp_path: Path, date: str, expected: str) -> None:
    data = good_seed()
    data["repo"]["commits"][0]["date"] = date
    assert load_seed(write_seed(tmp_path, data)).repo.commits[0].date == expected


def commit(data: dict[str, Any]) -> dict[str, Any]:
    first: dict[str, Any] = data["repo"]["commits"][0]
    return first


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda data: data.pop("files"), "the seed: missing field 'files'"),
        (lambda data: data.update(files=[]), "the seed: 'files' must be a JSON object"),
        (lambda data: data["files"].update({"a.txt": "text"}), "'a.txt' must be a list of lines"),
        (lambda data: data["files"].update({"a.txt": [1]}), "'a.txt' must be a list of lines"),
        (lambda data: data.pop("repo"), "the seed: missing field 'repo'"),
        (lambda data: data.update(repo=[]), "'repo' must be a JSON object"),
        (lambda data: data["repo"].update(commits=[]), "'commits' must be a list with at least one commit"),
        (lambda data: data["repo"].update(commits={}), "'commits' must be a list with at least one commit"),
        (lambda data: data["repo"]["commits"].append("x"), r"repo\.commits\[2\] must be a JSON object"),
        (lambda data: commit(data).update(branch="Main"), "'Main' is not a simple branch name"),
        (lambda data: commit(data).update(branch="a//b"), "'a//b' is not a simple branch name"),
        (lambda data: commit(data).update(branch=""), "'branch' must be a string that is not empty"),
        (lambda data: commit(data).update(author="Ann"), "'author' must look like 'Name <email>'"),
        (lambda data: commit(data).update(date="yesterday"), "'date' must be a date and time with a time zone"),
        (lambda data: commit(data).update(date="2026-03-02T09:12:00"), "'date' must be a date and time with a time"),
        (lambda data: commit(data).pop("message"), r"repo\.commits\[0\]: missing field 'message'"),
        (lambda data: commit(data).update(message=7), "'message' must be a string that is not empty"),
        (lambda data: commit(data).update(write={}), "'write' must name at least one file"),
        (lambda data: data["repo"].update(checkout="dev"), "'checkout' is 'dev', but no commit is on that branch"),
        (lambda data: data["repo"].update(untracked=None), "repo: 'untracked' must be a JSON object"),
    ],
)
def test_bad_seeds_raise(tmp_path: Path, change: Callable[[dict[str, Any]], object], message: str) -> None:
    data = good_seed()
    change(data)
    with pytest.raises(ValueError, match=message):
        load_seed(write_seed(tmp_path, data))


@pytest.mark.parametrize("name", ["../x.txt", "/etc/x", "a//b.txt", "a\\b.txt", ".git/config", "C:x.txt", "", "a b"])
def test_paths_must_stay_inside_the_folder(tmp_path: Path, name: str) -> None:
    data = good_seed()
    data["files"][name] = ["x"]
    with pytest.raises(ValueError, match="must be a relative path of letters, digits"):
        load_seed(write_seed(tmp_path, data))


@pytest.mark.parametrize("text", ["[]", '"seed"', "null"])
def test_the_top_level_must_be_an_object(tmp_path: Path, text: str) -> None:
    path = tmp_path / "sandbox.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=r"sandbox\.json: the seed must be a JSON object"):
        load_seed(path)


def test_bad_json_raises_with_the_path(tmp_path: Path) -> None:
    path = tmp_path / "sandbox.json"
    path.write_text('{"files": ', encoding="utf-8")
    with pytest.raises(ValueError, match=r"sandbox\.json: Expecting value"):
        load_seed(path)

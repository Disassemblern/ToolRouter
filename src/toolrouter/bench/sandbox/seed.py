"""The sandbox seed: env/seed/sandbox.json lists the files and the git history to build.

A file's content is a list of lines. Each line gets a "\\n", so the files are the same on every machine.
"""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

_AUTHOR = re.compile(r"^(?P<name>[^<>]+) <(?P<email>[^<>\s]+)>$")
_BRANCH = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
_PATH_PART = re.compile(r"^[A-Za-z0-9._-]+$")


@dataclass(frozen=True)
class Commit:
    branch: str  # a new branch starts from the commit before it
    name: str  # author and committer
    email: str
    date: str  # git's own format, for example "@1772431920 +0300"
    message: str
    write: Mapping[str, str]  # path -> the file's new content


@dataclass(frozen=True)
class RepoSeed:
    commits: tuple[Commit, ...]
    checkout: str  # the branch that is checked out at the end
    staged: Mapping[str, str]  # changes added to the index, not committed
    unstaged: Mapping[str, str]  # changes in the working tree only
    untracked: Mapping[str, str]  # new files that git does not track


@dataclass(frozen=True)
class Seed:
    files: Mapping[str, str]
    repo: RepoSeed


def load_seed(path: Path) -> Seed:
    """Read the seed. Raises ValueError that names the file and the place of the problem."""
    try:
        data = _object(json.loads(path.read_text(encoding="utf-8")), "the seed")
        files = _contents(data, "files", "the seed")
        return Seed(files=files, repo=_repo(_object(_get(data, "repo", "the seed"), "'repo'")))
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def _repo(data: dict[str, Any]) -> RepoSeed:
    items = _get(data, "commits", "repo")
    if not isinstance(items, list) or not items:
        raise ValueError("repo: 'commits' must be a list with at least one commit")
    commits = tuple(_commit(item, f"repo.commits[{index}]") for index, item in enumerate(items))
    checkout = _text(data, "checkout", "repo")
    if checkout not in {commit.branch for commit in commits}:
        raise ValueError(f"repo: 'checkout' is {checkout!r}, but no commit is on that branch")
    return RepoSeed(
        commits=commits,
        checkout=checkout,
        staged=_contents(data, "staged", "repo", optional=True),
        unstaged=_contents(data, "unstaged", "repo", optional=True),
        untracked=_contents(data, "untracked", "repo", optional=True),
    )


def _commit(value: object, where: str) -> Commit:
    data = _object(value, where)
    branch = _text(data, "branch", where)
    if not _BRANCH.fullmatch(branch):
        raise ValueError(f"{where}: {branch!r} is not a simple branch name")
    author = _AUTHOR.fullmatch(_text(data, "author", where))
    if author is None:
        raise ValueError(f"{where}: 'author' must look like 'Name <email>'")
    write = _contents(data, "write", where)
    if not write:
        raise ValueError(f"{where}: 'write' must name at least one file")
    return Commit(
        branch=branch,
        name=author["name"],
        email=author["email"],
        date=_git_date(_text(data, "date", where), where),
        message=_text(data, "message", where),
        write=write,
    )


def _git_date(value: str, where: str) -> str:
    """Turn "2026-03-02T09:12:00+03:00" into "@1772431920 +0300", which git reads the same everywhere."""
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        moment = None
    offset = None if moment is None else moment.utcoffset()
    if moment is None or offset is None:
        raise ValueError(f"{where}: 'date' must be a date and time with a time zone, like 2026-03-02T09:12:00+03:00")
    minutes = int(offset.total_seconds()) // 60
    hours, rest = divmod(abs(minutes), 60)
    sign = "-" if minutes < 0 else "+"
    return f"@{int(moment.timestamp())} {sign}{hours:02d}{rest:02d}"


def _contents(data: dict[str, Any], key: str, where: str, optional: bool = False) -> dict[str, str]:
    if optional and key not in data:
        return {}
    files = _object(_get(data, key, where), f"{where}: {key!r}")
    contents = {}
    for name, lines in files.items():
        if not all(_PATH_PART.fullmatch(part) and part not in (".", "..", ".git") for part in name.split("/")):
            raise ValueError(f"{where}: {name!r} must be a relative path of letters, digits, '.', '_' and '-'")
        if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
            raise ValueError(f"{where}: {name!r} must be a list of lines")
        contents[name] = "".join(f"{line}\n" for line in lines)
    return contents


def _text(data: dict[str, Any], key: str, where: str) -> str:
    value = _get(data, key, where)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{where}: {key!r} must be a string that is not empty")
    return value


def _get(data: dict[str, Any], key: str, where: str) -> Any:
    if key not in data:
        raise ValueError(f"{where}: missing field {key!r}")
    return data[key]


def _object(value: object, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{where} must be a JSON object")
    return value

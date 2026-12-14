"""Benchmark tasks: tasks/tasks.jsonl, one JSON object per line."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

_FIELDS = frozenset({"id", "prompt", "expected", "category", "difficulty", "situation"})


@dataclass(frozen=True)
class BenchTask:
    id: str  # "github-007"
    prompt: str  # what the user asks
    expected: tuple[str, ...]  # tool ids that count as correct, best first, at least one
    category: str  # the server the task is about, e.g. "github"
    difficulty: Literal["easy", "confusable"]
    situation: str = ""  # the background a real conversation would have; "" if none


def load_tasks(path: Path) -> tuple[BenchTask, ...]:
    """Read one task per line and skip blank lines. Raises ValueError that names the line number."""
    tasks = []
    lines = path.read_text(encoding="utf-8-sig").split("\n")
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            tasks.append(_task(line))
        except ValueError as error:
            raise ValueError(f"{path}: line {number}: {error}") from error
    return tuple(tasks)


def _task(line: str) -> BenchTask:
    try:
        data = json.loads(line)
    except json.JSONDecodeError as error:
        raise ValueError(f"not valid JSON: {error.msg} at column {error.colno}") from error
    if not isinstance(data, dict):
        raise ValueError("a task must be a JSON object")
    unknown = sorted(data.keys() - _FIELDS)
    if unknown:
        raise ValueError(f"unknown field {unknown[0]!r}")
    return BenchTask(
        id=_text(data, "id"),
        prompt=_text(data, "prompt"),
        expected=_expected(data),
        category=_text(data, "category"),
        difficulty=_difficulty(data),
        situation=_text(data, "situation", default=""),
    )


def _text(data: dict[str, Any], field: str, default: str | None = None) -> str:
    if field not in data:
        if default is None:
            raise ValueError(f"missing field {field!r}")
        return default
    value = data[field]
    if not isinstance(value, str):
        raise ValueError(f"{field!r} must be a string")
    return value


def _expected(data: dict[str, Any]) -> tuple[str, ...]:
    if "expected" not in data:
        raise ValueError("missing field 'expected'")
    value = data["expected"]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError("'expected' must be a list of tool ids")
    if not value:
        raise ValueError("'expected' must name at least one tool")
    return tuple(value)


def _difficulty(data: dict[str, Any]) -> Literal["easy", "confusable"]:
    value = _text(data, "difficulty")
    if value == "easy":
        return "easy"
    if value == "confusable":
        return "confusable"
    raise ValueError(f"'difficulty' must be 'easy' or 'confusable', not {value!r}")

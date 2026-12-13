"""Test data for the check tests. These are not benchmark tasks, and this file has no tests."""

from typing import Any

from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord
from toolrouter.shared.tasks import BenchTask


def tool(server: str, name: str) -> ToolRecord:
    return ToolRecord(f"{server}__{name}", server, name, "A tool.", {"type": "object"})


def server(name: str, *tools: str) -> ServerRecord:
    return ServerRecord(name, f"The {name} server.", tuple(tool(name, item) for item in tools))


CATALOG = Catalog(
    (
        server("git", "git_log", "git_status"),
        server("github", "list_commits", "create_issue"),
        server("time", "get_current_time"),
    )
)
FIRST_TOOL = {"git": "git__git_log", "github": "github__list_commits", "time": "time__get_current_time"}


def task(**changes: Any) -> BenchTask:
    fields: dict[str, Any] = {
        "id": "git-001",
        "prompt": "Show me what I committed this morning.",
        "expected": ("git__git_log",),
        "category": "git",
        "difficulty": "easy",
        "situation": "The user is about to push their work.",
    }
    fields.update(changes)
    return BenchTask(**fields)


def healthy() -> list[BenchTask]:
    """100 tasks that meet every amount: 34 confusable, and every server has at least 8."""
    tasks = []
    for number in range(100):
        category = ("git", "github", "time")[number % 3]
        tasks.append(
            task(
                id=f"{category}-{number:03d}",
                category=category,
                expected=(FIRST_TOOL[category],),
                difficulty="confusable" if number % 3 == 0 else "easy",
            )
        )
    return tasks

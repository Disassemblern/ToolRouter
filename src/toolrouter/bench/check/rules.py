"""The rules of tasks/WRITING.md that a program can check: errors and warnings."""

import re
from collections import Counter
from collections.abc import Iterator, Sequence

from toolrouter.shared.catalog import Catalog
from toolrouter.shared.tasks import BenchTask

TASK_ID = re.compile(r"^[a-z][a-z0-9]*-\d{3}$")
PROMPT_LENGTH = (15, 400)
MAX_SITUATION = 400
MIN_TASKS = 100
MIN_PER_SERVER = 8
MIN_CONFUSABLE_PERCENT = 30
MIN_RUNNABLE_AT_S = 30


def find_errors(tasks: Sequence[BenchTask], catalog: Catalog) -> list[str]:
    """Every broken rule, as "<task id>: <what is wrong>". Any error makes the check fail."""
    errors = [f"{task_id}: the id is used by {count} tasks" for task_id, count in _repeated(tasks)]
    servers = {server.name for server in catalog.servers}
    for task in tasks:
        errors.extend(f"{task.id or '(no id)'}: {problem}" for problem in _problems(task, catalog, servers))
    return errors


def find_warnings(tasks: Sequence[BenchTask], catalog: Catalog, runnable_at_s: int | None) -> list[str]:
    """The amounts the benchmark needs. runnable_at_s is None when there is no catalog for size S."""
    warnings = []
    if len(tasks) < MIN_TASKS:
        warnings.append(f"{len(tasks)} tasks; at least {MIN_TASKS} are needed, and 120 is the aim")
    per_server = Counter(task.category for task in tasks)
    warnings.extend(
        f"{server.name}: {per_server[server.name]} tasks; every server needs at least {MIN_PER_SERVER}"
        for server in catalog.servers
        if per_server[server.name] < MIN_PER_SERVER
    )
    confusable = sum(task.difficulty == "confusable" for task in tasks)
    if confusable * 100 < MIN_CONFUSABLE_PERCENT * len(tasks):
        share = percent(confusable, len(tasks))
        warnings.append(f"{share} of the tasks are confusable; at least {MIN_CONFUSABLE_PERCENT}% should be")
    if runnable_at_s is None:
        warnings.append("size S was not counted: there is no catalog.S.json next to the catalog")
    elif runnable_at_s < MIN_RUNNABLE_AT_S:
        warnings.append(f"{runnable_at_s} tasks can run at size S; at least {MIN_RUNNABLE_AT_S} are needed")
    easy = [task for task in tasks if task.difficulty == "easy"]
    bare = sum(not task.situation.strip() for task in easy)
    if bare * 2 > len(easy):
        warnings.append(f"{bare} of {len(easy)} easy tasks have no situation; at most half may have none")
    return warnings


def mentions(text: str, name: str) -> bool:
    """True if the text has the tool's name in it, in any case, also with "_" read as a space."""
    text, name = text.lower(), name.lower()
    return name in text or name.replace("_", " ") in text


def percent(part: int, whole: int) -> str:
    return f"{round(100 * part / whole) if whole else 0}%"


def _repeated(tasks: Sequence[BenchTask]) -> list[tuple[str, int]]:
    return [(task_id, count) for task_id, count in Counter(task.id for task in tasks).items() if count > 1]


def _problems(task: BenchTask, catalog: Catalog, servers: set[str]) -> Iterator[str]:
    if not TASK_ID.fullmatch(task.id):
        yield "the id must look like <category>-NNN, for example git-007"
    elif task.id.split("-")[0] != task.category:
        yield f"the id must start with its category, {task.category!r}"
    if task.category not in servers:
        yield f"the category {task.category!r} is not a server in the catalog"
    names = []
    for tool_id in task.expected:
        tool = catalog.get(tool_id)
        if tool is None:
            yield f"the expected tool {tool_id!r} is not in the catalog"
        else:
            names.append(tool.name)
    shortest, longest = PROMPT_LENGTH
    if not shortest <= len(task.prompt) <= longest:
        yield f"the prompt has {len(task.prompt)} characters; it needs {shortest} to {longest}"
    if len(task.situation) > MAX_SITUATION:
        yield f"the situation has {len(task.situation)} characters; at most {MAX_SITUATION} are allowed"
    if task.difficulty == "confusable" and not task.situation.strip():
        yield "a confusable task needs a situation"
    for part, text in (("prompt", task.prompt), ("situation", task.situation)):
        for name in names:
            if mentions(text, name):
                yield f"the {part} names the expected tool {name!r}"

"""The fixture catalog and tasks load and follow the rules of tasks/WRITING.md."""

from toolrouter.classifier import testing
from toolrouter.shared.catalog import Catalog, load_catalog
from toolrouter.shared.ids import is_valid_tool_id
from toolrouter.shared.tasks import BenchTask, load_tasks

CATALOG: Catalog = load_catalog(testing.CATALOG)
TASKS: tuple[BenchTask, ...] = load_tasks(testing.TASKS)
SERVERS = {server.name for server in CATALOG.servers}


def mentions(text: str, name: str) -> bool:
    """True when the text has the tool's name, in any case, with '_' read as a space too."""
    text, name = text.lower(), name.lower()
    return name in text or name.replace("_", " ") in text


def test_catalog_has_three_servers_and_about_twenty_tools() -> None:
    assert {"git", "filesystem", "github"} == SERVERS
    assert len(CATALOG.tools()) == 21


def test_every_tool_id_is_valid() -> None:
    for tool in CATALOG.tools():
        assert is_valid_tool_id(tool.id)


def test_read_only_covers_true_false_and_none() -> None:
    values = {tool.read_only for tool in CATALOG.tools()}
    assert values == {True, False, None}


def test_there_are_fifteen_tasks_five_per_server() -> None:
    assert len(TASKS) == 15
    per_category = {server: 0 for server in SERVERS}
    for task in TASKS:
        per_category[task.category] += 1
    assert per_category == {"git": 5, "filesystem": 5, "github": 5}


def test_at_least_a_third_are_confusable() -> None:
    confusable = sum(task.difficulty == "confusable" for task in TASKS)
    assert confusable * 100 >= 30 * len(TASKS)


def test_task_ids_are_unique_and_look_like_category_number() -> None:
    ids = [task.id for task in TASKS]
    assert len(set(ids)) == len(ids)
    for task in TASKS:
        category, _, number = task.id.partition("-")
        assert category == task.category
        assert number.isdigit() and len(number) == 3


def test_categories_and_expected_tools_are_in_the_catalog() -> None:
    for task in TASKS:
        assert task.category in SERVERS
        assert task.expected
        for tool_id in task.expected:
            assert CATALOG.get(tool_id) is not None


def test_prompt_and_situation_lengths_are_within_the_limits() -> None:
    for task in TASKS:
        assert 15 <= len(task.prompt) <= 400
        assert len(task.situation) <= 400


def test_confusable_tasks_have_a_situation() -> None:
    for task in TASKS:
        if task.difficulty == "confusable":
            assert task.situation.strip()


def test_no_prompt_or_situation_names_its_expected_tool() -> None:
    for task in TASKS:
        names = [CATALOG.get(tool_id).name for tool_id in task.expected]  # type: ignore[union-attr]
        for name in names:
            assert not mentions(task.prompt, name)
            assert not mentions(task.situation, name)

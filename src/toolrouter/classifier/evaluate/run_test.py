import pytest

from toolrouter.classifier.evaluate.run import evaluate, make_request, run_tasks, summarize
from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord
from toolrouter.shared.ranking import Candidate, ClassifierError, Ranking, SearchRequest
from toolrouter.shared.tasks import BenchTask

SCHEMA = {"type": "object"}


def catalog() -> Catalog:
    tools = (
        ToolRecord("srv__a", "srv", "a", "First tool.", SCHEMA),
        ToolRecord("srv__b", "srv", "b", "Second tool.", SCHEMA),
    )
    return Catalog((ServerRecord("srv", "A server.", tools),))


TASKS = (
    BenchTask("srv-001", "use a now", ("srv__a",), "srv", "easy", "a situation"),
    BenchTask("srv-002", "boom", ("srv__b",), "srv", "confusable", "needs a tool"),
    BenchTask("x-003", "gone", ("missing__tool",), "x", "easy", ""),
)


class Fake:
    """Returns the tools whose name is a word of the query. Raises on the query 'boom'."""

    name = "fake"

    def __init__(self) -> None:
        self.closed = False

    async def rank(self, request: SearchRequest, catalog: Catalog, k: int) -> Ranking:
        if request.query == "boom":
            raise ClassifierError("boom")
        hits = [Candidate(tool.id, 1.0) for tool in catalog.tools() if tool.name in request.query.split()]
        return Ranking(tuple(hits[:k]), self.name, 7)

    async def aclose(self) -> None:
        self.closed = True


def test_make_request_on_adds_situation_and_environment() -> None:
    request = make_request(TASKS[0], "on", "the setup")
    assert (request.query, request.goal, request.environment) == ("use a now", "a situation", "the setup")


def test_make_request_off_is_only_the_prompt() -> None:
    request = make_request(TASKS[0], "off", "the setup")
    assert (request.query, request.goal, request.environment) == ("use a now", "", "")


@pytest.mark.anyio
async def test_run_tasks_skips_tasks_whose_expected_tool_is_missing() -> None:
    outcomes = await run_tasks(Fake(), catalog(), TASKS, 5, "on", "", 1)
    assert [outcome.task.id for outcome in outcomes] == ["srv-001", "srv-002"]


@pytest.mark.anyio
async def test_a_classifier_error_is_recorded_and_counts_as_a_miss() -> None:
    report = await evaluate(Fake(), catalog(), TASKS, 5, "on", "", 1)
    assert report.overall.tasks == 2
    assert report.overall.errors == 1
    assert report.overall.recall1 == 0.5
    assert {miss.id for miss in report.misses} == {"srv-002"}
    assert report.by_category["srv"].tasks == 2
    assert set(report.by_difficulty) == {"easy", "confusable"}


@pytest.mark.anyio
async def test_concurrency_above_one_keeps_task_order() -> None:
    outcomes = await run_tasks(Fake(), catalog(), TASKS, 5, "off", "", 2)
    assert [outcome.task.id for outcome in outcomes] == ["srv-001", "srv-002"]


def test_summarize_of_no_outcomes_is_all_zero() -> None:
    summary = summarize([], 5)
    assert (summary.tasks, summary.recall1, summary.p95_ms, summary.errors) == (0, 0.0, 0.0, 0)

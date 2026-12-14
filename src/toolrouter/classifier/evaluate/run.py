"""Run a classifier over the tasks and gather the numbers for one context setting."""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import anyio

from toolrouter.classifier.evaluate.metrics import mean, percentile, recall_at, reciprocal_rank
from toolrouter.shared.catalog import Catalog
from toolrouter.shared.ranking import Classifier, ClassifierError, SearchRequest
from toolrouter.shared.tasks import BenchTask


@dataclass(frozen=True)
class Outcome:
    task: BenchTask
    ranked: tuple[str, ...]  # tool ids returned, best first
    latency_ms: float
    tokens: int
    error: str | None  # the ClassifierError reason, or None


@dataclass(frozen=True)
class Summary:
    tasks: int
    recall1: float
    recall3: float
    recallk: float
    mrr: float
    p50_ms: float
    p95_ms: float
    mean_tokens: float
    errors: int


@dataclass(frozen=True)
class Miss:
    id: str
    expected: tuple[str, ...]
    top: tuple[str, ...]


@dataclass(frozen=True)
class Report:
    context: str
    overall: Summary
    by_category: dict[str, Summary]
    by_difficulty: dict[str, Summary]
    misses: tuple[Miss, ...]


def make_request(task: BenchTask, context: str, environment: str) -> SearchRequest:
    """The request for a task. "off" sends only the prompt; "on" adds situation and environment."""
    if context == "off":
        return SearchRequest(query=task.prompt)
    return SearchRequest(query=task.prompt, goal=task.situation, environment=environment)


async def run_tasks(
    classifier: Classifier,
    catalog: Catalog,
    tasks: Sequence[BenchTask],
    k: int,
    context: str,
    environment: str,
    concurrency: int,
) -> list[Outcome]:
    """Time rank() for every task whose first expected tool is in the catalog, in task order."""
    runnable = [task for task in tasks if catalog.get(task.expected[0]) is not None]
    results: dict[int, Outcome] = {}
    limiter = anyio.CapacityLimiter(concurrency)

    async def one(index: int, task: BenchTask) -> None:
        async with limiter:
            results[index] = await _run_one(classifier, catalog, task, k, context, environment)

    async with anyio.create_task_group() as group:
        for index, task in enumerate(runnable):
            group.start_soon(one, index, task)
    return [results[index] for index in range(len(runnable))]


async def _run_one(
    classifier: Classifier, catalog: Catalog, task: BenchTask, k: int, context: str, environment: str
) -> Outcome:
    request = make_request(task, context, environment)
    start = time.perf_counter()
    try:
        ranking = await classifier.rank(request, catalog, k)
    except ClassifierError as error:
        return Outcome(task, (), (time.perf_counter() - start) * 1000, 0, error.reason)
    latency = (time.perf_counter() - start) * 1000
    ranked = tuple(candidate.tool_id for candidate in ranking.candidates)
    return Outcome(task, ranked, latency, ranking.tokens, None)


async def evaluate(
    classifier: Classifier,
    catalog: Catalog,
    tasks: Sequence[BenchTask],
    k: int,
    context: str,
    environment: str,
    concurrency: int,
) -> Report:
    """Run every task once and summarize overall, per category, per difficulty, with the misses."""
    outcomes = await run_tasks(classifier, catalog, tasks, k, context, environment, concurrency)
    return Report(
        context=context,
        overall=summarize(outcomes, k),
        by_category=_grouped(outcomes, lambda outcome: outcome.task.category, k),
        by_difficulty=_grouped(outcomes, lambda outcome: outcome.task.difficulty, k),
        misses=_misses(outcomes, k),
    )


def summarize(outcomes: Sequence[Outcome], k: int) -> Summary:
    """Recall, MRR, latency and tokens over these outcomes. An error counts as a miss."""
    return Summary(
        tasks=len(outcomes),
        recall1=mean([float(recall_at(out.ranked, out.task.expected, 1)) for out in outcomes]),
        recall3=mean([float(recall_at(out.ranked, out.task.expected, 3)) for out in outcomes]),
        recallk=mean([float(recall_at(out.ranked, out.task.expected, k)) for out in outcomes]),
        mrr=mean([reciprocal_rank(out.ranked, out.task.expected) for out in outcomes]),
        p50_ms=percentile([out.latency_ms for out in outcomes], 50),
        p95_ms=percentile([out.latency_ms for out in outcomes], 95),
        mean_tokens=mean([float(out.tokens) for out in outcomes]),
        errors=sum(out.error is not None for out in outcomes),
    )


def _grouped(outcomes: Sequence[Outcome], key: Callable[[Outcome], str], k: int) -> dict[str, Summary]:
    groups: dict[str, list[Outcome]] = {}
    for outcome in outcomes:
        groups.setdefault(key(outcome), []).append(outcome)
    return {name: summarize(group, k) for name, group in sorted(groups.items())}


def _misses(outcomes: Sequence[Outcome], k: int) -> tuple[Miss, ...]:
    return tuple(
        Miss(out.task.id, out.task.expected, out.ranked[:3])
        for out in outcomes
        if not recall_at(out.ranked, out.task.expected, k)
    )

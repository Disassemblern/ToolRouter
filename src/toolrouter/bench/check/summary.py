"""The summary of a check: tasks per category and difficulty, and the tasks that can run at each size."""

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from toolrouter.shared.catalog import Catalog
from toolrouter.shared.tasks import BenchTask

SIZES = ("S", "M", "L")
_SIZED_NAME = re.compile(r"^catalog\.[SML]\.json$")


def size_paths(catalog_path: Path) -> dict[str, Path]:
    """The snapshot of every size next to catalog.<size>.json. Empty for a catalog with another name."""
    if not _SIZED_NAME.fullmatch(catalog_path.name):
        return {}
    return {size: catalog_path.with_name(f"catalog.{size}.json") for size in SIZES}


def runnable(tasks: Sequence[BenchTask], catalog: Catalog) -> int:
    """How many tasks have their first expected tool in the catalog, so they can run at its size."""
    return sum(catalog.get(task.expected[0]) is not None for task in tasks)


def category_table(tasks: Sequence[BenchTask], catalog: Catalog) -> list[str]:
    """One row per server of the catalog and per other category, then the totals."""
    categories = sorted({server.name for server in catalog.servers} | {task.category for task in tasks})
    counts = Counter((task.category, task.difficulty) for task in tasks)
    rows = [(name, counts[(name, "easy")], counts[(name, "confusable")]) for name in categories]
    rows.append(("total", sum(row[1] for row in rows), sum(row[2] for row in rows)))
    width = max(len(name) for name, _, _ in [("category", 0, 0), *rows])
    lines = [f"  {'category':<{width}}  easy  confusable  total"]
    lines += [
        f"  {name:<{width}}  {easy:>4}  {confusable:>10}  {easy + confusable:>5}" for name, easy, confusable in rows
    ]
    return lines


def size_lines(tasks: Sequence[BenchTask], catalog_path: Path, sized: Mapping[str, Catalog | None]) -> list[str]:
    """Runnable tasks per size. sized maps each size to its catalog, or to None if its file is missing."""
    paths = size_paths(catalog_path)
    lines = []
    for size, catalog in sized.items():
        if catalog is None:
            lines.append(f"  {size}: not counted, {paths[size]} not found")
        else:
            lines.append(f"  {size}: {runnable(tasks, catalog)}")
    return lines

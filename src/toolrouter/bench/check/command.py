"""`toolrouter tasks check`: load the files, print the report, and write the review sample if asked."""

import sys
from pathlib import Path

from toolrouter.bench.check.rules import find_errors, find_warnings
from toolrouter.bench.check.sample import pick, review_sample
from toolrouter.bench.check.summary import category_table, runnable, size_lines, size_paths
from toolrouter.shared.catalog import Catalog, load_catalog
from toolrouter.shared.tasks import load_tasks


def check_tasks(tasks_path: Path, catalog_path: Path, sample: bool = False) -> int:
    """Print the report. Returns 1 if a file does not load or a task breaks a rule, else 0."""
    try:
        tasks = load_tasks(tasks_path)
        catalog = load_catalog(catalog_path)
        sized = _sized_catalogs(catalog_path, catalog)
    except (ValueError, OSError) as error:
        print(f"toolrouter tasks check: {error}", file=sys.stderr)
        return 1
    errors = find_errors(tasks, catalog)
    small = sized.get("S")
    warnings = find_warnings(tasks, catalog, None if small is None else runnable(tasks, small))
    print(f"{tasks_path}: {len(tasks)} tasks")
    print(f"{catalog_path}: {len(catalog.servers)} servers, {len(catalog.tools())} tools")
    _print_list(errors, "error")
    _print_list(warnings, "warning")
    print("\nTasks per category and difficulty:")
    print("\n".join(category_table(tasks, catalog)))
    print("\nTasks that can run at each size, because their first expected tool is in its catalog:")
    print("\n".join(size_lines(tasks, catalog_path, sized) or [f"  {catalog_path.name}: {runnable(tasks, catalog)}"]))
    if sample:
        sample_path = tasks_path.with_name("review-sample.md")
        if errors:
            print(f"\n{sample_path} was not written: fix the errors first.")
        else:
            sample_path.write_text(review_sample(tasks, tasks_path.as_posix()), encoding="utf-8", newline="\n")
            print(f"\nWrote {sample_path} with {len(pick(tasks))} tasks to review.")
    print(f"\n{_count(len(errors), 'error')}, {_count(len(warnings), 'warning')}.")
    return 1 if errors else 0


def _sized_catalogs(catalog_path: Path, catalog: Catalog) -> dict[str, Catalog | None]:
    sized: dict[str, Catalog | None] = {}
    for size, path in size_paths(catalog_path).items():
        if path == catalog_path:
            sized[size] = catalog
        else:
            sized[size] = load_catalog(path) if path.is_file() else None
    return sized


def _print_list(items: list[str], kind: str) -> None:
    if items:
        print(f"\n{_count(len(items), kind)}:")
        print("\n".join(f"  {item}" for item in items))


def _count(number: int, kind: str) -> str:
    return f"{number} {kind}{'' if number == 1 else 's'}"

from pathlib import Path

from toolrouter.bench.check.helpers_test import CATALOG, task
from toolrouter.bench.check.summary import category_table, runnable, size_lines, size_paths
from toolrouter.shared.catalog import Catalog


def test_size_paths_for_a_sized_catalog() -> None:
    folder = Path("env/catalogs")
    assert size_paths(folder / "catalog.M.json") == {
        "S": folder / "catalog.S.json",
        "M": folder / "catalog.M.json",
        "L": folder / "catalog.L.json",
    }


def test_size_paths_for_other_names_is_empty() -> None:
    assert size_paths(Path("tests/small.json")) == {}
    assert size_paths(Path("catalog.X.json")) == {}


def test_only_the_first_expected_tool_counts_for_runnable() -> None:
    small = Catalog(CATALOG.servers[:1])
    tasks = [
        task(id="git-001"),
        task(id="github-001", category="github", expected=("github__list_commits", "git__git_log")),
    ]
    assert runnable(tasks, small) == 1
    assert runnable(tasks, CATALOG) == 2
    assert runnable([], CATALOG) == 0


def test_the_category_table_has_every_server_and_the_totals() -> None:
    tasks = [
        task(id="git-001"),
        task(id="git-002", difficulty="confusable"),
        task(id="filesystem-001", category="filesystem"),
    ]
    assert category_table(tasks, CATALOG) == [
        "  category    easy  confusable  total",
        "  filesystem     1           0      1",
        "  git            1           1      2",
        "  github         0           0      0",
        "  time           0           0      0",
        "  total          2           1      3",
    ]


def test_the_category_table_of_nothing() -> None:
    assert category_table([], Catalog(())) == [
        "  category  easy  confusable  total",
        "  total        0           0      0",
    ]


def test_size_lines_count_each_size_or_say_what_is_missing() -> None:
    sized: dict[str, Catalog | None] = {"S": Catalog(CATALOG.servers[:1]), "M": None, "L": CATALOG}
    tasks = [task(id="git-001"), task(id="time-001", category="time", expected=("time__get_current_time",))]
    path = Path("env/catalogs/catalog.L.json")
    assert size_lines(tasks, path, sized) == [
        "  S: 1",
        f"  M: not counted, {path.with_name('catalog.M.json')} not found",
        "  L: 2",
    ]

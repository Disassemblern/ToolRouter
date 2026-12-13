import json
from dataclasses import asdict
from pathlib import Path

import pytest

from toolrouter.bench.check.command import check_tasks
from toolrouter.bench.check.helpers_test import CATALOG, healthy, task
from toolrouter.shared.catalog import Catalog, save_catalog
from toolrouter.shared.tasks import BenchTask


def write_tasks(path: Path, tasks: list[BenchTask]) -> Path:
    lines = [json.dumps({**asdict(item), "expected": list(item.expected)}) for item in tasks]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def setup(tmp_path: Path, tasks: list[BenchTask], sizes: str = "SL") -> tuple[Path, Path]:
    catalogs = tmp_path / "env" / "catalogs"
    catalogs.mkdir(parents=True)
    for size in sizes:
        servers = CATALOG.servers[:1] if size == "S" else CATALOG.servers
        save_catalog(Catalog(servers), catalogs / f"catalog.{size}.json")
    (tmp_path / "tasks").mkdir()
    return write_tasks(tmp_path / "tasks" / "tasks.jsonl", tasks), catalogs / "catalog.L.json"


def test_good_tasks_pass_and_get_a_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tasks_path, catalog_path = setup(tmp_path, healthy())
    assert check_tasks(tasks_path, catalog_path) == 0
    out = capsys.readouterr().out
    assert f"{tasks_path}: 100 tasks\n{catalog_path}: 3 servers, 5 tools\n" in out
    assert "\nTasks per category and difficulty:\n  category  easy  confusable  total\n" in out
    assert "  total       66          34    100\n" in out
    assert "  S: 34\n" in out
    assert f"  M: not counted, {catalog_path.with_name('catalog.M.json')} not found\n" in out
    assert "  L: 100\n" in out
    assert out.endswith("\n0 errors, 0 warnings.\n")
    assert not (tmp_path / "tasks" / "review-sample.md").exists()


def test_broken_rules_fail_with_one_line_each(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tasks_path, catalog_path = setup(tmp_path, [task(), task(id="git-002", prompt="Too short.")])
    assert check_tasks(tasks_path, catalog_path) == 1
    out = capsys.readouterr().out
    assert "\n1 error:\n  git-002: the prompt has 10 characters; it needs 15 to 400\n" in out
    assert "\n6 warnings:\n  2 tasks; at least 100 are needed, and 120 is the aim\n" in out
    assert out.endswith("\n1 error, 6 warnings.\n")


def test_size_s_is_not_counted_without_its_snapshot(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tasks_path, catalog_path = setup(tmp_path, healthy(), sizes="L")
    assert check_tasks(tasks_path, catalog_path) == 0
    out = capsys.readouterr().out
    assert "  size S was not counted: there is no catalog.S.json next to the catalog\n" in out
    assert "\n1 warning:\n" in out


def test_a_catalog_with_another_name_counts_only_itself(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tasks_path = write_tasks(tmp_path / "tasks.jsonl", [task()])
    catalog_path = tmp_path / "small.json"
    save_catalog(CATALOG, catalog_path)
    assert check_tasks(tasks_path, catalog_path) == 0
    assert "its catalog:\n  small.json: 1\n" in capsys.readouterr().out


def test_the_sample_is_written_when_there_are_no_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tasks_path, catalog_path = setup(tmp_path, healthy())
    assert check_tasks(tasks_path, catalog_path, sample=True) == 0
    sample = tmp_path / "tasks" / "review-sample.md"
    assert f"\nWrote {sample} with 20 tasks to review.\n" in capsys.readouterr().out
    assert "by sorted id: 20 of 100 tasks (20%)." in sample.read_text(encoding="utf-8")


def test_the_sample_is_not_written_when_there_are_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tasks_path, catalog_path = setup(tmp_path, [task(), task()])
    assert check_tasks(tasks_path, catalog_path, sample=True) == 1
    sample = tmp_path / "tasks" / "review-sample.md"
    assert f"\n{sample} was not written: fix the errors first.\n" in capsys.readouterr().out
    assert not sample.exists()


def test_tasks_that_do_not_load_fail(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tasks_path, catalog_path = setup(tmp_path, [task()])
    tasks_path.write_text('{"id": "git-001"}\n', encoding="utf-8")
    assert check_tasks(tasks_path, catalog_path) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"toolrouter tasks check: {tasks_path}: line 1: missing field 'prompt'\n"


def test_a_missing_tasks_file_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _, catalog_path = setup(tmp_path, [task()])
    assert check_tasks(tmp_path / "nothing.jsonl", catalog_path) == 1
    assert "nothing.jsonl" in capsys.readouterr().err


@pytest.mark.parametrize("broken", ["L", "S"])
def test_a_catalog_that_does_not_load_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str], broken: str) -> None:
    tasks_path, catalog_path = setup(tmp_path, [task()])
    catalog_path.with_name(f"catalog.{broken}.json").write_text("[]", encoding="utf-8")
    assert check_tasks(tasks_path, catalog_path) == 1
    assert f"catalog.{broken}.json: the catalog must be a JSON object\n" in capsys.readouterr().err

import json
from pathlib import Path

import pytest

from toolrouter import cli
from toolrouter.classifier import testing

CATALOG = str(testing.CATALOG)
TASKS = str(testing.TASKS)


def run_eval(*extra: str) -> int:
    return cli.run(["classifier", "eval", "--catalog", CATALOG, "--tasks", TASKS, "--classifier", "keyword", *extra])


def test_keyword_eval_on_the_fixtures_prints_a_report(capsys: pytest.CaptureFixture[str]) -> None:
    code = run_eval()
    out = capsys.readouterr().out
    assert code == 0
    assert "== context on ==" in out
    assert "overall: 15 tasks" in out
    assert "by category:" in out
    assert "by difficulty:" in out
    assert "misses:" in out


def test_context_both_prints_both_tables_and_the_difference(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_eval("--context", "both") == 0
    out = capsys.readouterr().out
    assert "== context on ==" in out
    assert "== context off ==" in out
    assert "context adds (on - off)" in out


def test_context_off_runs_one_table(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_eval("--context", "off") == 0
    out = capsys.readouterr().out
    assert "== context off ==" in out
    assert "== context on ==" not in out


def test_config_top_level_context_is_read(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = tmp_path / "servers.json"
    config.write_text(json.dumps({"context": "The shop runs on Postgres.", "mcpServers": {}}), encoding="utf-8")
    assert run_eval("--config", str(config)) == 0
    capsys.readouterr()


def test_tuning_only_uses_fewer_tasks(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_eval("--tuning-only") == 0
    assert "overall: 6 tasks" in capsys.readouterr().out


def test_a_large_k_leaves_no_misses(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_eval("--k", "21") == 0
    assert "no misses" in capsys.readouterr().out


def test_out_writes_everything_as_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "report.json"
    assert run_eval("--context", "both", "--out", str(out)) == 0
    capsys.readouterr()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["classifier"] == "keyword"
    assert data["k"] == 5
    assert len(data["runs"]) == 2
    assert data["runs"][0]["overall"]["tasks"] == 15

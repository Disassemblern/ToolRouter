from pathlib import Path

import pytest

from toolrouter.bench.check.helpers_test import CATALOG
from toolrouter.bench.sandbox.build_test import make_env
from toolrouter.cli import run
from toolrouter.shared.catalog import save_catalog


def test_tasks_check_runs_through_the_root_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    catalog_path = tmp_path / "catalog.L.json"
    save_catalog(CATALOG, catalog_path)
    tasks_path = tmp_path / "tasks.jsonl"
    tasks_path.write_text(
        '{"id": "git-001", "prompt": "Show me my commits from today.", "expected": ["git__git_log"], '
        '"category": "git", "difficulty": "easy", "situation": "Before a push."}\n',
        encoding="utf-8",
    )
    assert run(["tasks", "check", "--tasks", str(tasks_path), "--catalog", str(catalog_path)]) == 0
    assert "0 errors" in capsys.readouterr().out


def test_tasks_check_needs_both_files(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        run(["tasks", "check", "--tasks", "tasks.jsonl"])
    assert stopped.value.code == 2
    assert "the following arguments are required: --catalog" in capsys.readouterr().err


@pytest.mark.parametrize("command", [["tasks"], ["env"]])
def test_the_groups_need_a_sub_command(command: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        run(command)
    assert stopped.value.code == 2
    assert "the following arguments are required" in capsys.readouterr().err


def test_env_sandbox_builds_in_the_current_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    make_env(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert run(["env", "sandbox"]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"Built {(tmp_path / 'env' / 'sandbox').resolve()}\n")
    assert (tmp_path / "env" / "sandbox" / "repo" / ".git").is_dir()


def test_env_sandbox_outside_the_repo_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    assert run(["env", "sandbox"]) == 1
    expected = Path("env") / "seed" / "sandbox.json"
    assert (
        capsys.readouterr().err
        == f"toolrouter env sandbox: {expected} not found. Run this in the root folder of the repo.\n"
    )


def test_env_sandbox_reports_a_bad_seed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    (env / "seed" / "sandbox.json").write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert run(["env", "sandbox"]) == 1
    assert "missing field 'files'" in capsys.readouterr().err

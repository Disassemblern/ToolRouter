import os
import shutil
from pathlib import Path

import pytest

from toolrouter.bench.sandbox.errors import SandboxError
from toolrouter.bench.sandbox.git import Git, clean_environment, find_git


def test_find_git_returns_the_program() -> None:
    assert Path(find_git()).name.lower().startswith("git")


def test_find_git_without_git_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(SandboxError, match="git is not installed, or it is not on PATH"):
        find_git()


def test_the_clean_environment_drops_git_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_DIR", "/somewhere/else")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Someone")
    monkeypatch.setenv("TOOLROUTER_TEST_VALUE", "kept")
    env = clean_environment()
    assert "GIT_DIR" not in env
    assert "GIT_AUTHOR_NAME" not in env
    assert env["TOOLROUTER_TEST_VALUE"] == "kept"
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert env["GIT_CONFIG_GLOBAL"] == os.devnull


def test_commits_get_the_given_author_and_date(tmp_path: Path) -> None:
    git = Git(find_git(), tmp_path)
    git.run("init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text("a\n", encoding="utf-8")
    git.run("add", "-A")
    git.run("commit", "-q", "-m", "First", author=("Ann Lee", "ann@example.com", "@1772431920 +0300"))
    log = git.run("log", "--format=%an|%ae|%ad|%cn|%ce|%cd|%s", "--date=raw")
    assert log == "Ann Lee|ann@example.com|1772431920 +0300|Ann Lee|ann@example.com|1772431920 +0300|First\n"


def test_a_failing_command_raises_with_what_git_said(tmp_path: Path) -> None:
    git = Git(find_git(), tmp_path)
    git.run("init", "-q", "-b", "main")
    with pytest.raises(SandboxError, match=r"git log failed: .+"):
        git.run("log")

import json
import os
import shutil
import sqlite3
import stat
from pathlib import Path
from typing import Any

import pytest

from toolrouter.bench.sandbox.build import Built, build_sandbox, describe, make_writable
from toolrouter.bench.sandbox.errors import SandboxError
from toolrouter.bench.sandbox.git import Git, find_git

SQL = "CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT);\nINSERT INTO books VALUES (1, 'Dracula');\n"


def commit(branch: str, message: str, day: int, **write: list[str]) -> dict[str, Any]:
    author = "Ann Lee <ann@example.com>"
    return {
        "branch": branch,
        "author": author,
        "date": f"2026-03-0{day}T09:00:00+03:00",
        "message": message,
        "write": write,
    }


def small_seed(checkout: str = "main") -> dict[str, Any]:
    return {
        "files": {"notes/a.md": ["# A"], "list.txt": ["eggs", "bread"]},
        "repo": {
            "commits": [
                commit("main", "First", 2, readme=["# Web"]),
                commit("feature/form", "Add the form", 3, form=["<form></form>"]),
                commit("main", "Second", 4, readme=["# Web", "", "More."]),
            ],
            "checkout": checkout,
            "staged": {"readme": ["# Web", "", "Staged."]},
            "unstaged": {"readme": ["# Web", "", "Staged.", "Not staged."]},
            "untracked": {"todo.md": ["- one"]},
        },
    }


def make_env(root: Path, seed: dict[str, Any] | None = None, sql: str = SQL) -> Path:
    env = root / "env"
    (env / "seed").mkdir(parents=True)
    (env / "seed" / "sandbox.json").write_text(json.dumps(seed or small_seed()), encoding="utf-8")
    (env / "seed" / "library.sql").write_text(sql, encoding="utf-8")
    return env


def git_in(built: Built) -> Git:
    return Git(find_git(), built.path / "repo")


def test_build_writes_the_files_the_repo_and_the_library(tmp_path: Path) -> None:
    built = build_sandbox(make_env(tmp_path))
    assert built == Built((tmp_path / "env" / "sandbox").resolve(), 2, 3, ("main", "feature/form"), ("books",))
    assert (built.path / "files" / "list.txt").read_bytes() == b"eggs\nbread\n"
    assert (built.path / "files" / "notes" / "a.md").read_text(encoding="utf-8") == "# A\n"
    git = git_in(built)
    assert git.run("log", "--format=%s", "main") == "Second\nFirst\n"
    assert git.run("log", "--format=%s", "feature/form") == "Add the form\nFirst\n"
    assert git.run("branch", "--show-current") == "main\n"
    assert git.run("status", "--porcelain") == "MM readme\n?? todo.md\n"
    assert (built.path / "repo" / "readme").read_text(encoding="utf-8") == "# Web\n\nStaged.\nNot staged.\n"
    with sqlite3.connect(built.path / "library.db") as connection:
        assert connection.execute("SELECT title FROM books").fetchall() == [("Dracula",)]


def test_two_builds_give_the_same_commit_hashes(tmp_path: Path) -> None:
    first = git_in(build_sandbox(make_env(tmp_path / "one")))
    second = git_in(build_sandbox(make_env(tmp_path / "two")))
    assert first.run("rev-parse", "main", "feature/form") == second.run("rev-parse", "main", "feature/form")


def test_the_last_checkout_can_be_another_branch(tmp_path: Path) -> None:
    seed = small_seed(checkout="feature/form")
    del seed["repo"]["staged"]
    built = build_sandbox(make_env(tmp_path, seed))
    assert git_in(built).run("branch", "--show-current") == "feature/form\n"


def test_a_new_build_removes_old_changes(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    built = build_sandbox(env)
    (built.path / "files" / "stray.txt").write_text("left over", encoding="utf-8")
    git_in(built).run("checkout", "-q", "-b", "leftover")
    build_sandbox(env)
    assert not (built.path / "files" / "stray.txt").exists()
    assert git_in(built).run("branch", "--list", "leftover") == ""


@pytest.mark.parametrize("missing", ["sandbox.json", "library.sql"])
def test_missing_seed_files_raise(tmp_path: Path, missing: str) -> None:
    env = make_env(tmp_path)
    (env / "seed" / missing).unlink()
    with pytest.raises(SandboxError, match=rf"{missing} not found\. Run this in the root folder of the repo\."):
        build_sandbox(env)


def test_bad_sql_raises_and_keeps_the_old_sandbox(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    built = build_sandbox(env)
    (env / "seed" / "library.sql").write_text("CREATE TABLE (;", encoding="utf-8")
    with pytest.raises(SandboxError, match=r"library\.sql: .*syntax error"):
        build_sandbox(env)
    assert (built.path / "files" / "list.txt").exists()


def test_a_bad_seed_keeps_the_old_sandbox(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    built = build_sandbox(env)
    (env / "seed" / "sandbox.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="missing field 'files'"):
        build_sandbox(env)
    assert (built.path / "library.db").exists()


def test_no_git_raises_before_anything_is_deleted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(tmp_path)
    built = build_sandbox(env)
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(SandboxError, match="git is not installed"):
        build_sandbox(env)
    assert (built.path / "repo" / "readme").exists()


def test_a_commit_that_changes_nothing_raises(tmp_path: Path) -> None:
    seed = small_seed()
    seed["repo"]["commits"].append(commit("main", "Again", 5, readme=["# Web", "", "More."]))
    with pytest.raises(SandboxError, match="git commit failed"):
        build_sandbox(make_env(tmp_path, seed))


def test_a_sandbox_that_is_a_file_raises(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    (env / "sandbox").write_text("not a folder", encoding="utf-8")
    with pytest.raises(SandboxError, match=r"is not a folder\. Move it away"):
        build_sandbox(env)


def test_a_sandbox_that_is_a_link_raises(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    (tmp_path / "elsewhere").mkdir()
    try:
        (env / "sandbox").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    except OSError:
        pytest.skip("this machine cannot make symbolic links")
    with pytest.raises(SandboxError, match="is not a folder"):
        build_sandbox(env)
    assert (tmp_path / "elsewhere").is_dir()


def test_make_writable_clears_the_read_only_flag_and_retries(tmp_path: Path) -> None:
    path = tmp_path / "object"
    path.write_text("x", encoding="utf-8")
    path.chmod(stat.S_IREAD)
    make_writable(os.remove, str(path), PermissionError("read-only"))
    assert not path.exists()


def test_make_writable_raises_other_errors() -> None:
    with pytest.raises(FileNotFoundError, match="gone"):
        make_writable(os.remove, "missing", FileNotFoundError("gone"))


def test_describe_says_what_was_built() -> None:
    built = Built(Path("/work/env/sandbox"), 20, 15, ("main", "feature/contact-form"), ("books", "loans"))
    assert describe(built).splitlines() == [
        f"Built {built.path}",
        "  files/      20 files",
        "  repo/       15 commits on 2 branches: main, feature/contact-form",
        "  library.db  2 tables: books, loans",
        f"Set TOOLROUTER_SANDBOX={built.path} in your .env file.",
    ]

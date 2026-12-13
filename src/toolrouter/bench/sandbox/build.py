"""Delete env/sandbox and build it again from env/seed, so everyone has the same data.

Everything that can fail is read and checked first, so a broken seed leaves the old sandbox alone.
"""

import os
import shutil
import sqlite3
import stat
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from toolrouter.bench.sandbox.errors import SandboxError
from toolrouter.bench.sandbox.git import Git, find_git
from toolrouter.bench.sandbox.seed import RepoSeed, load_seed


@dataclass(frozen=True)
class Built:
    path: Path  # absolute: the value for TOOLROUTER_SANDBOX
    files: int
    commits: int
    branches: tuple[str, ...]
    tables: tuple[str, ...]


def build_sandbox(env: Path) -> Built:
    """Build env/sandbox: files/ from the seed, repo/ with its git history, and library.db."""
    seed_file = env / "seed" / "sandbox.json"
    sql_file = env / "seed" / "library.sql"
    for needed in (seed_file, sql_file):
        if not needed.is_file():
            raise SandboxError(f"{needed} not found. Run this in the root folder of the repo.")
    seed = load_seed(seed_file)
    sql = sql_file.read_text(encoding="utf-8")
    _check_sql(sql, sql_file)
    git = find_git()
    sandbox = env / "sandbox"
    _remove(sandbox)
    sandbox.mkdir()
    _write(sandbox / "files", seed.files)
    branches = _build_repo(Git(git, sandbox / "repo"), sandbox / "repo", seed.repo)
    tables = _build_library(sandbox / "library.db", sql)
    return Built(sandbox.resolve(), len(seed.files), len(seed.repo.commits), branches, tables)


def describe(built: Built) -> str:
    """What `toolrouter env sandbox` prints when it is done."""
    return "\n".join(
        [
            f"Built {built.path}",
            f"  files/      {built.files} files",
            f"  repo/       {built.commits} commits on {len(built.branches)} branches: {', '.join(built.branches)}",
            f"  library.db  {len(built.tables)} tables: {', '.join(built.tables)}",
            f"Set TOOLROUTER_SANDBOX={built.path} in your .env file.",
        ]
    )


def _check_sql(sql: str, path: Path) -> None:
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(sql)
    except sqlite3.Error as error:
        raise SandboxError(f"{path}: {error}") from error
    finally:
        connection.close()


def _remove(sandbox: Path) -> None:
    if sandbox.is_symlink() or (sandbox.exists() and not sandbox.is_dir()):
        raise SandboxError(f"{sandbox} is not a folder. Move it away, then run this again.")
    if sandbox.exists():
        shutil.rmtree(sandbox, onexc=make_writable)


def make_writable(function: Callable[..., Any], path: str, error: BaseException) -> None:
    """Windows keeps git's object files read-only, so clear that flag and try once more."""
    if not isinstance(error, PermissionError):
        raise error
    os.chmod(path, stat.S_IWRITE)
    function(path)


def _write(root: Path, files: Mapping[str, str]) -> None:
    for name, content in files.items():
        target = root.joinpath(*name.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")


def _build_repo(git: Git, repo: Path, seed: RepoSeed) -> tuple[str, ...]:
    repo.mkdir()
    branches = [seed.commits[0].branch]
    git.run("init", "-q", "--object-format=sha1", "-b", branches[0])
    current = branches[0]
    for commit in seed.commits:
        if commit.branch != current:
            if commit.branch in branches:
                git.run("checkout", "-q", commit.branch)
            else:
                git.run("checkout", "-q", "-b", commit.branch)
                branches.append(commit.branch)
            current = commit.branch
        _write(repo, commit.write)
        git.run("add", "-A")
        git.run("commit", "-q", "--no-verify", "-m", commit.message, author=(commit.name, commit.email, commit.date))
    if seed.checkout != current:
        git.run("checkout", "-q", seed.checkout)
    _write(repo, seed.staged)
    if seed.staged:
        git.run("add", "--", *seed.staged)
    _write(repo, seed.unstaged)
    _write(repo, seed.untracked)
    return tuple(branches)


def _build_library(path: Path, sql: str) -> tuple[str, ...]:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(sql)
        connection.commit()
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall()
    finally:
        connection.close()
    return tuple(str(name) for (name,) in rows)

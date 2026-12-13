"""Checks on the real seed in env/seed, built in a temporary folder."""

import shutil
import sqlite3
from pathlib import Path

import pytest

from toolrouter.bench.sandbox.build import Built, build_sandbox
from toolrouter.bench.sandbox.git import Git, find_git

SEED = Path(__file__).resolve().parents[4] / "env" / "seed"

# Change these only after you changed env/seed/sandbox.json on purpose.
# If they differ on one machine only, git made other commits there, and its sandbox is not the same.
MAIN = "47b2f588c16207985255e41b60b2c8d831431f2b"
FEATURE = "23c0b133bc343ac4873f175e897993d64f9fff79"


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Built:
    env = tmp_path_factory.mktemp("env")
    shutil.copytree(SEED, env / "seed")
    return build_sandbox(env)


@pytest.fixture(scope="module")
def git(built: Built) -> Git:
    return Git(find_git(), built.path / "repo")


def test_the_sandbox_has_about_20_files_15_commits_and_3_tables(built: Built) -> None:
    assert 18 <= built.files <= 22
    assert built.commits == 15
    assert built.branches == ("main", "feature/contact-form")
    assert built.tables == ("books", "loans", "members")


def test_the_repo_is_as_writing_md_says(git: Git) -> None:
    assert git.run("rev-list", "--count", "main") == "11\n"
    assert git.run("rev-list", "--count", "main..feature/contact-form") == "4\n"
    assert git.run("branch", "--show-current") == "main\n"
    assert git.run("status", "--porcelain") == "M  CHANGELOG.md\n M index.html\n?? todo.md\n"


def test_the_commit_hashes_are_the_same_on_every_machine(git: Git) -> None:
    assert git.run("rev-parse", "main", "feature/contact-form") == f"{MAIN}\n{FEATURE}\n"


def test_the_library_has_books_members_and_loans(built: Built) -> None:
    with sqlite3.connect(built.path / "library.db") as connection:
        count = connection.execute
        assert count("SELECT COUNT(*) FROM books").fetchone() == (20,)
        assert count("SELECT COUNT(*) FROM members").fetchone() == (10,)
        assert count("SELECT COUNT(*) FROM loans").fetchone() == (20,)
        assert count("SELECT COUNT(*) FROM loans WHERE returned IS NULL").fetchone() == (9,)

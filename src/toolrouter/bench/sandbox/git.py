"""Run git so that the same seed gives the same commits, with the same hashes, on every machine."""

import os
import shutil
import subprocess
from pathlib import Path

from toolrouter.bench.sandbox.errors import SandboxError

# Settings that would change the commits or stop git: signing and line endings.
_SETTINGS = ("-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false")


def find_git() -> str:
    """The path of the git program. Raises SandboxError if there is none."""
    git = shutil.which("git")
    if git is None:
        raise SandboxError("git is not installed, or it is not on PATH")
    return git


def clean_environment() -> dict[str, str]:
    """The environment without GIT_* variables, and without the user's and the system's git settings."""
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return env


class Git:
    """One repo. Every command runs in it with the clean environment."""

    def __init__(self, git: str, repo: Path) -> None:
        self._git = git
        self._repo = repo
        self._env = clean_environment()

    def run(self, *args: str, author: tuple[str, str, str] | None = None) -> str:
        """Run one git command and return what it printed. author is (name, email, date)."""
        env = dict(self._env)
        if author is not None:
            name, email, date = author
            for role in ("AUTHOR", "COMMITTER"):
                env.update({f"GIT_{role}_NAME": name, f"GIT_{role}_EMAIL": email, f"GIT_{role}_DATE": date})
        result = subprocess.run(
            [self._git, *_SETTINGS, *args],
            cwd=self._repo,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if result.returncode != 0:
            raise SandboxError(f"git {args[0]} failed: {(result.stderr or result.stdout).strip()}")
        return result.stdout

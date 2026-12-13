"""Skip a test, with the reason, when something it needs is missing."""

import functools
import json
import os
import re
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

from toolrouter.shared.catalog import Catalog, load_catalog

from .helpers import config_path, run_toolrouter, snapshot_path

VARIABLE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
SANDBOX_PARTS = ("files", "repo", "library.db")
COMPOSE = "docker compose --env-file .env -f env/compose.yaml up -d"


def need_env(*names: str) -> None:
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        pytest.skip(f"{', '.join(missing)} not set: put it in .env and run with uv run --env-file .env")


def need_command(name: str) -> None:
    if shutil.which(name) is None:
        pytest.skip(f"the {name} command is not installed")


@functools.cache
def docker_runs() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=30, check=False).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def need_docker() -> None:
    if not docker_runs():
        pytest.skip("Docker is not running")


def need_port(host: str, port: int, start: str) -> None:
    try:
        socket.create_connection((host, port), timeout=3).close()
    except OSError:
        pytest.skip(f"nothing answers on {host}:{port}; start it with: {start}")


def need_sandbox() -> None:
    need_env("TOOLROUTER_SANDBOX")
    folder = Path(os.environ["TOOLROUTER_SANDBOX"])
    if not all((folder / part).exists() for part in SANDBOX_PARTS):
        pytest.skip(f"{folder} is not a sandbox: run toolrouter env sandbox and set TOOLROUTER_SANDBOX")


def need_config(path: Path) -> None:
    """Skip unless every command, variable and service the config uses is there."""
    text = path.read_text(encoding="utf-8")
    names = sorted(set(VARIABLE.findall(text)))
    if "TOOLROUTER_SANDBOX" in names:
        need_sandbox()
    need_env(*names)
    for server in json.loads(text)["mcpServers"].values():
        if "command" in server:
            need_command(server["command"])
            if server["command"] == "docker":
                need_docker()
        env = server.get("env", {})
        if "POSTGRES_PORT" in env:
            need_port(env.get("POSTGRES_HOST", "127.0.0.1"), int(env["POSTGRES_PORT"]), COMPOSE)


@functools.cache
def has_command(*words: str) -> bool:
    return run_toolrouter(*words, "--help", timeout=60).returncode == 0


def need_gateway() -> None:
    if not (has_command("serve") and has_command("catalog", "dump")):
        pytest.skip("toolrouter has no serve or catalog dump command yet: the gateway is not in this branch")


def need_size(size: str) -> None:
    """Everything that serving one catalog size needs."""
    need_gateway()
    need_config(config_path(size))


def need_snapshot(size: str) -> Catalog:
    path = snapshot_path(size)
    if not path.exists():
        pytest.skip(f"no snapshot {path.name} yet: dump it as env/SERVERS.md says")
    return load_catalog(path)

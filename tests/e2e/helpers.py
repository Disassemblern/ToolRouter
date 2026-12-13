"""Start the gateway for the e2e tests, and compare catalogs."""

import asyncio
import os
import subprocess
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

from toolrouter.shared.catalog import Catalog

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / "env"
SIZES = ("S", "M", "L")
# The first run of npx, uvx and docker downloads the servers.
START_SECONDS = 180
CLI = "from toolrouter.cli import main; main()"


def config_path(size: str) -> Path:
    return ENV / f"servers.{size}.json"


def snapshot_path(size: str) -> Path:
    return ENV / "catalogs" / f"catalog.{size}.json"


def toolrouter(*args: str) -> list[str]:
    """The command line that runs toolrouter with this Python."""
    return [sys.executable, "-c", CLI, *args]


def run_toolrouter(*args: str, timeout: float = START_SECONDS) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        toolrouter(*args), cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=timeout, check=False
    )


class Gateway:
    """Starts `toolrouter serve` as a subprocess and talks to it over stdio."""

    def __init__(self, folder: Path) -> None:
        self.stderr = folder / "gateway-stderr.txt"

    def tail(self, lines: int = 40) -> str:
        if not self.stderr.exists():
            return ""
        return "\n".join(self.stderr.read_text(encoding="utf-8").splitlines()[-lines:])

    @asynccontextmanager
    async def open(self, config: Path, *flags: str) -> AsyncIterator[Client]:
        command = toolrouter("serve", "--config", str(config), *flags)
        params = StdioServerParameters(command=command[0], args=command[1:], env=dict(os.environ), cwd=ROOT)
        started = False
        with self.stderr.open("a", encoding="utf-8") as errlog:
            try:
                async with (
                    asyncio.timeout(START_SECONDS) as timer,
                    Client(stdio_client(params, errlog=errlog), cache=None) as client,
                ):
                    started = True
                    timer.reschedule(None)
                    yield client
            except Exception as exc:
                if started:
                    raise
                error = f"{type(exc).__name__}: {exc}"
                pytest.fail(f"The gateway did not start ({error}). Its stderr ends with:\n{self.tail()}", pytrace=False)


def differences(expected: Catalog, actual: Catalog) -> list[str]:
    """What differs between two catalogs, one short line each."""
    lines: list[str] = []
    old = {server.name: server for server in expected.servers}
    new = {server.name: server for server in actual.servers}
    lines += [f"server {name} is missing" for name in old if name not in new]
    lines += [f"server {name} is new" for name in new if name not in old]
    lines += [
        f"server {name}: the description changed"
        for name in old
        if name in new and old[name].description != new[name].description
    ]
    old_tools = {tool.id: tool for tool in expected.tools()}
    new_tools = {tool.id: tool for tool in actual.tools()}
    lines += [f"tool {name} is missing" for name in old_tools if name not in new_tools]
    lines += [f"tool {name} is new" for name in new_tools if name not in old_tools]
    for name, tool in old_tools.items():
        if name in new_tools:
            for field in ("description", "input_schema", "read_only"):
                if getattr(tool, field) != getattr(new_tools[name], field):
                    lines.append(f"tool {name}: the {field} changed")
    if not lines and expected != actual:
        lines.append("the order of the servers or tools changed")
    return lines

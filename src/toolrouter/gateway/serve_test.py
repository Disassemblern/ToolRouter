import argparse
import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from mcp import Client

from toolrouter.cli import run as run_root
from toolrouter.shared.ranking import Candidate, Ranking

from . import serve
from .cli import register
from .server import app
from .server.router_test import content
from .testing.fakes import FakeClassifier


def test_serve_commands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    parser = argparse.ArgumentParser()
    register(parser.add_subparsers())
    args = parser.parse_args(["serve", "--config", "settings.json"])
    assert (
        args.mode,
        args.classifier,
        args.k,
        args.transport,
        args.port,
        args.log_file,
    ) == ("router", "jev", 5, "stdio", 8765, None)
    with pytest.raises(SystemExit):
        parser.parse_args(["serve", "--config", "f", "--no-context", "--free-context"])
    path = tmp_path / "config.json"
    server = Path(__file__).resolve().parents[3] / "spikes/gateway-class6/server.py"
    path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "demo": {
                        "command": sys.executable,
                        "args": [str(server)],
                        "description": "Demo",
                    }
                }
            }
        )
    )
    classifier = FakeClassifier(Ranking((Candidate("demo__hello", 1),), "fake", 0))
    factory = Mock(return_value=classifier)
    monkeypatch.setitem(sys.modules, "toolrouter.classifier", Mock(create_classifier=factory))

    async def check(server: object, transport: str, port: int) -> None:
        async with Client(server) as client:  # type: ignore[arg-type]
            tools = (await client.list_tools()).tools
            if tools[0].name == "search_tools":
                reply = await client.call_tool("search_tools", {"query": "hello"})
                assert json.loads(content(reply))["tools"][0]["name"] == "demo__hello"
            else:
                assert tools[0].name == "demo__hello"

    monkeypatch.setattr(serve, "run", check)
    for mode in ("router", "passthrough"):
        assert (
            run_root(
                [
                    "serve",
                    "--config",
                    str(path),
                    "--classifier",
                    "keyword",
                    "--mode",
                    mode,
                ]
            )
            == 0
        )
    factory.assert_called_once_with("keyword")
    assert classifier.closed == 1
    monkeypatch.setitem(sys.modules, "toolrouter.classifier", object())
    assert run_root(["serve", "--config", str(path)]) == 1
    monkeypatch.setitem(sys.modules, "toolrouter.classifier", Mock(create_classifier=factory))
    factory.side_effect = ValueError("missing key")
    assert run_root(["serve", "--config", str(path)]) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_transports(monkeypatch: pytest.MonkeyPatch) -> None:
    server = Mock(run=AsyncMock())
    uvicorn = Mock()
    uvicorn.Server.return_value.serve = AsyncMock()
    monkeypatch.setattr(app, "uvicorn", uvicorn)
    await app.run(server, "http", 8123)
    uvicorn.Config.assert_called_once_with(server.streamable_http_app(), host="127.0.0.1", port=8123, log_config=None)
    uvicorn.Server.return_value.serve.assert_awaited_once()

    @asynccontextmanager
    async def streams() -> AsyncIterator[tuple[str, str]]:
        yield "read", "write"

    monkeypatch.setattr(app, "stdio_server", streams)
    await app.run(server, "stdio", 8765)
    server.run.assert_awaited_once_with("read", "write", server.create_initialization_options())

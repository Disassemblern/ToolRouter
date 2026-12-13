import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import cast

import pytest
from mcp import Client, StdioServerParameters
from mcp.server import MCPServer
from mcp.types import CallToolResult, ListToolsResult, TextContent, Tool

from ..config.model import GatewayConfig, HttpServer, ServerConfig, StdioServer
from .connection import UpstreamError, UpstreamTimeout, open_mcp_client
from .pool import Pool

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class TestClient:
    __test__ = False

    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.calls = 0

    @asynccontextmanager
    async def listen(self, **kwargs: bool) -> AsyncIterator[object]:
        from mcp.client.subscriptions import ListenNotSupportedError

        raise ListenNotSupportedError("legacy")
        yield

    async def list_tools(self, *, cursor: str | None) -> ListToolsResult:
        if self.mode == "slow":
            await asyncio.sleep(10)
        if self.mode == "error":
            raise ValueError("private value")
        if cursor is None:
            return ListToolsResult(
                tools=[Tool(name="one", input_schema={})], next_cursor="next"
            )
        assert cursor == "next"
        return ListToolsResult(tools=[Tool(name="two", input_schema={})])

    async def call_tool(self, name: str, args: dict[str, object]) -> CallToolResult:
        self.calls += 1
        if name == "slow":
            await asyncio.sleep(10)
        if name == "error":
            raise ValueError("private value")
        return CallToolResult(
            content=[TextContent(type="text", text=str(args["value"]))]
        )


async def test_pool(tmp_path: object, caplog: pytest.LogCaptureFixture) -> None:
    release = asyncio.Event()
    entered = asyncio.Event()
    fake = TestClient("ok")
    closed = []

    @asynccontextmanager
    async def connect(config: ServerConfig) -> AsyncIterator[Client]:
        if config.name == "slowopen":
            await asyncio.sleep(10)
        if config.name == "failed":
            raise ValueError("private value")
        if config.name == "first":
            await entered.wait()
        if config.name == "healthy":
            entered.set()
        try:
            client = fake if config.name == "healthy" else TestClient(config.name)
            yield cast(Client, client)
        finally:
            assert not release.is_set()
            closed.append(config.name)

    names = ("first", "healthy", "failed", "slowopen", "slow", "error")
    servers = tuple(
        StdioServer(name, name, "node", (), {}, frozenset({"one", "missing"}))
        for name in names
    )
    caplog.set_level("INFO")
    async with Pool(
        GatewayConfig(servers),
        open_client=connect,
        connect_timeout=0.25,
        list_timeout=0.05,
        call_timeout=0.02,
    ) as pool:
        assert pool.failures == {"failed", "slowopen", "slow", "error"}
        assert [server.name for server in pool.store.current.servers] == [
            "first",
            "healthy",
        ]
        assert [tool.id for tool in pool.store.current.tools()] == [
            "first__two",
            "healthy__two",
        ]
        assert pool.get("unknown") is None
        connection = pool.get("healthy")
        assert connection is not None and connection.available
        result = await connection.call("one", {"value": "ok"})
        assert isinstance(result.content[0], TextContent)
        assert result.content[0].text == "ok"
        with pytest.raises(UpstreamTimeout, match="call timeout"):
            await connection.call("slow", {})
        with pytest.raises(UpstreamError, match="ValueError"):
            await connection.call("error", {})
        assert fake.calls == 3
        failed = pool.get("failed")
        assert failed is not None
        with pytest.raises(UpstreamError, match="unavailable"):
            await failed.list_tools()
    release.set()
    assert not connection.available
    assert sorted(closed) == ["error", "first", "healthy", "slow"]
    assert "private value" not in caplog.text
    assert caplog.text.count("server healthy: disabled tool missing not found") == 1
    assert "catalog: 2 servers, 2 tools, 2 skipped" in caplog.text


async def test_pool_real_sdk_in_memory() -> None:
    server = MCPServer("demo")

    @server.tool()
    def hello() -> str:
        return "hello"

    async with Pool(
        GatewayConfig((HttpServer("local", "Local server", "http://localhost/mcp"),)),
        open_client=lambda config: Client(server),
    ) as pool:
        connection = pool.get("local")
        assert connection is not None
        result = await connection.call("hello", {})
        assert not result.is_error
        assert [tool.id for tool in pool.store.current.tools()] == ["local__hello"]


def test_client_transports() -> None:
    local = StdioServer("local", "Local", "python", ("test.py",), {"DEMO": "x"})
    stdio = open_mcp_client(local)
    assert isinstance(stdio.server, StdioServerParameters)
    assert stdio.server.command == "python"
    assert stdio.server.args == ["test.py"]
    assert stdio.server.env == {"DEMO": "x"}
    assert stdio.input_required_max_rounds == 0
    http = open_mcp_client(HttpServer("remote", "Remote", "http://localhost/mcp"))
    assert http.server == "http://localhost/mcp"

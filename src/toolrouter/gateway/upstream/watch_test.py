import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import cast
from unittest.mock import Mock

import pytest
from mcp import Client
from mcp.client.subscriptions import ToolsListChanged
from mcp.types import Tool

from ..config.model import GatewayConfig, HttpServer, ServerConfig
from .pool import Pool
from .pool_test import TestClient
from .watch import listen, message_handler

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def test_events() -> None:
    refresh = Mock()
    broken = Mock()
    handle = message_handler(refresh, broken)
    await handle(Mock(method="notifications/tools/list_changed"))
    await handle(Mock(method="other"))
    with pytest.raises(ValueError):
        await handle(ValueError())
    broken.assert_called_once()
    refresh.assert_called_once()

    async def events() -> AsyncIterator[object]:
        yield object()
        yield ToolsListChanged()

    @asynccontextmanager
    async def stream(**flags: bool) -> AsyncIterator[AsyncIterator[object]]:
        assert flags == {"tools_list_changed": True}
        yield events()

    await listen(Mock(listen=stream), refresh)
    assert refresh.call_count == 2


async def test_retry_refresh_and_disconnect(monkeypatch: pytest.MonkeyPatch) -> None:
    from mcp.client.session import MessageHandlerFnT
    from mcp.types import ListToolsResult

    from . import connection

    attempts = 0
    handlers: list[MessageHandlerFnT] = []
    names = ["old"]
    listings = 0

    class Dynamic(TestClient):
        async def list_tools(self, *, cursor: str | None) -> ListToolsResult:
            nonlocal listings
            listings += 1
            return ListToolsResult(tools=[Tool(name=n, input_schema={}) for n in names])

    @asynccontextmanager
    async def connect(
        config: ServerConfig, handler: MessageHandlerFnT
    ) -> AsyncIterator[Client]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OSError("offline")
        handlers.append(handler)
        yield cast(Client, Dynamic("ok"))

    monkeypatch.setattr(connection, "open_mcp_client", connect)
    config = GatewayConfig(
        (HttpServer("local", "Test", "http://localhost", frozenset({"hidden"})),)
    )
    async with (
        asyncio.timeout(4),
        Pool(config, refresh_interval=0.15, debounce=0.01) as pool,
    ):
        assert pool.failures == {"local"}
        while pool.failures:
            await asyncio.sleep(0.005)
        snapshot = pool.store.current
        names[:] = ["new"]
        for _ in range(3):
            pool.request_refresh("local")
        async with asyncio.timeout(0.12):
            while not pool.store.current.get("local__new"):
                await asyncio.sleep(0.002)
        assert (
            listings == 2
            and snapshot.get("local__old")
            and not pool.store.current.get("local__old")
        )
        while listings < 3:
            await asyncio.sleep(0.005)
        with pytest.raises(OSError):
            await handlers[-1](OSError("broken"))
        while not pool.failures:
            await asyncio.sleep(0.005)
        assert pool.store.current.tools() == ()
        while pool.failures:
            await asyncio.sleep(0.005)
        assert pool.store.current.get("local__new")

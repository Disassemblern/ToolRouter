import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from mcp import Client
from mcp.server import Server, ServerRequestContext
from mcp.server.subscriptions import (
    InMemorySubscriptionBus,
    ListenHandler,
    ServerEvent,
    ToolsListChanged,
)
from mcp.types import ListToolsResult, PaginatedRequestParams, Tool
from toolrouter.shared.ranking import Candidate, Ranking

from ..config.model import GatewayConfig, HttpServer
from ..server.requestlog import RequestLog
from ..server.router import Router
from ..testing.fakes import FakeClassifier
from .pool import Pool


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_notification_makes_new_tool_searchable() -> None:
    subscribed = asyncio.Event()

    class TestBus(InMemorySubscriptionBus):
        def subscribe(
            self, listener: Callable[[ServerEvent], None]
        ) -> Callable[[], None]:
            unsubscribe = super().subscribe(listener)
            subscribed.set()
            return unsubscribe

    bus = TestBus()
    tools = [Tool(name="one", input_schema={"type": "object"})]

    async def list_tools(
        ctx: ServerRequestContext[Any], params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        return ListToolsResult(tools=tools)

    server: Server[Any] = Server(
        "dynamic", on_list_tools=list_tools, on_subscriptions_listen=ListenHandler(bus)
    )
    config = GatewayConfig((HttpServer("local", "Test", "http://localhost"),))
    async with (
        asyncio.timeout(10),
        Pool(
            config,
            open_client=lambda _: Client(server, cache=None),
            refresh_interval=60,
            debounce=0.01,
        ) as pool,
    ):
        classifier = FakeClassifier(Ranking((Candidate("local__new", 1),), "fake", 0))
        router = Router(pool.store, pool, classifier, RequestLog(None))
        assert not pool.store.current.get("local__new")
        await subscribed.wait()
        tools.append(Tool(name="new", input_schema={"type": "object"}))
        await bus.publish(ToolsListChanged())
        while not pool.store.current.get("local__new"):
            await asyncio.sleep(0.01)
        result = await router.search("new")
        assert (
            result.structured_content
            and result.structured_content["tools"][0]["name"] == "local__new"
        )

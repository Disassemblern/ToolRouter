import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager
from typing import Any

from mcp import Client, StdioServerParameters
from mcp.client.session import MessageHandlerFnT
from mcp.types import CallToolResult, Tool

from ..config.model import ServerConfig, StdioServer
from .watch import message_handler

OpenClient = Callable[[ServerConfig], AbstractAsyncContextManager[Client]]


class UpstreamError(Exception):
    def __init__(self, server: str, reason: str) -> None:
        self.server = server
        self.reason = reason
        super().__init__(f"{server}: {reason}")


class UpstreamTimeout(UpstreamError):
    """An upstream operation took too long."""


def open_mcp_client(
    config: ServerConfig, handler: MessageHandlerFnT | None = None
) -> Client:
    if isinstance(config, StdioServer):
        return Client(
            StdioServerParameters(
                command=config.command, args=list(config.args), env=dict(config.env)
            ),
            input_required_max_rounds=0,
            message_handler=handler,
            cache=None,
        )
    return Client(
        config.url, input_required_max_rounds=0, message_handler=handler, cache=None
    )


class Connection:
    def __init__(
        self,
        config: ServerConfig,
        open_client: OpenClient | None,
        *,
        connect_timeout: float = 30,
        list_timeout: float = 30,
        call_timeout: float = 60,
    ) -> None:
        self.config = config
        self.name = config.name
        self._open_client = open_client
        self._connect_timeout = connect_timeout
        self._list_timeout = list_timeout
        self._call_timeout = call_timeout
        self._client: Client | None = None

    @property
    def available(self) -> bool:
        return self._client is not None

    @asynccontextmanager
    async def open(
        self, refresh: Callable[[], None], broken: Callable[[], None]
    ) -> AsyncIterator[Client]:
        try:
            async with AsyncExitStack() as stack:
                async with asyncio.timeout(self._connect_timeout):
                    client = await stack.enter_async_context(
                        self._open_client(self.config)
                        if self._open_client
                        else open_mcp_client(
                            self.config, message_handler(refresh, broken)
                        )
                    )
                self._client = client
                yield client
        finally:
            self._client = None

    def _connected(self) -> Client:
        if self._client is None:
            raise UpstreamError(self.name, "unavailable")
        return self._client

    async def list_tools(self) -> list[Tool]:
        client = self._connected()
        tools: list[Tool] = []
        cursor = None
        try:
            async with asyncio.timeout(self._list_timeout):
                while True:
                    page = await client.list_tools(cursor=cursor)
                    tools.extend(page.tools)
                    cursor = page.next_cursor
                    if not cursor:
                        return tools
        except TimeoutError as exc:
            raise UpstreamTimeout(self.name, "list timeout") from exc
        except Exception as exc:
            raise UpstreamError(self.name, type(exc).__name__) from exc

    async def call(self, tool: str, arguments: dict[str, Any]) -> CallToolResult:
        client = self._connected()
        try:
            async with asyncio.timeout(self._call_timeout):
                return await client.call_tool(tool, arguments)
        except TimeoutError as exc:
            raise UpstreamTimeout(self.name, "call timeout") from exc
        except Exception as exc:
            raise UpstreamError(self.name, type(exc).__name__) from exc

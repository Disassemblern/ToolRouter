import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from types import TracebackType
from typing import Self

from anyio import Event

from ..catalog.build import build_server
from ..catalog.store import CatalogStore
from ..config.model import GatewayConfig
from .connection import Connection, OpenClient, UpstreamError, open_mcp_client

logger = logging.getLogger(__name__)


class Pool:
    def __init__(
        self,
        config: GatewayConfig,
        *,
        open_client: OpenClient = open_mcp_client,
        connect_timeout: float = 30,
        list_timeout: float = 30,
        call_timeout: float = 60,
    ) -> None:
        self.store = CatalogStore(server.name for server in config.servers)
        self._connections = {
            server.name: Connection(
                server,
                open_client,
                connect_timeout=connect_timeout,
                list_timeout=list_timeout,
                call_timeout=call_timeout,
            )
            for server in config.servers
        }
        self._context: AbstractAsyncContextManager[Pool] = self._run()
        self.failures: set[str] = set()

    def get(self, server: str) -> Connection | None:
        return self._connections.get(server)

    async def _hold(self, connection: Connection, ready: Event, stop: Event) -> None:
        try:
            await connection.hold(ready, stop)
        except Exception as exc:  # noqa: BLE001 - Each upstream server fails independently.
            self.failures.add(connection.name)
            self.store.remove(connection.name)
            logger.warning(
                "server %s: connection failed (%s)", connection.name, type(exc).__name__
            )
        finally:
            ready.set()

    async def _discover(self, connection: Connection, ready: Event, stop: Event) -> int:
        await ready.wait()
        if not connection.available:
            return 0
        try:
            tools = await connection.list_tools()
        except UpstreamError as exc:
            self.failures.add(connection.name)
            stop.set()
            logger.warning("server %s: %s", connection.name, exc.reason)
            return 0

        missing = connection.config.disabled_tools - {tool.name for tool in tools}
        for name in sorted(missing):
            logger.warning(
                "server %s: disabled tool %s not found", connection.name, name
            )
        record, skipped = build_server(connection.config, tools)
        for reason in skipped:
            logger.info("server %s: skipped %s", connection.name, reason)
        self.store.replace(record)
        return len(skipped)

    @asynccontextmanager
    async def _run(self) -> AsyncIterator["Pool"]:
        tasks = [
            (connection, Event(), Event()) for connection in self._connections.values()
        ]
        async with asyncio.TaskGroup() as group:
            for connection, ready, stop in tasks:
                group.create_task(self._hold(connection, ready, stop))
            try:
                skipped = await asyncio.gather(
                    *(
                        self._discover(connection, ready, stop)
                        for connection, ready, stop in tasks
                    )
                )
                catalog = self.store.current
                logger.info(
                    "catalog: %d servers, %d tools, %d skipped",
                    len(catalog.servers),
                    len(catalog.tools()),
                    sum(skipped),
                )
                yield self
            finally:
                for _, _, stop in tasks:
                    stop.set()

    async def __aenter__(self) -> Self:
        await self._context.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self._context.__aexit__(exc_type, exc, traceback)

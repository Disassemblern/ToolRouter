import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from types import TracebackType
from typing import Self

from ..catalog.build import build_server
from ..catalog.store import CatalogStore
from ..config.model import GatewayConfig
from .connection import Connection, OpenClient
from .watch import listen

logger = logging.getLogger(__name__)


class Pool:
    def __init__(
        self,
        config: GatewayConfig,
        *,
        open_client: OpenClient | None = None,
        connect_timeout: float = 30,
        list_timeout: float = 30,
        call_timeout: float = 60,
        refresh_interval: float = 60,
        debounce: float = 1,
    ) -> None:
        self.store = CatalogStore(server.name for server in config.servers)
        self._changed = {server.name: asyncio.Event() for server in config.servers}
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
        self._skipped: dict[str, int] = {}
        self._warned: set[tuple[str, str]] = set()
        self._interval = refresh_interval
        self._debounce = debounce

    def get(self, server: str) -> Connection | None:
        return self._connections.get(server)

    def request_refresh(self, server: str) -> None:
        self._changed[server].set()

    def _summary(self) -> None:
        catalog = self.store.current
        logger.info(
            "catalog: %d servers, %d tools, %d skipped",
            len(catalog.servers),
            len(catalog.tools()),
            sum(self._skipped.values()),
        )

    async def _discover(self, connection: Connection) -> None:
        tools = await connection.list_tools()
        for name in sorted(
            connection.config.disabled_tools - {tool.name for tool in tools}
        ):
            warning = (connection.name, name)
            if warning not in self._warned:
                self._warned.add(warning)
                logger.warning(
                    "server %s: disabled tool %s not found", connection.name, name
                )
        record, skipped = build_server(connection.config, tools)
        for reason in skipped:
            logger.info("server %s: skipped %s", connection.name, reason)
        self.store.replace(record)
        self._skipped[connection.name] = len(skipped)
        self.failures.discard(connection.name)
        self._summary()

    async def _serve_connection(
        self, connection: Connection, ready: asyncio.Event
    ) -> None:
        changed = self._changed[connection.name]
        while True:
            try:
                broken = asyncio.Event()

                def disconnect(signal: asyncio.Event = broken) -> None:
                    signal.set()
                    changed.set()

                async with (
                    connection.open(changed.set, disconnect) as client,
                    asyncio.TaskGroup() as group,
                ):
                    watcher = group.create_task(listen(client, changed.set))
                    try:
                        await self._discover(connection)
                        ready.set()
                        while True:
                            try:
                                await asyncio.wait_for(changed.wait(), self._interval)
                            except TimeoutError:
                                pass
                            if broken.is_set():
                                raise ConnectionError("connection closed")
                            if changed.is_set():
                                await asyncio.sleep(self._debounce)
                                changed.clear()
                            await self._discover(connection)
                    finally:
                        watcher.cancel()
            except Exception as exc:  # noqa: BLE001 - Isolate each upstream.
                self.failures.add(connection.name)
                self.store.remove(connection.name)
                self._skipped.pop(connection.name, None)
                logger.warning(
                    "server %s: connection failed (%s)",
                    connection.name,
                    type(exc).__name__,
                )
                self._summary()
                ready.set()
            await asyncio.sleep(self._interval)

    @asynccontextmanager
    async def _run(self) -> AsyncIterator["Pool"]:
        async with asyncio.TaskGroup() as group:
            ready = [asyncio.Event() for _ in self._connections]
            tasks = [
                group.create_task(self._serve_connection(connection, event))
                for connection, event in zip(
                    self._connections.values(), ready, strict=True
                )
            ]
            try:
                await asyncio.gather(*(event.wait() for event in ready))
                yield self
            finally:
                for task in tasks:
                    task.cancel()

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

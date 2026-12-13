from collections.abc import Mapping
from time import perf_counter
from typing import Any

from mcp.types import CallToolResult, Tool

from ..catalog.store import CatalogStore
from ..upstream.connection import UpstreamError, UpstreamTimeout
from ..upstream.pool import Pool
from .requestlog import RequestLog
from .results import error


class Passthrough:
    def __init__(self, store: CatalogStore, pool: Pool, log: RequestLog) -> None:
        self.store = store
        self.pool = pool
        self.log = log

    def list_tools(self) -> list[Tool]:
        return [
            Tool(
                name=t.id, description=t.description, input_schema=dict(t.input_schema)
            )
            for t in self.store.current.tools()
        ]

    async def call(self, name: str, arguments: Mapping[str, Any]) -> CallToolResult:
        start = perf_counter()
        record = self.store.current.get(name)
        reason = None
        server = None
        if record is None:
            reason = "unknown_tool"
            result = error(
                f"Unknown tool '{name}'. Call search_tools to find tool names."
            )
        else:
            server = record.server
            connection = self.pool.get(server)
            if connection is None or not connection.available:
                reason = "unavailable"
                result = error(f"The {server} server is not available right now.")
            else:
                try:
                    result = await connection.call(record.name, dict(arguments))
                    if result.is_error:
                        reason = "tool_error"
                except UpstreamTimeout:
                    reason = "timeout"
                    result = error(f"The {server} server did not answer in 60 s.")
                except UpstreamError as exc:
                    reason = exc.reason
                    result = error(f"The {server} server failed: {reason}.")
        self.log.write(
            "call",
            tool=name,
            server=server,
            argument_names=list(arguments),
            ms=round((perf_counter() - start) * 1000, 1),
            is_error=result.is_error,
            error=reason,
        )
        return result

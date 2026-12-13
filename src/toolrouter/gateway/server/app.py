from importlib.metadata import PackageNotFoundError, version
from typing import Any

import uvicorn
from mcp.server import Server, ServerRequestContext
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolRequestParams,
    CallToolResult,
    ListToolsResult,
    PaginatedRequestParams,
)

from .passthrough import Passthrough
from .results import error
from .router import Router
from .schemas import meta_tools


def build_server(mode: str, handler: Passthrough) -> Server[Any]:
    router = handler if mode == "router" and isinstance(handler, Router) else None

    async def list_tools(
        ctx: ServerRequestContext[Any], params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        return ListToolsResult(
            tools=meta_tools(router.free_context) if router else handler.list_tools()
        )

    async def call_tool(
        ctx: ServerRequestContext[Any], params: CallToolRequestParams
    ) -> CallToolResult:
        args = params.arguments or {}
        if router is None:
            return await handler.call(params.name, args)
        if params.name == "search_tools":
            fields = ("query", "goal", "reason", "expected", "context")
            if any(key in args and not isinstance(args[key], str) for key in fields):
                return router.invalid_search("Search fields must be strings.")
            limit = args.get("limit")
            if limit is not None and type(limit) is not int:
                return router.invalid_search("Limit must be an integer.")
            return await router.search(
                args.get("query", ""),
                args.get("goal"),
                args.get("reason"),
                args.get("expected"),
                args.get("context"),
                limit,
            )
        if params.name == "call_tool":
            name = args.get("name")
            arguments = args.get("arguments", {})
            if not isinstance(name, str) or not isinstance(arguments, dict):
                router.log.write(
                    "call",
                    tool=name if isinstance(name, str) else None,
                    server=None,
                    argument_names=list(arguments)
                    if isinstance(arguments, dict)
                    else [],
                    ms=0.0,
                    is_error=True,
                    error="invalid_arguments",
                )
                return error("Provide a tool name and an arguments object.")
            return await router.call(name, arguments)
        return error(f"Unknown gateway tool '{params.name}'.")

    try:
        release = version("toolrouter")
    except PackageNotFoundError:
        release = "0+local"
    return Server(
        "toolrouter", version=release, on_list_tools=list_tools, on_call_tool=call_tool
    )


async def run(server: Server[Any], transport: str, port: int) -> None:
    if transport == "http":
        config = uvicorn.Config(
            server.streamable_http_app(), host="127.0.0.1", port=port, log_config=None
        )
        await uvicorn.Server(config).serve()
    else:
        async with stdio_server() as (reader, writer):
            await server.run(reader, writer, server.create_initialization_options())

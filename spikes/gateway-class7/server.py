import asyncio

from mcp.server import Server, ServerRequestContext
from mcp.server.stdio import stdio_server
from mcp.server.subscriptions import (
    InMemorySubscriptionBus,
    ListenHandler,
    ToolsListChanged,
)
from mcp.types import (
    CallToolRequestParams,
    CallToolResult,
    ListToolsResult,
    PaginatedRequestParams,
    TextContent,
    Tool,
)

bus = InMemorySubscriptionBus()
tools = [
    Tool(name="hello", description="Say hello.", input_schema={"type": "object"}),
    Tool(
        name="notify",
        description="Send a tool-list change.",
        input_schema={"type": "object"},
    ),
]


async def list_tools(
    ctx: ServerRequestContext, params: PaginatedRequestParams | None
) -> ListToolsResult:
    if params is None or params.cursor is None:
        return ListToolsResult(tools=tools[:1], next_cursor="second-page")
    assert params.cursor == "second-page"
    return ListToolsResult(tools=tools[1:])


async def call_tool(
    ctx: ServerRequestContext, params: CallToolRequestParams
) -> CallToolResult:
    if params.name == "notify":
        if ctx.protocol_version == "2026-07-28":
            await bus.publish(ToolsListChanged())
        else:
            await ctx.session.send_tool_list_changed()
        text = "Tool list changed."
    elif params.name == "hello":
        text = "Hello, ToolRouter!"
    else:
        return CallToolResult(
            content=[TextContent(type="text", text="Unknown tool.")], is_error=True
        )
    return CallToolResult(
        content=[TextContent(type="text", text=text)],
        structured_content={"message": text},
    )


server = Server(
    "class7-test",
    on_list_tools=list_tools,
    on_call_tool=call_tool,
    on_subscriptions_listen=ListenHandler(bus),
)
app = server.streamable_http_app()


async def main() -> None:
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())

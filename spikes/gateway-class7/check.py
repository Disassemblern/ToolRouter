import asyncio
import os
import socket
import subprocess
import sys
from pathlib import Path

import httpx2
from mcp import Client, StdioServerParameters
from mcp.client.session import IncomingMessage
from mcp.client.subscriptions import ListenNotSupportedError, ToolsListChanged
from mcp.types import TextContent
from server import server

HERE = Path(__file__).resolve().parent


async def check_tools(client: Client, label: str) -> None:
    names = []
    cursor = None
    while True:
        page = await client.list_tools(cursor=cursor)
        names.extend(tool.name for tool in page.tools)
        cursor = page.next_cursor
        if cursor is None:
            break
    assert names == ["hello", "notify"]
    result = await client.call_tool("hello", {})
    assert not result.is_error
    content = result.content[0]
    assert isinstance(content, TextContent)
    assert content.text == "Hello, ToolRouter!"
    assert result.structured_content == {"message": "Hello, ToolRouter!"}
    error = await client.call_tool("missing", {})
    assert error.is_error
    print(f"{label}: two pages, text and structured content OK")


async def check_notifications() -> None:
    async with (
        Client(server) as client,
        client.listen(tools_list_changed=True) as events,
    ):
        await client.list_tools(cursor="second-page")
        await client.call_tool("notify", {})
        assert isinstance(await anext(events), ToolsListChanged)
    print("Modern subscription: ToolsListChanged received")

    changed = asyncio.Event()

    async def message_handler(message: IncomingMessage) -> None:
        if isinstance(message, Exception):
            raise message
        if message.method == "notifications/tools/list_changed":
            changed.set()

    target = StdioServerParameters(
        command=sys.executable, args=[str(HERE / "server.py")]
    )
    async with Client(target, mode="legacy", message_handler=message_handler) as client:
        try:
            async with client.listen(tools_list_changed=True):
                raise AssertionError("Legacy listen unexpectedly succeeded")
        except ListenNotSupportedError:
            print("Legacy subscription: ListenNotSupportedError confirmed")
        await client.list_tools(cursor="second-page")
        await client.call_tool("notify", {})
        await asyncio.wait_for(changed.wait(), timeout=5)
        print("Legacy notification: notifications/tools/list_changed received")
    try:
        await message_handler(RuntimeError("test connection error"))
    except RuntimeError as error:
        assert str(error) == "test connection error"
    else:
        raise AssertionError("Connection error was not re-raised")


async def check_http() -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "server:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--log-level",
        "error",
    ]
    process = await asyncio.create_subprocess_exec(
        *command,
        cwd=HERE,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    try:
        async with httpx2.AsyncClient(trust_env=False) as http:
            for _ in range(100):
                if process.returncode is not None:
                    raise RuntimeError("HTTP server stopped before startup")
                try:
                    await http.get(f"http://127.0.0.1:{port}/mcp", timeout=1)
                    break
                except httpx2.TransportError:
                    await asyncio.sleep(0.1)
            else:
                raise TimeoutError("HTTP server did not start")
        async with Client(f"http://127.0.0.1:{port}/mcp") as client:
            await check_tools(client, "HTTP")
    finally:
        if process.returncode is None:
            process.terminate()
        await asyncio.wait_for(process.wait(), timeout=10)


async def main() -> None:
    async with asyncio.timeout(90):
        async with Client(server) as client:
            await check_tools(client, "In memory")
        target = StdioServerParameters(
            command=sys.executable, args=[str(HERE / "server.py")]
        )
        async with Client(target) as client:
            await check_tools(client, "Stdio")
        await check_http()
        await check_notifications()


if __name__ == "__main__":
    asyncio.run(main())

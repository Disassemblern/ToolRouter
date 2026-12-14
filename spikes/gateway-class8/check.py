import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.types import TextContent

SERVER = Path(__file__).resolve().parents[1] / "gateway-class6" / "server.py"


async def main() -> None:
    ready = asyncio.Event()
    finished = asyncio.Event()
    target = StdioServerParameters(command=sys.executable, args=[str(SERVER)])

    async def connection_owner() -> None:
        async with client:
            ready.set()
            await finished.wait()

    async def caller() -> None:
        await ready.wait()
        try:
            assert asyncio.current_task() is not owner
            result = await client.call_tool("hello", {"name": "ToolRouter"})
            assert not result.is_error
            assert isinstance(result.content[0], TextContent)
            assert result.content[0].text == "Hello, ToolRouter!"
        finally:
            finished.set()

    client = Client(target)
    async with asyncio.timeout(30), asyncio.TaskGroup() as tasks:
        owner = tasks.create_task(connection_owner())
        tasks.create_task(caller())
    print("A different task called hello, and the owner closed the connection.")


if __name__ == "__main__":
    asyncio.run(main())

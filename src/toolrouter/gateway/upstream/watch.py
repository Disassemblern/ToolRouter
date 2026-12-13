from collections.abc import Callable

from mcp import Client
from mcp.client.session import IncomingMessage, MessageHandlerFnT
from mcp.client.subscriptions import ListenNotSupportedError, ToolsListChanged


def message_handler(
    refresh: Callable[[], None], broken: Callable[[], None]
) -> MessageHandlerFnT:
    async def handle(message: IncomingMessage) -> None:
        if isinstance(message, Exception):
            broken()
            raise message
        if message.method == "notifications/tools/list_changed":
            refresh()

    return handle


async def listen(client: Client, refresh: Callable[[], None]) -> None:
    try:
        async with client.listen(tools_list_changed=True) as events:
            async for event in events:
                if isinstance(event, ToolsListChanged):
                    refresh()
    except ListenNotSupportedError:
        return

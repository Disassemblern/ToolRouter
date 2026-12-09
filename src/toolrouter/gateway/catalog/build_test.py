from mcp.types import Tool, ToolAnnotations

from ..config.model import StdioServer
from .build import build_server
from .store import CatalogStore


def test_build_server() -> None:
    config = StdioServer("files", "Files", "node", (), {}, frozenset({"disabled"}))
    empty = {"type": "object"}
    server, skips = build_server(
        config,
        [
            Tool(
                name="read",
                input_schema=empty,
                annotations=ToolAnnotations(read_only_hint=True),
            ),
            Tool(
                name="write",
                input_schema=empty,
                description="Write a file",
                annotations=ToolAnnotations(read_only_hint=False),
            ),
            Tool(name="legacy", input_schema=empty).model_copy(
                update={"input_schema": None}
            ),
            Tool(name="read", input_schema=empty),
            Tool(name="has.dot", input_schema=empty),
            Tool(name="disabled", input_schema=empty),
        ],
    )
    assert [tool.id for tool in server.tools] == [
        "files__read",
        "files__write",
        "files__legacy",
    ]
    assert skips == ["read: duplicate", "has.dot: invalid id", "disabled: disabled"]
    assert [tool.read_only for tool in server.tools] == [True, False, None]
    assert [tool.description for tool in server.tools] == [
        "No description.",
        "Write a file",
        "No description.",
    ]
    assert server.tools[0].input_schema == empty
    assert server.tools[2].input_schema == {"type": "object", "properties": {}}


def test_store_keeps_order_and_old_snapshot() -> None:
    store = CatalogStore(["first", "second"])
    second, _ = build_server(StdioServer("second", "B", "node", (), {}), [])
    first, _ = build_server(StdioServer("first", "A", "node", (), {}), [])
    store.replace(second)
    old = store.current
    store.replace(first)
    assert old.servers == (second,)
    assert store.current.servers == (first, second)
    store.remove("second")
    assert [record.name for record in store.current.servers] == ["first"]

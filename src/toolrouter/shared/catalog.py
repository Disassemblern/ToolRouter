"""The tool catalog: every tool of every server, and its JSON snapshot."""

import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from toolrouter.shared import ids

_NO_DESCRIPTION = "No description."
_SERVER_RULE = "a lowercase letter, then up to 19 lowercase letters or digits"
_TOOL_ID_RULE = "1 to 64 letters, digits, '_' or '-'"


@dataclass(frozen=True)
class ToolRecord:
    id: str  # "github__create_issue"
    server: str  # "github"
    name: str  # "create_issue", the name on the real server
    description: str  # "" becomes "No description."
    # JSON Schema exactly as the server sent it. Not in the hash, because a dict cannot be hashed.
    input_schema: Mapping[str, Any] = field(hash=False)
    read_only: bool | None = None  # the tool's readOnlyHint annotation; None when the server does not say


@dataclass(frozen=True)
class ServerRecord:
    name: str
    description: str  # from the config file
    tools: tuple[ToolRecord, ...]


@dataclass(frozen=True)
class Catalog:
    servers: tuple[ServerRecord, ...]

    def tools(self) -> tuple[ToolRecord, ...]:
        """Every tool, in server order then tool order."""
        return tuple(tool for server in self.servers for tool in server.tools)

    def get(self, tool_id: str) -> ToolRecord | None:
        """The tool with this id, or None."""
        for tool in self.tools():
            if tool.id == tool_id:
                return tool
        return None


def load_catalog(path: Path) -> Catalog:
    """Read a snapshot. A missing read_only loads as None; an empty description as "No description.".

    Any other missing or wrong field raises ValueError, and so do a bad server name,
    a bad tool id, and a server name or tool id used twice.
    """
    try:
        return _catalog(json.loads(path.read_text(encoding="utf-8-sig")))
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def save_catalog(catalog: Catalog, path: Path) -> None:
    """Write a snapshot: UTF-8 JSON with a 4-space indent, in catalog order."""
    data = {"servers": [_server_json(server) for server in catalog.servers]}
    text = json.dumps(data, indent=4, ensure_ascii=False, default=_plain)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def _catalog(data: object) -> Catalog:
    servers = _field(_object(data, "the catalog"), "servers", list, "the catalog")
    catalog = Catalog(tuple(_server(item, f"servers[{index}]") for index, item in enumerate(servers)))
    _check_unique("server name", [server.name for server in catalog.servers])
    _check_unique("tool id", [tool.id for tool in catalog.tools()])
    return catalog


def _check_unique(kind: str, values: list[str]) -> None:
    repeated = [value for value, count in Counter(values).items() if count > 1]
    if repeated:
        raise ValueError(f"{kind} {repeated[0]!r} is used more than once")


def _server(data: object, where: str) -> ServerRecord:
    item = _object(data, where)
    name = _field(item, "name", str, where)
    if not ids.SERVER_NAME.fullmatch(name):
        raise ValueError(f"{where}: server name {name!r} is not valid; it must be {_SERVER_RULE}")
    description = _field(item, "description", str, where)
    tools = _field(item, "tools", list, where)
    return ServerRecord(
        name=name,
        description=description,
        tools=tuple(_tool(name, tool, f"{where}.tools[{index}]") for index, tool in enumerate(tools)),
    )


def _tool(server: str, data: object, where: str) -> ToolRecord:
    item = _object(data, where)
    name = _field(item, "name", str, where)
    description = _field(item, "description", str, where)
    input_schema = _field(item, "input_schema", dict, where)
    read_only = item.get("read_only")
    if read_only is not None and not isinstance(read_only, bool):
        raise ValueError(f"{where}: 'read_only' must be true, false or null")
    tool_id = ids.tool_id(server, name)
    if not name or not ids.is_valid_tool_id(tool_id):
        raise ValueError(f"{where}: tool id {tool_id!r} is not valid; it must be {_TOOL_ID_RULE}")
    return ToolRecord(
        id=tool_id,
        server=server,
        name=name,
        description=description or _NO_DESCRIPTION,
        input_schema=input_schema,
        read_only=read_only,
    )


def _object(data: object, where: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError(f"{where} must be a JSON object")
    return data


_KIND_NAMES: dict[type, str] = {str: "a string", list: "a list", dict: "a JSON object"}


def _field[T](item: dict[str, Any], key: str, kind: type[T], where: str) -> T:
    if key not in item:
        raise ValueError(f"{where}: missing field {key!r}")
    value = item[key]
    if not isinstance(value, kind):
        raise ValueError(f"{where}: {key!r} must be {_KIND_NAMES[kind]}")
    return value


def _server_json(server: ServerRecord) -> dict[str, Any]:
    return {
        "name": server.name,
        "description": server.description,
        "tools": [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema,
                "read_only": tool.read_only,
            }
            for tool in server.tools
        ],
    }


def _plain(value: object) -> dict[str, Any]:
    """Let json.dumps write any Mapping, not only dict."""
    if isinstance(value, Mapping):
        return dict(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")

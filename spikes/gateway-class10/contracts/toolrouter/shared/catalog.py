"""Temporary test contract from PROJECT.md."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ToolRecord:
    id: str
    server: str
    name: str
    description: str
    input_schema: Mapping[str, Any]
    read_only: bool | None = None


@dataclass(frozen=True)
class ServerRecord:
    name: str
    description: str
    tools: tuple[ToolRecord, ...]


@dataclass(frozen=True)
class Catalog:
    servers: tuple[ServerRecord, ...]

    def get(self, tool_id: str) -> ToolRecord | None:
        return next((t for t in self.tools() if t.id == tool_id), None)

    def tools(self) -> tuple[ToolRecord, ...]:
        return tuple(tool for server in self.servers for tool in server.tools)


def save_catalog(catalog: Catalog, path: Path) -> None:
    servers = [
        {
            "name": server.name,
            "description": server.description,
            "tools": [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": dict(tool.input_schema),
                    "read_only": tool.read_only,
                }
                for tool in server.tools
            ],
        }
        for server in catalog.servers
    ]
    path.write_text(json.dumps({"servers": servers}, indent=4) + "\n", encoding="utf-8")

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class StdioServer:
    name: str
    description: str
    command: str
    args: tuple[str, ...]
    env: Mapping[str, str]
    disabled_tools: frozenset[str] = frozenset()


@dataclass(frozen=True)
class HttpServer:
    name: str
    description: str
    url: str
    disabled_tools: frozenset[str] = frozenset()


ServerConfig = StdioServer | HttpServer


@dataclass(frozen=True)
class GatewayConfig:
    servers: tuple[ServerConfig, ...]
    context: str = ""

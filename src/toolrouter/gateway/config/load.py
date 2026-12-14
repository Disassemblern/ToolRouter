import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from toolrouter.shared.ids import SERVER_NAME

from .model import GatewayConfig, HttpServer, ServerConfig, StdioServer

VARIABLE = re.compile(r"\$\{([A-Z0-9_]+)\}")


class ConfigError(ValueError):
    """The gateway settings are missing or invalid."""


def string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{field} must be a non-empty string")
    return value


def strings(value: Any, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"{field} must be a list of strings")
    return tuple(value)


def expand(value: str, field: str, environ: Mapping[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match[1]
        if key not in environ:
            raise ConfigError(f"{field}: {key} is not set")
        return environ[key]

    return VARIABLE.sub(replace, value)


def load_server(name: str, data: Any, environ: Mapping[str, str]) -> ServerConfig:
    label = f"server {name}"
    if not SERVER_NAME.fullmatch(name):
        raise ConfigError(f"{label}: invalid name")
    if not isinstance(data, dict):
        raise ConfigError(f"{label}: settings must be an object")
    if ("command" in data) == ("url" in data):
        raise ConfigError(f"{label}: set exactly one of command or url")
    transport = {"command", "args", "env"} if "command" in data else {"url"}
    unknown = data.keys() - transport - {"description", "disabledTools", "type"}
    if unknown:
        raise ConfigError(f"{label}: unknown field {min(unknown)}")
    description = string(data.get("description"), f"{label}: description")
    disabled = frozenset(strings(data.get("disabledTools", []), f"{label}: disabledTools"))
    if "url" in data:
        field = f"{label}: url"
        url = expand(string(data["url"], field), field, environ)
        return HttpServer(name, description, url, disabled)
    command = string(data["command"], f"{label}: command")
    args = tuple(
        expand(arg, f"{label}: args[{index}]", environ)
        for index, arg in enumerate(strings(data.get("args", []), f"{label}: args"))
    )
    env = data.get("env", {})
    if not isinstance(env, dict) or not all(isinstance(value, str) for value in env.values()):
        raise ConfigError(f"{label}: env must be an object of strings")
    expanded = {key: expand(value, f"{label}: env.{key}", environ) for key, value in env.items()}
    return StdioServer(name, description, command, args, expanded, disabled)


def load_config(path: Path, environ: Mapping[str, str]) -> GatewayConfig:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"Cannot read config {path}") from exc
    if not isinstance(data, dict):
        raise ConfigError("Config must be an object")
    unknown = data.keys() - {"mcpServers", "context"}
    if unknown:
        raise ConfigError(f"Unknown config field {min(unknown)}")
    servers = data.get("mcpServers")
    if not isinstance(servers, dict) or not servers:
        raise ConfigError("mcpServers must be a non-empty object")
    context = data.get("context", "")
    if not isinstance(context, str) or len(context) > 1000:
        raise ConfigError("context must be a string of at most 1,000 characters")
    return GatewayConfig(
        tuple(load_server(name, settings, environ) for name, settings in servers.items()),
        context,
    )

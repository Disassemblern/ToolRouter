import json
from pathlib import Path
from typing import Any

import pytest

from .load import ConfigError, load_config
from .model import GatewayConfig, HttpServer, StdioServer


def test_valid_settings(tmp_path: Path) -> None:
    path = tmp_path / "servers.json"
    path.write_text(
        json.dumps(
            {
                "context": "Local test",
                "mcpServers": {
                    "files": {
                        "description": "Files",
                        "command": "node",
                        "args": ["server.js", "${TOOLROUTER_SANDBOX}/files"],
                        "env": {"TOKEN": "prefix-${TOKEN}"},
                        "disabledTools": ["write_file"],
                    },
                    "web": {
                        "description": "Web",
                        "type": "http",
                        "url": "https://${HOST}/mcp",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    config = load_config(path, {"TOKEN": "test", "HOST": "example.org", "TOOLROUTER_SANDBOX": "test folder"})
    assert config == GatewayConfig(
        (
            StdioServer(
                "files",
                "Files",
                "node",
                ("server.js", "test folder/files"),
                {"TOKEN": "prefix-test"},
                frozenset({"write_file"}),
            ),
            HttpServer("web", "Web", "https://example.org/mcp"),
        ),
        "Local test",
    )


def test_default_settings(tmp_path: Path) -> None:
    path = tmp_path / "servers.json"
    path.write_text('{"mcpServers":{"files":{"description":"Files","command":"node"}}}')
    assert load_config(path, {}) == GatewayConfig((StdioServer("files", "Files", "node", (), {}),))


@pytest.mark.parametrize(
    ("name", "settings", "field"),
    [
        (
            "files",
            {"command": "node", "description": "Files", "args": ["server.js", "${MISSING}/files"]},
            r"server files: args\[1\]: MISSING is not set",
        ),
        ("bad_name", {}, "invalid name"),
        ("test", [], "object"),
        ("test", {}, "exactly one"),
        ("test", {"command": "a", "url": "b"}, "exactly one"),
        ("test", {"command": "a", "argsx": []}, "argsx"),
        ("test", {"command": "a"}, "description"),
        ("test", {"command": "a", "description": " "}, "description"),
        ("test", {"command": "", "description": "Test"}, "command"),
        ("test", {"url": 0, "description": "Test"}, "url"),
        ("test", {"command": "a", "description": "Test", "args": {}}, "args"),
        ("test", {"command": "a", "description": "Test", "args": [0]}, "args"),
        ("test", {"command": "a", "description": "Test", "env": []}, "env"),
        ("test", {"command": "a", "description": "Test", "env": {"A": 1}}, "env"),
        (
            "test",
            {"command": "a", "description": "Test", "disabledTools": [0]},
            "disabledTools",
        ),
        (
            "test",
            {"url": "https://${HOST}/mcp", "description": "Test"},
            "HOST is not set",
        ),
    ],
)
def test_invalid_server(tmp_path: Path, name: str, settings: Any, field: str) -> None:
    path = tmp_path / "servers.json"
    path.write_text(json.dumps({"mcpServers": {name: settings}}))
    with pytest.raises(ConfigError, match=field):
        load_config(path, {})


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ([], "object"),
        ({"bad": True}, "bad"),
        ({}, "mcpServers"),
        ({"mcpServers": {}}, "mcpServers"),
        ({"mcpServers": {"test": {}}, "context": 1}, "context"),
        ({"mcpServers": {"test": {}}, "context": "a" * 1001}, "context"),
    ],
)
def test_invalid_config(tmp_path: Path, data: Any, field: str) -> None:
    path = tmp_path / "servers.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ConfigError, match=field):
        load_config(path, {})


def test_missing_or_broken_file(tmp_path: Path) -> None:
    path = tmp_path / "servers.json"
    with pytest.raises(ConfigError, match="Cannot read config"):
        load_config(path, {})
    path.write_text("{")
    with pytest.raises(ConfigError, match="Cannot read config"):
        load_config(path, {})

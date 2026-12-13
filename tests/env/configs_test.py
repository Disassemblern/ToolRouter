"""The server configs follow TASK-qa and PROJECT.md, and pin every package."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from toolrouter.shared.ids import SERVER_NAME

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / "env"
S = {"filesystem", "git", "memory", "time", "fetch"}
M = S | {"github", "postgres"}
L = M | {"playwright", "sqlite", "slack", "everything"}
SIZES = {"S": S, "M": M, "L": L}
FIELDS = {"description", "command", "args", "env", "disabledTools"}
VARIABLE = re.compile(r"\$\{([A-Z0-9_]+)\}")
NPM_PACKAGE = re.compile(r"(@[a-z0-9-]+/)?[a-z0-9.-]+@\d+\.\d+\.\d+")
PYPI_PACKAGE = re.compile(r"[a-z0-9-]+@\d+(\.\d+)+")
IMAGE = re.compile(r"[a-z0-9.-]+(/[a-z0-9._-]+)+:[A-Za-z0-9._-]+@sha256:[0-9a-f]{64}")


def config(size: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((ENV / f"servers.{size}.json").read_text(encoding="utf-8"))
    return data


def settings(size: str, name: str) -> dict[str, Any]:
    server: dict[str, Any] = config(size)["mcpServers"][name]
    return server


def every_server() -> list[tuple[str, str]]:
    """Every (size, server name) of every config."""
    return [(size, name) for size in SIZES for name in sorted(SIZES[size])]


def without_toolsets(server: dict[str, Any]) -> dict[str, Any]:
    """The settings without GITHUB_TOOLSETS, the one value that may differ between sizes."""
    env = {key: value for key, value in server.get("env", {}).items() if key != "GITHUB_TOOLSETS"}
    return {**server, "env": env}


@pytest.mark.parametrize("size", SIZES)
def test_each_size_has_its_servers(size: str) -> None:
    assert set(config(size)) == {"context", "mcpServers"}
    assert set(config(size)["mcpServers"]) == SIZES[size]


def test_catalog_l_has_at_least_ten_servers() -> None:
    assert len(config("L")["mcpServers"]) >= 10


@pytest.mark.parametrize("size", SIZES)
def test_the_context_holds_facts_in_at_most_1000_characters(size: str) -> None:
    context = config(size)["context"]
    assert 0 < len(context) <= 1000
    # Facts only: no rules like "use tool X for Y", and no tool ids.
    assert not re.search(r"\buse\b", context, re.IGNORECASE)
    assert "__" not in context


@pytest.mark.parametrize(("size", "name"), every_server())
def test_every_server_follows_the_config_format(size: str, name: str) -> None:
    server = settings(size, name)
    assert SERVER_NAME.fullmatch(name)
    assert set(server) <= FIELDS
    assert isinstance(server["command"], str)
    assert all(isinstance(arg, str) for arg in server.get("args", []))
    assert all(isinstance(value, str) for value in server.get("env", {}).values())
    assert all(isinstance(tool, str) for tool in server.get("disabledTools", []))


@pytest.mark.parametrize("name", sorted(L))
def test_every_description_is_one_short_sentence(name: str) -> None:
    description = settings("L", name)["description"]
    assert description.endswith(".")
    assert ". " not in description
    assert len(description) <= 160


@pytest.mark.parametrize("name", sorted(L))
def test_a_server_has_the_same_settings_in_every_size(name: str) -> None:
    sizes = [size for size in SIZES if name in SIZES[size]]
    first = without_toolsets(settings(sizes[0], name))
    assert all(without_toolsets(settings(size, name)) == first for size in sizes[1:])


def test_github_has_its_default_toolsets_in_m_and_more_in_l() -> None:
    medium = settings("M", "github")["env"]["GITHUB_TOOLSETS"]
    large = settings("L", "github")["env"]["GITHUB_TOOLSETS"]
    assert medium == "default"
    assert set(medium.split(",")) < set(large.split(","))


@pytest.mark.parametrize("name", sorted(L))
def test_every_package_is_pinned(name: str) -> None:
    server = settings("L", name)
    args = server["args"]
    if server["command"] == "npx":
        assert args[0] == "-y"
        assert NPM_PACKAGE.fullmatch(args[1])
    elif server["command"] == "uvx":
        assert PYPI_PACKAGE.fullmatch(args[0])
    else:
        assert server["command"] == "docker"
        assert args[:3] == ["run", "-i", "--rm"]
        images = [arg for arg in args if "/" in arg and not arg.startswith("-")]
        assert len(images) == 1
        assert IMAGE.fullmatch(images[0])


def test_the_pin_patterns_reject_loose_versions() -> None:
    assert not NPM_PACKAGE.fullmatch("@modelcontextprotocol/server-memory")
    assert not NPM_PACKAGE.fullmatch("@modelcontextprotocol/server-memory@latest")
    assert not NPM_PACKAGE.fullmatch("@playwright/mcp@^0.0.87")
    assert not PYPI_PACKAGE.fullmatch("mcp-server-git")
    assert not IMAGE.fullmatch("ghcr.io/github/github-mcp-server:v2.3.0")
    assert not IMAGE.fullmatch("ghcr.io/github/github-mcp-server@sha256:" + "0" * 64)


def test_every_variable_is_listed_in_env_example() -> None:
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    listed = set(re.findall(r"^(?:# )?([A-Z0-9_]+)=", example, re.MULTILINE))
    used: set[str] = set()
    for size, name in every_server():
        server = settings(size, name)
        for text in [*server.get("args", []), *server.get("env", {}).values()]:
            used |= set(VARIABLE.findall(text))
    assert used == {"TOOLROUTER_SANDBOX", "GITHUB_TOKEN", "SLACK_BOT_TOKEN", "POSTGRES_PASSWORD"}
    assert used <= listed


def test_secrets_come_only_from_variables() -> None:
    for size, name in every_server():
        for key, value in settings(size, name).get("env", {}).items():
            if re.search(r"TOKEN|PASSWORD|SECRET|KEY", key):
                assert VARIABLE.fullmatch(value), (size, name, key)


def test_every_disabled_tool_has_a_reason_in_servers_md() -> None:
    text = (ENV / "SERVERS.md").read_text(encoding="utf-8")
    rows = text.split("## Disabled tools", 1)[1].split("\n## ", 1)[0].splitlines()
    for size, name in every_server():
        for tool in settings(size, name).get("disabledTools", []):
            assert any(row.startswith(f"| `{name}`") and f"`{tool}`" in row for row in rows), (name, tool)

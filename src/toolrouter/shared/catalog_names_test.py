import json
from pathlib import Path
from typing import Any

import pytest

from toolrouter.shared.catalog import load_catalog


def server(name: str, *tools: str) -> dict[str, Any]:
    return {
        "name": name,
        "description": "A server.",
        "tools": [{"name": tool, "description": "A tool.", "input_schema": {}} for tool in tools],
    }


def catalog_file(tmp_path: Path, *servers: dict[str, Any]) -> Path:
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"servers": list(servers)}), encoding="utf-8")
    return path


@pytest.mark.parametrize("name", ["git", "a", "s3", "a" * 20])
def test_good_server_names_load(tmp_path: Path, name: str) -> None:
    assert load_catalog(catalog_file(tmp_path, server(name, "log"))).servers[0].name == name


@pytest.mark.parametrize("name", ["My_Server", "git_hub", "Git", "1git", "", "a" * 21, "git\n", "gît", "git-hub"])
def test_bad_server_names_raise(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError, match=r"servers\[0\]: server name .* is not valid; it must be a lowercase letter"):
        load_catalog(catalog_file(tmp_path, server(name, "log")))


@pytest.mark.parametrize("tool", ["log", "Get-Me", "a" * 59, "create_issue"])
def test_good_tool_names_load(tmp_path: Path, tool: str) -> None:
    assert load_catalog(catalog_file(tmp_path, server("git", tool))).tools()[0].id == f"git__{tool}"


@pytest.mark.parametrize("tool", ["has.dot", "has space", "", "a" * 60, "ş", "log\n"])
def test_bad_tool_ids_raise(tmp_path: Path, tool: str) -> None:
    with pytest.raises(ValueError, match=r"servers\[0\]\.tools\[0\]: tool id .* is not valid; it must be 1 to 64"):
        load_catalog(catalog_file(tmp_path, server("git", tool)))


def test_the_review_example_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="server name 'My_Server' is not valid"):
        load_catalog(catalog_file(tmp_path, server("My_Server", "has.dot")))


def test_a_repeated_server_name_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="server name 'git' is used more than once"):
        load_catalog(catalog_file(tmp_path, server("git", "log"), server("time", "now"), server("git", "diff")))


def test_a_repeated_tool_id_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="tool id 'git__log' is used more than once"):
        load_catalog(catalog_file(tmp_path, server("git", "log", "diff", "log")))

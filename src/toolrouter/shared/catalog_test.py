import functools
import json
from collections.abc import Callable
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord, load_catalog, save_catalog

ISSUE_SCHEMA = {
    "type": "object",
    "properties": {"title": {"type": "string"}, "body": {"type": "string"}},
    "required": ["title"],
}


def make_catalog() -> Catalog:
    github = ServerRecord(
        name="github",
        description="GitHub: repositories, issues and pull requests on github.com.",
        tools=(
            ToolRecord(
                "github__issue_write", "github", "issue_write", "Create or update an issue.", ISSUE_SCHEMA, False
            ),
            ToolRecord(
                "github__get_me", "github", "get_me", "Details of the signed-in user.", {"type": "object"}, True
            ),
        ),
    )
    time = ServerRecord(
        name="time",
        description="Current time in any time zone: Zürich, Muğla, Kraków.",
        tools=(ToolRecord("time__get_current_time", "time", "get_current_time", "Now.", {"type": "object"}),),
    )
    return Catalog((github, time))


def raw_catalog() -> dict[str, Any]:
    tool = {"name": "git_log", "description": "Commit history.", "input_schema": {"type": "object"}, "read_only": True}
    return {"servers": [{"name": "git", "description": "Local git repository.", "tools": [tool]}]}


def write_json(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_tool_record_read_only_defaults_to_none() -> None:
    tool = ToolRecord("time__now", "time", "now", "Now.", {"type": "object"})
    assert tool.read_only is None


def test_round_trip_keeps_every_field(tmp_path: Path) -> None:
    catalog = make_catalog()
    path = tmp_path / "catalog.json"
    save_catalog(catalog, path)
    loaded = load_catalog(path)
    assert loaded == catalog
    assert [tool.read_only for tool in loaded.tools()] == [False, True, None]


def test_empty_catalog_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "catalog.json"
    save_catalog(Catalog(()), path)
    assert path.read_text(encoding="utf-8") == '{\n    "servers": []\n}\n'
    assert load_catalog(path) == Catalog(())


def test_save_writes_utf8_json_with_four_space_indent_in_order(tmp_path: Path) -> None:
    schema = {"type": "object", "properties": {"zone": {"type": "string"}, "at": {"type": "string"}}}
    tool = ToolRecord("time__convert", "time", "convert", "Çevir: şimdi.", schema, None)
    catalog = Catalog((ServerRecord("time", "Time zones.", (tool,)), ServerRecord("fetch", "Web pages.", ())))
    path = tmp_path / "catalog.json"
    save_catalog(catalog, path)
    expected = """{
    "servers": [
        {
            "name": "time",
            "description": "Time zones.",
            "tools": [
                {
                    "name": "convert",
                    "description": "Çevir: şimdi.",
                    "input_schema": {
                        "type": "object",
                        "properties": {
                            "zone": {
                                "type": "string"
                            },
                            "at": {
                                "type": "string"
                            }
                        }
                    },
                    "read_only": null
                }
            ]
        },
        {
            "name": "fetch",
            "description": "Web pages.",
            "tools": []
        }
    ]
}
"""
    assert path.read_bytes() == expected.encode("utf-8")


def test_save_accepts_any_mapping(tmp_path: Path) -> None:
    schema = MappingProxyType({"type": "object", "properties": MappingProxyType({"q": {"type": "string"}})})
    tool = ToolRecord("fetch__fetch", "fetch", "fetch", "Get a page.", schema, True)
    path = tmp_path / "catalog.json"
    save_catalog(Catalog((ServerRecord("fetch", "Web pages.", (tool,)),)), path)
    loaded = load_catalog(path).tools()[0]
    assert loaded.input_schema == {"type": "object", "properties": {"q": {"type": "string"}}}


def test_save_refuses_values_json_cannot_hold(tmp_path: Path) -> None:
    tool = ToolRecord("fetch__fetch", "fetch", "fetch", "Get a page.", {"enum": {"a", "b"}})
    with pytest.raises(TypeError, match="set is not JSON serializable"):
        save_catalog(Catalog((ServerRecord("fetch", "Web pages.", (tool,)),)), tmp_path / "catalog.json")


def test_load_builds_ids_from_server_and_tool_names(tmp_path: Path) -> None:
    catalog = load_catalog(write_json(tmp_path / "catalog.json", raw_catalog()))
    tool = catalog.tools()[0]
    assert (tool.id, tool.server, tool.name) == ("git__git_log", "git", "git_log")
    assert tool.description == "Commit history."
    assert tool.input_schema == {"type": "object"}
    assert catalog.servers[0].description == "Local git repository."


@pytest.mark.parametrize(("value", "expected"), [(True, True), (False, False), (None, None)])
def test_load_read_only_values(tmp_path: Path, value: bool | None, expected: bool | None) -> None:
    data = raw_catalog()
    data["servers"][0]["tools"][0]["read_only"] = value
    assert load_catalog(write_json(tmp_path / "catalog.json", data)).tools()[0].read_only is expected


def test_missing_read_only_loads_as_none(tmp_path: Path) -> None:
    data = raw_catalog()
    del data["servers"][0]["tools"][0]["read_only"]
    assert load_catalog(write_json(tmp_path / "catalog.json", data)).tools()[0].read_only is None


def test_empty_description_becomes_no_description(tmp_path: Path) -> None:
    data = raw_catalog()
    data["servers"][0]["tools"][0]["description"] = ""
    assert load_catalog(write_json(tmp_path / "catalog.json", data)).tools()[0].description == "No description."


def test_load_ignores_unknown_fields(tmp_path: Path) -> None:
    data = raw_catalog()
    data["dumped_at"] = "2026-12-13"
    data["servers"][0]["tools"][0]["title"] = "Git log"
    assert load_catalog(write_json(tmp_path / "catalog.json", data)).tools()[0].name == "git_log"


@pytest.mark.parametrize(
    ("location", "field", "message"),
    [
        ((), "servers", "the catalog: missing field 'servers'"),
        (("servers", 0), "name", r"servers\[0\]: missing field 'name'"),
        (("servers", 0), "description", r"servers\[0\]: missing field 'description'"),
        (("servers", 0), "tools", r"servers\[0\]: missing field 'tools'"),
        (("servers", 0, "tools", 0), "name", r"servers\[0\].tools\[0\]: missing field 'name'"),
        (("servers", 0, "tools", 0), "description", r"servers\[0\].tools\[0\]: missing field 'description'"),
        (("servers", 0, "tools", 0), "input_schema", r"servers\[0\].tools\[0\]: missing field 'input_schema'"),
    ],
)
def test_missing_fields_raise(tmp_path: Path, location: tuple[str | int, ...], field: str, message: str) -> None:
    data = raw_catalog()
    part: Any = data
    for key in location:
        part = part[key]
    del part[field]
    with pytest.raises(ValueError, match=message):
        load_catalog(write_json(tmp_path / "catalog.json", data))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda data: data.update(servers={}), "'servers' must be a list"),
        (lambda data: data["servers"].append("git"), r"servers\[1\] must be a JSON object"),
        (lambda data: data["servers"][0].update(name=7), "'name' must be a string"),
        (lambda data: data["servers"][0].update(tools=None), "'tools' must be a list"),
        (lambda data: data["servers"][0]["tools"].append([]), r"tools\[1\] must be a JSON object"),
        (lambda data: data["servers"][0]["tools"][0].update(input_schema=[]), "'input_schema' must be a JSON object"),
        (
            lambda data: data["servers"][0]["tools"][0].update(read_only="yes"),
            "'read_only' must be true, false or null",
        ),
        (lambda data: data["servers"][0]["tools"][0].update(read_only=0), "'read_only' must be true, false or null"),
    ],
)
def test_wrong_types_raise(tmp_path: Path, change: Callable[[dict[str, Any]], object], message: str) -> None:
    data = raw_catalog()
    change(data)
    with pytest.raises(ValueError, match=message):
        load_catalog(write_json(tmp_path / "catalog.json", data))


@pytest.mark.parametrize("text", ["[]", '"servers"', "null"])
def test_top_level_must_be_an_object(tmp_path: Path, text: str) -> None:
    path = tmp_path / "catalog.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="the catalog must be a JSON object"):
        load_catalog(path)


def test_bad_json_raises_value_error_with_the_path(tmp_path: Path) -> None:
    path = tmp_path / "broken.json"
    path.write_text('{"servers": [', encoding="utf-8")
    with pytest.raises(ValueError, match=r"broken\.json: Expecting value"):
        load_catalog(path)


def test_load_accepts_a_byte_order_mark(tmp_path: Path) -> None:
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(raw_catalog()), encoding="utf-8-sig")
    assert load_catalog(path).tools()[0].id == "git__git_log"


def test_tools_are_in_server_order_then_tool_order() -> None:
    ids = [tool.id for tool in make_catalog().tools()]
    assert ids == ["github__issue_write", "github__get_me", "time__get_current_time"]


def test_get_finds_a_tool_by_id() -> None:
    catalog = make_catalog()
    tool = catalog.get("time__get_current_time")
    assert tool is not None
    assert tool.server == "time"
    assert catalog.get("github__get_me") is catalog.servers[0].tools[1]


@pytest.mark.parametrize("tool_id", ["github__nope", "get_me", "", "time__get_current_time "])
def test_get_returns_none_for_unknown_ids(tool_id: str) -> None:
    assert make_catalog().get(tool_id) is None
    assert Catalog(()).get(tool_id) is None


def test_records_and_catalogs_can_be_hashed() -> None:
    catalog = make_catalog()
    assert len(set(catalog.tools())) == 3
    assert hash(catalog) == hash(make_catalog())
    assert functools.cache(lambda value: len(value.tools()))(catalog) == 3


def test_tools_with_other_schemas_are_still_not_equal() -> None:
    first = ToolRecord("time__now", "time", "now", "Now.", {"type": "object"})
    second = ToolRecord("time__now", "time", "now", "Now.", {"type": "string"})
    assert first != second
    assert hash(first) == hash(second)

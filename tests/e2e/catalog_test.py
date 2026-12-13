"""Catalog L is big enough, every id is valid, and the snapshots match the live servers (G4.2)."""

from pathlib import Path

import pytest

from toolrouter.shared.catalog import load_catalog
from toolrouter.shared.ids import SERVER_NAME, TOOL_ID, tool_id

from .helpers import SIZES, config_path, differences, run_toolrouter
from .needs import need_size, need_snapshot

pytestmark = pytest.mark.e2e


def test_catalog_l_has_10_servers_and_100_tools() -> None:
    catalog = need_snapshot("L")
    assert len(catalog.servers) >= 10
    assert len(catalog.tools()) >= 100


@pytest.mark.parametrize("size", SIZES)
def test_every_id_is_valid(size: str) -> None:
    catalog = need_snapshot(size)
    ids = [tool.id for tool in catalog.tools()]
    assert [server.name for server in catalog.servers if not SERVER_NAME.fullmatch(server.name)] == []
    assert [tool.id for tool in catalog.tools() if tool.id != tool_id(tool.server, tool.name)] == []
    assert [name for name in ids if not TOOL_ID.fullmatch(name)] == []
    assert len(set(ids)) == len(ids)


@pytest.mark.parametrize("size", SIZES)
def test_the_live_catalog_equals_the_snapshot(size: str, tmp_path: Path) -> None:
    snapshot = need_snapshot(size)
    need_size(size)
    out = tmp_path / f"catalog.{size}.json"
    dump = run_toolrouter("catalog", "dump", "--config", str(config_path(size)), "--out", str(out))
    assert dump.returncode == 0, dump.stderr[-4000:]
    assert differences(snapshot, load_catalog(out)) == []

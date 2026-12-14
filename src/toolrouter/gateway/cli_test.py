import argparse
import json
import sys
from pathlib import Path

import pytest

from toolrouter.cli import run as run_root

from .cli import register


def test_cli_runs_catalog_dump(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = Path(__file__).resolve().parents[3] / "spikes/gateway-class6/server.py"
    monkeypatch.setenv("GATEWAY_SCRIPT", str(server))
    source = tmp_path / "servers.json"
    output = tmp_path / "catalog.json"
    settings = {
        "demo": {
            "description": "Demo",
            "command": sys.executable,
            "args": ["${GATEWAY_SCRIPT}"],
        }
    }

    def run() -> int:
        source.write_text(json.dumps({"mcpServers": settings}))
        return run_root(["catalog", "dump", "--config", str(source), "--out", str(output)])

    assert run() == 0
    assert capsys.readouterr().err == "demo: 1 tools\n"
    exported = json.loads(output.read_text())
    assert exported["servers"][0]["tools"][0]["name"] == "hello"

    settings["broken"] = {
        "description": "Broken",
        "command": str(tmp_path / "missing.exe"),
    }
    assert run() == 1
    assert "broken: unavailable" in capsys.readouterr().err
    assert json.loads(output.read_text()) == exported

    args = [
        "catalog",
        "dump",
        "--config",
        str(source),
        "--out",
        str(tmp_path / "absent/out.json"),
    ]
    assert run_root(args) == 1


def test_cli_bad_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{}")
    assert run_root(["catalog", "dump", "--config", str(path), "--out", str(path)]) == 1
    assert "mcpServers" in capsys.readouterr().err
    parser = argparse.ArgumentParser()
    register(parser.add_subparsers())
    args = parser.parse_args(["catalog", "dump", "--config", "config.json", "--out", "out.json"])
    assert callable(args.handler)

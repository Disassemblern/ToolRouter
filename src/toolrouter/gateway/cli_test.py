import argparse
import json
import runpy
import sys
from pathlib import Path

import pytest

from .cli import add_catalog_command, main


def test_cli_runs_catalog_dump(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = Path(__file__).resolve().parents[3] / "spikes/gateway-class6/server.py"
    source = tmp_path / "servers.json"
    output = tmp_path / "catalog.json"
    settings = {
        "demo": {
            "description": "Demo",
            "command": sys.executable,
            "args": [str(server)],
        }
    }

    def run() -> int:
        source.write_text(json.dumps({"mcpServers": settings}))
        return main(["catalog", "dump", "--config", str(source), "--out", str(output)])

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
    assert main(args) == 1
    monkeypatch.setattr(sys, "argv", ["toolrouter", *args])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("toolrouter.gateway.__main__", run_name="__main__")
    assert exc.value.code == 1


def test_cli_bad_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{}")
    assert main(["catalog", "dump", "--config", str(path), "--out", str(path)]) == 1
    assert "mcpServers" in capsys.readouterr().err
    parser = argparse.ArgumentParser()
    add_catalog_command(parser.add_subparsers())
    args = parser.parse_args(
        ["catalog", "dump", "--config", "config.json", "--out", "out.json"]
    )
    assert callable(args.func)

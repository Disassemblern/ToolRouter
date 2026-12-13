from __future__ import annotations

import argparse
import sys

import pytest

import toolrouter
from toolrouter import cli
from toolrouter.bench import cli as bench_cli


def answer(args: argparse.Namespace) -> int:
    code: int = args.code
    return code


def register_fake(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    fake = commands.add_parser("fake-command")
    fake.add_argument("--code", type=int, default=0)
    fake.set_defaults(handler=answer)


@pytest.fixture
def with_fake_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bench_cli, "register", register_fake)


def test_version() -> None:
    assert toolrouter.__version__ == "0.1.0"


@pytest.mark.usefixtures("with_fake_command")
def test_run_returns_the_handlers_exit_code() -> None:
    assert cli.run(["fake-command", "--code", "3"]) == 3
    assert cli.run(["fake-command"]) == 0


def test_run_without_a_command_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli.run([])
    assert exit_info.value.code == 2
    error = capsys.readouterr().err
    assert error.startswith("usage: toolrouter")
    assert "the following arguments are required: command" in error


def test_help_names_the_program(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli.run(["--help"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.startswith("usage: toolrouter")


@pytest.mark.usefixtures("with_fake_command")
def test_main_exits_with_the_handlers_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["toolrouter", "fake-command", "--code", "4"])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    assert exit_info.value.code == 4

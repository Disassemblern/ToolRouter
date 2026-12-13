"""The benchmark sub-commands: `tasks check` and `env sandbox`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from toolrouter.bench.check.command import check_tasks
from toolrouter.bench.sandbox.build import build_sandbox, describe
from toolrouter.bench.sandbox.errors import SandboxError


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `tasks check` and `env sandbox`. Each one sets handler= with set_defaults."""
    tasks = commands.add_parser("tasks", help="check the benchmark tasks")
    tasks_commands = tasks.add_subparsers(dest="tasks_command", required=True)
    check = tasks_commands.add_parser("check", help="check tasks against the rules in tasks/WRITING.md")
    check.add_argument("--tasks", type=Path, required=True, help="the tasks file, like tasks/tasks.jsonl")
    check.add_argument("--catalog", type=Path, required=True, help="a snapshot, like env/catalogs/catalog.L.json")
    check.add_argument("--sample", action="store_true", help="also write review-sample.md next to the tasks file")
    check.set_defaults(handler=run_check)

    env = commands.add_parser("env", help="the benchmark environment")
    env_commands = env.add_subparsers(dest="env_command", required=True)
    sandbox = env_commands.add_parser("sandbox", help="delete env/sandbox and build it again from env/seed")
    sandbox.set_defaults(handler=run_sandbox)


def run_check(args: argparse.Namespace) -> int:
    return check_tasks(args.tasks, args.catalog, sample=args.sample)


def run_sandbox(args: argparse.Namespace) -> int:
    try:
        built = build_sandbox(Path("env"))
    except (SandboxError, ValueError, OSError) as error:
        print(f"toolrouter env sandbox: {error}", file=sys.stderr)
        return 1
    print(describe(built))
    return 0

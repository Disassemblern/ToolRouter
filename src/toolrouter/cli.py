"""The `toolrouter` command. Each part adds its sub-commands with register() in its own cli.py."""

import argparse
import sys
from collections.abc import Callable

from toolrouter.bench import cli as bench_cli
from toolrouter.classifier.evaluate import cli as evaluate_cli
from toolrouter.gateway import cli as gateway_cli
from toolrouter.measure import cli as measure_cli


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="toolrouter")
    commands = parser.add_subparsers(dest="command", required=True)
    for register in (gateway_cli.register, evaluate_cli.register, measure_cli.register, bench_cli.register):
        register(commands)
    args = parser.parse_args(argv)
    # Every sub-command sets handler= with set_defaults.
    handler: Callable[[argparse.Namespace], int] = args.handler
    return handler(args)


def main() -> None:
    sys.exit(run(sys.argv[1:]))

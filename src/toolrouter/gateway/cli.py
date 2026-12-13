from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

from toolrouter.shared.catalog import save_catalog

from .config.load import ConfigError, load_config
from .serve import add_serve_command
from .upstream.pool import Pool


async def dump_catalog(config_path: Path, output_path: Path) -> int:
    config = load_config(config_path, os.environ)
    async with Pool(config) as pool:
        catalog = pool.store.current
    save_catalog(catalog, output_path)
    counts = {server.name: len(server.tools) for server in catalog.servers}
    for server_config in config.servers:
        name = server_config.name
        summary = f"{counts[name]} tools" if name in counts else "unavailable"
        print(f"{name}: {summary}", file=sys.stderr)
    return int(bool(pool.failures))


def run_catalog_dump(args: argparse.Namespace) -> int:
    try:
        return asyncio.run(dump_catalog(args.config, args.out))
    except (ConfigError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1


def add_catalog_command(
    subcommands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    catalog = subcommands.add_parser("catalog", help="Work with the tool catalog")
    subparser = catalog.add_subparsers(dest="catalog_command", required=True)
    dump = subparser.add_parser("dump", help="Save a live catalog as JSON")
    dump.add_argument("--config", type=Path, required=True)
    dump.add_argument("--out", type=Path, required=True)
    dump.set_defaults(func=run_catalog_dump)


def register_commands(
    subcommands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    add_catalog_command(subcommands)
    add_serve_command(subcommands)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(prog="toolrouter")
    register_commands(parser.add_subparsers(dest="command", required=True))
    args = parser.parse_args(argv)
    return int(args.func(args))

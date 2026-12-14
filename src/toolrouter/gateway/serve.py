from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from contextlib import AsyncExitStack
from importlib import import_module
from pathlib import Path
from typing import Literal, cast

from toolrouter.shared.ranking import Classifier

from .config.load import ConfigError, load_config
from .server.app import build_server, run
from .server.passthrough import Passthrough
from .server.requestlog import RequestLog
from .server.router import Router
from .upstream.pool import Pool


def load_classifier(name: Literal["jev", "keyword"]) -> Classifier:
    module = import_module("toolrouter.classifier")
    factory = getattr(module, "create_classifier", None)
    if factory is None:
        raise ImportError("The classifier package does not provide create_classifier yet.")
    return cast(Classifier, factory(name))


async def serve(args: argparse.Namespace) -> None:
    config = load_config(args.config, os.environ)
    log = RequestLog(args.log_file)
    async with AsyncExitStack() as stack:
        classifier = None
        if args.mode == "router":
            classifier = load_classifier(args.classifier)
            stack.push_async_callback(classifier.aclose)
        pool = await stack.enter_async_context(Pool(config))
        handler: Passthrough
        if classifier is None:
            handler = Passthrough(pool.store, pool, log)
        else:
            handler = Router(
                pool.store,
                pool,
                classifier,
                log,
                config.context,
                not args.no_context,
                args.free_context,
                args.k,
            )
        await run(build_server(args.mode, handler), args.transport, args.port)


def run_serve(args: argparse.Namespace) -> int:
    logging.basicConfig(format="%(message)s")
    logging.getLogger().setLevel(args.log_level.upper())
    try:
        asyncio.run(serve(args))
    except (ConfigError, ValueError, ImportError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


def add_serve_command(
    subcommands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    parser = subcommands.add_parser("serve", help="Start the MCP gateway")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--mode", choices=("router", "passthrough"), default="router")
    parser.add_argument("--classifier", choices=("jev", "keyword"), default="jev")
    parser.add_argument("--k", type=int, default=5)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--no-context", action="store_true")
    flags.add_argument("--free-context", action="store_true")
    parser.add_argument("--log-file", type=Path)
    parser.add_argument("--transport", choices=("stdio", "http"), default="stdio")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--log-level",
        choices=("debug", "info", "warning", "error", "critical"),
        default="info",
    )
    parser.set_defaults(handler=run_serve)

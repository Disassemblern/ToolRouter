"""The gateway's sub-commands: `serve` and `catalog dump`. Not added yet."""

from __future__ import annotations

import argparse


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the gateway's sub-commands. Each one sets handler= with set_defaults."""

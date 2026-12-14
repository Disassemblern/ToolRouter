"""The measurement and dashboard sub-commands. Not added yet."""

from __future__ import annotations

import argparse


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the measurement sub-commands. Each one sets handler= with set_defaults."""

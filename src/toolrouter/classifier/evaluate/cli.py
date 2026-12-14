"""The search engine's sub-command: `classifier eval`. Not added yet."""

from __future__ import annotations

import argparse


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the search engine's sub-commands. Each one sets handler= with set_defaults."""

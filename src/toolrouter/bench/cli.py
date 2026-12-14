"""The benchmark sub-commands: `tasks check` and `env sandbox`. They come in class 10."""

from __future__ import annotations

import argparse


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the benchmark sub-commands. Each one sets handler= with set_defaults."""

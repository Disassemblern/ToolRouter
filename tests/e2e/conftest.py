"""The shared fixture: it starts the gateway as a subprocess over stdio."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from .helpers import Gateway


@pytest.fixture
def gateway(tmp_path: Path) -> Iterator[Gateway]:
    """Use it as `async with gateway.open(config, *flags) as client`."""
    started = Gateway(tmp_path)
    yield started
    # pytest shows this only when the test fails.
    if started.stderr.exists():
        print(f"--- gateway stderr ---\n{started.tail(200)}")

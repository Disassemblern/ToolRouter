import pytest


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    """Run every async test on asyncio. Session scope lets fixtures of any scope be async."""
    return "asyncio"

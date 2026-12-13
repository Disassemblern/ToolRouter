import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from mcp import Client
from mcp.types import CallToolResult, TextContent
from toolrouter.shared.ranking import Candidate, ClassifierError, Ranking, SearchRequest

from ..config.model import GatewayConfig, HttpServer
from ..testing.fakes import FakeClassifier, fake_server
from ..upstream.connection import UpstreamError, UpstreamTimeout
from ..upstream.pool import Pool
from .app import build_server
from .requestlog import RequestLog
from .router import Router
from .schemas import CALL_DESCRIPTION, FREE_DESCRIPTION, SEARCH_DESCRIPTION

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def content(result: CallToolResult) -> str:
    first = result.content[0]
    assert isinstance(first, TextContent)
    return first.text


@pytest.fixture
def pool() -> Pool:
    upstream = fake_server()
    return Pool(
        GatewayConfig((HttpServer("local", "Test", "http://localhost"),)),
        open_client=lambda _: Client(upstream),
    )


async def test_mcp_search_and_call(pool: Pool, tmp_path: Path) -> None:
    ranking = Ranking(
        (
            Candidate("missing", 1),
            Candidate("local__hello", 0.9),
            Candidate("local__count", 0.6),
        ),
        "keyword-test",
        12,
    )
    classifier = FakeClassifier(ranking)
    path = tmp_path / "log.jsonl"
    async with pool:
        router = Router(pool.store, pool, classifier, RequestLog(path), "sandbox facts")
        async with Client(build_server("router", router)) as client:
            tools = (await client.list_tools()).tools
            assert [(t.name, t.description) for t in tools] == [
                ("search_tools", SEARCH_DESCRIPTION),
                ("call_tool", CALL_DESCRIPTION),
            ]
            args = {
                "query": " say hello ",
                "goal": "a" * 301,
                "expected": " greeting ",
                "limit": 0,
            }
            result = await client.call_tool("search_tools", args)
            assert classifier.requests[-1] == (
                SearchRequest(
                    "say hello", "a" * 300, "", "greeting", environment="sandbox facts"
                ),
                pool.store.current,
                1,
            )
            data = json.loads(content(result))
            assert [t["name"] for t in data["tools"]] == ["local__hello"]
            assert set(data["tools"][0]) == {"name", "description", "input_schema"}
            structured = result.structured_content
            assert structured is not None
            assert structured["tools"] == [dict(data["tools"][0], score=0.9)]
            assert structured["stats"]["classifier_tokens"] == 12
            assert structured["stats"]["search_ms"] >= 0
            call = await client.call_tool(
                "call_tool",
                {"name": "local__hello", "arguments": {"name": "private-value"}},
            )
            assert "Hello, private-value!" in content(call)
            invalid_inputs: list[tuple[str, dict[str, object]]] = [
                ("search_tools", {"query": 7}),
                ("search_tools", {"query": "x", "limit": True}),
                ("call_tool", {"name": 23}),
                ("call_tool", {"name": "abc", "arguments": []}),
                ("other", {}),
            ]
            for name, invalid in invalid_inputs:
                assert (await client.call_tool(name, invalid)).is_error
        entries = [json.loads(line) for line in path.read_text().splitlines()]
        assert set(entries[0]) == {
            "time",
            "event",
            "query",
            "goal",
            "reason",
            "expected",
            "used_environment",
            "limit",
            "tools",
            "classifier",
            "search_ms",
            "classifier_tokens",
            "error",
        }
        assert set(entries[1]) == {
            "time",
            "event",
            "tool",
            "server",
            "argument_names",
            "ms",
            "is_error",
            "error",
        }
        assert entries[1]["argument_names"] == ["name"]
        assert (
            "private-value" not in path.read_text()
            and "sandbox facts" not in path.read_text()
        )
        async with Client(build_server("passthrough", router)) as client:
            assert {t.name for t in (await client.list_tools()).tools} == {
                "local__hello",
                "local__count",
            }
            assert (
                content(await client.call_tool("local__count", {"text": "abc"})) == "3"
            )


async def test_search_modes_and_failures(
    pool: Pool, monkeypatch: pytest.MonkeyPatch
) -> None:
    classifier = FakeClassifier(Ranking((), "fake", 0))
    async with pool:
        router = Router(
            pool.store,
            pool,
            classifier,
            RequestLog(None),
            "facts",
            free_context=True,
            search_timeout=0.01,
        )
        async with Client(build_server("router", router)) as client:
            first = (await client.list_tools()).tools[0]
            assert first.description == FREE_DESCRIPTION and first.input_schema[
                "required"
            ] == ["query", "context"]
        assert not (await router.search(" q ", context="x" * 950, limit=90)).is_error
        assert classifier.requests[-1] == (
            SearchRequest("q", context="x" * 900, environment="facts"),
            pool.store.current,
            10,
        )
        router.use_context = False
        await router.search("q", goal="discard", context="discard")
        assert classifier.requests[-1] == (SearchRequest("q"), pool.store.current, 5)
        for q in [" ", "x" * 1001]:
            assert (await router.search(q)).is_error
        for reason in ["bad_reply", "too_many_tools:local"]:
            classifier.answer = ClassifierError(reason)
            result = await router.search("q")
            assert result.is_error and (
                reason in content(result)
                or "local server has too many tools" in content(result)
            )

        async def slow(*args: object) -> None:
            await asyncio.sleep(5)

        monkeypatch.setattr(classifier, "rank", slow)
        assert (
            content(await router.search("q"))
            == "Tool search failed (timeout). Try again."
        )


async def test_call_failures(pool: Pool, monkeypatch: pytest.MonkeyPatch) -> None:
    async with pool:
        router = Router(
            pool.store, pool, FakeClassifier(Ranking((), "demo", 0)), RequestLog(None)
        )
        assert "Unknown tool" in content(await router.call("unknown", {}))
        connection = Mock()
        monkeypatch.setattr(pool, "get", lambda _: connection)
        connection.available = False
        assert "not available" in content(await router.call("local__hello", {}))
        connection.available = True
        for exc, text in [
            (UpstreamTimeout("local", "timeout"), "60 s"),
            (UpstreamError("local", "broken"), "failed: broken"),
        ]:
            connection.call = AsyncMock(side_effect=exc)
            assert text in content(await router.call("local__hello", {}))
            connection.call.assert_awaited_once()
        upstream_result = CallToolResult(content=[], is_error=True)
        connection.call = AsyncMock(return_value=upstream_result)
        assert await router.call("local__hello", {}) is upstream_result

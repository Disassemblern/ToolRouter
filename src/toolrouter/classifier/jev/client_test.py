from collections.abc import Callable
from typing import Any

import httpx
import pytest

from toolrouter.classifier.jev import client as client_module
from toolrouter.classifier.jev.client import JevReply, ask
from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.shared.ranking import ClassifierError

SETTINGS = JevSettings()
FAST = JevSettings(backoff_ms=0)  # keeps the retry sleep at zero

BODY: dict[str, Any] = {
    "model": "jev-1.14.0",
    "state": {"task": "q"},
    "questions": {
        "server": {"type": "choice", "criteria": {"git": "...", "none_of_these": "..."}},
        "changes": {"type": "noul", "criteria": {"true": "...", "false": "..."}},
    },
}
GOOD: dict[str, Any] = {
    "model": "jev-1.14.0",
    "answers": {
        "server": {"type": "choice", "probabilities": {"git": 0.9, "none_of_these": 0.1}},
        "changes": {"type": "noul", "noul": 0.2},
    },
    "usage": {"input_tokens": 120},
}

Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture(autouse=True)
def reset_key_warned(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_module, "_key_warned", False)


async def run(handler: Handler, settings: JevSettings = SETTINGS) -> JevReply:
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        return await ask(http, BODY, settings, "secret")


@pytest.mark.anyio
async def test_a_good_reply_is_parsed() -> None:
    reply = await run(lambda request: httpx.Response(200, json=GOOD))
    assert reply.choices["server"]["git"] == 0.9
    assert reply.changes == 0.2
    assert reply.input_tokens == 120


@pytest.mark.anyio
async def test_a_429_with_a_short_retry_after_then_success() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={}, headers={"retry-after": "0"})
        return httpx.Response(200, json=GOOD)

    reply = await run(handler, FAST)
    assert reply.input_tokens == 120
    assert calls["n"] == 2


@pytest.mark.anyio
async def test_an_unparseable_retry_after_falls_back_to_the_backoff() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={}, headers={"retry-after": "soon"})
        return httpx.Response(200, json=GOOD)

    reply = await run(handler, FAST)
    assert calls["n"] == 2
    assert reply.input_tokens == 120


@pytest.mark.anyio
async def test_500_twice_fails() -> None:
    with pytest.raises(ClassifierError, match="http_500"):
        await run(lambda request: httpx.Response(500, json={}), FAST)


@pytest.mark.anyio
async def test_a_retry_after_that_is_too_long_gets_no_retry() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, json={}, headers={"retry-after": "100"})

    with pytest.raises(ClassifierError, match="http_429"):
        await run(handler, FAST)
    assert calls["n"] == 1


@pytest.mark.anyio
async def test_a_read_timeout_fails_after_the_retry() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(ClassifierError, match="timeout"):
        await run(handler, FAST)


@pytest.mark.anyio
async def test_a_connect_error_is_network() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(ClassifierError, match="network"):
        await run(handler, FAST)


@pytest.mark.anyio
async def test_a_non_json_body_is_bad_reply() -> None:
    with pytest.raises(ClassifierError, match="bad_reply"):
        await run(lambda request: httpx.Response(200, text="not json"))


@pytest.mark.anyio
async def test_a_missing_answer_is_bad_reply() -> None:
    data = {"model": "jev-1.14.0", "answers": {"server": GOOD["answers"]["server"]}, "usage": {"input_tokens": 1}}
    with pytest.raises(ClassifierError, match="bad_reply"):
        await run(lambda request: httpx.Response(200, json=data))


@pytest.mark.anyio
async def test_probabilities_that_do_not_add_up_are_bad_reply() -> None:
    data = {
        "model": "jev-1.14.0",
        "answers": {
            "server": {"type": "choice", "probabilities": {"git": 0.1, "none_of_these": 0.1}},
            "changes": {"type": "noul", "noul": 0.2},
        },
        "usage": {"input_tokens": 1},
    }
    with pytest.raises(ClassifierError, match="bad_reply"):
        await run(lambda request: httpx.Response(200, json=data))


@pytest.mark.anyio
async def test_a_malformed_envelope_is_bad_reply() -> None:
    with pytest.raises(ClassifierError, match="bad_reply"):
        await run(lambda request: httpx.Response(200, json={"model": "jev-1.14.0", "answers": {}}))


@pytest.mark.anyio
async def test_a_choice_answer_without_probabilities_is_bad_reply() -> None:
    data = {
        "model": "jev-1.14.0",
        "answers": {"server": {"type": "choice"}, "changes": {"type": "noul", "noul": 0.2}},
        "usage": {"input_tokens": 1},
    }
    with pytest.raises(ClassifierError, match="bad_reply"):
        await run(lambda request: httpx.Response(200, json=data))


@pytest.mark.anyio
async def test_choice_probabilities_with_the_wrong_options_are_bad_reply() -> None:
    data = {
        "model": "jev-1.14.0",
        "answers": {
            "server": {"type": "choice", "probabilities": {"git": 1.0}},
            "changes": {"type": "noul", "noul": 0.2},
        },
        "usage": {"input_tokens": 1},
    }
    with pytest.raises(ClassifierError, match="bad_reply"):
        await run(lambda request: httpx.Response(200, json=data))


@pytest.mark.anyio
async def test_another_model_is_an_error() -> None:
    with pytest.raises(ClassifierError, match="model:jev-2"):
        await run(lambda request: httpx.Response(200, json={**GOOD, "model": "jev-2.0.0"}))


@pytest.mark.anyio
async def test_401_is_logged_once(capsys: pytest.CaptureFixture[str]) -> None:
    for _ in range(2):
        with pytest.raises(ClassifierError, match="http_401"):
            await run(lambda request: httpx.Response(401, json={}))
    assert capsys.readouterr().err.count("HTTP 401") == 1


@pytest.mark.anyio
async def test_a_400_is_not_retried() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(400, json={})

    with pytest.raises(ClassifierError, match="http_400"):
        await run(handler)
    assert calls["n"] == 1


@pytest.mark.anyio
async def test_a_changes_noul_out_of_range_is_bad_reply() -> None:
    data = {
        "model": "jev-1.14.0",
        "answers": {"server": GOOD["answers"]["server"], "changes": {"type": "noul", "noul": 2.0}},
        "usage": {"input_tokens": 1},
    }
    with pytest.raises(ClassifierError, match="bad_reply"):
        await run(lambda request: httpx.Response(200, json=data))


@pytest.mark.anyio
async def test_a_changes_answer_without_a_noul_is_bad_reply() -> None:
    data = {
        "model": "jev-1.14.0",
        "answers": {"server": GOOD["answers"]["server"], "changes": {"type": "noul"}},
        "usage": {"input_tokens": 1},
    }
    with pytest.raises(ClassifierError, match="bad_reply"):
        await run(lambda request: httpx.Response(200, json=data))

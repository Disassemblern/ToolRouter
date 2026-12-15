import json
from typing import Any

import httpx
import pytest

from toolrouter.classifier.jev import questions
from toolrouter.classifier.jev.classifier import JevClassifier
from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord
from toolrouter.shared.ranking import ClassifierError, SearchRequest

SCHEMA = {"type": "object"}


def catalog() -> Catalog:
    git = ServerRecord(
        "git",
        "Local git.",
        (
            ToolRecord("git__log", "git", "log", "History.", SCHEMA, True),
            ToolRecord("git__commit", "git", "commit", "Commit.", SCHEMA, False),
        ),
    )
    fs = ServerRecord("fs", "Files.", (ToolRecord("fs__read", "fs", "read", "Read a file.", SCHEMA, True),))
    return Catalog((git, fs))


def answer_everything(request: httpx.Request) -> httpx.Response:
    """A reply that fits whatever questions the body asks: uniform probabilities."""
    body = json.loads(request.content)
    answers: dict[str, dict[str, Any]] = {}
    for key, question in body["questions"].items():
        if question["type"] == "choice":
            options = list(question["criteria"])
            share = 1 / len(options)
            answers[key] = {"type": "choice", "probabilities": {option: share for option in options}}
        else:
            answers[key] = {"type": "noul", "noul": 0.3}
    return httpx.Response(200, json={"model": "jev-1.14.0", "answers": answers, "usage": {"input_tokens": 10}})


@pytest.mark.anyio
async def test_rank_returns_scored_candidates() -> None:
    classifier = JevClassifier("secret", transport=httpx.MockTransport(answer_everything))
    ranking = await classifier.rank(SearchRequest("q"), catalog(), 5)
    assert ranking.classifier == "jev-1.14.0"
    assert ranking.candidates
    assert all(0.0 <= candidate.score <= 1.0 for candidate in ranking.candidates)
    assert ranking.tokens >= 10
    await classifier.aclose()


@pytest.mark.anyio
async def test_empty_catalog_returns_empty_without_calling_jev() -> None:
    def never(request: httpx.Request) -> httpx.Response:
        raise AssertionError("Jev must not be called for an empty catalog")

    classifier = JevClassifier("secret", transport=httpx.MockTransport(never))
    ranking = await classifier.rank(SearchRequest("q"), Catalog(()), 5)
    assert ranking.candidates == ()
    assert ranking.tokens == 0
    await classifier.aclose()


@pytest.mark.anyio
async def test_a_split_catalog_warns_once(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(questions, "_BODY_LIMIT", 1)
    classifier = JevClassifier("secret", transport=httpx.MockTransport(answer_everything))
    same = catalog()
    await classifier.rank(SearchRequest("q"), same, 5)
    await classifier.rank(SearchRequest("q2"), same, 5)
    assert capsys.readouterr().err.count("Jev requests per search") == 1
    await classifier.aclose()


@pytest.mark.anyio
async def test_one_failing_body_fails_the_whole_search(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(questions, "_BODY_LIMIT", 1)

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if "tools_fs" in body["questions"]:
            return httpx.Response(200, json={"model": "other", "answers": {}, "usage": {"input_tokens": 1}})
        return answer_everything(request)

    classifier = JevClassifier("secret", transport=httpx.MockTransport(handler))
    with pytest.raises(ClassifierError, match="model:other"):
        await classifier.rank(SearchRequest("q"), catalog(), 5)
    await classifier.aclose()


@pytest.mark.anyio
async def test_aclose_closes_the_http_client() -> None:
    classifier = JevClassifier("secret", transport=httpx.MockTransport(answer_everything))
    await classifier.aclose()
    assert classifier._http.is_closed

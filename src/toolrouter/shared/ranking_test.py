import dataclasses

import pytest

from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord
from toolrouter.shared.ranking import Candidate, Classifier, ClassifierError, Ranking, SearchRequest


def test_search_request_defaults() -> None:
    request = SearchRequest("open an issue in toolrouter-sandbox/web")
    assert request.query == "open an issue in toolrouter-sandbox/web"
    assert request.goal == ""
    assert request.reason == ""
    assert request.expected == ""
    assert request.context == ""
    assert request.environment == ""


def test_search_request_keeps_every_field() -> None:
    request = SearchRequest("q", goal="g", reason="r", expected="e", context="c", environment="env")
    assert dataclasses.astuple(request) == ("q", "g", "r", "e", "c", "env")


def test_ranking_holds_candidates_best_first() -> None:
    ranking = Ranking((Candidate("git__git_log", 0.9), Candidate("github__list_commits", 0.05)), "keyword-bm25", 0)
    assert [candidate.tool_id for candidate in ranking.candidates] == ["git__git_log", "github__list_commits"]
    assert ranking.candidates[0].score == 0.9
    assert (ranking.classifier, ranking.tokens) == ("keyword-bm25", 0)


def test_records_are_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        SearchRequest("q").query = "other"  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        Candidate("a__b", 0.5).score = 1.0  # type: ignore[misc]


def test_classifier_error_keeps_the_reason() -> None:
    error = ClassifierError("http_429")
    assert error.reason == "http_429"
    assert str(error) == "http_429"
    with pytest.raises(ClassifierError) as caught:
        raise ClassifierError("timeout")
    assert caught.value.reason == "timeout"


class FirstTools:
    """A fake classifier: the first k tools of the catalog, all with the same score."""

    name = "first"

    def __init__(self) -> None:
        self.closed = False

    async def rank(self, request: SearchRequest, catalog: Catalog, k: int) -> Ranking:
        candidates = tuple(Candidate(tool.id, 1.0) for tool in catalog.tools()[:k])
        return Ranking(candidates, self.name, len(request.query))

    async def aclose(self) -> None:
        self.closed = True


@pytest.mark.anyio
async def test_a_class_with_rank_and_aclose_is_a_classifier() -> None:
    tools = tuple(ToolRecord(f"time__t{n}", "time", f"t{n}", "A tool.", {"type": "object"}) for n in range(3))
    catalog = Catalog((ServerRecord("time", "Time.", tools),))
    fake = FirstTools()
    classifier: Classifier = fake
    ranking = await classifier.rank(SearchRequest("what time is it"), catalog, 2)
    assert [candidate.tool_id for candidate in ranking.candidates] == ["time__t0", "time__t1"]
    assert (classifier.name, ranking.tokens) == ("first", 15)
    await classifier.aclose()
    assert fake.closed

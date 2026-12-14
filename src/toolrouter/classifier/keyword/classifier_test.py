import pytest

from toolrouter.classifier.keyword.classifier import KeywordClassifier
from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord
from toolrouter.shared.ranking import SearchRequest

SCHEMA = {"type": "object"}


def catalog() -> Catalog:
    tools = (
        ToolRecord("git__git_log", "git", "git_log", "Show the commit history.", SCHEMA),
        ToolRecord("git__git_commit", "git", "git_commit", "Record staged changes.", SCHEMA),
    )
    return Catalog((ServerRecord("git", "Local git repository.", tools),))


@pytest.mark.anyio
async def test_best_match_scores_one_and_order_is_best_first() -> None:
    ranking = await KeywordClassifier().rank(SearchRequest("show the commit history"), catalog(), 5)
    assert ranking.classifier == "keyword-bm25"
    assert ranking.tokens == 0
    assert ranking.candidates[0].tool_id == "git__git_log"
    assert ranking.candidates[0].score == 1.0


@pytest.mark.anyio
async def test_goal_and_reason_words_count() -> None:
    request = SearchRequest("do it", goal="record staged changes", reason="", expected="", context="commit")
    ranking = await KeywordClassifier().rank(request, catalog(), 5)
    assert ranking.candidates[0].tool_id == "git__git_commit"


@pytest.mark.anyio
async def test_k_limits_the_number_of_candidates() -> None:
    ranking = await KeywordClassifier().rank(SearchRequest("commit history"), catalog(), 1)
    assert len(ranking.candidates) == 1


@pytest.mark.anyio
async def test_no_matching_word_gives_an_empty_ranking() -> None:
    ranking = await KeywordClassifier().rank(SearchRequest("kubernetes helm chart"), catalog(), 5)
    assert ranking.candidates == ()


@pytest.mark.anyio
async def test_index_is_reused_for_the_same_catalog_and_rebuilt_for_another() -> None:
    classifier = KeywordClassifier()
    first = catalog()
    await classifier.rank(SearchRequest("commit"), first, 5)
    index = classifier._index
    await classifier.rank(SearchRequest("history"), first, 5)
    assert classifier._index is index
    await classifier.rank(SearchRequest("history"), catalog(), 5)
    assert classifier._index is not index


@pytest.mark.anyio
async def test_aclose_does_nothing() -> None:
    classifier = KeywordClassifier()
    await classifier.aclose()
    assert classifier.name == "keyword-bm25"

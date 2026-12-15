from toolrouter.classifier.jev.client import JevReply
from toolrouter.classifier.jev.scoring import rank_from_reply
from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord
from toolrouter.shared.ranking import Ranking

SCHEMA = {"type": "object"}


def catalog() -> Catalog:
    tools = (
        ToolRecord("git__log", "git", "log", "L", SCHEMA, True),  # read-only
        ToolRecord("git__commit", "git", "commit", "C", SCHEMA, False),  # changes things
        ToolRecord("git__show", "git", "show", "S", SCHEMA, None),  # unknown
    )
    return Catalog((ServerRecord("git", "Git.", tools),))


def reply(
    server: float = 1.0, log: float = 0.0, commit: float = 0.0, show: float = 0.0, changes: float | None = None
) -> JevReply:
    return JevReply(
        {
            "server": {"git": server, "none_of_these": round(1 - server, 6)},
            "tools_git": {"log": log, "commit": commit, "show": show, "none_of_these": 0.0},
        },
        changes,
        42,
    )


def scores_of(ranking: Ranking) -> dict[str, float]:
    return {candidate.tool_id: candidate.score for candidate in ranking.candidates}


def test_score_is_server_times_tool_times_factor() -> None:
    ranking = rank_from_reply(reply(server=0.8, show=0.5), catalog(), 5, JevSettings(read_write_weight=0))
    assert ranking.candidates[0].tool_id == "git__show"
    assert abs(ranking.candidates[0].score - 0.4) < 1e-9
    assert ranking.classifier == "jev-1.14.0"
    assert ranking.tokens == 42


def test_read_only_tool_is_favored_when_the_task_only_reads() -> None:
    settings = JevSettings(read_write_weight=1.0, min_score=0.0)
    scores = scores_of(rank_from_reply(reply(log=0.5, commit=0.5, changes=0.0), catalog(), 5, settings))
    assert scores["git__log"] == 0.5
    assert scores["git__commit"] == 0.0


def test_write_tool_is_favored_when_the_task_changes_things() -> None:
    settings = JevSettings(read_write_weight=1.0, min_score=0.0)
    scores = scores_of(rank_from_reply(reply(log=0.5, commit=0.5, changes=1.0), catalog(), 5, settings))
    assert scores["git__commit"] == 0.5
    assert scores["git__log"] == 0.0


def test_weight_zero_ignores_read_or_write() -> None:
    settings = JevSettings(read_write_weight=0.0, min_score=0.0)
    scores = scores_of(rank_from_reply(reply(log=0.4, commit=0.4, changes=1.0), catalog(), 5, settings))
    assert scores["git__log"] == 0.4
    assert scores["git__commit"] == 0.4


def test_scores_under_min_score_are_dropped() -> None:
    ranking = rank_from_reply(reply(log=0.005, show=0.5), catalog(), 5, JevSettings(read_write_weight=0))
    ids = [candidate.tool_id for candidate in ranking.candidates]
    assert "git__log" not in ids
    assert "git__show" in ids


def test_ties_keep_catalog_order() -> None:
    ranking = rank_from_reply(reply(log=0.5, commit=0.5, show=0.5), catalog(), 5, JevSettings(read_write_weight=0))
    assert [candidate.tool_id for candidate in ranking.candidates] == ["git__log", "git__commit", "git__show"]


def test_at_most_k_candidates() -> None:
    ranking = rank_from_reply(reply(log=0.5, commit=0.4, show=0.3), catalog(), 2, JevSettings(read_write_weight=0))
    assert len(ranking.candidates) == 2


def test_none_of_these_is_never_returned() -> None:
    ranking = rank_from_reply(reply(log=0.5), catalog(), 5, JevSettings(read_write_weight=0))
    assert all("none_of_these" not in candidate.tool_id for candidate in ranking.candidates)

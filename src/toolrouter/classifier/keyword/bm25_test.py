from toolrouter.classifier.keyword.bm25 import Bm25Index
from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord

SCHEMA = {"type": "object"}


def catalog() -> Catalog:
    git = ServerRecord(
        "git",
        "Local git repository.",
        (
            ToolRecord("git__git_log", "git", "git_log", "Show the commit history of the repo.", SCHEMA),
            ToolRecord("git__git_commit", "git", "git_commit", "Record staged changes.", SCHEMA),
        ),
    )
    github = ServerRecord(
        "github",
        "GitHub issues and pull requests.",
        (ToolRecord("github__list_commits", "github", "list_commits", "List commits on a branch.", SCHEMA),),
    )
    return Catalog((git, github))


def test_scores_line_up_with_the_tools_in_order() -> None:
    index = Bm25Index(catalog())
    assert index.tool_ids == ("git__git_log", "git__git_commit", "github__list_commits")
    assert len(index.scores(["commit"])) == 3


def test_a_query_word_lifts_the_matching_tool() -> None:
    index = Bm25Index(catalog())
    scores = index.scores(["history"])
    assert scores[0] > 0
    assert scores[1] == 0
    assert scores[2] == 0


def test_a_word_in_no_tool_scores_zero() -> None:
    assert Bm25Index(catalog()).scores(["kubernetes"]) == [0.0, 0.0, 0.0]


def test_empty_catalog_has_no_scores() -> None:
    index = Bm25Index(Catalog(()))
    assert index.tool_ids == ()
    assert index.scores(["anything"]) == []

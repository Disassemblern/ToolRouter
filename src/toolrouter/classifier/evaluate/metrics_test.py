from toolrouter.classifier.evaluate.metrics import mean, percentile, recall_at, reciprocal_rank

RANKED = ("a", "b", "c")


def test_recall_at_finds_an_expected_tool_within_n() -> None:
    assert recall_at(RANKED, ["c"], 3)
    assert not recall_at(RANKED, ["c"], 2)
    assert not recall_at((), ["a"], 5)


def test_reciprocal_rank_uses_the_first_expected_tool() -> None:
    assert reciprocal_rank(RANKED, ["b", "c"]) == 0.5
    assert reciprocal_rank(RANKED, ["z"]) == 0.0


def test_percentile_handles_empty_single_and_many() -> None:
    assert percentile([], 50) == 0.0
    assert percentile([7.0], 95) == 7.0
    assert percentile([0.0, 10.0], 50) == 5.0  # interpolation
    assert percentile([1.0, 2.0, 3.0], 50) == 2.0  # exact index


def test_mean_handles_empty_and_many() -> None:
    assert mean([]) == 0.0
    assert mean([2.0, 4.0]) == 3.0

"""Metrics for one eval run: recall@n, MRR and percentiles."""

import math
from collections.abc import Sequence


def recall_at(ranked: Sequence[str], expected: Sequence[str], n: int) -> bool:
    """True when an expected tool is among the first n candidates."""
    wanted = set(expected)
    return any(tool_id in wanted for tool_id in ranked[:n])


def reciprocal_rank(ranked: Sequence[str], expected: Sequence[str]) -> float:
    """1 / (rank of the first expected tool), or 0 when none is in the list."""
    wanted = set(expected)
    for index, tool_id in enumerate(ranked, start=1):
        if tool_id in wanted:
            return 1.0 / index
    return 0.0


def percentile(values: Sequence[float], share: float) -> float:
    """The value at this percentile (0 to 100), with linear interpolation. 0 for no values."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (share / 100) * (len(ordered) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[low]
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def mean(values: Sequence[float]) -> float:
    """The average, or 0 for no values."""
    return sum(values) / len(values) if values else 0.0

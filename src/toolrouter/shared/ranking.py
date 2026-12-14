"""What the gateway asks a classifier, and what it gets back."""

from dataclasses import dataclass
from typing import Protocol

from toolrouter.shared.catalog import Catalog


@dataclass(frozen=True)
class SearchRequest:
    query: str  # one sentence from the assistant: what to do
    goal: str = ""  # from the assistant: what it and the user are working on
    reason: str = ""  # from the assistant: why it needs a tool now
    expected: str = ""  # from the assistant: what the tool should return or change
    context: str = ""  # free-text background; only with --free-context (router-jev-free)
    environment: str = ""  # fixed facts about this setup, from the config's "context"


@dataclass(frozen=True)
class Candidate:
    tool_id: str
    score: float  # 0 to 1, higher is better


@dataclass(frozen=True)
class Ranking:
    candidates: tuple[Candidate, ...]  # best first, at most k
    classifier: str  # "jev-1.14.0" or "keyword-bm25"
    tokens: int  # input tokens the classifier spent; 0 for keyword


class ClassifierError(Exception):
    """The classifier failed. `reason` is short: "timeout", "http_429", "bad_reply"."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Classifier(Protocol):
    name: str

    async def rank(self, request: SearchRequest, catalog: Catalog, k: int) -> Ranking: ...

    async def aclose(self) -> None: ...  # the gateway calls it once when it stops

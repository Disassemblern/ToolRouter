"""Test copy of the shared ranking contract in PROJECT.md."""

from dataclasses import dataclass
from typing import Protocol

from .catalog import Catalog


@dataclass(frozen=True)
class SearchRequest:
    query: str
    goal: str = ""
    reason: str = ""
    expected: str = ""
    context: str = ""
    environment: str = ""


@dataclass(frozen=True)
class Candidate:
    tool_id: str
    score: float


@dataclass(frozen=True)
class Ranking:
    candidates: tuple[Candidate, ...]
    classifier: str
    tokens: int


class ClassifierError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Classifier(Protocol):
    name: str

    async def rank(
        self, request: SearchRequest, catalog: Catalog, k: int
    ) -> Ranking: ...
    async def aclose(self) -> None: ...

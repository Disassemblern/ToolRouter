"""A small BM25 index over the catalog's tools. One document per tool."""

import math
from collections import Counter
from collections.abc import Sequence

from toolrouter.classifier.keyword.tokens import tokenize
from toolrouter.shared.catalog import Catalog, ServerRecord, ToolRecord

_K1 = 1.2
_B = 0.75


def _document(tool: ToolRecord, server: ServerRecord) -> list[str]:
    """The words of a tool: server name, server description, tool name twice, tool description."""
    name_words = tokenize(tool.name)
    server_words = tokenize(server.name) + tokenize(server.description)
    return server_words + name_words + name_words + tokenize(tool.description)


class Bm25Index:
    """Scores every tool against a list of search words."""

    def __init__(self, catalog: Catalog) -> None:
        self.tool_ids = tuple(tool.id for tool in catalog.tools())
        documents = [_document(tool, server) for server in catalog.servers for tool in server.tools]
        self._counts = [Counter(document) for document in documents]
        self._lengths = [len(document) for document in documents]
        self._average = sum(self._lengths) / len(documents) if documents else 0.0
        self._idf = _inverse_document_frequency(documents)

    def scores(self, words: Sequence[str]) -> list[float]:
        """The BM25 score of every tool, in catalog order."""
        return [self._score(counts, length, words) for counts, length in zip(self._counts, self._lengths, strict=True)]

    def _score(self, counts: Counter[str], length: int, words: Sequence[str]) -> float:
        total = 0.0
        for word in words:
            frequency = counts.get(word, 0)
            if frequency:
                norm = frequency + _K1 * (1 - _B + _B * length / self._average)
                total += self._idf[word] * frequency * (_K1 + 1) / norm
        return total


def _inverse_document_frequency(documents: list[list[str]]) -> dict[str, float]:
    count = len(documents)
    seen: Counter[str] = Counter()
    for document in documents:
        seen.update(set(document))
    return {word: math.log(1 + (count - have + 0.5) / (have + 0.5)) for word, have in seen.items()}

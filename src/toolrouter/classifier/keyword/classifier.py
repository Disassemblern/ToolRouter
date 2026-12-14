"""KeywordClassifier: rank tools by BM25, no network."""

from toolrouter.classifier.keyword.bm25 import Bm25Index
from toolrouter.classifier.keyword.tokens import tokenize
from toolrouter.shared.catalog import Catalog
from toolrouter.shared.ranking import Candidate, Ranking, SearchRequest


class KeywordClassifier:
    """BM25 over the catalog. The index of the last catalog is kept and reused."""

    name = "keyword-bm25"

    def __init__(self) -> None:
        self._last: Catalog | None = None
        self._index: Bm25Index | None = None

    async def rank(self, request: SearchRequest, catalog: Catalog, k: int) -> Ranking:
        index = self._index_for(catalog)
        words = tokenize(" ".join((request.query, request.goal, request.reason, request.expected, request.context)))
        pairs = list(zip(index.tool_ids, index.scores(words), strict=True))
        top = max((score for _, score in pairs), default=0.0)
        if top <= 0:
            return Ranking((), self.name, 0)
        best = sorted(pairs, key=lambda pair: pair[1], reverse=True)[:k]
        return Ranking(tuple(Candidate(tool_id, score / top) for tool_id, score in best), self.name, 0)

    async def aclose(self) -> None:
        """Nothing to close."""

    def _index_for(self, catalog: Catalog) -> Bm25Index:
        if self._index is None or catalog is not self._last:
            self._index = Bm25Index(catalog)
            self._last = catalog
        return self._index

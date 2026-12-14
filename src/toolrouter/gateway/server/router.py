import asyncio
from time import perf_counter
from typing import Any

from mcp.types import CallToolResult

from toolrouter.shared.ranking import Classifier, ClassifierError, SearchRequest

from ..catalog.store import CatalogStore
from ..upstream.pool import Pool
from .passthrough import Passthrough
from .requestlog import RequestLog
from .results import error, search_result


class Router(Passthrough):
    def __init__(
        self,
        store: CatalogStore,
        pool: Pool,
        classifier: Classifier,
        log: RequestLog,
        environment: str = "",
        use_context: bool = True,
        free_context: bool = False,
        default_k: int = 5,
        search_timeout: float = 10,
    ) -> None:
        super().__init__(store, pool, log)
        self.classifier = classifier
        self.environment = environment
        self.use_context = use_context
        self.free_context = free_context
        self.default_k = default_k
        self.search_timeout = search_timeout

    def invalid_search(self, message: str) -> CallToolResult:
        stats = {
            "classifier": self.classifier.name,
            "classifier_tokens": 0,
            "search_ms": 0.0,
        }
        self.log.write(
            "search",
            query="",
            goal="",
            reason="",
            expected="",
            used_environment=False,
            limit=self.default_k,
            tools=[],
            **stats,
            error="invalid_arguments",
        )
        return error(message, stats)

    async def search(
        self,
        query: str,
        goal: str | None = None,
        reason: str | None = None,
        expected: str | None = None,
        context: str | None = None,
        limit: int | None = None,
    ) -> CallToolResult:
        query = query.strip()
        fields: dict[str, str] = {}
        if self.free_context:
            fields["context"] = (context or "").strip()[:900]
        else:
            for key, value in (
                ("goal", goal),
                ("reason", reason),
                ("expected", expected),
            ):
                fields[key] = (value or "").strip()[:300]
        request = (
            SearchRequest(query, **fields, environment=self.environment) if self.use_context else SearchRequest(query)
        )
        k = max(1, min(10, self.default_k if limit is None else limit))
        catalog = self.store.current
        start = perf_counter()
        stats: dict[str, Any] = {
            "classifier": self.classifier.name,
            "classifier_tokens": 0,
        }
        tools: list[dict[str, Any]] = []
        failure = None
        message = ""
        if not query or len(query) > 1000:
            failure = "invalid_query"
            message = "Query must contain between 1 and 1000 characters."
        else:
            try:
                async with asyncio.timeout(self.search_timeout):
                    ranking = await self.classifier.rank(request, catalog, k)
                stats.update(classifier=ranking.classifier, classifier_tokens=ranking.tokens)
                for candidate in ranking.candidates:
                    record = catalog.get(candidate.tool_id)
                    if record is not None:
                        tools.append(
                            {
                                "name": record.id,
                                "description": record.description,
                                "input_schema": dict(record.input_schema),
                                "score": candidate.score,
                            }
                        )
                        if len(tools) == k:
                            break
            except (TimeoutError, ClassifierError) as exc:
                failure = exc.reason if isinstance(exc, ClassifierError) else "timeout"
                if failure.startswith("too_many_tools:"):
                    server = failure.split(":", 1)[1]
                    message = (
                        f"Tool search failed: the {server} server has too many tools. "
                        "Ask the user to turn some off with disabledTools."
                    )
                else:
                    message = f"Tool search failed ({failure}). Try again."
        stats["search_ms"] = round((perf_counter() - start) * 1000, 1)
        self.log.write(
            "search",
            query=query,
            **fields,
            used_environment=bool(request.environment),
            limit=k,
            tools=[{"id": t["name"], "score": t["score"]} for t in tools],
            **stats,
            error=failure,
        )
        return error(message, stats) if failure else search_result(tools, stats)

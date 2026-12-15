"""JevClassifier: build the bodies, ask Jev for all at once, merge and score."""

import sys

import anyio
import httpx

from toolrouter.classifier.jev.client import JevReply, ask
from toolrouter.classifier.jev.questions import build_requests
from toolrouter.classifier.jev.scoring import rank_from_reply
from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.shared.catalog import Catalog
from toolrouter.shared.ranking import ClassifierError, Ranking, SearchRequest


class JevClassifier:
    """Asks Jev. One httpx client for its whole life. Splits a big catalog into parallel requests."""

    def __init__(
        self,
        api_key: str,
        settings: JevSettings | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._settings = settings or JevSettings()
        self._http = httpx.AsyncClient(transport=transport)
        self._warned_for: Catalog | None = None
        self.name = self._settings.model

    async def rank(self, request: SearchRequest, catalog: Catalog, k: int) -> Ranking:
        bodies = build_requests(request, catalog, self._settings)
        if not bodies:
            return Ranking((), self.name, 0)
        replies = await self._ask_all(bodies)
        if len(bodies) > 1 and catalog is not self._warned_for:
            self._warn(catalog, len(bodies))
            self._warned_for = catalog
        return rank_from_reply(_merge(replies), catalog, k, self._settings)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _ask_all(self, bodies: list[dict[str, object]]) -> list[JevReply]:
        replies: dict[int, JevReply] = {}
        errors: list[ClassifierError] = []

        async def call(index: int, body: dict[str, object]) -> None:
            try:
                replies[index] = await ask(self._http, body, self._settings, self._api_key)
            except ClassifierError as error:
                errors.append(error)

        async with anyio.create_task_group() as group:
            for index, body in enumerate(bodies):
                group.start_soon(call, index, body)
        if errors:
            raise errors[0]
        return [replies[index] for index in range(len(bodies))]

    def _warn(self, catalog: Catalog, requests: int) -> None:
        tools = len(catalog.tools())
        servers = len(catalog.servers)
        print(
            f"{tools} tools on {servers} servers need {requests} Jev requests per search. "
            "Turn off servers or tools you do not need with disabledTools.",
            file=sys.stderr,
        )


def _merge(replies: list[JevReply]) -> JevReply:
    choices: dict[str, dict[str, float]] = {}
    changes: float | None = None
    tokens = 0
    for reply in replies:
        choices.update(reply.choices)
        if reply.changes is not None:
            changes = reply.changes
        tokens += reply.input_tokens
    return JevReply(choices, changes, tokens)

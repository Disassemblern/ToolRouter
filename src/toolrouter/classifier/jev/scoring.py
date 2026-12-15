"""Turn Jev's chances into a Ranking: P(server) x P(tool) x read-or-write factor."""

from toolrouter.classifier.jev.client import JevReply
from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.shared.catalog import Catalog
from toolrouter.shared.ranking import Candidate, Ranking


def rank_from_reply(reply: JevReply, catalog: Catalog, k: int, settings: JevSettings) -> Ranking:
    """Score every tool, drop the low ones, sort and keep the top k. Ties keep catalog order."""
    server_chances = reply.choices.get("server", {})
    scored: list[tuple[str, float]] = []
    for server in catalog.servers:
        p_server = server_chances.get(server.name, 0.0)
        tool_chances = reply.choices.get(f"tools_{server.name}", {})
        for tool in server.tools:
            score = p_server * tool_chances.get(tool.name, 0.0) * _factor(tool.read_only, reply, settings)
            if score >= settings.min_score:
                scored.append((tool.id, score))
    scored.sort(key=lambda pair: pair[1], reverse=True)
    candidates = tuple(Candidate(tool_id, score) for tool_id, score in scored[:k])
    return Ranking(candidates, settings.model, reply.input_tokens)


def _factor(read_only: bool | None, reply: JevReply, settings: JevSettings) -> float:
    if read_only is None or reply.changes is None:
        return 1.0
    weight, changes = settings.read_write_weight, reply.changes
    if read_only:
        return 1 - weight + weight * (1 - changes)
    return 1 - weight + weight * changes

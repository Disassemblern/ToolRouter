from mcp.server import MCPServer

from toolrouter.shared.catalog import Catalog
from toolrouter.shared.ranking import ClassifierError, Ranking, SearchRequest


class FakeClassifier:
    name = "fake"

    def __init__(self, answer: Ranking | ClassifierError) -> None:
        self.answer = answer
        self.requests: list[tuple[SearchRequest, Catalog, int]] = []
        self.closed = 0

    async def rank(self, request: SearchRequest, catalog: Catalog, k: int) -> Ranking:
        self.requests.append((request, catalog, k))
        if isinstance(self.answer, ClassifierError):
            raise self.answer
        return self.answer

    async def aclose(self) -> None:
        self.closed += 1


def fake_server() -> MCPServer:
    server = MCPServer("demo")

    @server.tool()
    def hello(name: str = "team") -> str:
        return f"Hello, {name}!"

    @server.tool()
    def count(text: str) -> int:
        return len(text)

    return server

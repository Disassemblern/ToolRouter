from collections.abc import Iterable

from toolrouter.shared.catalog import Catalog, ServerRecord


class CatalogStore:
    def __init__(self, names: Iterable[str]) -> None:
        self._names = tuple(names)
        self._records: dict[str, ServerRecord] = {}
        self.current = Catalog(())

    def _publish(self) -> None:
        self.current = Catalog(
            tuple(self._records[name] for name in self._names if name in self._records)
        )

    def replace(self, server: ServerRecord) -> None:
        self._records[server.name] = server
        self._publish()

    def remove(self, name: str) -> None:
        self._records.pop(name, None)
        self._publish()

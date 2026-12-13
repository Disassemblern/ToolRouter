import json
from datetime import UTC, datetime
from pathlib import Path


class RequestLog:
    def __init__(self, path: Path | None) -> None:
        self.path = path

    def write(self, event: str, **fields: object) -> None:
        if self.path is None:
            return
        time = (
            datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        )
        with self.path.open("a", encoding="utf-8") as output:
            print(
                json.dumps(
                    {"time": time, "event": event, **fields}, ensure_ascii=False
                ),
                file=output,
                flush=True,
            )

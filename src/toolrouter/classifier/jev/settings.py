"""JevSettings: every number you can tune, with the defaults used until tuning."""

from dataclasses import dataclass


@dataclass(frozen=True)
class JevSettings:
    model: str = "jev-1.14.0"
    url: str = "https://api.typesafe.ai/v1/systemone"
    description_chars: int = 300  # tool description length in an option
    input_names: int = 8  # how many input parameter names to add
    server_tool_names: int = 40  # tool names added to a server's option
    min_score: float = 0.01
    use_context: bool = True  # put goal, reason and expected in the state
    use_environment: bool = True  # put the setup's facts in the state
    read_write_weight: float = 0.5  # 0 turns the read-or-write question off
    try_timeout_s: float = 3.0
    backoff_ms: int = 300
    max_wait_ms: int = 1500

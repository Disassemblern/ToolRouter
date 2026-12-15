"""Build the JSON state Jev reads from a SearchRequest."""

from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.shared.ranking import SearchRequest


def build_state(request: SearchRequest, settings: JevSettings) -> dict[str, str]:
    """The state object: always the task, plus the context parts that are on and not empty."""
    state = {"task": request.query}
    if settings.use_context:
        parts = (
            ("goal", request.goal),
            ("reason", request.reason),
            ("expected", request.expected),
            ("context", request.context),
        )
        for key, value in parts:
            if value:
                state[key] = value
    if settings.use_environment and request.environment:
        state["environment"] = request.environment
    return state

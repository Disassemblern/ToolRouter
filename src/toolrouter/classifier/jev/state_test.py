from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.classifier.jev.state import build_state
from toolrouter.shared.ranking import SearchRequest


def test_task_only_when_everything_else_is_empty() -> None:
    assert build_state(SearchRequest("do it"), JevSettings()) == {"task": "do it"}


def test_all_context_and_environment_are_included() -> None:
    request = SearchRequest("q", goal="g", reason="r", expected="e", context="c", environment="env")
    assert build_state(request, JevSettings()) == {
        "task": "q",
        "goal": "g",
        "reason": "r",
        "expected": "e",
        "context": "c",
        "environment": "env",
    }


def test_use_context_off_drops_the_context_parts() -> None:
    request = SearchRequest("q", goal="g", context="c", environment="env")
    assert build_state(request, JevSettings(use_context=False)) == {"task": "q", "environment": "env"}


def test_use_environment_off_drops_the_environment() -> None:
    request = SearchRequest("q", goal="g", environment="env")
    assert build_state(request, JevSettings(use_environment=False)) == {"task": "q", "goal": "g"}

import pytest

from toolrouter.classifier import create_classifier
from toolrouter.classifier.jev.classifier import JevClassifier
from toolrouter.classifier.keyword.classifier import KeywordClassifier


def test_keyword_needs_nothing() -> None:
    classifier = create_classifier("keyword")
    assert isinstance(classifier, KeywordClassifier)
    assert classifier.name == "keyword-bm25"


def test_jev_with_a_key_is_built(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TYPESAFE_API_KEY", "secret")
    classifier = create_classifier("jev")
    assert isinstance(classifier, JevClassifier)
    assert classifier.name == "jev-1.14.0"


def test_jev_without_a_key_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="TYPESAFE_API_KEY is not set"):
        create_classifier("jev")


def test_an_unknown_name_is_an_error() -> None:
    with pytest.raises(ValueError, match="unknown classifier 'bm25'"):
        create_classifier("bm25")  # type: ignore[arg-type]

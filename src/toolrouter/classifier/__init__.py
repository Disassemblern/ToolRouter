"""The search engine: create_classifier builds a classifier by name."""

import os
from typing import Literal

from toolrouter.classifier.keyword.classifier import KeywordClassifier
from toolrouter.shared.ranking import Classifier


def create_classifier(name: Literal["jev", "keyword"]) -> Classifier:
    """Build a classifier. "jev" needs TYPESAFE_API_KEY; "keyword" needs nothing."""
    if name == "keyword":
        return KeywordClassifier()
    if name == "jev":
        if not os.environ.get("TYPESAFE_API_KEY"):
            raise ValueError("TYPESAFE_API_KEY is not set")
        # The Jev classifier itself arrives in class 11.
        raise NotImplementedError("the Jev classifier is not built yet")
    raise ValueError(f"unknown classifier {name!r}")

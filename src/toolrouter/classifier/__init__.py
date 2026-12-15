"""The search engine: create_classifier builds a classifier by name."""

import os
from typing import Literal

from toolrouter.classifier.jev.classifier import JevClassifier
from toolrouter.classifier.keyword.classifier import KeywordClassifier
from toolrouter.shared.ranking import Classifier


def create_classifier(name: Literal["jev", "keyword"]) -> Classifier:
    """Build a classifier. "jev" needs TYPESAFE_API_KEY; "keyword" needs nothing."""
    if name == "keyword":
        return KeywordClassifier()
    if name == "jev":
        key = os.environ.get("TYPESAFE_API_KEY")
        if not key:
            raise ValueError("TYPESAFE_API_KEY is not set")
        return JevClassifier(key)
    raise ValueError(f"unknown classifier {name!r}")

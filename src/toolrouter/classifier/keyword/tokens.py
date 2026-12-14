"""Split text into search words: lowercase, no camelCase or snake_case, no stop words."""

import re

# Put a space before an uppercase letter that starts a new word, then split on the rest.
_SPLIT_CAMEL = (
    re.compile(r"([a-z0-9])([A-Z])"),
    re.compile(r"([A-Z]+)([A-Z][a-z])"),
)
_NON_WORD = re.compile(r"[^a-z0-9]+")

_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "for",
        "from",
        "has",
        "have",
        "i",
        "in",
        "into",
        "is",
        "it",
        "its",
        "me",
        "my",
        "of",
        "on",
        "or",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "up",
        "was",
        "what",
        "when",
        "which",
        "who",
        "will",
        "with",
        "you",
        "your",
    }
)


def tokenize(text: str) -> list[str]:
    """The search words of a text, in order, without stop words."""
    for pattern in _SPLIT_CAMEL:
        text = pattern.sub(r"\1 \2", text)
    words = _NON_WORD.split(text.lower())
    return [word for word in words if word and word not in _STOP_WORDS]

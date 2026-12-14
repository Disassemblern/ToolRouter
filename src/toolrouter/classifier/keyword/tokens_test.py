from toolrouter.classifier.keyword.tokens import tokenize


def test_lowercases_and_keeps_order() -> None:
    assert tokenize("Open An Issue") == ["open", "issue"]


def test_splits_camel_case() -> None:
    assert tokenize("getFileContents") == ["get", "file", "contents"]


def test_splits_acronyms_from_the_next_word() -> None:
    assert tokenize("HTMLParser readURLNow") == ["html", "parser", "read", "url", "now"]


def test_splits_snake_case_and_punctuation() -> None:
    assert tokenize("git_log, please!") == ["git", "log", "please"]


def test_keeps_digits() -> None:
    assert tokenize("release 1.0.0 v2") == ["release", "1", "0", "0", "v2"]


def test_drops_stop_words_and_empty_pieces() -> None:
    assert tokenize("  the and of  ") == []

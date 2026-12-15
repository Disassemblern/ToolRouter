"""Call Jev: one try, one retry, and a checked reply. Never logs the key."""

import json
import random
import sys
from dataclasses import dataclass
from typing import Any, TypeGuard

import anyio
import httpx
import pydantic

from toolrouter.classifier.jev.settings import JevSettings
from toolrouter.shared.ranking import ClassifierError

_key_warned = False


@dataclass(frozen=True)
class JevReply:
    choices: dict[str, dict[str, float]]  # question key -> {option: probability}
    changes: float | None  # the "changes" chance, or None when not asked
    input_tokens: int


@dataclass(frozen=True)
class _Retryable:
    reason: str
    retry_after: str | None


class _Usage(pydantic.BaseModel):
    input_tokens: int


class _Envelope(pydantic.BaseModel):
    model: str
    answers: dict[str, dict[str, Any]]
    usage: _Usage


async def ask(http: httpx.AsyncClient, body: dict[str, Any], settings: JevSettings, api_key: str) -> JevReply:
    """POST the body, retry once on a temporary failure, and return a checked reply."""
    headers = {"authorization": f"Bearer {api_key}", "content-type": "application/json"}
    outcome = await _attempt(http, body, settings, headers)
    if isinstance(outcome, JevReply):
        return outcome
    wait = _wait(outcome.retry_after, settings)
    if wait is None:
        raise ClassifierError(outcome.reason)
    await _sleep(wait)
    retry = await _attempt(http, body, settings, headers)
    if isinstance(retry, JevReply):
        return retry
    raise ClassifierError(retry.reason)


async def _attempt(
    http: httpx.AsyncClient, body: dict[str, Any], settings: JevSettings, headers: dict[str, str]
) -> JevReply | _Retryable:
    try:
        response = await http.post(settings.url, json=body, headers=headers, timeout=settings.try_timeout_s)
    except httpx.TimeoutException:
        return _Retryable("timeout", None)
    except httpx.HTTPError:
        return _Retryable("network", None)
    status = response.status_code
    if status == 200:
        return _parse(response, body, settings)
    if status == 401:
        _warn_about_the_key()
        raise ClassifierError("http_401")
    if status in (408, 429) or 500 <= status < 600:
        return _Retryable(f"http_{status}", response.headers.get("retry-after"))
    raise ClassifierError(f"http_{status}")


def _wait(retry_after: str | None, settings: JevSettings) -> float | None:
    """Seconds to wait before the retry, or None when there should be no retry."""
    if retry_after is not None:
        seconds = _parse_retry_after(retry_after)
        if seconds is not None:
            return None if seconds * 1000 > settings.max_wait_ms else seconds
    base = settings.backoff_ms / 1000
    return base + random.random() * base


def _parse_retry_after(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None


async def _sleep(seconds: float) -> None:
    await anyio.sleep(seconds)


def _parse(response: httpx.Response, body: dict[str, Any], settings: JevSettings) -> JevReply:
    try:
        data = response.json()
    except json.JSONDecodeError as error:
        raise ClassifierError("bad_reply") from error
    try:
        reply = _Envelope.model_validate(data)
    except pydantic.ValidationError as error:
        raise ClassifierError("bad_reply") from error
    if reply.model != settings.model:
        raise ClassifierError(f"model:{reply.model}"[:40])
    choices: dict[str, dict[str, float]] = {}
    changes: float | None = None
    for key, question in body["questions"].items():
        answer = reply.answers.get(key)
        if answer is None:
            raise ClassifierError("bad_reply")
        if question["type"] == "choice":
            choices[key] = _choice(answer, set(question["criteria"]))
        else:
            changes = _noul(answer)
    return JevReply(choices, changes, reply.usage.input_tokens)


def _choice(answer: dict[str, Any], options: set[str]) -> dict[str, float]:
    probabilities = answer.get("probabilities")
    if not isinstance(probabilities, dict) or set(probabilities) != options:
        raise ClassifierError("bad_reply")
    values = list(probabilities.values())
    if not all(_is_fraction(value) for value in values) or abs(sum(values) - 1) > 0.02:
        raise ClassifierError("bad_reply")
    return {option: float(value) for option, value in probabilities.items()}


def _noul(answer: dict[str, Any]) -> float:
    value = answer.get("noul")
    if not _is_fraction(value):
        raise ClassifierError("bad_reply")
    return float(value)


def _is_fraction(value: Any) -> TypeGuard[float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0.0 <= value <= 1.0


def _warn_about_the_key() -> None:
    global _key_warned
    if not _key_warned:
        print("Jev rejected the API key (HTTP 401). Check TYPESAFE_API_KEY.", file=sys.stderr)
        _key_warned = True

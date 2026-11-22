"""Shared helpers for the class 7 Jev spike. Throwaway code, not merged.

Option texts and questions follow the "Jev classifier" part of
docs/tasks/TASK-search-engine.md. Only the standard library is used.
"""

import http.client
import json
import os
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CLASS6 = HERE.parent / "search-engine-class6"
RESULTS = HERE / "results"

MODEL = "jev-1.14.0"
HOST = "api.typesafe.ai"
URL_PATH = "/v1/systemone"
NONE = "none_of_these"
DESCRIPTION_CHARS = 300
INPUT_NAMES = 8
SERVER_TOOL_NAMES = 40

INTRO = (
    'An AI assistant wants to do the task in "task". '
    'When present, "goal" is what it and the user are working on, '
    '"reason" is why it needs a tool now, '
    '"expected" is what the tool should return or change, '
    '"context" is background from its conversation, '
    'and "environment" holds facts about its setup.'
)
SERVER_ASK = INTRO + " Which service should do the task?"
FLAT_ASK = INTRO + " Which tool should be used?"
NONE_SERVER = "No listed service can do this task."
NONE_TOOL = "None of these tools does this task."

Servers = list[dict[str, Any]]
Ranking = list[tuple[str, float]]


def load_catalog() -> Servers:
    data = json.loads((CLASS6 / "catalog.json").read_text())
    servers: Servers = data["servers"]
    return servers


def load_queries() -> list[dict[str, str]]:
    lines = (CLASS6 / "queries.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def tool_text(tool: dict[str, Any]) -> str:
    text = " ".join(tool["description"].split())
    if len(text) > DESCRIPTION_CHARS:
        cut = text[:DESCRIPTION_CHARS]
        space = cut.rfind(" ")
        text = cut[:space] if space > 0 else cut
    schema = tool["input_schema"]
    names = list(schema.get("properties", {}))
    required = set(schema.get("required", []))
    names = [n for n in names if n in required] + [
        n for n in names if n not in required
    ]
    if names:
        text += f" Inputs: {', '.join(names[:INPUT_NAMES])}."
    return text


def server_text(server: dict[str, Any]) -> str:
    names = [tool["name"] for tool in server["tools"]][:SERVER_TOOL_NAMES]
    text: str = server["description"]
    if names:
        text += f" Tools: {', '.join(names)}."
    return text


def choice(instructions: str, criteria: dict[str, str]) -> dict[str, Any]:
    return {"type": "choice", "instructions": instructions, "criteria": criteria}


def ordered(items: list[Any], reverse: bool) -> list[Any]:
    return list(reversed(items)) if reverse else list(items)


def server_question(servers: Servers, reverse: bool = False) -> dict[str, Any]:
    criteria = {s["name"]: server_text(s) for s in ordered(servers, reverse)}
    criteria[NONE] = NONE_SERVER
    return choice(SERVER_ASK, criteria)


def tools_question(server: dict[str, Any], reverse: bool = False) -> dict[str, Any]:
    tools = ordered(server["tools"], reverse)
    criteria = {t["name"]: tool_text(t) for t in tools}
    criteria[NONE] = NONE_TOOL
    ask = f"{INTRO} If the {server['name']} service does it, which of its tools should be used?"
    return choice(ask, criteria)


def flat_question(servers: Servers) -> dict[str, Any]:
    criteria = {
        f"{s['name']}__{t['name']}": tool_text(t) for s in servers for t in s["tools"]
    }
    criteria[NONE] = NONE_TOOL
    return choice(FLAT_ASK, criteria)


def body(query: str, questions: dict[str, Any]) -> dict[str, Any]:
    return {"model": MODEL, "state": {"task": query}, "questions": questions}


def two_stage_body(
    query: str, servers: Servers, reverse: bool = False
) -> dict[str, Any]:
    questions = {"server": server_question(servers, reverse)}
    for server in servers:
        questions[f"tools_{server['name']}"] = tools_question(server, reverse)
    return body(query, questions)


def flat_body(query: str, servers: Servers) -> dict[str, Any]:
    return body(query, {"tools": flat_question(servers)})


class Jev:
    """One kept-open HTTPS connection to Jev. It never prints the key."""

    def __init__(self) -> None:
        key = os.environ.get("TYPESAFE_API_KEY", "")
        if not key:
            raise SystemExit("TYPESAFE_API_KEY is not set. Use uv run --env-file .env.")
        self._headers = {
            "authorization": f"Bearer {key}",
            "content-type": "application/json",
        }
        self._conn = http.client.HTTPSConnection(HOST, timeout=10)

    def _send(self, data: bytes) -> http.client.HTTPResponse:
        self._conn.request("POST", URL_PATH, body=data, headers=self._headers)
        return self._conn.getresponse()

    def ask(self, request: dict[str, Any]) -> dict[str, Any]:
        data = json.dumps(request).encode()
        new_connection = self._conn.sock is None
        start = time.perf_counter()
        try:
            response = self._send(data)
        except (http.client.RemoteDisconnected, BrokenPipeError, ConnectionResetError):
            # The server closed the idle connection: open a new one, once.
            self._conn.close()
            new_connection = True
            response = self._send(data)
        raw = response.read()
        ms = (time.perf_counter() - start) * 1000
        if response.status == 401:
            raise SystemExit("HTTP 401: Jev refused the key. Stopping.")
        try:
            reply: Any = json.loads(raw)
        except ValueError:
            reply = raw.decode(errors="replace")[:500]
        return {
            "status": response.status,
            "ms": round(ms, 1),
            "new_connection": new_connection,
            "retry_after": response.getheader("retry-after"),
            "reply": reply,
        }

    def close(self) -> None:
        self._conn.close()


def check(request: dict[str, Any], result: dict[str, Any]) -> list[str]:
    """Checks a reply the way the real client will. Returns the problems."""
    if result["status"] != 200:
        return [f"http_{result['status']}"]
    reply = result["reply"]
    if not isinstance(reply, dict):
        return ["bad_reply: not JSON"]
    problems = []
    if reply.get("model") != MODEL:
        problems.append(f"model:{str(reply.get('model'))[:40]}")
    answers = reply.get("answers", {})
    for key, question in request["questions"].items():
        answer = answers.get(key)
        if not isinstance(answer, dict):
            problems.append(f"{key}: answer missing")
            continue
        chances = answer.get("probabilities", {})
        if set(chances) != set(question["criteria"]):
            problems.append(f"{key}: option keys differ from the ones asked")
        total = sum(v for v in chances.values() if isinstance(v, (int, float)))
        if abs(total - 1) > 0.02:
            problems.append(f"{key}: chances add up to {total:.3f}")
    return problems


def chances(reply: dict[str, Any], key: str) -> dict[str, float]:
    found: dict[str, float] = reply["answers"][key]["probabilities"]
    return found


def rank_two_stage(reply: dict[str, Any], servers: Servers) -> Ranking:
    """P(server) x P(tool | server), best first; ties keep catalog order."""
    p_server = chances(reply, "server")
    scored = []
    for server in servers:
        p_tool = chances(reply, f"tools_{server['name']}")
        for tool in server["tools"]:
            score = p_server.get(server["name"], 0.0) * p_tool.get(tool["name"], 0.0)
            scored.append((f"{server['name']}__{tool['name']}", score))
    return sorted(scored, key=lambda item: -item[1])


def rank_flat(reply: dict[str, Any], servers: Servers) -> Ranking:
    p_tool = chances(reply, "tools")
    ids = [f"{s['name']}__{t['name']}" for s in servers for t in s["tools"]]
    return sorted(((i, p_tool.get(i, 0.0)) for i in ids), key=lambda item: -item[1])


def rank_of(ranking: Ranking, tool_id: str) -> int | None:
    for place, (candidate, _) in enumerate(ranking, start=1):
        if candidate == tool_id:
            return place
    return None


def save(name: str, data: Any) -> Path:
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / name
    path.write_text(json.dumps(data, indent=4, ensure_ascii=False) + "\n")
    return path

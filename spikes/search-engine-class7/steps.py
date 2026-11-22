"""Class 7 Jev spike, steps 0 to 4. Throwaway code, not merged.

Run from the repo root, one step at a time:

    uv run --no-project --python 3.12 --env-file .env \
        python spikes/search-engine-class7/steps.py <step>

Steps: one, compare, reverse, offtopic. Results go to results/.
"""

import argparse
import json
from typing import Any

from jev_spike import (
    NONE,
    RESULTS,
    Jev,
    Ranking,
    body,
    chances,
    check,
    flat_body,
    load_catalog,
    load_queries,
    rank_flat,
    rank_of,
    rank_two_stage,
    save,
    server_question,
    two_stage_body,
)

OFF_TOPIC = "Book a table for two at an Italian restaurant tonight."


def ask_checked(jev: Jev, request: dict[str, Any]) -> dict[str, Any]:
    result = jev.ask(request)
    result["problems"] = check(request, result)
    result["request"] = request
    if result["problems"]:
        print(f"  problem: {', '.join(result['problems'])}")
        if result["status"] != 200:
            print(f"  reply: {str(result['reply'])[:300]}")
    return result


def top(ranking: Ranking) -> str:
    return f"{ranking[0][0]} ({ranking[0][1]:.3f})"


def step_one(jev: Jev) -> None:
    servers = load_catalog()
    query = load_queries()[0]
    request = body(query["query"], {"server": server_question(servers)})
    result = ask_checked(jev, request)
    save("step0-one.json", {"query": query, **result})
    print(f"Query {query['id']}: {query['query']}")
    print(f"HTTP {result['status']} in {result['ms']} ms")
    if result["problems"]:
        return
    reply = result["reply"]
    print(f"model: {reply['model']}, usage: {reply.get('usage')}")
    print(f"choice: {reply['answers']['server'].get('choice')}")
    for option, chance in sorted(chances(reply, "server").items(), key=lambda i: -i[1]):
        print(f"  {option:<15} {chance:.3f}")
    print("Reply checks: OK")


def step_compare(jev: Jev) -> None:
    servers = load_catalog()
    rows = []
    for query in load_queries():
        row: dict[str, Any] = {"query": query}
        for kind, request in (
            ("two_stage", two_stage_body(query["query"], servers)),
            ("flat", flat_body(query["query"], servers)),
        ):
            result = ask_checked(jev, request)
            if not result["problems"]:
                rank = rank_two_stage if kind == "two_stage" else rank_flat
                ranking = rank(result["reply"], servers)
                result["ranking"] = ranking[:5]
                result["rank_of_expected"] = rank_of(ranking, query["expected"])
            row[kind] = result
        if query["id"] == "q01":
            save("q01-two-stage-request.json", row["two_stage"]["request"])
        rows.append(row)
    save("step2-compare.json", rows)
    print(f"{'id':<4} {'expected':<28} {'two-stage top (rank)':<36} flat top (rank)")
    wins = {"two_stage": 0, "flat": 0}
    for row in rows:
        cells = []
        for kind in ("two_stage", "flat"):
            result = row[kind]
            if result["problems"]:
                cells.append("error")
                continue
            place = result["rank_of_expected"]
            wins[kind] += place == 1
            cells.append(f"{result['ranking'][0][0]} ({place})")
        query = row["query"]
        print(f"{query['id']:<4} {query['expected']:<28} {cells[0]:<36} {cells[1]}")
    print(f"Top-1 right: two-stage {wins['two_stage']}/10, flat {wins['flat']}/10")
    for kind in ("two_stage", "flat"):
        times = [r[kind]["ms"] for r in rows]
        print(f"{kind} mean time: {sum(times) / len(times):.0f} ms")


def step_reverse(jev: Jev) -> None:
    path = RESULTS / "step2-compare.json"
    if not path.exists():
        raise SystemExit("Run the compare step first.")
    normal = {
        row["query"]["id"]: row["two_stage"] for row in json.loads(path.read_text())
    }
    servers = load_catalog()
    rows, changed = [], 0
    print(f"{'id':<4} {'normal top':<38} {'reversed top':<38} expected score")
    for query in load_queries():
        result = ask_checked(jev, two_stage_body(query["query"], servers, reverse=True))
        before = normal[query["id"]]
        if result["problems"] or before["problems"]:
            print(f"{query['id']:<4} error")
            rows.append({"query": query, "reversed": result})
            continue
        ranking = rank_two_stage(result["reply"], servers)
        old = rank_two_stage(before["reply"], servers)
        result["ranking"] = ranking[:5]
        old_score = dict(old)[query["expected"]]
        new_score = dict(ranking)[query["expected"]]
        changed += ranking[0][0] != old[0][0]
        rows.append(
            {"query": query, "reversed": result, "changed": ranking[0][0] != old[0][0]}
        )
        scores = f"{old_score:.3f} -> {new_score:.3f}"
        print(f"{query['id']:<4} {top(old):<38} {top(ranking):<38} {scores}")
    save("step3-reverse.json", rows)
    print(f"Top tool changed for {changed} of 10 queries.")


def step_offtopic(jev: Jev) -> None:
    servers = load_catalog()
    result = ask_checked(jev, two_stage_body(OFF_TOPIC, servers))
    save("step4-offtopic.json", {"query": OFF_TOPIC, **result})
    print(f"Query: {OFF_TOPIC}")
    if result["problems"]:
        return
    reply = result["reply"]
    print("Server question:")
    for option, chance in sorted(chances(reply, "server").items(), key=lambda i: -i[1]):
        print(f"  {option:<15} {chance:.3f}")
    for server in servers:
        key = f"tools_{server['name']}"
        print(f"{key}: {NONE} {chances(reply, key)[NONE]:.3f}")
    ranking = rank_two_stage(reply, servers)
    kept = [item for item in ranking if item[1] >= 0.01]
    print(f"Best tool score: {top(ranking)}")
    print(f"Tools at or above 0.01: {len(kept)}")


STEPS = {
    "one": step_one,
    "compare": step_compare,
    "reverse": step_reverse,
    "offtopic": step_offtopic,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=list(STEPS))
    step = STEPS[parser.parse_args().step]
    jev = Jev()
    try:
        step(jev)
    finally:
        jev.close()


if __name__ == "__main__":
    main()

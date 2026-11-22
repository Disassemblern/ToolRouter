"""Class 8 Jev spike, step 5: twenty requests in a row. Throwaway code.

Sends the q01 two-stage request that the class 7 compare step saved,
20 times on one kept-open connection. Prints p50 and p95 latency, and
the top tool of every reply, to see whether Jev answers the same way.

Run from the repo root:

    uv run --no-project --python 3.12 --env-file .env \
        python spikes/search-engine-class8/latency.py
"""

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CLASS7 = HERE.parent / "search-engine-class7"
sys.path.insert(0, str(CLASS7))

from jev_spike import Jev, check, load_catalog, rank_two_stage

REQUEST = CLASS7 / "results" / "q01-two-stage-request.json"
RESULTS = HERE / "results"
RUNS = 20


def percentile(values: list[float], share: float) -> float:
    """Linear interpolation between the two closest ranks."""
    ordered = sorted(values)
    place = (len(ordered) - 1) * share
    low = int(place)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (place - low)


def spread(values: list[float]) -> dict[str, float]:
    return {
        "p50": round(percentile(values, 0.50), 1),
        "p95": round(percentile(values, 0.95), 1),
        "min": min(values),
        "max": max(values),
    }


def one_run(jev: Jev, request: dict[str, Any], number: int) -> dict[str, Any]:
    result = jev.ask(request)
    run: dict[str, Any] = {
        "run": number,
        "ms": result["ms"],
        "status": result["status"],
        "new_connection": result["new_connection"],
        "retry_after": result["retry_after"],
        "problems": check(request, result),
    }
    if run["problems"]:
        run["reply"] = result["reply"]
        return run
    reply = result["reply"]
    ranking = rank_two_stage(reply, load_catalog())
    run["top"] = ranking[0][0]
    run["top_score"] = round(ranking[0][1], 4)
    run["input_tokens"] = reply["usage"]["input_tokens"]
    run["answers"] = reply["answers"]
    return run


def main() -> None:
    if not REQUEST.exists():
        raise SystemExit("Run the class 7 compare step first.")
    request = json.loads(REQUEST.read_text())
    jev = Jev()
    runs = []
    try:
        for number in range(1, RUNS + 1):
            run = one_run(jev, request, number)
            runs.append(run)
            new = " (new connection)" if run["new_connection"] else ""
            what = ", ".join(run["problems"]) or f"{run['top']} {run['top_score']:.3f}"
            print(
                f"{number:>2}  {run['ms']:>7.1f} ms  HTTP {run['status']}  {what}{new}"
            )
    finally:
        jev.close()

    times = [run["ms"] for run in runs]
    warm = [run["ms"] for run in runs if not run["new_connection"]]
    answers = {
        (run.get("top"), run.get("top_score")) for run in runs if not run["problems"]
    }
    summary = {
        "all_runs": spread(times),
        "warm_connection_runs": spread(warm) if warm else None,
        "new_connection_ms": [run["ms"] for run in runs if run["new_connection"]],
        "failed_runs": sum(bool(run["problems"]) for run in runs),
        "http_429": sum(run["status"] == 429 for run in runs),
        "distinct_top_answers": sorted(answers, key=str),
    }
    RESULTS.mkdir(exist_ok=True)
    out = {"request_file": str(REQUEST.relative_to(HERE.parent.parent)), "runs": runs}
    out["summary"] = summary
    (RESULTS / "step5-latency.json").write_text(json.dumps(out, indent=4) + "\n")

    print(f"All {len(times)} runs: {summary['all_runs']}")
    print(f"Warm connection ({len(warm)} runs): {summary['warm_connection_runs']}")
    print(f"New connection: {summary['new_connection_ms']} ms")
    print(f"Failed runs: {summary['failed_runs']}, HTTP 429: {summary['http_429']}")
    print(f"Distinct (top tool, score) answers: {summary['distinct_top_answers']}")


if __name__ == "__main__":
    main()

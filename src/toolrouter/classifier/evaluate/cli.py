"""`toolrouter classifier eval`: measure recall offline, with no LLM."""

from __future__ import annotations

import argparse
import dataclasses
import json
from pathlib import Path
from typing import Any

import anyio

from toolrouter.classifier import create_classifier
from toolrouter.classifier.evaluate.run import Report, Summary, evaluate
from toolrouter.shared.catalog import load_catalog
from toolrouter.shared.tasks import load_tasks

_TUNING_DIGITS = "147"


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the `classifier eval` sub-command. The handler returns an exit code."""
    classifier = commands.add_parser("classifier", help="the search engine")
    sub = classifier.add_subparsers(dest="classifier_command", required=True)
    parser = sub.add_parser("eval", help="measure recall offline")
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--tasks", required=True, type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--classifier", choices=("jev", "keyword"), default="jev")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--context", choices=("on", "off", "both"), default="on")
    parser.add_argument("--tuning-only", action="store_true", dest="tuning_only")
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--out", type=Path)
    parser.set_defaults(handler=_handle_eval)


def _handle_eval(args: argparse.Namespace) -> int:
    catalog = load_catalog(args.catalog)
    tasks = load_tasks(args.tasks)
    if args.tuning_only:
        tasks = tuple(task for task in tasks if task.id[-1] in _TUNING_DIGITS)
    environment = _read_context(args.config)
    reports = anyio.run(_run_all, args, catalog, tasks, environment)
    for report in reports:
        _print_report(report, args.k)
    if len(reports) == 2:
        _print_difference(reports[0], reports[1])
    if args.out is not None:
        _write_json(args.out, args, reports)
    return 0


async def _run_all(args: argparse.Namespace, catalog: Any, tasks: Any, environment: str) -> list[Report]:
    classifier = create_classifier(args.classifier)
    try:
        contexts = ["on", "off"] if args.context == "both" else [args.context]
        return [
            await evaluate(classifier, catalog, tasks, args.k, context, environment, args.concurrency)
            for context in contexts
        ]
    finally:
        await classifier.aclose()


def _read_context(config: Path | None) -> str:
    if config is None:
        return ""
    data = json.loads(config.read_text(encoding="utf-8"))
    return str(data.get("context", ""))


def _print_report(report: Report, k: int) -> None:
    print(f"== context {report.context} ==")
    print(_summary_line("overall", report.overall, k))
    print("by category:")
    for name, summary in report.by_category.items():
        print("  " + _summary_line(name, summary, k))
    print("by difficulty:")
    for name, summary in report.by_difficulty.items():
        print("  " + _summary_line(name, summary, k))
    if report.misses:
        print("misses:")
        for miss in report.misses:
            print(f"  {miss.id}: expected {list(miss.expected)}, top {list(miss.top)}")
    else:
        print("no misses")


def _summary_line(name: str, summary: Summary, k: int) -> str:
    return (
        f"{name}: {summary.tasks} tasks, r@1 {summary.recall1:.0%}, r@3 {summary.recall3:.0%}, "
        f"r@{k} {summary.recallk:.0%}, MRR {summary.mrr:.2f}, "
        f"p50 {summary.p50_ms:.0f}ms, p95 {summary.p95_ms:.0f}ms, "
        f"tokens {summary.mean_tokens:.0f}, errors {summary.errors}"
    )


def _print_difference(on: Report, off: Report) -> None:
    print("== context adds (on - off), recall@k by difficulty ==")
    for name, summary in on.by_difficulty.items():
        delta = summary.recallk - off.by_difficulty[name].recallk
        print(f"  {name}: {delta:+.0%}")


def _write_json(out: Path, args: argparse.Namespace, reports: list[Report]) -> None:
    payload = {
        "classifier": args.classifier,
        "k": args.k,
        "context": args.context,
        "runs": [dataclasses.asdict(report) for report in reports],
    }
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

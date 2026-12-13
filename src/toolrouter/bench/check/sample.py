"""tasks/review-sample.md: every fifth task by sorted id, as a checklist for the second reader."""

from collections.abc import Sequence

from toolrouter.bench.check.rules import percent
from toolrouter.shared.tasks import BenchTask


def pick(tasks: Sequence[BenchTask]) -> tuple[BenchTask, ...]:
    """Every fifth task by sorted id, starting with the first, so never less than 20%."""
    return tuple(sorted(tasks, key=lambda task: task.id)[::5])


def review_sample(tasks: Sequence[BenchTask], source: str) -> str:
    """The checklist as Markdown, with room for the reader's answer under every task."""
    picked = pick(tasks)
    share = percent(len(picked), len(tasks))
    lines = [
        "# Review sample",
        "",
        f"Every fifth task of `{source}` by sorted id: {len(picked)} of {len(tasks)} tasks ({share}).",
        "",
        "For each task, check that the prompt reads like a real request and names no tool, that a confusable",
        "task's situation makes the right tool clear, and that the expected tools are right, best first.",
        "Tick one box. If something is wrong, write what in the notes.",
    ]
    for task in picked:
        lines += [
            "",
            f"## {task.id}",
            "",
            f"- Difficulty: {task.difficulty}",
            f"- Situation: {task.situation or '(none)'}",
            f"- Prompt: {task.prompt}",
            f"- Expected: {', '.join(f'`{tool_id}`' for tool_id in task.expected)}",
            "- [ ] Looks right",
            "- [ ] Needs a change",
            "- Notes:",
        ]
    return "\n".join(lines) + "\n"

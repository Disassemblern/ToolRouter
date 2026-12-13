from toolrouter.bench.check.helpers_test import task
from toolrouter.bench.check.sample import pick, review_sample


def test_pick_takes_every_fifth_task_by_sorted_id() -> None:
    tasks = [task(id=f"git-{number:03d}") for number in range(12, 0, -1)]
    assert [item.id for item in pick(tasks)] == ["git-001", "git-006", "git-011"]


def test_pick_never_takes_less_than_a_fifth() -> None:
    for count in range(1, 31):
        tasks = [task(id=f"git-{number:03d}") for number in range(count)]
        assert len(pick(tasks)) * 5 >= count


def test_the_review_sample_is_a_checklist() -> None:
    tasks = [
        task(id="git-002", situation="", prompt="Which files did I change?"),
        task(id="git-001", difficulty="confusable", expected=("git__git_log", "github__list_commits")),
    ]
    assert review_sample(tasks, "tasks/tasks.jsonl") == "\n".join(
        [
            "# Review sample",
            "",
            "Every fifth task of `tasks/tasks.jsonl` by sorted id: 1 of 2 tasks (50%).",
            "",
            "For each task, check that the prompt reads like a real request and names no tool, that a confusable",
            "task's situation makes the right tool clear, and that the expected tools are right, best first.",
            "Tick one box. If something is wrong, write what in the notes.",
            "",
            "## git-001",
            "",
            "- Difficulty: confusable",
            "- Situation: The user is about to push their work.",
            "- Prompt: Show me what I committed this morning.",
            "- Expected: `git__git_log`, `github__list_commits`",
            "- [ ] Looks right",
            "- [ ] Needs a change",
            "- Notes:",
            "",
        ]
    )


def test_a_task_without_a_situation_says_so() -> None:
    text = review_sample([task(situation="")], "tasks.jsonl")
    assert "- Situation: (none)\n" in text


def test_the_review_sample_of_nothing() -> None:
    assert "0 of 0 tasks (0%)." in review_sample([], "tasks/tasks.jsonl")

# Writing benchmark tasks

The tasks live in `tasks/tasks.jsonl`, one JSON object per line. Write them by hand. Never let an LLM write them.

```json
{
    "id": "git-001",
    "prompt": "Show me the last five commits.",
    "expected": ["git__git_log"],
    "category": "git",
    "difficulty": "confusable",
    "situation": "The user is about to push their local changes and wants to check what they committed since this morning."
}
```

In the file, each task is on one line.

## Rules

- **Write like a user.** A real request in plain English, with every value the tool needs: repo names, file paths, table names, channel names, dates. Only sandbox targets (see below).
- **Never name the tool**, and never copy words from its description. "Create issue" in a prompt for `github__create_issue` makes the task too easy.
- **One tool call starts the task.** No "and then". A task can need more steps later, but the first call must be clear.
- **`expected`** lists every tool a careful person would accept, best first. If more than three would do, the task is vague: rewrite it.
- **`situation`** is one to three sentences, at most 400 characters: what the user is working on and why, as a real conversation would have it before this request. It never names the tool and never copies words from its description.
- **`confusable` tasks** need a situation, and the situation is what makes the right tool clear. The prompt alone may stay ambiguous, as real requests often are.
- **Easy tasks** get a short situation too, so we can measure what context adds. At most half of them may have none.
- **`category`** is the server the task is about. The id is `<category>-NNN`, for example `github-007`.
- **`difficulty`** is `confusable` when a tool of another server looks right too. Otherwise it is `easy`.

## Confusable pairs

| Pair                      | Example of the line between them                            |
| ------------------------- | ----------------------------------------------------------- |
| `git` and `github`        | history of the local sandbox repo, or commits on github.com |
| `git` and `filesystem`    | a file as it was in a commit, or the file on disk now       |
| `fetch` and `playwright`  | the text of a page, or clicking and filling a form on it    |
| `memory` and `filesystem` | remember a fact about a person, or write a note into a file |
| `postgres` and `sqlite`   | the shop database, or the library database                  |
| `github` and `slack`      | open an issue for the team, or tell the team in a channel   |

## Amounts

- At least 100 tasks; aim for 120.
- At least 8 per server in catalog L.
- At least 30% `confusable`.
- At least 30 whose first expected tool is in catalog S, so size S has enough runs. S has filesystem, git, memory, time and fetch. M adds github and postgres. L adds playwright, sqlite, slack and everything.
- A mix of reading, searching, and creating or changing things.

## Check your tasks

```bash
uv run toolrouter tasks check --tasks tasks/tasks.jsonl --catalog env/catalogs/catalog.L.json
```

It fails (exit code 1) when the file does not load, an id is used twice, an id does not look like `<category>-NNN`, the category or an expected tool is not in the catalog, the prompt is not 15 to 400 characters long, the situation is longer than 400 characters or missing in a confusable task, or the prompt or the situation names an expected tool. It warns about the amounts above. It also prints the tasks per category and difficulty, and how many tasks can run at each size. If `catalog.S.json` and `catalog.M.json` are next to the catalog, it counts those sizes too.

Add `--sample` to write `tasks/review-sample.md`: every fifth task by sorted id, as a checklist for the second reader. It is only written when there are no errors.

## What the sandbox holds

`uv run toolrouter env sandbox` builds `env/sandbox/` from `env/seed/`. Look around in it before you write tasks for the local servers.

- `files/`: notes, reports, lists, recipes, travel plans, a log and a settings file of a small stationery shop's web team.
- `repo/`: the git repo of the shop's website. `main` has 11 commits and the release 1.0.0. `feature/contact-form` adds a contact page in 4 commits of its own and is not merged. On `main`, `CHANGELOG.md` has a staged change, `index.html` a change that is not staged, and `todo.md` is not tracked.
- `library.db`: an SQLite library with `books`, `members` and `loans`. Loans with no `returned` date are still out.
- `memory.jsonl`: the memory server's knowledge graph, made when the server first saves something. `env sandbox` deletes it, so the graph starts empty.

Outside `env/sandbox/`:

- The Postgres `shop` database, from `env/seed/postgres.sql`: the online shop's `customers` (10), `products` (12) and `orders` (28), from January to March 2026. Prices are in Turkish lira. The pencil case is out of stock.
- The GitHub organization and the Slack workspace: see "Sandbox accounts" in `env/SERVERS.md`.
- Each config's `context` in `env/servers.*.json`: the facts every mode gets. Read it, so that your situations do not repeat it.

# Servers

The pinned MCP servers of the benchmark. `env/servers.{S,M,L}.json` start them, and the snapshots in `env/catalogs/` are dumped from them. Change a version only on purpose: dump the snapshots again, and tell Berken and Elif.

**Status: draft.** The versions and digests are checked against their registries. The tool counts come from each version's own docs. No server has been started from these configs yet, so the first `catalog dump` must confirm that each one starts in under 30 s and that the counts are right. Fill in the columns marked "snapshot" after it.

## The list

Every server was picked by the rules in TASK-qa: maintained in 2026, started with `docker run`, `npx` or `uvx` without a paid account, quick to start, and with tool names that pass the id rule.

| Server       | Package or image                                                             | Version and digest                                                                                        | Tools (docs)      | Needs                                            | Why this one                                                                                                                               |
| ------------ | ---------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- | ----------------- | ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `filesystem` | npm `@modelcontextprotocol/server-filesystem`                                | `2.4.3`, released 2026-12-11                                                                              | 16, 15 used       | Node, `TOOLROUTER_SANDBOX`                       | Reference server. Allowed to touch only `env/sandbox/files`.                                                                               |
| `git`        | PyPI `mcp-server-git`                                                        | `2026.12.11`, released 2026-12-11                                                                         | 14                | uv, `TOOLROUTER_SANDBOX`                         | Reference server. `--repository` keeps every call inside `env/sandbox/repo`.                                                               |
| `memory`     | npm `@modelcontextprotocol/server-memory`                                    | `2.2.3`, released 2026-12-05                                                                              | 9                 | Node, `TOOLROUTER_SANDBOX`                       | Reference server. Its graph is the file `env/sandbox/memory.jsonl`, so `toolrouter env sandbox` empties it.                                |
| `time`       | PyPI `mcp-server-time`                                                       | `2026.12.5`, released 2026-12-05                                                                          | 3                 | uv                                               | Reference server. The local zone is fixed to `Europe/Istanbul`, so every machine gives the same answers.                                   |
| `fetch`      | PyPI `mcp-server-fetch`                                                      | `2026.12.11`, released 2026-12-11                                                                         | 1                 | uv, internet                                     | Reference server. It refuses private and local addresses by default.                                                                       |
| `github`     | image `ghcr.io/github/github-mcp-server`                                     | `v2.3.0`, released 2026-11-24, `sha256:f8ee4dedc7d5c8cb32854ab91cc92a31c55a8a5510708cf8742e9f9427588ca6`  | M 45, L 52        | Docker, `GITHUB_TOKEN`                           | GitHub's own server. `GITHUB_TOOLSETS` sets its size.                                                                                      |
| `postgres`   | npm `@toolbox-sdk/server` (MCP Toolbox for Databases, `--prebuilt postgres`) | `1.20.0`, released 2026-12-11                                                                             | 29, 8 used        | Node, `POSTGRES_PASSWORD`, the compose container | Google's MCP Toolbox, with a release almost every week. The reference Postgres server is archived.                                         |
| `playwright` | image `mcr.microsoft.com/playwright/mcp`                                     | `v0.0.87`, released 2026-12-10, `sha256:34a09f5634672531a7955a6a9ae5a4934aa014ec7afc91606c91a8c060d30c14` | 25, 24 used       | Docker                                           | Microsoft's server. The image brings its own headless Chromium, so nobody installs a browser.                                              |
| `sqlite`     | npm `@toolbox-sdk/server` (`--prebuilt sqlite`)                              | `1.20.0`, released 2026-12-11                                                                             | 2                 | Node, `TOOLROUTER_SANDBOX`                       | The same maintained package as `postgres`. It reads the file's path from an environment variable. The reference SQLite server is archived. |
| `slack`      | image `ghcr.io/korotovsky/slack-mcp-server`                                  | `v1.3.0`, released 2026-05-14, `sha256:35cbc988d9282409e27b755957e48a6096fcf037dee72118e97177fe38b1a1b3`  | 18, 7 used        | Docker, `SLACK_BOT_TOKEN`                        | The most used Slack server, and it works with a bot token. Its last release is 7 months old: see [open points](#open-points).              |
| `everything` | npm `@modelcontextprotocol/server-everything`                                | `2.4.1`, released 2026-12-05                                                                              | about 25, 24 used | Node                                             | Reference test server, there as a distractor.                                                                                              |

The Postgres container comes from `env/compose.yaml`: image `postgres:18.7-alpine3.25`, `sha256:160c9d77c84f677c94b26bd4756374f9e5a482a2d225b727776e4d8ad864bf58`.

Every digest is a multi-platform index, so the same pin works on Intel and ARM machines.

## Sizes

| Size | Servers                                                                                  | Tools (docs) | Tools (snapshot) | With `readOnlyHint` (snapshot) |
| ---- | ---------------------------------------------------------------------------------------- | ------------ | ---------------- | ------------------------------ |
| S    | filesystem, git, memory, time, fetch                                                     | 42           |                  |                                |
| M    | S + github (default toolsets), postgres                                                  | 93           |                  |                                |
| L    | M + playwright, sqlite, slack, everything, and GitHub's labels, actions and git toolsets | 157          |                  |                                |

L has 11 servers, so it meets G4.2 (at least 10 servers and 100 tools). Its baseline prompt must stay under 30,000 tokens: check it with `toolrouter measure prompt-size --size L` once Elif's command exists. GitHub's tools have long descriptions, so L may be over. Then remove GitHub's extra L toolsets first, then trim `everything` (TASK-qa, Risks).

Per server, the `readOnlyHint` count answers open item 7 for Berken. Count the tools whose `read_only` is not `null` in each snapshot.

## Disabled tools

`disabledTools` in the configs leaves these out of the catalog. The gateway logs a warning for a name the server does not have. Remove those names after the first dump.

| Server       | Tools                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | Why                                                                                                                       |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `filesystem` | `read_file`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | An old name for `read_text_file`. Two tools that do the same thing would make tasks ambiguous.                            |
| `github`     | `delete_repository`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | Deletes a whole sandbox repo. That cannot be undone.                                                                      |
| `github`     | `ui_get`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | Serves data for GitHub's own app views, not for tasks. Its two-word description only adds noise to the search.            |
| `postgres`   | `list_active_queries`, `list_available_extensions`, `list_installed_extensions`, `long_running_transactions`, `list_locks`, `replication_stats`, `list_autovacuum_configurations`, `list_memory_configurations`, `list_top_bloated_tables`, `list_replication_slots`, `list_invalid_indexes`, `list_triggers`, `list_sequences`, `list_query_stats`, `get_column_cardinality`, `list_publication_tables`, `list_tablespaces`, `list_pg_settings`, `list_database_stats`, `list_roles`, `list_stored_procedure` | Database admin tools. The small shop database has nothing for them to show, and they would push M over its target size.   |
| `playwright` | `browser_run_code_unsafe`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Runs any code the model writes inside the server.                                                                         |
| `slack`      | `conversations_search_messages`, `conversations_unreads`, `conversations_mark`, `saved_list`, `saved_update`, `saved_clear_completed`                                                                                                                                                                                                                                                                                                                                                                          | Search, unread counts and saved items need a user token. The sandbox uses a bot token, so these would fail on every call. |
| `slack`      | `usergroups_list`, `usergroups_me`, `usergroups_create`, `usergroups_update`, `usergroups_users_update`                                                                                                                                                                                                                                                                                                                                                                                                        | User groups are a paid Slack feature. The free sandbox workspace has none.                                                |
| `everything` | `get-env`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Lists the environment of the server's process, which shows paths and names from the user's machine.                       |

`merge_pull_request` and `delete_file` stay on GitHub. Their changes can be undone with git, and they give the tasks real write actions.

## Settings

- **filesystem, git, memory, sqlite:** they reach the sandbox through `${TOOLROUTER_SANDBOX}`. filesystem and git get it in `args`, which the gateway does not expand yet: see [open points](#open-points).
- **github:** `GITHUB_TOOLSETS` is `default` in M (context, repos, issues, pull_requests, users) and `default,labels,actions,git` in L.
- **postgres:** connects to the compose container at `127.0.0.1:55432`, database and user `shop`, password `POSTGRES_PASSWORD` from `.env`.
- **slack:** posting (`SLACK_MCP_ADD_MESSAGE_TOOL`) and reactions (`SLACK_MCP_REACTION_TOOL`) are on for every channel the bot is in.
- **playwright:** headless Chromium inside the container. It reaches the internet, but not services on the host.

## Starting the environment

Until `SETUP.md` exists, from the repo root:

1. `uv run toolrouter env sandbox`, then set `TOOLROUTER_SANDBOX` in `.env` to the path it prints.
2. Set `POSTGRES_PASSWORD` in `.env` to any value, then `docker compose --env-file .env -f env/compose.yaml up -d`.
3. Make the snapshot folder once with `mkdir env/catalogs`, because `catalog dump` does not create it.
4. For each size: `uv run --env-file .env toolrouter catalog dump --config env/servers.S.json --out env/catalogs/catalog.S.json`.
5. Run `uv run --env-file .env pytest -m e2e --no-cov tests/e2e/catalog_test.py`, then tell Berken and Elif that the snapshots changed.

The first start downloads every package and image, so it takes a few minutes. The time that matters is the second start.

## Sandbox accounts

What the sandbox accounts should hold, so that the tasks and the context match. I make them with the PM, who is a co-owner:

- **GitHub organization `toolrouter-sandbox`:**
    - `web`: the website from `env/sandbox/repo`, with `main` pushed only up to the commit "Add package.json". The local repo then has two commits of `main` and the `feature/contact-form` branch that GitHub does not have, as the context says. Add a few issues, for example one about the footer showing 2025, the labels `bug`, `feature` and `docs`, and one open pull request.
    - `api` and `docs`: a README and one or two issues each.
    - The token: fine-grained, only for this organization, with read and write on contents, issues and pull requests, and read on actions and metadata.
- **Slack workspace `toolrouter-sandbox`:** `#general`, `#dev` and `#random`, with a few messages each. The bot needs the scopes `channels:read`, `channels:history`, `chat:write`, `reactions:write` and `users:read`, and must be invited to all three channels.

## Open points

1. **`${...}` in `args`.** TASK-qa says to use `${TOOLROUTER_SANDBOX}` in the configs. But PROJECT.md and the gateway replace `${NAME}` only in `env` and `url`. filesystem and git take the sandbox path as an argument, so they do not start until the gateway expands `args` too. That is a small change for Buğra, plus a line in PROJECT.md for the PM.
2. **Environment variables.** The postgres server takes the password on its own, not as a URL, so `.env` has `POSTGRES_PASSWORD` instead of `POSTGRES_URL`. The slack server does not use `SLACK_TEAM_ID`. `.env.example` is updated. PROJECT.md's table needs the PM.
3. **Slack's release is 7 months old,** and the rule asks for one in the last 6. No other Slack server meets the other rules. The old reference server is deprecated. `@zencoderai/slack-mcp-server` was last released in July 2025. Slack's own server is remote and needs a user's OAuth sign-in. The bot-token servers released since then come only as binaries, without Docker, npx or uvx. The PM decides.
4. **The counts are from the docs.** `everything` is counted from its current docs, not from version 2.4.1's. The first dump gives the real numbers.

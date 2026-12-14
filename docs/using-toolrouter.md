# Using ToolRouter

## Connect Claude Desktop or Cursor

In a checkout with the team CLI, classifier and server configs, run `uv sync` and set the variables required by the config in the repo's `.env`. The default classifier, Jev, needs `TYPESAFE_API_KEY`. To select the offline classifier, add `"--classifier", "keyword"` to the arguments.

Paste this entry into `claude_desktop_config.json` or `.cursor/mcp.json`. Replace the path with the absolute path of your checkout. Restart the client after saving.

```json
{
    "mcpServers": {
        "toolrouter": {
            "command": "uv",
            "args": [
                "--directory",
                "<absolute path of the repo>",
                "run",
                "--env-file",
                ".env",
                "toolrouter",
                "serve",
                "--config",
                "env/servers.L.json"
            ]
        }
    }
}
```

To use your own upstream servers, copy their `mcpServers` entries into a separate JSON file under `env/`, give each server a short `description`, and pass that file to `--config`. Only include upstream servers in that file. Keep credentials in the environment.

## Try it in MCP Inspector

```sh
uv run --env-file .env toolrouter serve --config env/servers.L.json --transport http --port 8765
```

In MCP Inspector choose **Streamable HTTP**, connect to `http://127.0.0.1:8765/mcp`, and list tools. In router mode you will see `search_tools` and `call_tool`.

1. Open `search_tools`. For a read-only demo, enter the query “List open issues in the GitHub repo toolrouter-sandbox/web”, goal “Review the sandbox backlog”, reason “I need the current issue list”, and expected “A list of open issues, read only”.
2. Copy the returned tool name and inspect its input schema. Call `call_tool` with that exact name and the arguments required by the schema. Show the real server's reply.
3. For the baseline, restart with `--mode passthrough`. List tools again to see the individual upstream tools by ID.

Add `--log-file requests.jsonl` to append one JSON record per search or call in the working directory. Search lines include timings and ranking scores. Call lines include the argument names. Use `--no-context` for query-only ranking or `--free-context` for a single background field.

## Check the gateway locally

From the repository root, install the locked dependencies and run the test suite:

```sh
uv sync --locked
uv run pytest
```

With a local server config, use the root CLI:

```sh
uv run toolrouter catalog dump --config settings.json --out catalog.json
uv run toolrouter serve --config settings.json --mode passthrough --transport http
```

The config expands `${NAME}` in stdio arguments, environment values and HTTP URLs. Set `TOOLROUTER_SANDBOX` to an absolute path for configs that use it, or add `--env-file .env` immediately after `uv run`. Router mode needs the classifier package's `create_classifier` factory.

## Gateway test report

- Both passthrough transports listed the reference filesystem server's 15 enabled tools. The stdio client and MCP Inspector over HTTP called the read-only directory permissions tool.
- With a fixed test ranking, router mode returned the filesystem tool from `search_tools` and forwarded `call_tool` to the real server over both transports.
- The gateway suite covers server failure and recovery, request logging, timeouts and tool-list notifications. The notification test searches for a newly published tool before the periodic refresh runs.
- The team classifier, shared package, S/L configs and experiment harness were unavailable on the published branches for this check. The full L experiment and live GitHub classroom demo remain to be verified with the team.

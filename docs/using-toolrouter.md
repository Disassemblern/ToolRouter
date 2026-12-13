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

## Check this gateway branch on its own

The team CLI can register both commands with `toolrouter.gateway.cli.register_commands(subcommands)` and dispatch through `args.func(args)`. Until the team packages are available, the gateway tests use the shared contract fixtures. From the repo root in PowerShell:

```powershell
$env:PYTHONPATH = "src;spikes/gateway-class10/contracts"
uv run --no-project --python 3.12 --with mcp==2.3.0 --with pytest --with coverage python -m coverage run --branch --source=src/toolrouter/gateway -m pytest --import-mode=importlib -o 'python_files=*_test.py' src/toolrouter/gateway
uv run --no-project --python 3.12 --with coverage python -m coverage report --omit='*_test.py' --fail-under=100
```

For a local passthrough session, replace `settings.json` with a config for an installed upstream server:

```powershell
uv run --no-project --python 3.12 --with mcp==2.3.0 python -m toolrouter.gateway serve --config settings.json --mode passthrough --transport http
```

Router mode imports the team's classifier factory. The gateway tests inject a fixed ranking to exercise search and forwarding independently.

## Gateway test report

- Both passthrough transports listed the reference filesystem server's 15 enabled tools. The stdio client and MCP Inspector over HTTP called the read-only directory permissions tool.
- With a fixed test ranking, router mode returned the filesystem tool from `search_tools` and forwarded `call_tool` to the real server over both transports.
- The gateway suite covers server failure and recovery, request logging, timeouts and tool-list notifications. The notification test searches for a newly published tool before the periodic refresh runs.
- The team classifier, shared package, S/L configs and experiment harness were unavailable on the published branches for this check. The full L experiment and live GitHub classroom demo remain to be verified with the team.

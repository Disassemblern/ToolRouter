# Gateway, Classes 9 and 10

The gateway reads server settings, connects to the configured servers, lists all tool pages and builds a catalog. If a server fails, the dump still saves the available tools and exits with code 1.

Run the commands from the repository root:

```sh
uv sync --locked
uv run pytest
uv run toolrouter catalog dump --config servers.json --out catalog.json
```

Replace `servers.json` with the path to your config. The Class 10 filesystem test listed 15 tools after disabling `write_file`. See [Using ToolRouter](../../docs/using-toolrouter.md) for client setup.

# Gateway, Classes 9 and 10

For Class 9, I reviewed the shared contracts in PROJECT.md and used the
planned folders for configuration, the catalog, and server connections.
The shared package, root CLI, and `env/servers.S.json` were missing from
the available GitHub branches when I started. The example below uses temporary
contract files for local testing. Gateway code imports the shared package
through its planned path.

For Class 10, the gateway reads the settings, connects to the configured
servers, lists all tool pages, and builds the catalog. The catalog dump keeps
working when one server fails. It saves the available tools and exits with
code 1 if any server failed.

## Run locally

From the repository root in PowerShell, with Python 3.12 and uv:

```powershell
$env:PYTHONPATH = "src;spikes/gateway-class10/contracts"
uv run --no-project --python 3.12 --with mcp==2.3.0 --with pytest --with coverage python -m coverage run --branch --source=src/toolrouter/gateway -m pytest --import-mode=importlib -o 'python_files=*_test.py' src/toolrouter/gateway
uv run --no-project --python 3.12 --with coverage python -m coverage report --omit='*_test.py' --fail-under=100
```

With a settings file, run the catalog dump directly:

```powershell
uv run --no-project --python 3.12 --with mcp==2.3.0 python -m toolrouter.gateway catalog dump --config servers.json --out catalog.json
```

I tested this command with the reference filesystem MCP server. The catalog
contained 15 tools after disabling `write_file`. The real S configuration
and the root command can be checked once the team setup lands. The root
CLI can register the gateway command with `add_catalog_command(subcommands)`
and dispatch it through `args.func(args)`. Once `shared/` lands, run the checks
using the team's package and remove the temporary contracts from `PYTHONPATH`.

For the current `serve` command and team CLI registration, see [Using ToolRouter](../../docs/using-toolrouter.md).

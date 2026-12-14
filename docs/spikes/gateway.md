# Gateway Spike Notes

## Class 6: First MCP Tests

I used Python 3.12 and the MCP Python SDK (version 2.3.0).

1. I made a small server with one tool called `hello`. The client found and
   called the tool in the same Python process and then in a separate process
   using stdio. Both calls returned `Hello, ToolRouter!`.
2. I started the MCP filesystem server (version 2.2.0) with npx and gave it
   access to the test folder. The client listed 16 tools. I called
   `list_directory` and got `[FILE] example.txt`.

### How to run it

Open `spikes/gateway-class6` and install the dependency with
`python -m pip install -r requirements.txt` in a Python 3.12 environment.
Run `python check.py` for the small server. To also run the filesystem test,
use Node.js 24 or later and run `python check.py "path/to/npx-cli.js"`.
The script `npx-cli.js` is in npm's `bin` folder.

## Class 7: SDK Checks

I used MCP Python SDK 2.3.0. The small tests are in `spikes/gateway-class7`.

### 3. Low-level server

The handlers are `on_list_tools` and `on_call_tool`, passed to `Server(...)`.
They receive `ctx` and `params`. The list handler returns `ListToolsResult`.
The call handler returns `CallToolResult` with `content` for text and
`structured_content` for data. Tool errors use `is_error=True`.

For stdio, use `stdio_server()` and `server.run(...)`. For HTTP, create
`app = server.streamable_http_app()` and start it with:

```sh
python -m uvicorn server:app --host 127.0.0.1 --port 8765
```

### 4. Tool-list changes

Older servers send `ToolListChangedNotification` with the method
`notifications/tools/list_changed`. We receive it through
`Client(..., message_handler=handler)`. The handler also receives connection
exceptions and should re-raise them. The SDK logs these exceptions internally,
so the gateway must also track connection failures.

Modern servers use `client.listen(tools_list_changed=True)`. The event is
`ToolsListChanged`. Older connections raise `ListenNotSupportedError` when
entering this subscription. Both classes are in `mcp.client.subscriptions`.

### 5. Pagination

Call `client.list_tools(cursor=cursor)`, starting with `cursor=None`.
Collect `result.tools`, then send back `result.next_cursor` for the next page.
Stop when `next_cursor` is `None`.

### Tests

From `spikes/gateway-class7`, run `python check.py` in the Python 3.12 environment
from Class 6. It checks two tool-list pages, text and structured results, tool
errors, stdio, and both notification paths. These checks passed.

For HTTP, start the server with the command above in a second terminal, then run:

```sh
python check.py http://127.0.0.1:8765/mcp
```

The HTTP check also passed. The script does not start the HTTP server for you.
These are SDK tests, not the full gateway.

The four diagrams are in
[gateway-sequences.md](../diagrams/gateway-sequences.md).

### References

- [Low-level Server](https://py.sdk.modelcontextprotocol.io/advanced/low-level-server/)
- [Subscriptions](https://py.sdk.modelcontextprotocol.io/client/subscriptions/)
- [Pagination](https://py.sdk.modelcontextprotocol.io/advanced/pagination/)

## Class 8: Use a connection from another task

I ran `python spikes/gateway-class8/check.py` with Python 3.12 and MCP SDK
2.3.0. One task opened the Class 6 stdio connection. A second task waited
until it was ready and called `hello`. It received `Hello, ToolRouter!`.
The first task then closed the connection.

The pool can keep a client open in one task while request handling uses it
from another task. The task that opens the client also closes it.

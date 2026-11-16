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

I checked the installed MCP Python SDK 2.3.0 and its official documentation.
The example code is in `spikes/gateway-class7`.

### 3. Low-level server and results

- Import `Server` from `mcp.server`.
- Register handlers with `Server(..., on_list_tools=list_tools,
on_call_tool=call_tool)`. These are constructor arguments, not decorators.
- Each handler receives `ctx` and `params`. Listing returns `ListToolsResult`.
  Calling reads `params.name` and `params.arguments`.
- Return `CallToolResult(content=[TextContent(type="text", text="...")],
structured_content={...})`. Use `is_error=True` for a tool error.
- For stdio, open `stdio_server()`, then call
  `server.run(reader, writer, server.create_initialization_options())`.
- For HTTP, create `app = server.streamable_http_app()` and serve it with
  `python -m uvicorn server:app --host 127.0.0.1 --port 8765`.
  The client connects to `http://127.0.0.1:8765/mcp`.

### 4. Tool-list changes

- Pass an async function to `Client(target, message_handler=handler)`.
  It receives a notification object or an `Exception`.
- Older tool-change notifications have the type `ToolListChangedNotification`
  in `mcp.types`, with method `notifications/tools/list_changed`.
- Modern connections use `async with
client.listen(tools_list_changed=True) as events` and iterate over events.
  The event type is `ToolsListChanged`.
- Import `ToolsListChanged` and `ListenNotSupportedError` from
  `mcp.client.subscriptions`. An older connection raises
  `ListenNotSupportedError` when entering the subscription.
- The gateway's handler should request a refresh on a tool-change notification
  and re-raise received exceptions. The SDK logs handler exceptions internally;
  a gateway must also track connection failures and not rely on the callback
  exception alone to stop its connection task.

### 5. Tool-list pages

Call `await client.list_tools(cursor=cursor)`. The response has `tools` and
`next_cursor`. Start with `cursor=None`, collect the tools, and pass back
`next_cursor` until it is `None`. Do not interpret the cursor value.

### Running the Class 7 checks

Use the Python 3.12 environment from Class 6, or install `requirements.txt` in
a new environment. From `spikes/gateway-class7`, run `python check.py`.
The script checks listing and calling in memory, over stdio, and over local
HTTP. It also checks legacy notifications, the legacy subscription error, and
a modern subscription event. The tool list has two pages.

These are small SDK experiments. They do not implement the gateway or the
Class 8 test of opening a connection in one task and calling from another.
The four planned gateway sequences are in
[gateway-sequences.md](../diagrams/gateway-sequences.md). They are ready for PM
review; no message has been sent to the PM.

### References

- [Low-level Server](https://py.sdk.modelcontextprotocol.io/advanced/low-level-server/)
- [Client subscriptions](https://py.sdk.modelcontextprotocol.io/client/subscriptions/)
- [Pagination](https://py.sdk.modelcontextprotocol.io/advanced/pagination/)
- Installed SDK source: `mcp/server/lowlevel/server.py`,
  `mcp/client/client.py`, `mcp/client/session.py`, and
  `mcp/client/subscriptions.py` (version 2.3.0).

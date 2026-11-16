# 3.2 Gateway Sequence Diagrams

These diagrams describe the planned gateway. The small SDK tests are separate
from the actual gateway implementation.

## 1. Startup

```mermaid
sequenceDiagram
    actor User
    participant GW as Gateway
    participant Config as Config loader
    participant Pool as Connection pool
    participant MCP as MCP servers
    participant Store as Catalog store
    User->>GW: toolrouter serve --config file
    GW->>Config: Read and check settings
    alt Invalid settings or missing variable
        Config-->>GW: Config error
        GW-->>User: Explain error and stop
    else Valid settings
        Config-->>GW: Servers and setup context
        opt Router mode
            GW->>GW: Create configured classifier
            Note over GW: Missing Jev key stops startup before connections
        end
        GW->>Pool: Start connections in parallel
        loop Each configured server
            Pool->>MCP: Open stdio or HTTP connection
            alt Server available
                loop Until next_cursor is empty
                    Pool->>MCP: list_tools(cursor)
                    MCP-->>Pool: Tool page and next_cursor
                end
                Pool->>Pool: Build records and skip disabled or invalid tools
                Pool->>Store: Replace server record in config order
            else Server failed
                Pool->>Pool: Log failure and leave server out
            end
        end
        Pool-->>GW: Available connections and catalog ready
        GW->>GW: Start notification watching and 60-second refresh
        GW-->>User: Serve MCP over stdio or HTTP
    end
```

Each upstream connection stays open in its own task. A failed server does not
stop the others. Shutdown closes the connections and the router's classifier.

## 2. Search for tools

```mermaid
sequenceDiagram
    participant AI as AI assistant
    participant GW as Gateway
    participant Store as Catalog store
    participant CL as Search engine (Berken)
    AI->>GW: search_tools(query, goal, reason, expected, limit)
    GW->>GW: Check query and prepare context and limit
    alt Empty query or query over 1000 characters
        GW-->>AI: Error result
    else Valid query
        GW->>Store: Read current catalog once
        Store-->>GW: Catalog snapshot
        GW->>CL: rank(SearchRequest, catalog, k)
        Note over CL: Berken's classification diagram describes this step
        alt Ranking succeeds within 10 seconds
            CL-->>GW: Ranked tool IDs, scores and classifier tokens
            GW->>GW: Find matching records in the snapshot
            GW-->>AI: Tools as text JSON, scores and stats as structured content
        else Classifier error or timeout
            CL-->>GW: Error or 10-second timeout
            GW-->>AI: Error result and available stats
        end
    end
    GW->>GW: Write optional search log
```

The default limit is 5; accepted limits are kept between 1 and 10. Normal
searches use the three assistant fields and setup context. With
`--no-context`, only the query is sent. With `--free-context`, one background
field replaces the three fields. There is no conversation history.
Classifier errors do not silently switch to keyword search. An oversized-server
error names the server and suggests `disabledTools`.

## 3. Call a tool

```mermaid
sequenceDiagram
    participant AI as AI assistant
    participant GW as Gateway
    participant Store as Catalog store
    participant Pool as Connection pool
    participant MCP as Selected MCP server
    AI->>GW: call_tool(server__tool, arguments)
    GW->>Store: Find tool record
    alt Tool not found
        Store-->>GW: No record
        GW-->>AI: Unknown tool error
    else Tool found
        Store-->>GW: Server and original tool name
        GW->>Pool: Get server connection
        alt Connection unavailable
            Pool-->>GW: Unavailable
            GW-->>AI: Server unavailable error
        else Connection available
            Pool-->>GW: Connection
            GW->>MCP: call_tool(original name, arguments)
            alt Server answers within 60 seconds
                MCP-->>GW: Original CallToolResult
                GW-->>AI: Return result unchanged
            else Timeout or upstream failure
                GW-->>AI: Timeout or server failure error
            end
        end
    end
    GW->>GW: Write optional call log without argument values
```

Passthrough uses the same forwarding steps, but the assistant calls the catalog
tool directly. A tool call is never automatically retried.

## 4. Tool-list change

```mermaid
sequenceDiagram
    participant MCP as MCP server
    participant Watch as Connection watcher
    participant Pool as Connection pool
    participant Store as Catalog store
    alt Older protocol
        MCP-->>Watch: notifications/tools/list_changed
    else 2026 protocol
        Watch->>MCP: listen(tools_list_changed=True)
        MCP-->>Watch: ToolsListChanged event
    end
    Watch->>Pool: request_refresh(server)
    Pool->>Pool: Wait 1 second to collect notifications
    loop Until next_cursor is empty
        Pool->>MCP: list_tools(cursor)
        MCP-->>Pool: Tool page and next_cursor
    end
    alt Listing succeeds
        Pool->>Pool: Build updated server record
        Pool->>Store: Replace with a new catalog
        Note over Store: Ongoing searches keep their old snapshot
    else Server unavailable
        Pool->>Store: Remove server from catalog
    end
    Note over Pool,Store: A new tool should be searchable within 30 seconds of notification
    loop Every 60 seconds
        Pool->>MCP: Re-list available servers and retry failed connections
        Pool->>Store: Replace or remove server records
    end
```

The subscription opens before waiting for modern events. If an older connection
raises `ListenNotSupportedError`, the watcher uses its notification handler.
The refresh loop also covers servers that send no notifications.

Source: PROJECT.md (Gateway and shared contracts) and TASK-gateway.md
(Connections, Watching for changes, Router and Class 7).

# 3.2 Gateway Sequence Diagrams

These diagrams show how the gateway is planned to work.

## 1. Startup

The gateway reads the settings, connects to the servers, and collects their tools.
Connections start in parallel. A failed server is left out.

```mermaid
sequenceDiagram
    actor User
    participant GW as Gateway
    participant MCP as MCP servers
    participant Catalog
    User->>GW: Start with a config file
    GW->>GW: Check settings and create classifier in router mode
    GW->>MCP: Open connections
    MCP-->>GW: Available connections
    GW->>MCP: List tools, including all pages
    MCP-->>GW: Tool lists
    GW->>Catalog: Save allowed tools with unique IDs
    GW-->>User: Ready for MCP requests
```

## 2. Search for tools

The assistant describes its task. The gateway asks Berken's search engine to
rank the tools and returns the results. The default limit is 5.

```mermaid
sequenceDiagram
    participant AI as AI assistant
    participant GW as Gateway
    participant Catalog
    participant Search as Search engine (Berken)
    AI->>GW: search_tools(query, goal, reason, expected, limit)
    GW->>GW: Check input and add setup context
    GW->>Catalog: Read current catalog
    Catalog-->>GW: Catalog snapshot
    GW->>Search: rank(request, catalog, k)
    Note over Search: Classification is described in Berken's diagram
    alt Search succeeds
        Search-->>GW: Ranked tools and scores
        GW-->>AI: Tools with descriptions and input schemas
    else Search fails or takes over 10 seconds
        GW-->>AI: Search error
    end
```

Scores and search statistics are also returned as structured content.

## 3. Call a tool

The gateway finds the tool's server and sends the call there. It returns the
original result and never retries the call automatically.

```mermaid
sequenceDiagram
    participant AI as AI assistant
    participant GW as Gateway
    participant Catalog
    participant MCP as Selected MCP server
    AI->>GW: call_tool(name, arguments)
    GW->>Catalog: Find tool and its server
    Catalog-->>GW: Tool record or not found
    alt Tool and connection available
        GW->>MCP: Call original tool with arguments
        MCP-->>GW: Result or failure
        GW-->>AI: Return result or explain error
    else Tool or connection missing
        GW-->>AI: Unknown tool or unavailable server error
    end
```

Calls have a 60-second timeout. Passthrough uses the same forwarding steps.

## 4. Tool-list change

The gateway updates the catalog when a server reports a change. Older servers
use notifications; modern servers use a subscription opened before the event.

```mermaid
sequenceDiagram
    participant MCP as MCP server
    participant GW as Gateway
    participant Catalog
    MCP-->>GW: Tool-list change notification or subscription event
    GW->>GW: Wait 1 second to collect more notifications
    GW->>MCP: List tools again, including all pages
    MCP-->>GW: Updated list or failure
    alt Server available
        GW->>Catalog: Replace server tools in a new catalog
    else Server unavailable
        GW->>Catalog: Remove server tools
    end
```

New tools should be searchable within 30 seconds of a notification. A separate
60-second loop refreshes tools and retries failed servers. Searches already
running keep their catalog snapshot.

Based on PROJECT.md and TASK-gateway.md, Class 7.

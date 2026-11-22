# Search engine: one classification (activity diagram, 3.2)

One search with the Jev classifier, from the gateway's `rank(request, catalog, k)` call to a `Ranking` or a `ClassifierError`. It follows the "Jev classifier" part of [TASK-search-engine.md](../tasks/TASK-search-engine.md). The default settings are in brackets.

```mermaid
flowchart TD
    start(["Gateway calls rank(request, catalog, k)"])
    empty{"Is the catalog empty?"}
    emptyRanking["Make an empty Ranking, without calling Jev"]
    state["Build the JSON state from the request:<br/>task, always<br/>goal, reason, expected, context: when filled and use_context is on<br/>environment: when filled and use_environment is on"]
    questions["Build the questions:<br/>server: every server, then none_of_these<br/>tools_#lt;server#gt;: that server's tools, then none_of_these<br/>changes, yes or no: only when read_write_weight #gt; 0"]
    size{"Size check, tokens = characters / 3, state counted every time:<br/>does a server have more than 254 tools,<br/>or a tool question plus the state pass 30,000 tokens?"}
    pack["Pack the questions into bodies, in catalog order:<br/>the first body gets server, changes, then tool questions while it stays under 60,000 tokens;<br/>a tool question that does not fit starts a new body with the same model and state"]
    many{"More than one body?"}
    warn["Write the split warning to stderr, once per catalog"]
    send["Send all bodies at the same time:<br/>one anyio task group, one shared httpx.AsyncClient"]

    subgraph ask ["ask(): runs for each body"]
        tryPost["POST to Jev, timeout try_timeout_s [3 s]"]
        outcome{"What came back?"}
        retry{"Is this the first try,<br/>and is Retry-After missing or at most max_wait_ms [1.5 s]?"}
        wait["Wait Retry-After,<br/>or backoff_ms [300 ms] plus up to 300 ms at random"]
        logKey["Log to stderr once, in plain words, that the key was refused.<br/>Never log the key"]
        checks{"Does the reply pass the checks?<br/>JSON; model is jev-1.14.0;<br/>each choice has exactly the options asked, chances 0 to 1 that add up to 1 ± 0.02;<br/>changes, when asked, has a noul from 0 to 1"}
        bodyOk["JevReply for this body"]
        bodyFail["This body fails with a short reason:<br/>timeout, network, http_#lt;status#gt;, bad_reply or model:#lt;name#gt;"]
    end

    anyFail{"Did any body fail?"}
    merge["Merge the replies into one JevReply"]
    score["Score each tool of each server, leaving out none_of_these:<br/>P(server) × P(tool, within its server) × f(tool)"]
    factor["f(tool), with w = read_write_weight [0.5] and c = chance of changes:<br/>read_only true: 1 − w + w × (1 − c)<br/>read_only false: 1 − w + w × c<br/>read_only None, or changes not asked: 1"]
    cut["Drop scores under min_score [0.01]"]
    order["Sort highest first; on a tie keep catalog order"]
    take["Take the first k"]
    build["Build Ranking: candidates with scores,<br/>classifier jev-1.14.0, tokens = input tokens of all bodies added up"]
    ranking(["Return Ranking to the gateway"])
    error(["Raise ClassifierError(reason) to the gateway"])
    gateway["Gateway: cancels a search that takes longer than 10 s.<br/>Worst case here is 3 s + 1.5 s + 3 s = 7.5 s,<br/>because all bodies run at the same time"]

    start --> empty
    empty -- yes --> emptyRanking --> ranking
    empty -- no --> state --> questions --> size
    size -- "yes: too_many_tools:#lt;server#gt;" --> error
    size -- no --> pack --> many
    many -- yes --> warn --> send
    many -- no --> send
    send --> tryPost --> outcome
    outcome -- "HTTP 200" --> checks
    outcome -- "timeout, network error, HTTP 408, 429 or 5xx" --> retry
    outcome -- "HTTP 401" --> logKey --> bodyFail
    outcome -- "any other HTTP status" --> bodyFail
    retry -- yes --> wait --> tryPost
    retry -- no --> bodyFail
    checks -- yes --> bodyOk --> anyFail
    checks -- no --> bodyFail --> anyFail
    anyFail -- "yes: the first error fails the whole search" --> error
    anyFail -- no --> merge --> score --> cut --> order --> take --> build --> ranking
    score -.- factor
    send -.- gateway
```

## Notes

- **Start and end match the gateway.** The gateway calls `rank(request, catalog, k)` and gets back either a `Ranking` (tools, best first, each with a score from 0 to 1) or a `ClassifierError` with a short reason, such as `timeout`, `http_429` or `too_many_tools:<server>`. The gateway turns the error into the `search_tools` error text from PROJECT.md.
- **The 10 s limit belongs to the gateway.** The search engine does not need its own overall limit. One body takes at most two tries of 3 s and one wait of at most 1.5 s, and the bodies run at the same time.
- **No silent fallback (D7).** Any failed body fails the whole search, because a ranking with missing servers would be wrong.
- **Almost always one body.** Catalog L has about 150 tools, so the split and its warning only happen with much bigger catalogs (D25).

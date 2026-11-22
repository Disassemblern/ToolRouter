# Search engine spikes

By Berken Taylan Gedik, for classes 6 to 8. The spike code is only for tests. It is not merged.

The Jev tests ran on 22 November 2026, from my Mac, with `jev-1.14.0`. There were 52 requests to Jev in total. None of them failed.

## Class 6

### Results

**Item 1: one choice question.** I asked Jev one question for q01 ("Open an issue in the GitHub repo acme/web saying the login button does nothing."): which service should do the task? The options were `git`, `filesystem`, `github` and `none_of_these`.

- The reply came in 293 ms, on a new connection, with HTTP 200 and model `jev-1.14.0`.
- `github` got 1.00. The other options got 0.00.
- It used 551 input tokens and 48 output tokens.
- The reply has the same form as in TypeSafe's API reference.

**Item 2: catalog and queries.**

- `catalog.json` has 3 servers (`git`, `filesystem`, `github`) with 7 tools each, so 21 tools. The names, descriptions and inputs come from the servers' READMEs (8 November 2026). The READMEs do not say which tools only read, so `read_only` is `null` for every tool.
- `queries.jsonl` has 10 queries, each with its right tool. 4 queries are clear. 6 queries aim at tools that are easy to mix up, for example `git_log` and GitHub's `list_commits`.
- Note: the GitHub server has no `create_issue` tool now. Its tool is `issue_write`. PROJECT.md still uses `github__create_issue` as an example.

### How to run it

Item 2 has nothing to run. The files are in `spikes/search-engine-class6/`.

Item 1 sends 1 request to Jev. Run it from the repo root. `.env` must have `TYPESAFE_API_KEY`. The script never prints the key.

```bash
uv run --no-project --python 3.12 --env-file .env python spikes/search-engine-class7/steps.py one
```

The result goes to `spikes/search-engine-class7/results/step0-one.json`.

## Class 7

The activity diagram (3.2) is in [docs/diagrams/search-engine-activity.md](../diagrams/search-engine-activity.md).

In items 3 to 5, Jev saw only the query: `{"task": "<query>"}`. There was no goal, reason, expected or environment, and no yes or no question.

### Results

**Item 3: two-stage (our design) or one flat question?** Two-stage means one question over the servers and one question per server over its tools, all in one request. Flat means one question over all 21 tools.

| Design    | Right tool at the top | Mean time                                 |
| --------- | --------------------- | ----------------------------------------- |
| Two-stage | 10 of 10              | 194 ms (182 ms without the first request) |
| Flat      | 10 of 10              | 176 ms                                    |

Both designs were right every time, and almost always 100% sure. Two-stage was a little less sure for q06 (0.97) and q09 (0.97). These queries are too easy to show a difference, because most of them name the service. We need harder queries to compare the two designs.

**Item 4: options in reverse order.** The top tool did not change for any of the 10 queries. Three scores moved by 0.02 or less (q06, q09, q10). Jev also moves by about 0.01 when we send the same request again (see Class 8). So option order has no clear effect here.

**Item 5: an off-topic query.** The query was "Book a table for two at an Italian restaurant tonight."

- `none_of_these` won the server question with 1.00.
- It also won the three tool questions (1.00, 0.99 and 1.00).
- The best tool score was 0.00, so no tool reaches `min_score` (0.01). The search returns no tools. This is the right result.

### How to run it

Run these from the repo root. Run `compare` before `reverse`, because `reverse` uses the results of `compare`.

```bash
# Item 3: 20 requests to Jev
uv run --no-project --python 3.12 --env-file .env python spikes/search-engine-class7/steps.py compare
# Item 4: 10 requests to Jev
uv run --no-project --python 3.12 --env-file .env python spikes/search-engine-class7/steps.py reverse
# Item 5: 1 request to Jev
uv run --no-project --python 3.12 --env-file .env python spikes/search-engine-class7/steps.py offtopic
```

The results go to `spikes/search-engine-class7/results/`.

## Class 8

### Results

**Item 6: twenty requests in a row.** I sent the q01 two-stage request 20 times, one after the other, on one open connection.

| Requests                  | p50    | p95    | Min    | Max    |
| ------------------------- | ------ | ------ | ------ | ------ |
| All 20                    | 184 ms | 264 ms | 155 ms | 271 ms |
| 19 on the open connection | 183 ms | 257 ms | 155 ms | 271 ms |

- The first request opened the connection. It took 264 ms, about 80 ms more than the others.
- No request failed. There was no HTTP 429.
- From my machine, p50 is well under our 300 ms goal (G3.1). This is only the time of the Jev request. We must measure again on the experiment machine.
- So TASK is right: keep one `httpx.AsyncClient` for the whole life of the classifier.

**Does Jev give the same answer every time?** Almost. 18 of the 20 replies were exactly the same. In the other 2 replies, one chance moved by 0.01. The top tool was the same every time.

### How to run it

Run the Class 7 `compare` step first. It saves the request that this step sends. Then, from the repo root:

```bash
# Item 6: 20 requests to Jev
uv run --no-project --python 3.12 --env-file .env python spikes/search-engine-class8/latency.py
```

The result goes to `spikes/search-engine-class8/results/step5-latency.json`.

## Questions for the PM

**1. The token estimate is not always on the safe side.** TASK says: estimate tokens as characters / 3, and this is on the safe side. Here are Jev's real counts:

| Request                                | Estimate    | Jev's count | Jev / estimate |
| -------------------------------------- | ----------- | ----------- | -------------- |
| Item 1: one small question             | 395         | 551         | 1.39           |
| Item 3, flat: one question, 22 options | about 990   | about 1,115 | 1.13           |
| Item 3, two-stage: 4 questions         | about 1,625 | about 1,600 | 0.98           |

One question with many options, like the tool question of one server, is about 13% over the estimate. So a tool question that we estimate at 30,000 tokens can really be about 33,900 tokens. Jev's limit is 32,000.

Should we use a safer estimate, for example characters / 2.5? Or a lower limit than 30,000?

**2. Jev rounds every chance to 0.01.** All 1,372 chances in these tests were steps of 0.01 (0.00, 0.01, 0.02 and so on). In every reply, they add up to exactly 1. Our `min_score` is also 0.01, and a score is two chances multiplied together. For example:

- server 0.10 × tool 0.10 = 0.010, so the tool stays;
- server 0.10 × tool 0.09 = 0.009, so the tool is dropped.

Also, a chance can change by 0.01 when we send the same request again.

Should `min_score` stay at 0.01? And when we tune, should we see a change of 0.02 or less as random?

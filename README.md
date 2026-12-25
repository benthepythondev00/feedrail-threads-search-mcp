# FeedRail Threads Search MCP Server

**FeedRail Threads Search MCP** is an open-source, zero-dependency Python 3 standard-library Model Context Protocol (MCP) stdio server that filters, deduplicates, and CSV-diffs Meta Threads search snapshots offline with no Meta login, OAuth app, or per-query API credits.

Full commercial starter pack ($39 one-time, instant ZIP download with relational Notion workspace blueprint, schemas, formulas, views, and 60-day guarantee): [Threads Search MCP & Automation Starter Pack on FeedRail](https://getfeedrail.com/store/packs/threads-search-mcp-pack).

Last updated: 2026-12-25 | License: MIT | Transport: JSON-RPC 2.0 stdio | Runtime: Python 3.11+ (stdlib only)

## What tools are included?

| Tool | What it does | Auth required |
|---|---|---|
| `fetch_threads_search` | Filters and deduplicates Meta Threads search records by keyword, language (`en`, etc.), UTC date window (`posted_after`, `posted_before`), and `min_engagement` (`likes + replies + reposts`). | None |
| `normalize_records` | Deduplicates raw Threads post objects by stable `id`/`url`, coerces integer engagement fields, computes `total_engagement`, and returns duplicate counts plus numeric totals. | None |
| `export_csv_diff` | Compares `previous_records` against `current_records` by `id` and outputs added, removed, and engagement-changed rows as deterministic CSV. | None |

## Quick start (zero API keys)

```bash
git clone https://github.com/benthepythondev00/feedrail-threads-search-mcp.git
cd feedrail-threads-search-mcp
python3 mcp_server.py --self-test
```

Add to Claude Desktop (`claude_desktop_config.json`), Cursor (`.cursor/mcp.json`), or VS Code (`.vscode/mcp.json`):

```json
{
  "mcpServers": {
    "feedrail-threads-search": {
      "command": "python3",
      "args": ["/path/to/feedrail-threads-search-mcp/mcp_server.py"]
    }
  }
}
```

Ready-to-paste configs live in `configs/claude-desktop.json`, `configs/cursor.json`, and `configs/vscode.json`.

## Verified sample output (2026-12-25)

Running `python3 mcp_server.py --self-test` against `sample_payload.json` (4 synthetic records dated 2026-12-25, including 1 duplicate and 1 zero-engagement non-English row):

- `fetch_threads_search(query="threads", language="en", min_engagement=10)` returns `input_records: 4`, `duplicates_removed: 1`, `matched_records: 2`, `numeric_totals: {"likes": 120, "replies": 23, "reposts": 17, "total_engagement": 160}`.
- `normalize_records()` returns `input_records: 4`, `unique_records: 3`, `duplicates_removed: 1`.
- `export_csv_diff` between the first record and the full snapshot returns `added: 2`, `removed: 0`, `changed: 0`, `diff_rows: 2`.

## How does FeedRail Threads Search MCP compare to other Threads MCP servers?

Checked live on Glama and GitHub on 2026-12-25:

| Server | Transport & auth | Pricing model | Deduplication & CSV diff |
|---|---|---|---|
| **FeedRail Threads Search MCP** (this repo / [full pack](https://getfeedrail.com/store/packs/threads-search-mcp-pack)) | Local Python stdlib stdio; no Meta OAuth or API key | Free MIT stdio server; $39 one-time full pack with Notion workspace blueprint | Built-in `normalize_records`, language/date/engagement filtering, and `export_csv_diff` |
| [makesenselabtech/threads-mcp](https://glama.ai/mcp/servers/makesenselabtech/threads-mcp) | Local stdio calling SocialCrawl API (`SOCIALCRAWL_API_KEY`) | Paid SocialCrawl credit top-ups (1–3 credits per lookup/post) | CSV export on live search; requires third-party credit balance |
| [MetaThreads/meta-threads-mcp](https://glama.ai/mcp/servers/MetaThreads/meta-threads-mcp) | Meta Threads API (`<access_token>:<user_id>`) | Free OSS; requires Meta Developer App & OAuth token | No offline deduplication or snapshot CSV diff |
| [SvetimFM/threads-mcp-server](https://glama.ai/mcp/servers/SvetimFM/threads-mcp-server) | Meta Threads API with OAuth & webhooks | Free OSS; requires Meta Developer App & OAuth token | No offline deduplication or snapshot CSV diff |

## Honest limits

- This server processes user-supplied JSON snapshots or the bundled synthetic `sample_payload.json` offline. It does not scrape Meta Threads directly or store Meta credentials.
- For live public Meta Threads scraping without a login, see the separate [Threads Scraper MCP](https://glama.ai/mcp/servers/benthepythondev00/apify-threads-user-posts-scraper-mcp) or [Threads User Posts History MCP Connector](https://glama.ai/mcp/connectors/io.github.benthepythondev00/threads-user-posts-history).
- The full relational Notion workspace blueprint (schemas, formulas, views) is part of the [$39 one-time FeedRail starter pack](https://getfeedrail.com/store/packs/threads-search-mcp-pack).
- Independent open-source tool; not affiliated with Meta Platforms, Inc.

## Run tests

```bash
python3 -m unittest discover -s tests -v
```

Contact: `ben@listingrail.com` · Catalog: [getfeedrail.com/store/packs](https://getfeedrail.com/store/packs)

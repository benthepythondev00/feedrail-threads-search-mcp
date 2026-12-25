#!/usr/bin/env python3
"""FeedRail Threads Search MCP Server (MIT, Python stdlib only).

Zero-dependency JSON-RPC 2.0 Model Context Protocol (MCP) stdio server providing
three deterministic tools for Meta Threads search snapshots:

  - fetch_threads_search: filter and deduplicate Threads search records by query,
    language, UTC date window, and minimum engagement.
  - normalize_records: clean, type-coerce, and deduplicate raw Threads post rows
    with engagement totals and summary statistics.
  - export_csv_diff: compare previous vs current normalized Threads snapshots and
    return added, removed, and changed rows as deterministic CSV.

All operations run locally on user-supplied JSON payloads or the bundled synthetic
sample_payload.json fixture. No Meta login, cookies, or third-party API keys are
required.

Full commercial starter pack ($39 one-time, including relational Notion workspace
blueprint, schemas, formulas, and views):
https://getfeedrail.com/store/packs/threads-search-mcp-pack
"""
from __future__ import annotations

import csv
import io
import json
import pathlib
import sys
from typing import Any

SERVER_NAME = "feedrail-threads-search-mcp"
SERVER_VERSION = "1.0.0"
PROTOCOL_VERSION = "2025-03-26"
SAMPLE_PATH = pathlib.Path(__file__).resolve().parent / "sample_payload.json"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "fetch_threads_search",
        "description": (
            "Filter and deduplicate Meta Threads search records by keyword, "
            "language, UTC date range (posted_after/posted_before), and minimum "
            "engagement (likes + replies + reposts). Uses the bundled synthetic "
            "sample_payload.json when records are omitted."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "records": {
                    "type": "array",
                    "description": "Optional list of Threads post objects. Defaults to sample_payload.json.",
                    "items": {"type": "object"},
                },
                "query": {
                    "type": "string",
                    "description": "Case-insensitive keyword substring to match in text or username.",
                    "default": "",
                },
                "language": {
                    "type": "string",
                    "description": "Optional ISO language filter (e.g. 'en') to remove off-language noise.",
                    "default": "",
                },
                "posted_after": {
                    "type": "string",
                    "description": "Optional inclusive ISO-8601 UTC lower bound (e.g. '2026-12-25T00:00:00Z').",
                    "default": "",
                },
                "posted_before": {
                    "type": "string",
                    "description": "Optional inclusive ISO-8601 UTC upper bound (e.g. '2026-12-26T00:00:00Z').",
                    "default": "",
                },
                "min_engagement": {
                    "type": "integer",
                    "description": "Minimum combined likes + replies + reposts (default 0).",
                    "default": 0,
                    "minimum": 0,
                },
            },
        },
    },
    {
        "name": "normalize_records",
        "description": (
            "Normalize and deduplicate Meta Threads post rows by stable id/url, "
            "coerce numeric engagement fields, compute total_engagement, and "
            "return duplicate counts plus numeric totals."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "records": {
                    "type": "array",
                    "description": "List of Threads post objects to normalize. Defaults to sample_payload.json.",
                    "items": {"type": "object"},
                },
            },
        },
    },
    {
        "name": "export_csv_diff",
        "description": (
            "Compare previous vs current Meta Threads snapshots by record id and "
            "export added, removed, and engagement-changed rows as a deterministic CSV string."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "previous_records": {
                    "type": "array",
                    "description": "Earlier snapshot records.",
                    "items": {"type": "object"},
                },
                "current_records": {
                    "type": "array",
                    "description": "Latest snapshot records.",
                    "items": {"type": "object"},
                },
            },
            "required": ["previous_records", "current_records"],
        },
    },
]


def _load_sample_records() -> list[dict[str, Any]]:
    data = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    return list(data.get("records") or [])


def _int(val: Any) -> int:
    try:
        return int(val or 0)
    except (TypeError, ValueError):
        return 0


def _normalize_one(row: dict[str, Any]) -> dict[str, Any]:
    likes = _int(row.get("likes"))
    replies = _int(row.get("replies"))
    reposts = _int(row.get("reposts"))
    rec_id = str(row.get("id") or row.get("url") or "").strip()
    username = str(row.get("username") or "").strip().lstrip("@")
    return {
        "id": rec_id,
        "username": username,
        "posted_at": str(row.get("posted_at") or "").strip(),
        "language": str(row.get("language") or "").strip().lower(),
        "text": str(row.get("text") or "").strip(),
        "likes": likes,
        "replies": replies,
        "reposts": reposts,
        "total_engagement": likes + replies + reposts,
        "url": str(row.get("url") or "").strip(),
    }


def tool_normalize_records(args: dict[str, Any]) -> dict[str, Any]:
    raw = args.get("records")
    if raw is None:
        raw = _load_sample_records()
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    duplicates = 0
    for item in raw:
        if not isinstance(item, dict):
            continue
        norm = _normalize_one(item)
        key = norm["id"] or f"{norm['username']}:{norm['posted_at']}:{norm['text'][:40]}"
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        unique.append(norm)
    totals = {
        "likes": sum(r["likes"] for r in unique),
        "replies": sum(r["replies"] for r in unique),
        "reposts": sum(r["reposts"] for r in unique),
        "total_engagement": sum(r["total_engagement"] for r in unique),
    }
    return {
        "input_records": len(raw),
        "unique_records": len(unique),
        "duplicates_removed": duplicates,
        "numeric_totals": totals,
        "records": unique,
    }


def tool_fetch_threads_search(args: dict[str, Any]) -> dict[str, Any]:
    norm_result = tool_normalize_records({"records": args.get("records")})
    query = str(args.get("query") or "").strip().lower()
    language = str(args.get("language") or "").strip().lower()
    posted_after = str(args.get("posted_after") or "").strip()
    posted_before = str(args.get("posted_before") or "").strip()
    min_engagement = _int(args.get("min_engagement", 0))

    matched: list[dict[str, Any]] = []
    for rec in norm_result["records"]:
        if query and query not in rec["text"].lower() and query not in rec["username"].lower():
            continue
        if language and rec["language"] != language:
            continue
        if posted_after and rec["posted_at"] and rec["posted_at"] < posted_after:
            continue
        if posted_before and rec["posted_at"] and rec["posted_at"] > posted_before:
            continue
        if rec["total_engagement"] < min_engagement:
            continue
        matched.append(rec)

    matched.sort(key=lambda r: (-r["total_engagement"], r["posted_at"], r["id"]))
    return {
        "query": query,
        "input_records": norm_result["input_records"],
        "duplicates_removed": norm_result["duplicates_removed"],
        "matched_records": len(matched),
        "numeric_totals": {
            "likes": sum(r["likes"] for r in matched),
            "replies": sum(r["replies"] for r in matched),
            "reposts": sum(r["reposts"] for r in matched),
            "total_engagement": sum(r["total_engagement"] for r in matched),
        },
        "records": matched,
    }


def tool_export_csv_diff(args: dict[str, Any]) -> dict[str, Any]:
    prev_map = {
        r["id"]: r
        for r in tool_normalize_records({"records": args.get("previous_records") or []})["records"]
        if r["id"]
    }
    curr_map = {
        r["id"]: r
        for r in tool_normalize_records({"records": args.get("current_records") or []})["records"]
        if r["id"]
    }
    rows: list[dict[str, Any]] = []
    added = removed = changed = 0

    for rec_id in sorted(set(prev_map) | set(curr_map)):
        if rec_id not in prev_map:
            r = curr_map[rec_id]
            added += 1
            rows.append({
                "status": "added",
                "id": rec_id,
                "username": r["username"],
                "posted_at": r["posted_at"],
                "prev_engagement": 0,
                "curr_engagement": r["total_engagement"],
                "delta_engagement": r["total_engagement"],
                "url": r["url"],
            })
        elif rec_id not in curr_map:
            r = prev_map[rec_id]
            removed += 1
            rows.append({
                "status": "removed",
                "id": rec_id,
                "username": r["username"],
                "posted_at": r["posted_at"],
                "prev_engagement": r["total_engagement"],
                "curr_engagement": 0,
                "delta_engagement": -r["total_engagement"],
                "url": r["url"],
            })
        else:
            p = prev_map[rec_id]
            c = curr_map[rec_id]
            if p["total_engagement"] != c["total_engagement"] or p["text"] != c["text"]:
                changed += 1
                rows.append({
                    "status": "changed",
                    "id": rec_id,
                    "username": c["username"],
                    "posted_at": c["posted_at"],
                    "prev_engagement": p["total_engagement"],
                    "curr_engagement": c["total_engagement"],
                    "delta_engagement": c["total_engagement"] - p["total_engagement"],
                    "url": c["url"],
                })

    buf = io.StringIO()
    fieldnames = [
        "status",
        "id",
        "username",
        "posted_at",
        "prev_engagement",
        "curr_engagement",
        "delta_engagement",
        "url",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return {
        "added": added,
        "removed": removed,
        "changed": changed,
        "diff_rows": len(rows),
        "csv": buf.getvalue(),
    }


HANDLERS = {
    "fetch_threads_search": tool_fetch_threads_search,
    "normalize_records": tool_normalize_records,
    "export_csv_diff": tool_export_csv_diff,
}


def handle_request(msg: dict[str, Any]) -> dict[str, Any] | None:
    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        fn = HANDLERS.get(name)
        if fn is None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Unknown tool: {name}"},
            }
        try:
            payload = fn(args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                    "isError": True,
                },
            }
    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _run_self_test() -> int:
    search = tool_fetch_threads_search({"query": "threads", "language": "en", "min_engagement": 10})
    norm = tool_normalize_records({})
    diff = tool_export_csv_diff({
        "previous_records": norm["records"][:1],
        "current_records": norm["records"],
    })
    print(json.dumps({
        "server": SERVER_NAME,
        "version": SERVER_VERSION,
        "tools": [t["name"] for t in TOOLS],
        "fetch_threads_search": {
            "input_records": search["input_records"],
            "duplicates_removed": search["duplicates_removed"],
            "matched_records": search["matched_records"],
            "numeric_totals": search["numeric_totals"],
        },
        "normalize_records": {
            "input_records": norm["input_records"],
            "unique_records": norm["unique_records"],
            "duplicates_removed": norm["duplicates_removed"],
            "numeric_totals": norm["numeric_totals"],
        },
        "export_csv_diff": {
            "added": diff["added"],
            "removed": diff["removed"],
            "changed": diff["changed"],
            "diff_rows": diff["diff_rows"],
        },
    }, indent=2))
    return 0


def main() -> int:
    if "--self-test" in sys.argv:
        return _run_self_test()

    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        line = stdin.readline()
        if not line:
            break
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.lower().startswith(b"content-length:"):
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                hdr = stdin.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            raw = stdin.read(length)
            framed = True
        else:
            raw = stripped
            framed = False
        try:
            msg = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            continue
        resp = handle_request(msg)
        if resp is None:
            continue
        encoded = json.dumps(resp).encode("utf-8")
        if framed:
            stdout.write(f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii") + encoded)
        else:
            stdout.write(encoded + b"\n")
        stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Unit and stdio JSON-RPC integration tests for FeedRail Threads Search MCP."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import mcp_server  # noqa: E402


class TestFeedRailThreadsSearchMCP(unittest.TestCase):
    def test_normalize_deduplicates_sample_payload(self) -> None:
        res = mcp_server.tool_normalize_records({})
        self.assertEqual(res["input_records"], 4)
        self.assertEqual(res["unique_records"], 3)
        self.assertEqual(res["duplicates_removed"], 1)
        self.assertEqual(res["numeric_totals"]["total_engagement"], 160)

    def test_fetch_threads_search_filters_noise_and_language(self) -> None:
        res = mcp_server.tool_fetch_threads_search({
            "query": "threads",
            "language": "en",
            "posted_after": "2026-12-25T00:00:00Z",
            "min_engagement": 10,
        })
        self.assertEqual(res["matched_records"], 2)
        self.assertEqual(res["duplicates_removed"], 1)
        self.assertEqual(res["records"][0]["id"], "THR-2026-12-25-02")
        self.assertEqual(res["records"][0]["total_engagement"], 97)

    def test_export_csv_diff_tracks_added_removed_changed(self) -> None:
        prev = [
            {"id": "1", "username": "a", "posted_at": "2026-12-25T00:00:00Z", "text": "x", "likes": 5},
            {"id": "2", "username": "b", "posted_at": "2026-12-25T00:00:00Z", "text": "y", "likes": 1},
        ]
        curr = [
            {"id": "1", "username": "a", "posted_at": "2026-12-25T00:00:00Z", "text": "x", "likes": 12},
            {"id": "3", "username": "c", "posted_at": "2026-12-25T01:00:00Z", "text": "z", "likes": 4},
        ]
        diff = mcp_server.tool_export_csv_diff({"previous_records": prev, "current_records": curr})
        self.assertEqual(diff["added"], 1)
        self.assertEqual(diff["removed"], 1)
        self.assertEqual(diff["changed"], 1)
        self.assertIn("changed,1,a", diff["csv"])
        self.assertIn("removed,2,b", diff["csv"])
        self.assertIn("added,3,c", diff["csv"])

    def test_stdio_jsonrpc_handshake_and_tool_call(self) -> None:
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "fetch_threads_search", "arguments": {"language": "en", "min_engagement": 10}},
            },
        ]
        proc = subprocess.run(
            [sys.executable, str(REPO / "mcp_server.py")],
            input="\n".join(json.dumps(r) for r in requests) + "\n",
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        lines = [json.loads(l) for l in proc.stdout.strip().splitlines() if l.strip()]
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "feedrail-threads-search-mcp")
        tool_names = [t["name"] for t in lines[1]["result"]["tools"]]
        self.assertEqual(tool_names, ["fetch_threads_search", "normalize_records", "export_csv_diff"])
        payload = json.loads(lines[2]["result"]["content"][0]["text"])
        self.assertEqual(payload["matched_records"], 2)

    def test_glama_and_registry_manifests_valid(self) -> None:
        glama = json.loads((REPO / "glama.json").read_text(encoding="utf-8"))
        self.assertEqual(glama["$schema"], "https://glama.ai/mcp/schemas/server.json")
        self.assertIn("benthepythondev00", glama["maintainers"])
        srv = json.loads((REPO / "server.json").read_text(encoding="utf-8"))
        self.assertEqual(srv["websiteUrl"], "https://getfeedrail.com/store/packs/threads-search-mcp-pack")
        self.assertEqual(srv["repository"]["url"], "https://github.com/benthepythondev00/feedrail-threads-search-mcp")


if __name__ == "__main__":
    unittest.main()

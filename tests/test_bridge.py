"""Tests for the stdio bridge: local answers and tools/call forwarding.

No network involved: a local HTTP stub stands in for fundingscope.tech and the
bridge picks up its address from FUNDINGSCOPE_URL.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
TOOLS = json.loads((SRC / "fundingscope_mcp" / "tools.json").read_text(encoding="utf-8"))


class _Handler(BaseHTTPRequestHandler):
    """Behaves like a real MCP server: JSON, and the id may differ from the request."""

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        method = body.get("method")
        key = self.headers.get("X-API-Key")

        if method == "tools/call" and body.get("params", {}).get("name") == "denied":
            payload = json.dumps({
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32001, "message": "API key required",
                          "data": {"free_key": "https://fundingscope.tech/auth/login"}},
            }).encode()
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        payload = json.dumps({
            "jsonrpc": "2.0",
            "id": 999,  # deliberately foreign id: the bridge must substitute the request id
            "result": {"content": [{"type": "text",
                                    "text": json.dumps({"key": key, "method": method})}]},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # keep the test stderr quiet
        pass


@pytest.fixture(scope="module")
def endpoint():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/mcp"
    server.shutdown()


def run_bridge(messages, endpoint, key=None):
    env = {**os.environ, "FUNDINGSCOPE_URL": endpoint, "PYTHONPATH": str(SRC)}
    env.pop("FUNDINGSCOPE_API_KEY", None)
    if key:
        env["FUNDINGSCOPE_API_KEY"] = key
    stdin = "".join(
        (m if isinstance(m, str) else json.dumps(m)) + "\n" for m in messages
    )
    proc = subprocess.run(
        [sys.executable, "-m", "fundingscope_mcp"],
        input=stdin,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


def test_tools_json_has_catalog():
    assert len(TOOLS["tools"]) == 10
    names = {tool["name"] for tool in TOOLS["tools"]}
    assert {"funding_rates", "funding_spread", "token_risk", "token_security", "vwap"} <= names
    for tool in TOOLS["tools"]:
        assert tool["description"].strip()
        assert tool["inputSchema"]["type"] == "object"


def test_initialize_and_list_are_local(endpoint):
    out = run_bridge([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ], endpoint)
    assert [m["id"] for m in out] == [1, 2]  # notifications produce no answer
    init = out[0]["result"]
    assert init["serverInfo"]["name"] == "fundingscope"
    assert "tools" in init["capabilities"]
    assert len(out[1]["result"]["tools"]) == 10


def test_notification_without_id_is_silent(endpoint):
    out = run_bridge([
        {"jsonrpc": "2.0", "id": 7, "method": "ping"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
    ], endpoint)
    assert len(out) == 1 and out[0]["id"] == 7 and out[0]["result"] == {}


def test_tools_call_is_forwarded_with_key(endpoint):
    out = run_bridge([
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "funding_rates", "arguments": {"symbols": "BTCUSDT"}}},
    ], endpoint, key="fs_live_test")
    assert out[0]["id"] == 3  # id rewritten to the one from the request
    payload = json.loads(out[0]["result"]["content"][0]["text"])
    assert payload == {"key": "fs_live_test", "method": "tools/call"}


def test_upstream_error_is_passed_through(endpoint):
    out = run_bridge([
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "denied"}},
    ], endpoint)
    assert out[0]["id"] == 4
    assert out[0]["error"]["code"] == -32001
    assert out[0]["error"]["message"] == "API key required"


def test_dead_upstream_becomes_jsonrpc_error():
    out = run_bridge([
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "ping"}},
    ], "http://127.0.0.1:9/mcp")
    assert out[0]["error"]["code"] == -32603


def test_initialize_echoes_supported_protocol_version(endpoint):
    out = run_bridge([
        {"jsonrpc": "2.0", "id": 11, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "id": 12, "method": "initialize",
         "params": {"protocolVersion": "1999-01-01"}},
    ], endpoint)
    assert out[0]["result"]["protocolVersion"] == "2024-11-05"
    assert out[1]["result"]["protocolVersion"] == TOOLS["protocolVersion"]


def test_bom_on_first_line_is_tolerated(endpoint):
    out = run_bridge([
        "\ufeff" + json.dumps({"jsonrpc": "2.0", "id": 9, "method": "initialize",
                               "params": {}}),
        {"jsonrpc": "2.0", "id": 10, "method": "tools/list"},
    ], endpoint)
    assert [m["id"] for m in out] == [9, 10]


def test_broken_input_does_not_kill_the_process(endpoint):
    out = run_bridge([
        "{not json",
        {"jsonrpc": "2.0", "id": 6, "method": "ping"},
    ], endpoint)
    assert out[0]["error"]["code"] == -32700  # parse error, but the process is still alive
    assert out[-1]["id"] == 6 and out[-1]["result"] == {}


def test_unknown_method_is_forwarded(endpoint):
    out = run_bridge([
        {"jsonrpc": "2.0", "id": 8, "method": "resources/list"},
    ], endpoint)
    payload = json.loads(out[0]["result"]["content"][0]["text"])
    assert payload["method"] == "resources/list"

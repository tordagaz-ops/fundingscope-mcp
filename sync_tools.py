"""Refreshes tools.json from the live MCP server.

The bridge answers tools/list offline, so the catalog has to be rebuilt after
every change to the tool set or to their schemas.

    python sync_tools.py
    FUNDINGSCOPE_URL=http://127.0.0.1:8000/mcp python sync_tools.py   # locally
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

URL = os.environ.get("FUNDINGSCOPE_URL", "https://fundingscope.tech/mcp").strip()
HERE = Path(__file__).resolve().parent
TARGET = HERE / "src" / "fundingscope_mcp" / "tools.json"


def rpc(method: str, params: dict | None = None, rid: int = 1) -> dict:
    body = json.dumps({
        "jsonrpc": "2.0",
        "id": rid,
        "method": method,
        "params": params or {},
    }).encode("utf-8")
    request = urllib.request.Request(
        URL,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    init = rpc("initialize", {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "sync-tools", "version": "1.0"},
    })["result"]
    tools = rpc("tools/list", {}, 2)["result"]["tools"]

    doc = {
        "serverInfo": init["serverInfo"],
        "protocolVersion": init.get("protocolVersion", "2025-06-18"),
        "instructions": init.get("instructions", ""),
        "tools": tools,
    }
    target = TARGET
    target.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(tools)} tools -> {target} ({target.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env bash
# Three calls that show what the server is for. Put your trial key below.
KEY="${FUNDINGSCOPE_KEY:-cd_trial_your_key}"
URL="https://fundingscope.45.15.176.8.nip.io/mcp"

rpc() {
  curl -s "$URL" -H 'Content-Type: application/json' -H "X-API-Key: $KEY" -d "$1"
}

echo '--- 1. where funding pays most (annualised, volume-filtered) ---'
rpc '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"funding_spread","arguments":{"limit":5}}}'

echo
echo '--- 2. what 250k BTC does to the book ---'
rpc '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"vwap","arguments":{"symbol":"BTCUSDT","side":"buy","size_usd":250000}}}'

echo
echo '--- 3. is that new ticker safe to touch ---'
rpc '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"token_risk","arguments":{"query":"PEPE"}}}'

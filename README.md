# FundingScope MCP

[![Glama](https://img.shields.io/badge/Glama-listed-1f6feb)](https://glama.ai/mcp/servers/tordagaz-ops/fundingscope-mcp)
[![MCP](https://img.shields.io/badge/MCP-compatible-1f6feb)](https://modelcontextprotocol.io)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Live crypto funding data for AI agents.** A hosted [Model Context Protocol](https://modelcontextprotocol.io) server that answers the questions a perp trader actually asks: where is funding paying, how much annualised, how much can I move before slippage, and is the token behind it safe.

- **Endpoint:** `https://fundingscope.tech/mcp` (Streamable HTTP, JSON-RPC 2.0)
- **Auth:** `X-API-Key: <your key>` — free trial key, 300 calls, no card
- **Exchanges:** Binance, Bybit, OKX (perpetual funding, tickers, order books)
- **Human pages:** <https://fundingscope.tech/tools>

This repository is the public documentation and client-config home of the hosted server. The server itself runs on our infrastructure; nothing here needs to be installed to use it.

It also contains a **stdio bridge** (`src/fundingscope_mcp`, `Dockerfile`, `pyproject.toml`): a 200-line, dependency-free package that lets stdio-only clients and MCP catalogs talk to the hosted endpoint. The tool catalog is answered locally from `tools.json`, so listing the server never depends on the network; only `tools/call` goes upstream.

## Why it exists

Funding rates are the cheapest edge in crypto and the most annoying to collect: three exchanges, three payload shapes, different funding intervals (4h on OKX for some pairs, 8h on Binance, 1h for a few), and a rate that means nothing until you annualise it. Handing that to an agent normally produces a mess of ad-hoc HTTP calls and arithmetic errors. This server does the normalisation once and returns one comparable number.

## Tools

| Tool | Cost | What it returns |
| --- | --- | --- |
| `funding_rates` | 1 | Current rate, next funding time and annualised % for the symbols you name, per exchange |
| `funding_spread` | 3 | Pairs ranked by annualised spread between the best-paying venue and the cheapest, with volume filter and outlier cutoff |
| `basis` | 1 | Perp price vs spot index, the basis in % and annualised — the other half of a carry trade |
| `open_interest` | 2 | Open interest per venue plus the long/short ratio where the exchange publishes it |
| `vwap` | 2 | Walks the real order book for a notional size and returns the execution VWAP and slippage in bps |
| `token_risk` | 2 | Ticker or contract address → safety verdict (GoPlus): mintable, pausable, proxy, owner share, holder concentration |
| `token_security` | 3 | Contract address → raw security facts plus a rule-based risk level |
| `cbr_rates` | 1 | Official Bank of Russia rates for a date (nominal handled: JPY and KZT quote per 100) |
| `steam_price` | 2 | Steam store price by name, app id or link, per region |
| `ping` | 1 | Health check that also echoes your quota |

Costs are in units; every plan includes all tools. See [pricing](https://fundingscope.tech/#pricing).

### Example output

`funding_rates` for `BTCUSDT`, cut down to one exchange set:

```json
{
  "as_of": "2026-12-01T10:54:27Z",
  "interval_hours": 8,
  "rows": [{
    "symbol": "BTCUSDT",
    "exchanges": {
      "binance": {"rate_pct": 0.0084, "interval_h": 8.0, "annual_pct": 9.2, "next_min": 306,
                  "mark": 61227.15, "index": 61257.69, "basis_pct": -0.0499},
      "bybit":   {"rate_pct": 0.01,   "interval_h": 8.0, "annual_pct": 10.95, "next_min": 306,
                  "mark": 61230.16, "index": 61255.06, "basis_pct": -0.0406},
      "okx":     {"rate_pct": 0.0058, "interval_h": 8.0, "annual_pct": 6.35,  "next_min": 306,
                  "mark": null, "index": null, "basis_pct": null}
    },
    "spread_pct": 4.6,
    "highest": {"exchange": "bybit", "annual_pct": 10.95},
    "lowest":  {"exchange": "okx",   "annual_pct": 6.35}
  }]
}
```

`vwap` priced into the real order book returns the execution price and the slippage you would pay:

```json
{"tool": "vwap", "result": {"symbol": "BTCUSDT", "side": "buy", "size_usd": 10000.0,
 "mid": 61225.55, "avg_price": 61225.6, "slippage_bps": 0.01, "levels_used": 1,
 "filled_usd": 10000.0, "enough_liquidity": true, "spread_bps": 0.02,
 "as_of": "2026-12-01T10:54:29Z"}}
```

`basis` adds the spot premium on top of the mark/index gap:

```json
{"tool": "basis", "result": {"symbol": "BTCUSDT", "as_of": "2026-12-01T10:54:28Z",
 "spot": 61253.98,
 "exchanges": {
   "binance": {"mark": 61227.15, "index": 61257.69, "basis_pct": -0.0499,
               "funding_annual_pct": 9.2, "spot_premium_pct": -0.0438},
   "bybit":   {"mark": 61230.16, "index": 61255.06, "basis_pct": -0.0406,
               "funding_annual_pct": 10.95, "spot_premium_pct": -0.0389}}}}
```

Fields that cannot be computed honestly come back as `null` — OKX publishes no mark price in that
endpoint, so the basis for it is `null` rather than a guess.

## Install

### Claude Code

```bash
claude mcp add --transport http fundingscope \
  https://fundingscope.tech/mcp \
  --header "X-API-Key: cd_trial_your_key"
```

### Cursor / any client that reads `mcp.json`

```json
{
  "mcpServers": {
    "fundingscope": {
      "url": "https://fundingscope.tech/mcp",
      "headers": { "X-API-Key": "cd_trial_your_key" }
    }
  }
}
```

### Any client, raw JSON-RPC

```bash
curl -s https://fundingscope.tech/mcp \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: cd_trial_your_key' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call",
       "params":{"name":"funding_spread","arguments":{"limit":5}}}'
```

`initialize`, `tools/list`, `tools/call` and `ping` are all supported, so any spec-compliant client works without a wrapper.

### stdio clients (Claude Desktop, catalogs that only speak stdio)

```bash
docker build -t fundingscope-mcp .
docker run -i --rm -e FUNDINGSCOPE_API_KEY=cd_trial_your_key fundingscope-mcp
```

Claude Desktop entry (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "fundingscope": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "-e", "FUNDINGSCOPE_API_KEY", "fundingscope-mcp"],
      "env": { "FUNDINGSCOPE_API_KEY": "cd_trial_your_key" }
    }
  }
}
```

From source, no Docker and no dependencies (Python 3.9+):

```bash
pip install -e .
FUNDINGSCOPE_API_KEY=cd_trial_your_key fundingscope-mcp
```

The bridge (`python -m fundingscope_mcp`) answers `initialize`, `ping` and `tools/list` from the bundled `tools.json`, forwards everything else to `https://fundingscope.tech/mcp`, and rewrites the response `id` so clients always see their own. `FUNDINGSCOPE_URL` points it at another deployment, `FUNDINGSCOPE_TIMEOUT` (seconds, default 45) caps an upstream call.

Note that catalogs usually run introspection with no key: `tools/list` works anonymously, `tools/call` returns the standard "get a free key" error pointing at the sign-in page.

## Getting a key

1. Open <https://fundingscope.tech/auth/login> and sign in with Telegram (email and OAuth are being wired up).
2. Press **Get a free key** — 300 calls, valid 7 days, no card, one per account.
3. Copy the `cd_trial_…` key into `X-API-Key`.

Plans: trial 300 units (7 days), free 1 000 units/month, pro $19 / 25 000 units, desk $49 / 250 000,
team $99 / 1 000 000. A repeat call for the same symbol within a minute costs 1 unit instead of 3.
Paid top-ups are crypto only: USDT on BEP-20 or TRC-20, and native TON — the checkout watches the chain
and credits the balance on confirmation.

## REST fallback

Same data, one HTTP call, no protocol:

```bash
curl -s -X POST https://fundingscope.tech/v1/tools/funding_spread \
  -H 'Content-Type: application/json' -H 'X-API-Key: cd_trial_your_key' \
  -d '{"args":{"limit":5}}'
```

`GET /v1/tools` lists every tool with its parameters, `GET /v1/plans` the plans, `GET /health` liveness.

## Notes on the data

- Everything comes from public exchange endpoints; no user accounts, no trading keys, no order placement. The server is read-only by design.
- Responses carry `as_of` timestamps, and per-exchange `errors` are reported instead of being silently swallowed — if OKX times out you see it, not a quietly shorter list.
- Figures that cannot be computed honestly (missing order book, unknown funding interval) are returned as `null` with a reason, never as a plausible-looking guess.

## Versioning and security

Releases follow the `mcp-vX.Y.Z` tags; see [CHANGELOG.md](CHANGELOG.md). The tool schemas in
`src/fundingscope_mcp/tools.json` are refreshed with `sync_tools.py`, so a client that introspects the
bridge sees exactly what the server serves.

Security issues: [SECURITY.md](SECURITY.md). Please do not open public issues for vulnerabilities.

## Development

```bash
pip install -e . pytest
python -m pytest -q          # 10 tests, no network: a stub HTTP server stands in for the endpoint

python sync_tools.py         # refresh src/fundingscope_mcp/tools.json from the live endpoint
```

The bridge is stdlib-only on purpose: a Docker image that builds in seconds and cannot rot when a transitive dependency moves.

## Listings

- [Glama](https://glama.ai/mcp/servers/tordagaz-ops/fundingscope-mcp) — indexed, release 1.0.0 (1 Dec 2026)
- [Official MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=fundingscope) —
  `io.github.tordagaz-ops/fundingscope`

## License

MIT for this repository's contents. The hosted service is proprietary; use of the endpoint is governed by the terms on the site.

# Kalshi Bridge

A hand-written Python 3.10+ / FastAPI MCP teaching project for the **Claude app**.
It exposes read-only Kalshi Predictions, perps, and CF Benchmarks tools. It does
not submit orders, read portfolios, create alerts, or transfer funds. No Node.js,
Claude Code, or MCP SDK is needed.

See the [runnable Python recipes](examples/PYTHON_EXAMPLES.md) and the
[sync, async, and TypeScript comparison](examples/SYNC_ASYNC_TYPESCRIPT.md). For how the
API, Claude, CI, and the local Docker demo fit together, see the
[architecture and CI guide](docs/ARCHITECTURE_AND_CI.md). To try the same MCP server with a local model,
see the [Transformers CUDA client](clients/README.md).

## Start here

Pick a folder below. Its README lists the files, what they do, and how to run,
extend, or upgrade that part of the project. Run commands from the repository
root unless the folder says otherwise.

| If you want to learn… | Go here |
| --- | --- |
| How FastAPI serves MCP and how tools read data | [bridge/](bridge/README.md) |
| How requests work in sync Python, async Python, and TypeScript | [examples/](examples/README.md) |
| How to use a local model with PyTorch CUDA | [clients/](clients/README.md) |
| How to connect another service like RavenCalc | [integrations/](integrations/README.md) |
| How to check something without prompting a model | [monitors/](monitors/README.md) |
| What to install and why | [requirements/](requirements/README.md) |
| How the pieces fit together and which tools exist | [docs/](docs/README.md) |
| How to run the local Docker demo | [deployment/](deployment/README.md) |
| How to test a change | [tests/](tests/README.md) and [GitHub Actions](.github/README.md) |
| What the old JavaScript prototype did | [legacy-js/](legacy-js/README.md) |
| Which licenses apply | [legal/](legal/README.md) |

## 1. Add the hosted bridge to the Claude app (Desktop or web)

Set `DEMO_FIXTURES=1` for a credential-free first run. Set `BRIDGE_TOKEN` to a new 64-character hex string. Generate one locally
with `python -c "import secrets; print(secrets.token_hex(32))"`. In a trusted
environment, first install `python -m pip install -r requirements/requirements.txt`,
then run `python -m bridge.server`. FastAPI runs on Uvicorn and binds to `127.0.0.1:8787` by default
and requires the token. Place a rate-limited HTTPS reverse proxy in front
of `/mcp`, forward the Authorization header, and don't log it. An explicit
`BRIDGE_ALLOWED_ORIGINS` list is available for clients that send an Origin
header. Don't wildcard this list.

In Claude, go to **Connectors → + (or Add) → Custom → Web** if shown.
Enter your hosted HTTPS `/mcp` URL. Choose **No sign in** for this fixed-token
example and add the request header `Authorization: Bearer <your bridge token>`.
Claude's hosted connector cannot reach your PC's localhost URL. Test with
fixtures first: “Use Kalshi Bridge to check exchange status and tell me
whether the result is live or synthetic.”

This is a small, stateless Streamable HTTP teaching implementation of
`initialize`, `ping`, `tools/list`, and `tools/call`. It does not expose an SSE
stream. Use managed authentication and a review
of data entitlements before offering a shared deployment.

## 2. Read-only tool reference

The bridge offers **51 read-only tools**, including all **45 unauthenticated
Predictions GET operations** in the supplied Kalshi 3.38.0 specification.
See [API coverage](docs/COVERAGE.md) for every route and what is not exposed.

- Exchange and fees: status, schedule, freshness timestamp, and series/event fee changes.
- Discovery: series, markets, events, milestones, collections, targets, and search filters.
- Data: single and batch order books, public trades, candles, live data, weather, and historical endpoints.
- Other feeds: perps listings, CF Benchmarks indices/latest/history, and short public WebSocket samples.

Candlesticks need a start and end in **Unix seconds** and an interval of 1, 60,
or 1440 minutes. The bridge caps a candle request to 500 periods across up to ten
tickers. For paginated trades and markets, pass back the returned `cursor` to
read the next page; don't make up a cursor. Series browsing returns a bounded
sample. Filter by exact `category` or `tags` if the upstream response is too large.

Try: “Check whether the exchange is active, then list five open markets.
Say whether this is demo, production, or fixture data.” In fixture mode, try
the last hour of candles ending at `1767229200` for series `EXAMPLE-SERIES`
and market `EXAMPLE-MARKET`. The fixtures are illustrative and not a live feed.

## 3. Run the tests

From the project directory:

```sh
python -m pip install -r requirements/requirements-dev.txt
python -m unittest discover -s tests -v
```

Use a virtual environment for the install. MCP over stdio works with the Python standard library in fixture mode.
FastAPI and Uvicorn serve the hosted HTTP endpoint.
`cryptography` is used for live Kalshi signing and signing tests.

### Optional developer check: Claude Code over stdio

Enable the bundled fake data before starting Claude Code:

| Shell | Command |
| --- | --- |
| PowerShell | `$env:DEMO_FIXTURES = '1'` |
| Bash or zsh | `export DEMO_FIXTURES=1` |

From the project directory, register the process:

```sh
claude mcp add --transport stdio market-data -- python -m bridge.server --stdio
```

Use `python3` or the absolute path to your virtual environment's Python if
that's how you launch Python. If updating the older Node setup, remove the
old entry first with `claude mcp remove market-data` (in the same scope).
Launch Claude Code from the same directory and shell, check `/mcp`, and ask:
“Use market-data to read BRTI. Tell me whether this is fixture or live.”
The fixture result says **FIXTURE - NOT LIVE**.

## 4. Switch on live data

Unset `DEMO_FIXTURES`. `list_perps` defaults to [Kalshi's demo market API](https://docs.kalshi.com/margin);
`KALSHI_ENV` also selects the environment for the Predictions GET tools above.
Set `KALSHI_ENV=production` for production data; the public Predictions methods do not send Kalshi credentials.

- For the [Kalshi CF Benchmarks passthrough](https://docs.kalshi.com/cfbenchmarks/rest-passthrough),
  keep `CFB_ROUTE=kalshi` and set `KALSHI_API_KEY_ID` plus the absolute path
  in `KALSHI_PRIVATE_KEY_FILE`. This endpoint uses production and requires
  entitlement, independently of `KALSHI_ENV`. Signing excludes the query string.
- For the [direct CF Benchmarks API](https://docs.cfbenchmarks.com/api/),
  set `CFB_ROUTE=direct`, `CFB_USERNAME`, and `CFB_API_KEY` using your own
  licensed credentials.

Provider credentials stay on the bridge. Never put them in Claude, URLs,
Git, or logs. Test results use fixture data and generated test keys; a live
account and Claude's hosted connection were not used to run the tests.

### Optional: sample Kalshi's public WebSocket feeds

For fixture samples, no extra install is needed. Try “Sample public trades for
EXAMPLE-MARKET and say if it's synthetic.” For live samples, install
`requirements/requirements-websocket.txt` and configure a dedicated Kalshi market-data key
using `KALSHI_WS_KEY_ID` and `KALSHI_WS_PRIVATE_KEY_FILE` on the server.
The key must match `KALSHI_ENV`. Kalshi [requires an authenticated handshake](https://docs.kalshi.com/getting_started/quick_start_websockets)
even for public feed messages. Each call filters to 1–10 selected markets, waits
up to five seconds after subscribing, and closes the connection. An empty
sample does not mean a market is inactive.

CF Benchmarks tools are distinct from the Predictions list. The index history
tool accepts a UTC timestamp ending in `Z` and requests a one-hour
window. Availability depends on your license or Kalshi entitlement. If the
upstream response exceeds the byte cap, the bridge returns an error, not an
incomplete series presented as complete.

## License and provider data

The original code and documentation are [MIT licensed](legal/LICENSE).
That license doesn't grant rights to provider data, APIs, names, or logos.
The fixtures are synthetic. This is an independent project and is not
endorsed by either provider. Check applicable terms and entitlements before
hosting or redistributing provider data.

Keep local environments outside the checkout or inside a folder that ignores
them. Pass secrets through the environment or a secret manager; do not create
credential files at the repository root.

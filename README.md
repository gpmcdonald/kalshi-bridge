# Kalshi Bridge

A hand-written Python 3.10+ / FastAPI MCP teaching project. It exposes only two
read-only tools: `list_perps` and `get_index_value`. It does not submit
orders, read portfolios, create alerts, or transfer funds. No Node.js or
MCP SDK is needed.

## 1. Run the tests

From the project directory:

```sh
python -m pip install -r requirements-dev.txt
python -m unittest -v
```

Use a virtual environment for the install. MCP over stdio works with the Python standard library in fixture mode.
FastAPI and Uvicorn serve the hosted HTTP endpoint.
`cryptography` is used for live Kalshi signing and signing tests.

## 2. Connect locally to Claude Code

Enable the bundled fake data before starting Claude Code:

| Shell | Command |
| --- | --- |
| PowerShell | `$env:DEMO_FIXTURES = '1'` |
| Bash or zsh | `export DEMO_FIXTURES=1` |

From the project directory, register the process:

```sh
claude mcp add --transport stdio market-data -- python ./server.py --stdio
```

Use `python3` or the absolute path to your virtual environment's Python if
that's how you launch Python. If updating the older Node setup, remove the
old entry first with `claude mcp remove market-data` (in the same scope).
Launch Claude Code from the same directory and shell, check `/mcp`, and ask:
“Use market-data to read BRTI. Tell me whether this is fixture or live.”
The fixture result says **FIXTURE - NOT LIVE**.

## 3. Connect a hosted bridge to Claude Desktop or web

Set `BRIDGE_TOKEN` to a new 64-character hex string. Generate one locally
with `python -c "import secrets; print(secrets.token_hex(32))"`. In a trusted
environment, first install `python -m pip install -r requirements.txt`,
then run `python server.py`. FastAPI runs on Uvicorn and binds to `127.0.0.1:8787` by default
and requires the token. Place a rate-limited HTTPS reverse proxy in front
of `/mcp`, forward the Authorization header, and don't log it. An explicit
`BRIDGE_ALLOWED_ORIGINS` list is available for clients that send an Origin
header. Don't wildcard this list.

In Claude, go to **Connectors → + (or Add) → Custom → Web** if shown.
Enter your hosted HTTPS `/mcp` URL. Choose **No sign in** for this fixed-token
example and add the request header `Authorization: Bearer <your bridge token>`.
Claude's hosted connector cannot reach your PC's localhost URL. Test with
fixtures first.

This is a small, stateless Streamable HTTP teaching implementation of
`initialize`, `ping`, `tools/list`, and `tools/call`. It does not expose an SSE
stream. Use managed authentication and a review
of data entitlements before offering a shared deployment.

## 4. Switch on live data

Unset `DEMO_FIXTURES`. `list_perps` defaults to [Kalshi's demo market API](https://docs.kalshi.com/margin);
set `KALSHI_ENV=production` only if the production endpoint is available to you.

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

## License and provider data

The original code and documentation are [MIT licensed](LICENSE).
That license doesn't grant rights to provider data, APIs, names, or logos.
The fixtures are synthetic. This is an independent project and is not
endorsed by either provider. Check applicable terms and entitlements before
hosting or redistributing provider data.

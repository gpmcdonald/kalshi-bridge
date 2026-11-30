# Kalshi Bridge

A dependency-free Node.js 22+ teaching project. It exposes two narrowly scoped,
read-only tools: list_perps and get_index_value. No trading, portfolio data,
alerts, transfers, or arbitrary requests are implemented.

## 1. Try it locally
Run node --test server.test.mjs. In PowerShell, set $env:DEMO_FIXTURES='1'.
Register it from the extracted project directory:
  claude mcp add --transport stdio market-data -- node ./server.mjs --stdio
Launch Claude Code from that same directory and shell and check /mcp.
Ask: "Use market-data to read BRTI. Tell me if it's fixture or live."
Fixture responses say FIXTURE - NOT LIVE. Unset DEMO_FIXTURES to request live data.

## 2. Use live providers
- list_perps defaults to the Kalshi demo host. Set KALSHI_ENV=production for the
  production host if available. The test returns only selected market metadata.
- get_index_value defaults to CFB_ROUTE=kalshi. Supply KALSHI_API_KEY_ID and
  KALSHI_PRIVATE_KEY_FILE (an absolute path to your existing key). The benchmark
  passthrough is production and requires Kalshi entitlement; switching
  KALSHI_ENV to demo does not change that.
- Or set CFB_ROUTE=direct and supply licensed CFB_USERNAME and CFB_API_KEY.
- Never put keys into Claude chats, URLs or Git. Review data licensing before hosting.

## 3. Use the browser or desktop Custom connector
If you only need Kalshi's public data, add https://api.elections.kalshi.com/mcp
directly with No sign in. For this custom bridge, set BRIDGE_TOKEN to a fresh
64-character hex token (node -p "require('node:crypto').randomBytes(32).toString('hex')").
Run node server.mjs on a trusted host. It binds to 127.0.0.1:8787 by default.
Put an HTTPS reverse proxy on that host in front of /mcp, preserving POST
and Authorization. Set rate limits and do not log authorization headers.
In Claude, open Connectors > + (or Add) > Custom > Web if shown. Enter your
hosted HTTPS /mcp URL and your bridge token as an Authorization: Bearer header
under Request headers. Do not supply the upstream API keys to Claude.
The app's Custom form cannot reach your localhost URL.
If a browser Origin is required by your chosen client, explicitly allow its
verified origin via BRIDGE_ALLOWED_ORIGINS. Do not wildcard origins.

The custom HTTP bridge is a stateless teaching implementation of MCP
Streamable HTTP with a small legacy initialize/list/call flow. Use an official
SDK and managed auth if converting it into a multi-user deployment.
The automated tests use fixtures and generated test keys; live account access
and an authenticated Claude session were not tested.

## License and provider data

Original bridge code and documentation: [MIT](LICENSE). The code license does
not grant rights to Kalshi or CF Benchmarks data, APIs, names, or logos. This
is an independent project, not affiliated with or endorsed by either provider.
The bundled fixtures are synthetic. Review the providers' applicable terms and
your data entitlements before hosting or redistributing any provider data:
[Kalshi](https://kalshi.com/regulatory/agreement) and
[CF Benchmarks](https://docs.cfbenchmarks.com/api/). Do not commit live payloads,
private keys, tokens, or logs.

# MCP server and data adapters

| File | Job |
| --- | --- |
| `server.py` | FastAPI entry point, authentication and MCP JSON-RPC messages |
| `predictions.py` | Validates and executes public Kalshi Predictions GETs |
| `public_catalog.py` | Route definitions, argument rules and fixture shapes |
| `providers.py` | HTTP access, Kalshi request signing, perps and CF Benchmarks |
| `public_socket.py` | Bounded samples from public WebSocket channels |
| `__init__.py` | Marks this directory as a Python package |

Run `python -m bridge.server` from the repo root with the
[bridge setup](../README.md#1-add-the-hosted-bridge-to-the-claude-app-desktop-or-web).
For a new public route, update the catalog and its validation, add a labeled
fixture and an example, then verify the exact upstream method and URL in
[tests](../tests/README.md). Keep order and account-write routes out.

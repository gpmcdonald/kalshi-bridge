# Sync Python, async Python, and TypeScript

**Sync and async describe how code waits. Python and TypeScript describe
what language the code is written in.** These are separate choices.
TypeScript can use async code, just like Python. It is not required for MCP.

## Same job, three ways

Imagine opening the exchange schedule and status in two browser tabs. With
**sync Python**, this one script waits for the first answer before it asks for
the second. With **async Python**, one script can ask for both, then do other
work while the network is responding. The **TypeScript** client does the same
overlapping waits as async Python, using JavaScript promises.

| Client | How it calls the bridge | When to use it |
| --- | --- | --- |
| [Sync Python](endpoint_examples.py) | A blocking HTTP call returns before the next one starts. | A simple script, one-off checks, or a tool that runs in a worker thread. |
| [Async Python](async_example.py) | `await` yields while HTTP waits; `asyncio.gather` starts both independent reads. | Many concurrent network requests or long-lived I/O. |
| [TypeScript](typescript_example.ts) | `fetch` returns a promise; `Promise.all` waits for both independent reads. | A Node or TypeScript project that already speaks HTTP. |

Async does not make the provider answer faster, bypass rate limits, or
automatically use extra CPU cores. Two `await` calls written one after
another are still sequential. Use concurrency only for independent calls.
Wait for a market lookup before using the returned ticker to fetch its order
book. TypeScript helps catch mistakes in your code before running it. It
doesn't validate the JSON Kalshi sends by itself.

## Where this fits in Kalshi Bridge

```text
Claude app or Python/TypeScript client
    -> POST /mcp (MCP JSON-RPC over HTTPS)
    -> FastAPI route reads the request asynchronously
    -> worker thread runs the blocking Python provider code
    -> Kalshi REST GET or a short, separate WebSocket sample
```

The POST is the **MCP transport**. It does not place a trade. The provider REST
calls are GETs. The main [server](../bridge/server.py) is already a hybrid: it uses async
FastAPI for request handling, and a worker thread for blocking upstream code.
Declaring a function `async def` doesn't make `requests.get()` or
`urllib.request.urlopen()` nonblocking. Keep it in a worker thread, or switch
the network client to an async library and await it.

**What I’d use here:** keep Python/FastAPI as the server. Use the sync script
to debug one endpoint at a time. Use the async client if you need several
independent reads at once. Use the TypeScript client only when calling the
bridge from a TypeScript project. Claude doesn't care which language the
server uses as long as the MCP messages match.

## Run all three against the same local server

Use two terminals. In the first, install `requirements-dev.txt` in a Python
virtual environment. Set `DEMO_FIXTURES=1` and set `BRIDGE_TOKEN` to a
64-character hex value generated with `python -c "import secrets; print(secrets.token_hex(32))"`.
Start `python -m bridge.server`. In the second terminal, set the same token.
The clients default to `http://127.0.0.1:8787/mcp`. Don't commit or paste a
live token into a browser frontend.

```sh
python -m examples.endpoint_examples get_exchange_status --bridge
python -m examples.endpoint_examples get_exchange_schedule --bridge
python -m examples.async_example
node examples/typescript_example.ts
```

The Node example uses Node 24+ type stripping. It runs this TypeScript file
without a build step, but Node isn't performing a TypeScript type check.
No Node installation is needed for the FastAPI server or the Claude app.

References: [FastAPI concurrency](https://fastapi.tiangolo.com/async/),
[HTTPX async clients](https://www.python-httpx.org/async/),
[TypeScript types](https://www.typescriptlang.org/docs/handbook/2/everyday-types.html),
[Node TypeScript support](https://nodejs.org/api/typescript.html).

# Connect a local model to Kalshi Bridge

Claude is one **MCP host**: it has a built-in client that discovers and calls
tools. A model served by Ollama returns proposed function calls. The Python
program here is the host/client: it translates those proposals into MCP
requests. The same FastAPI server and token work with both.

```text
Claude app (built-in MCP client) ──────────┐
                                            → Kalshi Bridge /mcp → fixtures or Kalshi
Python client ←→ Ollama (local model) ──────┘
```

## Run it

Install [Ollama](https://docs.ollama.com/capabilities/tool-calling) separately
and start it locally. In a Bash shell, download a tool-capable model:

```sh
ollama pull qwen3
```

In one terminal, from the repo, start the bridge in fixture mode:

```sh
python -m pip install -r requirements.txt
export DEMO_FIXTURES=1
export BRIDGE_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python server.py
```

In another terminal, set `BRIDGE_TOKEN` to the same value (use your local
secret store; don't paste it into GitHub or a model prompt), then run:

```sh
python ollama_example.py --model qwen3 "Use the exchange status tool. Is the exchange active, and is the result live?"
```

The example talks to Ollama on loopback port 11434 and defaults to the bridge
on loopback port 8787. It prints the bridge's own data source after the model
answer; in fixture mode this is `FIXTURE - NOT LIVE`. No Anthropic API key is
needed, and the bridge token never goes to the model. If the model answers
without requesting a tool, the example reports that it retrieved no market data.

## What our code handles

1. Connect with [MCP initialize](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle),
   then send `notifications/initialized`.
2. Read `tools/list`, filter it to four public market-data tools, and translate
   each MCP input schema into an Ollama function schema.
3. Send the question and tool definitions to the model. The model proposes a
   tool name and arguments; our code checks the allowlist and sends
   `tools/call`. The server still validates the arguments.
4. Pass the result back as a tool message and ask the model for the answer.
   This example allows up to three read calls in one round, with no tools
   offered on the final turn.

For your own model, use its function-calling API if it has one and replace the
Ollama adapter, not the bridge. If it only returns text, use a constrained JSON
tool request plus validation, or have your code choose the tool directly.
Either way, the host owns networking and credentials. No training change is
required for a model with working function calling.

The automated tests exercise the flow with FastAPI fixtures and a stub Ollama
HTTP server. They do not download or run model weights.

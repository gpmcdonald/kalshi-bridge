"""Hand-written MCP JSON-RPC bridge. No MCP SDK or order operations."""
import argparse
import hmac
import json
import os
import re
import sys

from bridge.predictions import PREDICTION_TOOLS, ROUTES, call_prediction
from bridge.providers import INDEX_PATTERN, Reader
from bridge.public_socket import CHANNELS, WS_TOOLS, sample_socket

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
MAX_BODY = 16_384
TOOLS = [
    {"name": "list_perps", "description": "Read Kalshi perpetual markets and contract metadata.",
     "inputSchema": {"type": "object", "properties": {"limit": {
         "type": "integer", "minimum": 1, "maximum": 10}}, "additionalProperties": False},
     "annotations": {"readOnlyHint": True}},
    {"name": "get_index_value", "description": "Read one CF Benchmarks index. Fixtures are not live data.",
     "inputSchema": {"type": "object", "properties": {"index_id": {
         "type": "string", "pattern": INDEX_PATTERN, "description": "For example, BRTI or BNBUSD_RTI."}},
         "required": ["index_id"], "additionalProperties": False},
     "annotations": {"readOnlyHint": True}},
]
EXTRA_BENCHMARK_TOOLS = {
    "list_benchmark_indices": ("List CF Benchmarks indices available through the configured data route.", {}),
    "get_benchmark_history": ("Read one hour of CF Benchmarks index values. Data access is entitlement-dependent.",
                              {"index_id": {"type": "string", "pattern": INDEX_PATTERN},
                               "timestamp": {"type": "string", "description": "UTC ISO 8601 timestamp ending in Z."}}),
}
TOOLS += [
    {"name": name, "description": description,
     "inputSchema": {"type": "object", "properties": properties, "required": list(properties),
                     "additionalProperties": False},
     "annotations": {"readOnlyHint": True}}
    for name, (description, properties) in EXTRA_BENCHMARK_TOOLS.items()
]

TOOLS += PREDICTION_TOOLS + WS_TOOLS
TOOL_BY_NAME = {t["name"]: t for t in TOOLS}


def error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle(raw, reader):
    try:
        req = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        return error(None, -32700, "Parse error")
    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
        return error(None, -32600, "Invalid request")
    if "id" not in req:
        return None  # No unsolicited server messages or notification responses.
    req_id, method = req["id"], req.get("method")
    params = req.get("params", {})
    if not isinstance(method, str) or type(req_id) not in (str, int):
        return error(None, -32600, "Invalid request")
    if not isinstance(params, dict):
        return error(req_id, -32602, "Invalid parameters")
    if method == "initialize":
        version = params.get("protocolVersion")
        result = {"protocolVersion": version if version in VERSIONS else VERSIONS[0],
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "kalshi-bridge", "version": "1.3.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments", {})
        if not isinstance(name, str) or name not in TOOL_BY_NAME:
            return error(req_id, -32602, "Tool not available")
        schema = TOOL_BY_NAME[name]["inputSchema"]
        if (not isinstance(args, dict) or not args.keys() <= schema["properties"].keys()
                or not set(schema.get("required", [])) <= args.keys()):
            return error(req_id, -32602, "Invalid tool arguments")
        try:
            if name in ROUTES:
                data = call_prediction(reader, name, args)
            elif name in CHANNELS:
                data = sample_socket(reader.env, name, **args)
            elif name in EXTRA_BENCHMARK_TOOLS:
                data = {"list_benchmark_indices": reader.list_benchmark_indices,
                        "get_benchmark_history": reader.get_benchmark_history}[name](**args)
            else:
                call = reader.list_perps if name == "list_perps" else reader.get_index_value
                data = call(**args)
            result = {"content": [{"type": "text", "text": json.dumps(data, allow_nan=False)}]}
        except ValueError as exc:
            result = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
        except Exception:
            result = {"isError": True, "content": [{"type": "text", "text": "Provider call failed"}]}
    else:
        return error(req_id, -32601, "Method not supported")
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def create_app(reader=None, token=None, origins=(), *, rpc_handler=handle):
    """Serve the hand-written MCP messages over FastAPI."""
    from fastapi import FastAPI
    from starlette.concurrency import run_in_threadpool
    from starlette.requests import ClientDisconnect, Request
    from starlette.responses import JSONResponse, Response

    if not re.fullmatch(r"[0-9a-fA-F]{64}", token or ""):
        raise ValueError("Set BRIDGE_TOKEN to 32 random bytes encoded as hex")
    authorization = ("Bearer " + token).encode()
    origins = frozenset(origins)
    app = FastAPI(title="Kalshi Bridge", docs_url=None, redoc_url=None, openapi_url=None)
    reader = Reader() if reader is None else reader

    def respond(status, result=None, headers=None):
        headers = {"Cache-Control": "no-store", **(headers or {})}
        if result is None:
            return Response(status_code=status, headers=headers)
        return JSONResponse(result, status_code=status, headers=headers)

    @app.api_route("/mcp", methods=["GET", "POST", "DELETE"])
    async def mcp(request: Request):
        if "origin" in request.headers and request.headers["origin"] not in origins:
            return respond(403)
        if not hmac.compare_digest(request.headers.get("authorization", "").encode(), authorization):
            return respond(401, headers={"WWW-Authenticate": "Bearer"})
        if request.method != "POST":
            return respond(405, headers={"Allow": "POST"})
        version = request.headers.get("mcp-protocol-version")
        if version is not None and version not in VERSIONS:
            return respond(400)
        kind = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if kind != "application/json":
            return respond(415)
        length = request.headers.get("content-length")
        if length is not None:
            if not re.fullmatch(r"[0-9]{1,10}", length):
                return respond(400)
            if int(length) > MAX_BODY:
                return respond(413)
        raw = bytearray()
        try:
            async for chunk in request.stream():
                if len(raw) + len(chunk) > MAX_BODY:
                    return respond(413)
                raw.extend(chunk)
        except ClientDisconnect:
            return respond(400)
        result = await run_in_threadpool(rpc_handler, raw, reader)
        return respond(202) if result is None else respond(200, result)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stdio", action="store_true", help="Run using stdin and stdout")
    args = parser.parse_args()
    reader = Reader()
    if args.stdio:
        for line in iter(sys.stdin.buffer.readline, b""):
            result = handle(line, reader)
            if result is not None:
                print(json.dumps(result), flush=True)
        return
    origins = [x.strip() for x in os.environ.get("BRIDGE_ALLOWED_ORIGINS", "").split(",") if x.strip()]
    try:
        import uvicorn
        app = create_app(reader, os.environ.get("BRIDGE_TOKEN"), origins)
        port = int(os.environ.get("PORT", 8787))
    except ImportError:
        parser.error("Install requirements/requirements.txt to run the FastAPI server")
    except ValueError as exc:
        parser.error(str(exc))
    uvicorn.run(app, host="127.0.0.1", port=port, access_log=False)


if __name__ == "__main__":
    main()

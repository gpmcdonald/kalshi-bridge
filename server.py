"""Hand-written MCP JSON-RPC bridge. No MCP SDK or order operations."""
import argparse
import hmac
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from providers import INDEX_IDS, Reader

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
MAX_BODY = 16_384
TOOLS = [
    {"name": "list_perps", "description": "Read Kalshi perpetual markets and contract metadata.",
     "inputSchema": {"type": "object", "properties": {"limit": {
         "type": "integer", "minimum": 1, "maximum": 10}}, "additionalProperties": False},
     "annotations": {"readOnlyHint": True}},
    {"name": "get_index_value", "description": "Read one CF Benchmarks index. Fixtures are not live data.",
     "inputSchema": {"type": "object", "properties": {"index_id": {
         "type": "string", "enum": list(INDEX_IDS)}},
         "required": ["index_id"], "additionalProperties": False},
     "annotations": {"readOnlyHint": True}},
]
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
                  "serverInfo": {"name": "kalshi-bridge", "version": "1.1.0"}}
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


def make_http_server(reader, token, port=8787, origins=()):
    if not re.fullmatch(r"[0-9a-fA-F]{64}", token or ""):
        raise ValueError("Set BRIDGE_TOKEN to 32 random bytes encoded as hex")
    authorization = ("Bearer " + token).encode()
    origins = frozenset(origins)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def log_message(self, *_args):
            pass

        def respond(self, code, result=None, headers=()):
            data = b"" if result is None else json.dumps(result).encode()
            self.send_response(code)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            if data:
                self.send_header("Content-Type", "application/json")
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            if data:
                self.wfile.write(data)

        def authorized(self):
            if self.path != "/mcp":
                self.respond(404)
            elif "Origin" in self.headers and self.headers["Origin"] not in origins:
                self.respond(403)
            elif not hmac.compare_digest(self.headers.get("Authorization", "").encode(), authorization):
                self.respond(401, headers=(("WWW-Authenticate", "Bearer"),))
            else:
                return True
            return False

        def do_GET(self):
            if self.authorized():
                self.respond(405, headers=(("Allow", "POST, GET"),))

        do_DELETE = do_GET

        def do_POST(self):
            if not self.authorized():
                return
            version = self.headers.get("MCP-Protocol-Version")
            if version is not None and version not in VERSIONS:
                return self.respond(400)
            if self.headers.get_content_type() != "application/json":
                return self.respond(415)
            length = self.headers.get("Content-Length", "")
            if not re.fullmatch(r"[0-9]{1,8}", length):
                return self.respond(411)
            if int(length) > MAX_BODY:
                return self.respond(413)
            raw = self.rfile.read(int(length))
            result = handle(raw, reader)
            if result is None:
                self.respond(202)
            else:
                self.respond(200, result)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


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
        with make_http_server(reader, os.environ.get("BRIDGE_TOKEN"),
                              int(os.environ.get("PORT", 8787)), origins) as server:
            print(f"MCP listening at http://127.0.0.1:{server.server_port}/mcp", file=sys.stderr)
            server.serve_forever()
    except ValueError as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

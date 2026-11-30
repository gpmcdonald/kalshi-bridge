"""Opt-in MCP entry point with the existing tools plus a narrow RavenCalc tool."""

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from bridge.providers import NoRedirect
from bridge.server import create_app, error, handle

TOOL_NAME = "ravencalc_differentiate_monomial"
COMPUTE_URL = "http://127.0.0.1:8791/api/compute"
TOOL = {
    "name": TOOL_NAME,
    "description": "Ask local RavenCalc for the exact first derivative of c*x**n.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "coefficient": {"type": "integer", "minimum": -1000, "maximum": 1000},
            "exponent": {"type": "integer", "minimum": 0, "maximum": 20},
        },
        "required": ["coefficient", "exponent"],
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": True},
}


def differentiate(arguments, api_key):
    if not isinstance(arguments, dict) or arguments.keys() != {"coefficient", "exponent"}:
        raise ValueError("Provide integer coefficient and exponent only")
    c, n = arguments["coefficient"], arguments["exponent"]
    if type(c) is not int or type(n) is not int or not (-1000 <= c <= 1000 and 0 <= n <= 20):
        raise ValueError("Coefficient must be -1000 to 1000 and exponent 0 to 20")
    payload = {"operation": "differentiate", "expression": f"({c})*x**{n}", "wrt": "x", "n": 1}
    request = Request(COMPUTE_URL, method="POST", data=json.dumps(payload).encode(), headers={
        "Content-Type": "application/json", "Accept": "application/json", "X-API-KEY": api_key,
    })
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=5) as response:
            raw = response.read(16385)
    except HTTPError as exc:
        status = exc.code
        exc.close()
        raise ValueError(f"RavenCalc returned HTTP {status}") from None
    except (OSError, URLError):
        raise ValueError("RavenCalc is unavailable on the local compute port") from None
    if len(raw) > 16384:
        raise ValueError("RavenCalc response exceeded the limit")
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        raise ValueError("Invalid RavenCalc response") from None
    if (not isinstance(data, dict) or data.get("ok") is not True
            or data.get("operation") != "differentiate" or not isinstance(data.get("result"), str)):
        raise ValueError("RavenCalc did not return a derivative")
    return {"source": "LOCAL RAVENCALC", "expression": payload["expression"], "result": data["result"]}


def make_handler(api_key):
    def rpc(raw, reader):
        # Reuse the core parser and envelope validation. Replace only the
        # unknown-tool response for the one allowlisted integration.
        result = handle(raw, reader)
        if result is None:
            return result
        if result.get("result", {}).get("tools") is not None:
            result["result"]["tools"] = [*result["result"]["tools"], TOOL]
        elif result.get("error", {}).get("code") == -32602 and result["id"] is not None:
            doc = json.loads(raw)
            params = doc.get("params")
            if (doc.get("method") == "tools/call" and isinstance(params, dict)
                    and params.get("name") == TOOL_NAME):
                try:
                    data = differentiate(params.get("arguments"), api_key)
                except ValueError as exc:
                    return error(result["id"], -32602, str(exc))
                return {"jsonrpc": "2.0", "id": result["id"],
                        "result": {"content": [{"type": "text", "text": json.dumps(data)}]}}
        return result
    return rpc


def create_ravencalc_app():
    key = os.environ.get("RAVENCALC_API_KEY", "")
    if not re.fullmatch(r"[!-~]{16,256}", key):
        raise ValueError("Set RAVENCALC_API_KEY to the same local key used by RavenCalc (16+ printable ASCII characters)")
    return create_app(token=os.environ.get("BRIDGE_TOKEN"), rpc_handler=make_handler(key))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(create_ravencalc_app(), host="127.0.0.1", port=8788, access_log=False)

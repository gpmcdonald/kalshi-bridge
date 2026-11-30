"""Check a local demo over HTTP, without using any market-data credentials."""

import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


URL = "http://127.0.0.1:8787/mcp"
OPENER = build_opener(ProxyHandler({}), NoRedirect())


def rpc(method, params=None, *, token=None, version=None, notification=False):
    message = {"jsonrpc": "2.0", "method": method}
    if not notification:
        message["id"] = 1
    if params is not None:
        message["params"] = params
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if version:
        headers["MCP-Protocol-Version"] = version
    request = Request(URL, data=json.dumps(message).encode(), headers=headers, method="POST")
    with OPENER.open(request, timeout=2) as response:
        return response.status, None if response.status == 202 else json.load(response)


def main():
    token = os.environ.get("BRIDGE_TOKEN", "")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", token):
        raise SystemExit("Set BRIDGE_TOKEN to the same 64-digit hex value as the demo server")
    for attempt in range(40):
        try:
            rpc("ping")
        except HTTPError as exc:
            with exc:
                if exc.code != 401:
                    raise SystemExit(f"Expected HTTP 401 without authorization; got {exc.code}") from None
            break
        except (URLError, ConnectionError, TimeoutError):
            if attempt == 39:
                raise SystemExit("Demo did not start on 127.0.0.1:8787") from None
            time.sleep(0.5)
        else:
            raise SystemExit("Request without authorization was accepted")

    _, initialized = rpc("initialize", {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "fixture-smoke-test", "version": "1"},
    }, token=token)
    version = initialized["result"]["protocolVersion"]
    kw = {"token": token, "version": version}
    status, _ = rpc("notifications/initialized", notification=True, **kw)
    if status != 202:
        raise SystemExit(f"Expected HTTP 202 for initialization notification; got {status}")
    _, catalog = rpc("tools/list", **kw)
    if "get_exchange_status" not in {item["name"] for item in catalog["result"]["tools"]}:
        raise SystemExit("Missing get_exchange_status tool")
    _, called = rpc("tools/call", {"name": "get_exchange_status", "arguments": {}}, **kw)
    result = called["result"]
    if result.get("isError") or json.loads(result["content"][0]["text"]).get("source") != "FIXTURE - NOT LIVE":
        raise SystemExit("Exchange status did not return labeled fixture data")
    print("PASS: unauthorized request rejected; MCP initialized, listed tools, and returned fixture data.")


if __name__ == "__main__":
    main()

import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from providers import BENCHMARKS, DEMO, FIXTURE, MARKETS, PROD, Reader, kalshi_headers
from server import create_app, handle


def rpc(method, params=None, req_id=1):
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}


class BridgeTest(unittest.TestCase):
    def test_market_request_is_bounded(self):
        def fake(url, headers):
            self.assertEqual(url, DEMO + MARKETS + "?limit=1")
            self.assertEqual(headers, {})
            return {"markets": [{"ticker": "X", "extra": "excluded"}, {"ticker": "Y"}], "cursor": "abc"}
        reader = Reader({}, fake)
        self.assertEqual(reader.list_perps(1)["markets"], [{"ticker": "X"}])
        self.assertTrue(reader.list_perps(1)["has_more"])
        for bad in (True, 0, 11):
            with self.assertRaises(ValueError):
                reader.list_perps(bad)

    def test_direct_basic_auth(self):
        def fake(url, headers):
            self.assertEqual(url, "https://www.cfbenchmarks.com/api/v1/values?id=BRTI")
            self.assertEqual(headers["Authorization"], "Basic ZXhhbXBsZTpmYWtl")
            return {"serverTime": "fixture", "payload": {"value": "1.23"}}
        reader = Reader({"CFB_ROUTE": "direct", "CFB_USERNAME": "example", "CFB_API_KEY": "fake"}, fake)
        self.assertEqual(reader.get_index_value("BRTI")["payload"]["value"], "1.23")
        with self.assertRaises(ValueError):
            reader.get_index_value("../orders")

    def test_passthrough_signed_path_and_envelope(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519
        key = ed25519.Ed25519PrivateKey.generate()
        def fake(url, headers):
            self.assertEqual(url, PROD + BENCHMARKS + "?id=BRTI")
            self.assertEqual(headers["KALSHI-ACCESS-KEY"], "test")
            key.public_key().verify(base64.b64decode(headers["KALSHI-ACCESS-SIGNATURE"]),
                                    (headers["KALSHI-ACCESS-TIMESTAMP"] + "GET" + BENCHMARKS).encode())
            return {"data": {"payload": {"value": "2.34"}}}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.pem"
            path.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                               serialization.PrivateFormat.PKCS8,
                                               serialization.NoEncryption()))
            reader = Reader({"KALSHI_API_KEY_ID": "test", "KALSHI_PRIVATE_KEY_FILE": str(path)}, fake)
            self.assertEqual(reader.get_index_value("BRTI")["payload"]["value"], "2.34")

    def test_rsa_pss_digest_salt(self):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        hdrs = kalshi_headers("test", key, BENCHMARKS + "?id=ignored", 123)
        digest = hashes.SHA256()
        key.public_key().verify(base64.b64decode(hdrs["KALSHI-ACCESS-SIGNATURE"]),
                               ("123GET" + BENCHMARKS).encode(),
                               padding.PSS(mgf=padding.MGF1(digest), salt_length=32), digest)

    def test_invalid_rpc_and_tool_args(self):
        reader = Reader({"DEMO_FIXTURES": "1"})
        self.assertEqual(handle(b"{", reader)["error"]["code"], -32700)
        for p in ({"name": "place_order"}, {"name": "get_index_value"},
                  {"name": "list_perps", "arguments": {"url": "example"}}):
            self.assertEqual(handle(json.dumps(rpc("tools/call", p)), reader)["error"]["code"], -32602)

    def test_subprocess_stdio(self):
        messages = [rpc("initialize", {"protocolVersion": "2025-11-25"}),
                    rpc("tools/list"), rpc("tools/call", {"name": "get_index_value", "arguments": {"index_id": "BRTI"}})]
        p = subprocess.run([sys.executable, "server.py", "--stdio"], check=True,
                           input="\n".join(map(json.dumps, messages)) + "\n", text=True,
                           capture_output=True, env={**os.environ, "DEMO_FIXTURES": "1"}, timeout=5,
                           cwd=Path(__file__).resolve().parent)
        a, b, c = map(json.loads, p.stdout.splitlines())
        self.assertEqual(a["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual([t["name"] for t in b["result"]["tools"]], ["list_perps", "get_index_value"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in b["result"]["tools"]))
        self.assertEqual(json.loads(c["result"]["content"][0]["text"])["source"], FIXTURE)

    def test_fastapi_transport_and_access_controls(self):
        from fastapi.testclient import TestClient
        reader, token = Reader({"DEMO_FIXTURES": "1"}), "a" * 64
        with self.assertRaises(ValueError):
            create_app(reader, "too short")
        auth = {"Authorization": "Bearer " + token}
        with TestClient(create_app(reader, token)) as client:
            self.assertEqual(client.post("/mcp", json=rpc("tools/list")).status_code, 401)
            self.assertEqual(client.post("/mcp", json=rpc("ping"), headers={
                **auth, "Origin": "https://elsewhere.example"}).status_code, 403)
            self.assertEqual(client.get("/mcp", headers=auth).status_code, 405)
            self.assertEqual(client.post("/mcp", json=rpc("ping"), headers={
                **auth, "MCP-Protocol-Version": "bad"}).status_code, 400)
            self.assertEqual(client.post("/mcp", json={"jsonrpc": "2.0",
                "method": "notifications/initialized"}, headers=auth).status_code, 202)
            self.assertEqual(client.post("/mcp", content=b"{}", headers=auth).status_code, 415)
            self.assertEqual(client.post("/mcp", content=b"x" * 16385, headers={
                **auth, "Content-Type": "application/json"}).status_code, 413)
            self.assertEqual(client.get("/docs").status_code, 404)
            listing = client.post("/mcp", json=rpc("tools/list"), headers=auth)
            self.assertEqual(len(listing.json()["result"]["tools"]), 2)
            data = client.post("/mcp", json=rpc("tools/call", {"name": "list_perps"}), headers=auth)
            self.assertEqual(data.status_code, 200)
            self.assertEqual(json.loads(data.json()["result"]["content"][0]["text"])["source"], FIXTURE)


if __name__ == "__main__":
    unittest.main()

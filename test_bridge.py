import base64
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from providers import BENCHMARKS, DEMO, FIXTURE, MARKETS, PROD, Reader, kalshi_headers
from server import handle, make_http_server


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

    def test_http_transport_and_access_controls(self):
        reader, token = Reader({"DEMO_FIXTURES": "1"}), "a" * 64
        with self.assertRaises(ValueError):
            make_http_server(reader, "too short", 0)
        with make_http_server(reader, token, 0) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            def send(body, extra=None, method="POST"):
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                try:
                    conn.request(method, "/mcp", json.dumps(body), headers={
                        "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                        **(extra or {})})
                    res = conn.getresponse()
                    return res.status, res.read()
                finally:
                    conn.close()
            try:
                auth = {"Authorization": "Bearer " + token}
                self.assertEqual(send(rpc("tools/list"))[0], 401)
                self.assertEqual(send(rpc("tools/list"), {**auth, "Origin": "https://elsewhere.example"})[0], 403)
                self.assertEqual(send({}, auth, method="GET")[0], 405)
                self.assertEqual(send(rpc("ping"), {**auth, "MCP-Protocol-Version": "bad"})[0], 400)
                self.assertEqual(send({"jsonrpc": "2.0", "method": "notifications/initialized"}, auth)[0], 202)
                status, data = send(rpc("tools/call", {"name": "list_perps"}), auth)
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(json.loads(data)["result"]["content"][0]["text"])["source"], FIXTURE)
            finally:
                server.shutdown()
                thread.join(3)


if __name__ == "__main__":
    unittest.main()

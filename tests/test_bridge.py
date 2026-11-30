import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from bridge.providers import BENCHMARKS, DEMO, FIXTURE, MARKETS, PROD, Reader, kalshi_headers
from bridge.predictions import ROUTES
from bridge.public_catalog import PUBLIC_ROUTES, CSV_PARAMS
from bridge.public_socket import CHANNELS, PATH as WS_PATH, sample_socket
from bridge.server import EXTRA_BENCHMARK_TOOLS, create_app, handle


def rpc(method, params=None, req_id=1):
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}


CANDLE = {"start_ts": 1767225600, "end_ts": 1767229200, "period_interval": 60}
PREDICTION_CASES = {
    "get_exchange_status": ("/exchange/status", {}, {}),
    "get_exchange_schedule": ("/exchange/schedule", {}, {}),
    "get_user_data_timestamp": ("/exchange/user_data_timestamp", {}, {}),
    "get_series_fee_changes": ("/series/fee_changes", {"series_ticker": "TEST", "show_historical": True},
                               {"series_ticker": ["TEST"], "show_historical": ["true"]}),
    "get_series": ("/series/TEST", {"series_ticker": "TEST"}, {}),
    "list_series": ("/series", {"category": "Sports & Games", "limit": 1}, {"category": ["Sports & Games"]}),
    "get_market": ("/markets/TEST-A", {"ticker": "TEST-A"}, {}),
    "list_markets": ("/markets", {"status": "open", "cursor": "a+b/="},
                     {"status": ["open"], "cursor": ["a+b/="], "limit": ["100"]}),
    "get_trades": ("/markets/trades", {"ticker": "TEST-A", "is_block_trade": False},
                   {"ticker": ["TEST-A"], "is_block_trade": ["false"], "limit": ["100"]}),
    "get_market_orderbook": ("/markets/TEST-A/orderbook", {"ticker": "TEST-A"}, {"depth": ["10"]}),
    "get_market_orderbooks": ("/markets/orderbooks", {"tickers": ["TEST-A", "TEST-B"]},
                              {"tickers": ["TEST-A", "TEST-B"]}),
    "get_market_candlesticks": ("/series/TEST/markets/TEST-A/candlesticks",
                                {"series_ticker": "TEST", "ticker": "TEST-A", **CANDLE},
                                {k: [str(v)] for k, v in CANDLE.items()}),
    "get_market_candlesticks_batch": ("/markets/candlesticks", {"market_tickers": ["TEST-A", "TEST-B"], **CANDLE},
                                      {"market_tickers": ["TEST-A,TEST-B"], **{k: [str(v)] for k, v in CANDLE.items()}}),
}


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
        p = subprocess.run([sys.executable, "-m", "bridge.server", "--stdio"], check=True,
                           input="\n".join(map(json.dumps, messages)) + "\n", text=True,
                           capture_output=True, env={**os.environ, "DEMO_FIXTURES": "1"}, timeout=5,
                           cwd=Path(__file__).resolve().parents[1])
        a, b, c = map(json.loads, p.stdout.splitlines())
        self.assertEqual(a["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual([t["name"] for t in b["result"]["tools"]], ["list_perps", "get_index_value", *EXTRA_BENCHMARK_TOOLS, *PREDICTION_CASES, *PUBLIC_ROUTES, *CHANNELS])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in b["result"]["tools"]))
        self.assertEqual(json.loads(c["result"]["content"][0]["text"])["source"], FIXTURE)

    def test_prediction_http_calls_construct_exact_allowlisted_get_urls(self):
        from fastapi.testclient import TestClient
        for name, (path, args, query) in PREDICTION_CASES.items():
            with self.subTest(name=name):
                def upstream(url, headers):
                    parsed = urlsplit(url)
                    self.assertEqual(f"{parsed.scheme}://{parsed.netloc}", PROD)
                    self.assertEqual(parsed.path, "/trade-api/v2" + path)
                    self.assertEqual(parse_qs(parsed.query), query)
                    self.assertEqual(headers, {})
                    return {"series": [{"ticker": "A"}, {"ticker": "B"}]} if name == "list_series" else {"ok": True}
                token = "a" * 64
                with TestClient(create_app(Reader({"KALSHI_ENV": "production",
                                                   "KALSHI_API_KEY_ID": "never-forward"}, upstream), token)) as client:
                    doc = client.post("/mcp", headers={"Authorization": "Bearer " + token},
                                      json=rpc("tools/call", {"name": name, "arguments": args})).json()
                result = doc["result"]
                self.assertFalse(result.get("isError"), result)
                data = json.loads(result["content"][0]["text"])
                self.assertEqual(data["source"], "Kalshi Predictions production")
                if name == "list_series":
                    self.assertEqual(data["data"], {"series": [{"ticker": "A"}], "truncated": True})

    def test_prediction_fixtures_and_validation_never_contact_upstream(self):
        def never(*args):
            self.fail("Unexpected upstream request")
        reader = Reader({"DEMO_FIXTURES": "1"}, never)
        for name, (_, args, _) in PREDICTION_CASES.items():
            with self.subTest(name=name):
                result = handle(json.dumps(rpc("tools/call", {"name": name, "arguments": args})), reader)["result"]
                self.assertEqual(json.loads(result["content"][0]["text"])["source"], FIXTURE)
        for name, args in (
            ("get_market", {"ticker": "../portfolio"}),
            ("get_market_orderbooks", {"tickers": ["TEST", "TEST"]}),
            ("get_trades", {"limit": True}),
            ("list_historical_markets", {"series_ticker": "TEST", "tickers": ["TEST-A"]}),
            ("get_trades", {"min_ts": 100, "max_ts": 10}),
            ("get_market_candlesticks_batch", {"market_tickers": ["TEST"], **CANDLE, "period_interval": 0}),
            ("get_market_candlesticks_batch", {"market_tickers": ["TEST"], **CANDLE, "end_ts": 1767225600000}),
            ("get_market_candlesticks_batch", {"market_tickers": ["A", "B"], **CANDLE,
                                              "end_ts": 1768225600, "period_interval": 1}),
        ):
            with self.subTest(name=name, args=args):
                result = handle(json.dumps(rpc("tools/call", {"name": name, "arguments": args})), reader)["result"]
                self.assertTrue(result["isError"])

    def test_extended_public_catalog_through_http(self):
        from fastapi.testclient import TestClient
        self.assertEqual(len({row[1] for row in ROUTES.values()}), 45)
        token = "f" * 64
        for name, (_, path, properties, required, defaults) in PUBLIC_ROUTES.items():
            with self.subTest(tool=name):
                special = {"start_ts": 1767225600, "end_ts": 1767229200, "period_interval": 60}
                def value(key, schema):
                    return special.get(key, {"array": ["TEST-A", "TEST-B"], "integer": 3,
                                             "boolean": True, "string": "TEST"}[schema["type"]])
                args = {key: value(key, properties[key]) for key in required}
                if name in ("list_events", "list_multivariate_events", "list_historical_markets"):
                    args["tickers"] = ["TEST-A", "TEST-B"]
                expected_query = {**defaults, **args}
                for key in args:
                    if "{" + key + "}" in path:
                        expected_query.pop(key)
                for key in CSV_PARAMS.get(name, ()):
                    if key in args:
                        expected_query[key] = ",".join(args[key])
                expected_query = {k: v if isinstance(v, list) else [str(v)] for k, v in expected_query.items()}
                def request(url, headers):
                    parsed = urlsplit(url)
                    self.assertEqual(parsed.scheme + "://" + parsed.netloc, DEMO)
                    self.assertEqual(parsed.path, "/trade-api/v2" + path.format(**args))
                    self.assertEqual(parse_qs(parsed.query), expected_query)
                    self.assertFalse(headers)
                    return {"example": True}
                params = {"name": name, "arguments": args}
                for reader in (Reader({}, request), Reader({"DEMO_FIXTURES": "1"}, lambda *_: self.fail())):
                    with TestClient(create_app(reader, token)) as client:
                        response = client.post("/mcp", json=rpc("tools/call", params),
                                               headers={"Authorization": "Bearer " + token})
                        self.assertEqual(response.status_code, 200)
                        data = response.json()["result"]
                        self.assertFalse(data.get("isError"), data)
                        payload = json.loads(data["content"][0]["text"])
                        self.assertEqual(payload["source"], FIXTURE if reader.env else "Kalshi Predictions demo")
        for name in ("create_order_v2", "get_balance", "get_api_keys", "get_fills", "cancel_all_orders"):
            reply = handle(json.dumps(rpc("tools/call", {"name": name})), Reader({}))
            self.assertEqual(reply["error"]["code"], -32602)

    def test_cfb_indices_and_history_use_fixed_gets(self):
        calls = []
        def fake(url, headers):
            calls.append(url)
            self.assertEqual(headers["Authorization"], "Basic ZXhhbXBsZTpmYWtl")
            return {"serverTime": "fixture", "payload": [{"value": "123.45"}]}
        reader = Reader({"CFB_ROUTE": "direct", "CFB_USERNAME": "example", "CFB_API_KEY": "fake"}, fake)
        self.assertEqual(reader.list_benchmark_indices()["payload"][0]["value"], "123.45")
        ts = "2026-01-01T00:00:00Z"
        self.assertEqual(reader.get_benchmark_history("BNBUSD_RTI", ts)["index_id"], "BNBUSD_RTI")
        self.assertEqual(calls[0], "https://www.cfbenchmarks.com/api/v1/indices")
        parsed = urlsplit(calls[1])
        self.assertEqual(parsed.path, "/api/v1/history/values")
        self.assertEqual(parse_qs(parsed.query), {"id": ["BNBUSD_RTI"], "timespan": ["HOUR"], "timestamp": [ts]})
        with self.assertRaises(ValueError):
            reader.get_benchmark_history("BRTI", "2026-02-30T00:00:00Z")
        self.assertEqual(len(calls), 2)

    def test_public_socket_fixture_http(self):
        from fastapi.testclient import TestClient
        token = "f" * 64
        with TestClient(create_app(Reader({"DEMO_FIXTURES": "1"}), token)) as client:
            for name, channel in CHANNELS.items():
                args = {"market_tickers": ["TEST-A"]}
                r = client.post("/mcp", json=rpc("tools/call", {"name": name, "arguments": args}),
                                headers={"Authorization": "Bearer " + token}).json()["result"]
                result = json.loads(r["content"][0]["text"])
                self.assertEqual(result["source"], FIXTURE)
                self.assertEqual(result["channel"], channel)
                self.assertEqual(result["messages"][0]["market_ticker"], "TEST-A")

    def test_public_socket_connection_signs_path_and_filters_and_closes(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519
        key = ed25519.Ed25519PrivateKey.generate()
        for name, channel in CHANNELS.items():
            with self.subTest(channel=channel), tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "fixture.pem"
                path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                   serialization.NoEncryption()))
                test = self
                closed = []
                class Peer:
                    def __enter__(self):
                        return self
                    def __exit__(self, *_):
                        closed.append(True)
                    def send(self, msg):
                        test.assertEqual(json.loads(msg), {"id": 1, "cmd": "subscribe",
                                         "params": {"channels": [channel], "market_tickers": ["TEST"]}})
                    def recv(self, timeout):
                        test.assertTrue(0 < timeout <= 3)
                        return json.dumps(next(frames))
                frames = iter([{"type": "subscribed"}, {"type": "fill", "msg": {"market_ticker": "TEST"}},
                               {"type": channel, "msg": {"market_ticker": "OTHER"}},
                               {"type": channel, "msg": {"market_ticker": "TEST"}}])
                def connect(url, additional_headers, **kwargs):
                    self.assertEqual(url, "wss://external-api-ws.demo.kalshi.co" + WS_PATH)
                    self.assertIsNone(kwargs["proxy"])
                    self.assertEqual(additional_headers["KALSHI-ACCESS-KEY"], "example")
                    key.public_key().verify(base64.b64decode(additional_headers["KALSHI-ACCESS-SIGNATURE"]),
                         (additional_headers["KALSHI-ACCESS-TIMESTAMP"] + "GET" + WS_PATH).encode())
                    return Peer()
                env = {"KALSHI_WS_KEY_ID": "example", "KALSHI_WS_PRIVATE_KEY_FILE": str(path)}
                observed = sample_socket(env, name, ["TEST"], limit=1, connect=connect)
                self.assertEqual(observed["messages"], [{"market_ticker": "TEST"}])
                self.assertFalse(observed["window_ended"])
                self.assertTrue(closed)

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
            self.assertEqual(len(listing.json()["result"]["tools"]), 51)
            data = client.post("/mcp", json=rpc("tools/call", {"name": "list_perps"}), headers=auth)
            self.assertEqual(data.status_code, 200)
            self.assertEqual(json.loads(data.json()["result"]["content"][0]["text"])["source"], FIXTURE)


if __name__ == "__main__":
    unittest.main()

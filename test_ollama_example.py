import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from fastapi.testclient import TestClient

from ollama_example import ALLOWED, ask
from providers import Reader
from server import create_app


class OllamaExampleTest(unittest.TestCase):
    def setUp(self):
        self.token = "f" * 64
        self.client = TestClient(create_app(Reader({"DEMO_FIXTURES": "1"}), self.token))
        self.addCleanup(self.client.close)
        self.methods = []

    def mcp(self, doc, version=None):
        headers = {"Authorization": f"Bearer {self.token}"}
        if version:
            headers["MCP-Protocol-Version"] = version
        self.methods.append(doc["method"])
        response = self.client.post("/mcp", headers=headers, json=doc)
        response.raise_for_status()
        return response.json() if response.content else None

    @staticmethod
    def tool(name, args=None):
        return {"function": {"name": name, "arguments": {} if args is None else args}}

    def test_fixture_round_trip_through_ollama_http(self):
        requests = []
        responses = [
            {"role": "assistant", "content": "", "tool_calls": [self.tool("get_exchange_status")]},
            {"role": "assistant", "content": "The fixture says the exchange is active."},
        ]

        class Stub(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, self.headers.get("Authorization"), payload))
                body = json.dumps({"message": responses[len(requests) - 1]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with ThreadingHTTPServer(("127.0.0.1", 0), Stub) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with patch("ollama_example.OLLAMA_URL", f"http://127.0.0.1:{server.server_port}/api/chat"):
                    answer, sources = ask("Is the exchange open?", "qwen3", self.mcp)
            finally:
                server.shutdown()
                thread.join()
        self.assertIn("fixture", answer)
        self.assertEqual(sources, [("get_exchange_status", "FIXTURE - NOT LIVE")])
        self.assertEqual(self.methods, ["initialize", "notifications/initialized", "tools/list", "tools/call"])
        self.assertEqual([x[:2] for x in requests], [("/api/chat", None), ("/api/chat", None)])
        first, second = (x[2] for x in requests)
        self.assertEqual({t["function"]["name"] for t in first["tools"]}, ALLOWED)
        self.assertNotIn("tools", second)
        self.assertEqual(second["messages"][-1]["tool_name"], "get_exchange_status")
        self.assertEqual(json.loads(second["messages"][-1]["content"])["source"], "FIXTURE - NOT LIVE")

    def test_rejects_an_unapproved_batch_before_any_call(self):
        def model(_):
            return {"role": "assistant", "tool_calls": [
                self.tool("get_exchange_status"), self.tool("sample_public_trades")]}
        with self.assertRaisesRegex(ValueError, "unapproved"):
            ask("Read status", "qwen3", self.mcp, model)
        self.assertNotIn("tools/call", self.methods)

    def test_no_tool_means_no_data(self):
        with self.assertRaisesRegex(ValueError, "no market data"):
            ask("Read status", "qwen3", self.mcp, lambda _: {"content": "It is open."})
        self.assertNotIn("tools/call", self.methods)


if __name__ == "__main__":
    unittest.main()

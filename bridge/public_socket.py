"""Small, bounded samples of public Kalshi WebSocket market data."""

import json
import time
from pathlib import Path
from threading import BoundedSemaphore

from bridge.predictions import TICKERS, check
from bridge.providers import FIXTURE, kalshi_headers

PATH = "/trade-api/ws/v2"
HOSTS = {"demo": "wss://external-api-ws.demo.kalshi.co",
         "production": "wss://external-api-ws.kalshi.com"}
CHANNELS = {"sample_market_ticker": "ticker", "sample_public_trades": "trade"}
LIMIT = {"type": "integer", "minimum": 1, "maximum": 20, "default": 5}
SECONDS = {"type": "integer", "minimum": 1, "maximum": 5, "default": 3}
CONCURRENCY = BoundedSemaphore(2)
WS_TOOLS = [
    {"name": name, "description": f"Take a short sample from the public Kalshi {channel} feed for selected markets. "
     "An empty sample can mean no events arrived in time; not a continuous stream.",
     "inputSchema": {"type": "object", "properties": {"market_tickers": TICKERS, "limit": LIMIT,
                                                    "seconds": SECONDS},
                     "required": ["market_tickers"], "additionalProperties": False},
     "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": True}}
    for name, channel in CHANNELS.items()
]


def sample_socket(env, name, market_tickers, limit=5, seconds=3, *, connect=None):
    channel = CHANNELS[name]
    check("market_tickers", market_tickers, TICKERS)
    check("limit", limit, LIMIT)
    check("seconds", seconds, SECONDS)
    if env.get("DEMO_FIXTURES") == "1":
        return {"source": FIXTURE, "channel": channel, "messages": [
            {"market_ticker": market_tickers[0],
             **({"price_dollars": "0.4200"} if channel == "ticker" else {"yes_price_dollars": "0.4200"})}
        ], "window_ended": True}
    environment = env.get("KALSHI_ENV", "demo")
    if environment not in HOSTS:
        raise ValueError("KALSHI_ENV must be demo or production")
    key_id, key_path = env.get("KALSHI_WS_KEY_ID"), env.get("KALSHI_WS_PRIVATE_KEY_FILE")
    if not key_id or not key_path:
        raise ValueError("Configure a Kalshi market-data key on the bridge to enable live socket samples")
    try:
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        if connect is None:
            from websockets.sync.client import connect
    except ImportError:
        raise ValueError("Install requirements/requirements-websocket.txt for live socket samples") from None
    try:
        key = load_pem_private_key(Path(key_path).read_bytes(), password=None)
        headers = kalshi_headers(key_id, key, PATH)
    except (ValueError, TypeError, OSError):
        raise ValueError("Could not load the configured WebSocket key") from None
    if not CONCURRENCY.acquire(blocking=False):
        raise ValueError("WebSocket sample limit reached; retry shortly")
    result = []
    try:
        with connect(HOSTS[environment] + PATH, additional_headers=headers,
                     open_timeout=4, close_timeout=1, max_size=65536,
                     compression=None, proxy=None) as peer:
            peer.send(json.dumps({"id": 1, "cmd": "subscribe",
                                  "params": {"channels": [channel], "market_tickers": market_tickers}}))
            deadline = time.monotonic() + seconds
            frames = 0
            while len(result) < limit and frames < 250:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                try:
                    raw = peer.recv(timeout=remaining)
                except TimeoutError:
                    break
                frames += 1
                frame = json.loads(raw)
                if not isinstance(frame, dict):
                    continue
                if frame.get("type") == "error":
                    raise ValueError("Kalshi rejected the market-data subscription")
                data = frame.get("msg")
                if (frame.get("type") == channel and isinstance(data, dict)
                        and data.get("market_ticker") in market_tickers):
                    result.append(data)
    except ValueError:
        raise
    except Exception:
        raise ValueError("Kalshi WebSocket did not complete; check network, credentials and rate limits") from None
    finally:
        CONCURRENCY.release()
    return {"source": f"Kalshi Predictions {environment} WebSocket", "channel": channel,
            "messages": result, "window_ended": len(result) < limit}

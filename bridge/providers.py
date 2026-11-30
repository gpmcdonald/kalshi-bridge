"""Narrow read-only REST adapter for Kalshi and CF Benchmarks."""
import base64
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

PROD = "https://external-api.kalshi.com"
DEMO = "https://external-api.demo.kalshi.co"
INDEX_PATTERN = r"^[A-Z0-9_-]{1,64}$"
MARKETS = "/trade-api/v2/margin/markets"
BENCHMARKS = "/trade-api/v2/cfbenchmarks/values"
FIXTURE = "FIXTURE - NOT LIVE"


def kalshi_headers(key_id, key, path, timestamp=None):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa

    timestamp = str(time.time_ns() // 1_000_000) if timestamp is None else str(timestamp)
    message = (timestamp + "GET" + path.split("?", 1)[0]).encode()
    if isinstance(key, ed25519.Ed25519PrivateKey):
        signature = key.sign(message)
    elif isinstance(key, rsa.RSAPrivateKey):
        digest = hashes.SHA256()
        signature = key.sign(message, padding.PSS(
            mgf=padding.MGF1(digest), salt_length=digest.digest_size
        ), digest)
    else:
        raise ValueError("Expected an RSA or Ed25519 private key")
    return {
        "KALSHI-ACCESS-KEY": key_id,
        "KALSHI-ACCESS-TIMESTAMP": timestamp,
        "KALSHI-ACCESS-SIGNATURE": base64.b64encode(signature).decode("ascii"),
    }


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_json(url, headers):
    req = Request(url, method="GET", headers={"Accept": "application/json", **headers})
    try:
        with build_opener(NoRedirect()).open(req, timeout=8) as rsp:
            raw = rsp.read(1_048_577)
    except HTTPError as exc:
        status = exc.code
        exc.close()
        hint = ("; check credentials and entitlement" if status in (401, 403)
                else "; wait and retry" if status == 429 else "")
        raise ValueError(f"Upstream HTTP {status}{hint}") from None
    except (URLError, OSError):
        raise ValueError("Data provider was unreachable or timed out") from None
    if len(raw) > 1_048_576:
        raise ValueError("Provider response exceeded the size limit")
    try:
        result = json.loads(raw)
    except (ValueError, UnicodeError):
        raise ValueError("Provider returned invalid JSON") from None
    if not isinstance(result, dict):
        raise ValueError("Unexpected provider response shape")
    return result


class Reader:
    def __init__(self, env=None, get=get_json):
        self.env = os.environ if env is None else env
        self.get = get

    def list_perps(self, limit=5):
        if type(limit) is not int or not 1 <= limit <= 10:
            raise ValueError("limit must be an integer from 1 through 10")
        if self.env.get("DEMO_FIXTURES") == "1":
            return {"source": FIXTURE, "has_more": False,
                    "markets": [{"ticker": "EXAMPLE-PERP", "title": "Example perp", "status": "active"}]}
        environment = self.env.get("KALSHI_ENV", "demo")
        if environment not in ("demo", "production"):
            raise ValueError("KALSHI_ENV must be demo or production")
        host = PROD if environment == "production" else DEMO
        payload = self.get(host + MARKETS + "?" + urlencode({"limit": limit}), {})
        markets = payload.get("markets")
        if not isinstance(markets, list):
            raise ValueError("Unexpected Kalshi markets response")
        keys = ("ticker", "title", "status", "contract_size", "underlying_multiplier")
        return {"source": f"Kalshi {environment}", "has_more": bool(payload.get("cursor")),
                "markets": [{k: row[k] for k in keys if k in row}
                            for row in markets[:limit] if isinstance(row, dict)]}

    def get_index_value(self, index_id):
        if not isinstance(index_id, str) or not re.fullmatch(INDEX_PATTERN, index_id):
            raise ValueError("Enter a valid CF Benchmarks index ID")
        if self.env.get("DEMO_FIXTURES") == "1":
            return {"source": FIXTURE, "index_id": index_id, "provider_time": "2026-01-01T00:00:00Z",
                    "payload": {"value": "12345.67"}}
        return self._read_benchmark("values", {"id": index_id}, index_id)

    def list_benchmark_indices(self):
        if self.env.get("DEMO_FIXTURES") == "1":
            return {"source": FIXTURE, "provider_time": "2026-01-01T00:00:00Z",
                    "payload": [{"id": "BRTI", "name": "Synthetic sample index"}]}
        return self._read_benchmark("indices", {})

    def get_benchmark_history(self, index_id, timestamp):
        if not isinstance(index_id, str) or not re.fullmatch(INDEX_PATTERN, index_id):
            raise ValueError("Enter a valid CF Benchmarks index ID")
        if not isinstance(timestamp, str) or not re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", timestamp):
            raise ValueError("timestamp must be an ISO 8601 UTC timestamp ending in Z")
        try:
            datetime.fromisoformat(timestamp[:-1] + "+00:00")
        except ValueError:
            raise ValueError("timestamp is not a valid UTC date or time") from None
        if self.env.get("DEMO_FIXTURES") == "1":
            return {"source": FIXTURE, "index_id": index_id, "provider_time": timestamp,
                    "payload": [{"timestamp": timestamp, "value": "12345.67"}]}
        return self._read_benchmark("history/values", {"id": index_id, "timespan": "HOUR",
                                                      "timestamp": timestamp}, index_id)

    def _read_benchmark(self, resource, params, index_id=None):
        if resource not in {"values", "indices", "history/values"}:
            raise ValueError("Benchmark resource not available")
        route = self.env.get("CFB_ROUTE", "kalshi")
        query = "?" + urlencode(params) if params else ""
        path = "/trade-api/v2/cfbenchmarks/" + resource
        if route == "kalshi":
            key_id = self.env.get("KALSHI_API_KEY_ID")
            key_file = self.env.get("KALSHI_PRIVATE_KEY_FILE")
            if not key_id or not key_file:
                raise ValueError("Set KALSHI_API_KEY_ID and KALSHI_PRIVATE_KEY_FILE on the bridge")
            try:
                from cryptography.hazmat.primitives.serialization import load_pem_private_key
            except ImportError:
                raise ValueError("Install requirements/requirements.txt for live Kalshi signing") from None
            try:
                key = load_pem_private_key(Path(key_file).read_bytes(), password=None)
            except (OSError, ValueError, TypeError):
                raise ValueError("Could not load the configured Kalshi private key") from None
            result = self.get(PROD + path + query,
                              kalshi_headers(key_id, key, path)).get("data")
        elif route == "direct":
            user, key = self.env.get("CFB_USERNAME"), self.env.get("CFB_API_KEY")
            if not user or not key:
                raise ValueError("Set licensed CF Benchmarks credentials on the bridge")
            auth = base64.b64encode(f"{user}:{key}".encode()).decode("ascii")
            result = self.get("https://www.cfbenchmarks.com/api/v1/" + resource + query,
                              {"Authorization": "Basic " + auth})
        else:
            raise ValueError("CFB_ROUTE must be kalshi or direct")
        if not isinstance(result, dict) or result.get("error") or "payload" not in result:
            raise ValueError("No benchmark payload returned")
        return {"source": "CF Benchmarks via Kalshi" if route == "kalshi" else "CF Benchmarks direct",
                **({"index_id": index_id} if index_id else {}), "provider_time": result.get("serverTime"),
                "payload": result["payload"]}

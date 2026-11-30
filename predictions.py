"""Allowlisted GET tools for Kalshi Predictions (separate from perps)."""
import re
from urllib.parse import urlencode

from providers import DEMO, FIXTURE, PROD

PREFIX = "/trade-api/v2"
TICKER = {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$", "maxLength": 200}
TICKERS = {"type": "array", "items": TICKER, "minItems": 1, "maxItems": 10, "uniqueItems": True}
LIMIT = {"type": "integer", "minimum": 1, "maximum": 100, "default": 100}
CURSOR = {"type": "string", "maxLength": 2048, "description": "Cursor from the previous page."}
TEXT = {"type": "string", "minLength": 1, "maxLength": 128}
BOOL = {"type": "boolean"}
TS = {"type": "integer", "minimum": 0, "maximum": 9_999_999_999, "description": "Unix seconds, not milliseconds."}
CANDLES = {
    "start_ts": TS, "end_ts": TS,
    "period_interval": {"type": "integer", "enum": [1, 60, 1440], "description": "Interval in minutes."},
    "include_latest_before_start": BOOL,
}
CANDLE_REQUIRED = ("start_ts", "end_ts", "period_interval")

# name: (description, relative path, optional/required arguments, defaults)
ROUTES = {
    "get_exchange_status": ("Read Kalshi Predictions exchange availability.", "/exchange/status", {}, (), {}),
    "get_exchange_schedule": ("Read Kalshi Predictions exchange hours.", "/exchange/schedule", {}, (), {}),
    "get_user_data_timestamp": ("Read the exchange's data freshness timestamp, not account records.",
                                "/exchange/user_data_timestamp", {}, (), {}),
    "get_series_fee_changes": ("Read scheduled series fee changes.", "/series/fee_changes",
                               {"series_ticker": TICKER, "show_historical": BOOL}, (), {}),
    "get_series": ("Read one series' metadata.", "/series/{series_ticker}",
                   {"series_ticker": TICKER}, ("series_ticker",), {}),
    "list_series": ("Browse series by exact category or tags. Returns a bounded sample, not a paginated catalog.",
                    "/series", {"category": TEXT, "tags": TEXT, "limit": LIMIT}, (), {"limit": 25}),
    "get_market": ("Read one Predictions market's metadata.", "/markets/{ticker}",
                   {"ticker": TICKER}, ("ticker",), {}),
    "list_markets": ("Read one page of Predictions markets. Pass the returned cursor to get the next page.",
                     "/markets", {"limit": LIMIT, "cursor": CURSOR, "series_ticker": TICKER, "event_ticker": TICKER,
                                  "status": {"type": "string", "enum": ["unopened", "open", "closed", "settled"]}},
                     (), {"limit": 100}),
    "get_trades": ("Read public completed market trades, not account fills. Pass the returned cursor for the next page.",
                   "/markets/trades", {"limit": LIMIT, "cursor": CURSOR, "ticker": TICKER, "min_ts": TS,
                                       "max_ts": TS, "is_block_trade": BOOL}, (), {"limit": 100}),
    "get_market_orderbook": ("Read the bid levels for one market.", "/markets/{ticker}/orderbook",
                             {"ticker": TICKER, "depth": {"type": "integer", "minimum": 0, "maximum": 100,
                                                          "default": 10}}, ("ticker",), {"depth": 10}),
    "get_market_orderbooks": ("Read the bid levels for up to ten markets.", "/markets/orderbooks",
                              {"tickers": TICKERS}, ("tickers",), {}),
    "get_market_candlesticks": ("Read recent OHLC candles for one market. Max 500 requested periods.",
                                "/series/{series_ticker}/markets/{ticker}/candlesticks",
                                {"series_ticker": TICKER, "ticker": TICKER, **CANDLES},
                                ("series_ticker", "ticker", *CANDLE_REQUIRED), {}),
    "get_market_candlesticks_batch": ("Read candles for up to ten markets. Max 500 periods across all tickers.",
                                      "/markets/candlesticks", {"market_tickers": TICKERS, **CANDLES},
                                      ("market_tickers", *CANDLE_REQUIRED), {}),
}

PREDICTION_TOOLS = [
    {"name": name, "description": description,
     "inputSchema": {"type": "object", "properties": properties, "required": list(required),
                     "additionalProperties": False},
     "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": True}}
    for name, (description, _, properties, required, _) in ROUTES.items()
]


def check(label, value, schema):
    kind = schema["type"]
    if type(value) is not {"string": str, "integer": int, "boolean": bool, "array": list}[kind]:
        raise ValueError(f"{label} must be {kind}")
    valid = value in schema["enum"] if "enum" in schema else True
    if kind == "string":
        valid &= schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 4096)
        if "pattern" in schema:
            valid &= re.fullmatch(schema["pattern"], value) is not None
    elif kind == "integer":
        valid &= schema.get("minimum", value) <= value <= schema.get("maximum", value)
    elif kind == "array":
        valid &= schema["minItems"] <= len(value) <= schema["maxItems"]
        if valid:
            for item in value:
                check(label + " item", item, schema["items"])
            valid &= len(value) == len(set(value))
    if not valid:
        raise ValueError(f"{label} is outside the supported values; see the tool's input schema")


def call_prediction(reader, name, args):
    _, path, properties, required, defaults = ROUTES[name]
    if not args.keys() <= properties.keys() or not set(required) <= args.keys():
        raise ValueError("Invalid tool arguments")
    query = {**defaults, **args}
    for key, value in query.items():
        check(key, value, properties[key])
    if "start_ts" in query:
        span = query["end_ts"] - query["start_ts"]
        seconds = 60 * query["period_interval"]
        count = len(query.get("market_tickers", [None]))
        if span <= 0 or ((span + seconds - 1) // seconds + 1) * count > 500:
            raise ValueError("Use start_ts < end_ts and request at most 500 candle periods across all tickers")
    if "min_ts" in query and "max_ts" in query and query["min_ts"] > query["max_ts"]:
        raise ValueError("min_ts must not exceed max_ts")
    if "{series_ticker}" in path:
        path = path.replace("{series_ticker}", query.pop("series_ticker"))
    if "{ticker}" in path:
        path = path.replace("{ticker}", query.pop("ticker"))
    if "market_tickers" in query:
        query["market_tickers"] = ",".join(query["market_tickers"])
    series_limit = query.pop("limit") if name == "list_series" else None
    if reader.env.get("DEMO_FIXTURES") == "1":
        return {"source": FIXTURE, "data": fixture(name, args)}
    env = reader.env.get("KALSHI_ENV", "demo")
    if env not in ("demo", "production"):
        raise ValueError("KALSHI_ENV must be demo or production")
    encoded = urlencode({key: str(val).lower() if type(val) is bool else val
                         for key, val in query.items()}, doseq=True)
    url = (PROD if env == "production" else DEMO) + PREFIX + path
    data = reader.get(url + ("?" + encoded if encoded else ""), {})
    result = {"source": f"Kalshi Predictions {env}", "data": data}
    if series_limit is not None:
        series = data.get("series")
        if not isinstance(series, list):
            raise ValueError("Unexpected series list response")
        result["data"] = {"series": series[:series_limit], "truncated": len(series) > series_limit}
    if name == "list_markets" and len(data.get("markets", [])) > query["limit"]:
        # Kalshi ignores limit for an unpaged event-only query. Keep results bounded.
        result["data"] = {**data, "markets": data["markets"][:query["limit"]], "truncated": True}
    return result


def fixture(name, args):
    ticker = args.get("ticker", "EXAMPLE-MARKET")
    series = args.get("series_ticker", "EXAMPLE-SERIES")
    market = {"ticker": ticker, "title": "Synthetic example market", "status": "open"}
    book = {"yes_dollars": [["0.4200", "12.00"]], "no_dollars": [["0.5400", "8.00"]]}
    candle = {"end_period_ts": args.get("end_ts", 1767229200),
              "price": {"open_dollars": "0.4100", "close_dollars": "0.4200",
                        "low_dollars": "0.4000", "high_dollars": "0.4300"}, "volume_fp": "12.00"}
    return {
        "get_exchange_status": {"exchange_active": True, "trading_active": True},
        "get_exchange_schedule": {"schedule": {"standard_hours": [], "maintenance_windows": []}},
        "get_user_data_timestamp": {"as_of_time": "2026-01-01T00:00:00Z"},
        "get_series_fee_changes": {"series_fee_change_arr": []},
        "get_series": {"series": {"ticker": series, "title": "Synthetic example series"}},
        "list_series": {"series": [{"ticker": series, "title": "Synthetic example series"}], "truncated": False},
        "get_market": {"market": market},
        "list_markets": {"markets": [market], "cursor": ""},
        "get_trades": {"trades": [{"ticker": ticker, "yes_price_dollars": "0.4200", "count_fp": "2.00",
                                  "created_time": "2026-01-01T00:00:00Z"}], "cursor": ""},
        "get_market_orderbook": {"orderbook_fp": book},
        "get_market_orderbooks": {"orderbooks": [{"ticker": t, "orderbook_fp": book} for t in args.get("tickers", [])]},
        "get_market_candlesticks": {"ticker": ticker, "candlesticks": [candle]},
        "get_market_candlesticks_batch": {"markets": [{"market_ticker": t, "candlesticks": [candle]}
                                                        for t in args.get("market_tickers", [])]},
    }[name]

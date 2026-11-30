"""Run one of Kalshi Bridge's original Python examples; defaults to offline fixtures."""

import argparse
import json
import os
import re
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from bridge.predictions import ROUTES, call_prediction
from bridge.providers import NoRedirect, Reader
from bridge.server import handle

BEGIN, END = 1767225600, 1767229200
CANDLES = {"start_ts": BEGIN, "end_ts": END, "period_interval": 60}
MARKET = "EXAMPLE-MARKET"
SERIES = "EXAMPLE-SERIES"
EVENT = "EXAMPLE-EVENT"
MILESTONE = "00000000-0000-4000-8000-000000000001"
TARGET = "00000000-0000-4000-8000-000000000002"
EXAMPLES = {
    "get_exchange_status": {},
    "get_exchange_schedule": {},
    "get_user_data_timestamp": {},
    "get_series_fee_changes": {"series_ticker": SERIES},
    "get_series": {"series_ticker": SERIES},
    "list_series": {"category": "Economics", "limit": 5},
    "get_market": {"ticker": MARKET},
    "list_markets": {"status": "open", "limit": 5},
    "get_trades": {"ticker": MARKET, "limit": 5, "min_ts": BEGIN, "max_ts": END},
    "get_market_orderbook": {"ticker": MARKET, "depth": 5},
    "get_market_orderbooks": {"tickers": [MARKET, "EXAMPLE-MARKET-2"]},
    "get_market_candlesticks": {"series_ticker": SERIES, "ticker": MARKET, **CANDLES},
    "get_market_candlesticks_batch": {"market_tickers": [MARKET, "EXAMPLE-MARKET-2"], **CANDLES},
    "get_event_candlesticks": {"series_ticker": SERIES, "ticker": EVENT, **CANDLES},
    "list_events": {"series_ticker": SERIES, "limit": 5},
    "list_multivariate_events": {"limit": 5},
    "get_event_fee_changes": {"event_ticker": EVENT, "limit": 5},
    "get_event": {"event_ticker": EVENT, "with_nested_markets": True},
    "get_event_metadata": {"event_ticker": EVENT},
    "get_public_endpoint_costs": {},
    "get_tags_for_series_categories": {},
    "get_filters_for_sports": {},
    "get_live_data_by_milestone": {"milestone_id": MILESTONE},
    "get_live_data": {"milestone_id": MILESTONE, "type": "basketball_game"},
    "get_live_data_batch": {"milestone_ids": [MILESTONE]},
    "get_game_stats": {"milestone_id": MILESTONE},
    "get_event_live_data": {"event_ticker": EVENT},
    "get_weather_index": {"city": "NYC", "from": BEGIN, "to": END},
    "get_weather_index_calibrations": {"city": "NYC"},
    "list_structured_targets": {"type": "basketball_player", "page_size": 5},
    "get_structured_target": {"structured_target_id": TARGET},
    "get_milestone": {"milestone_id": MILESTONE},
    "list_milestones": {"limit": 5, "category": "Sports"},
    "get_weather_point_availability": {},
    "get_concert_cancellation_availability": {},
    "get_flight_disruption_availability": {},
    "get_multivariate_event_collection": {"collection_ticker": "EXAMPLE-COLLECTION"},
    "list_multivariate_event_collections": {"limit": 5},
    "get_incentive_programs": {"status": "active", "limit": 5},
    "get_incentive_schedules": {},
    "get_historical_cutoff": {},
    "get_historical_candlesticks": {"ticker": MARKET, **CANDLES},
    "get_historical_trades": {"ticker": MARKET, "limit": 5},
    "list_historical_markets": {"series_ticker": SERIES, "limit": 5},
    "get_historical_market": {"ticker": MARKET},
    "list_perps": {"limit": 5},
    "get_index_value": {"index_id": "BRTI"},
    "list_benchmark_indices": {},
    "get_benchmark_history": {"index_id": "BRTI", "timestamp": "2026-01-01T00:00:00Z"},
    "sample_market_ticker": {"market_tickers": [MARKET], "limit": 2, "seconds": 3},
    "sample_public_trades": {"market_tickers": [MARKET], "limit": 2, "seconds": 3},
}


def config():
    url = os.environ.get("BRIDGE_EXAMPLE_URL", "http://127.0.0.1:8787/mcp")
    p = urlsplit(url)
    if (p.path != "/mcp" or p.query or p.fragment or not p.hostname or
            p.username is not None or p.password is not None or
            not (p.scheme == "https" or (p.scheme == "http" and p.hostname in ("127.0.0.1", "::1")))):
        raise ValueError("Set BRIDGE_EXAMPLE_URL to a trusted HTTPS /mcp URL or loopback HTTP")
    token = os.environ.get("BRIDGE_TOKEN", "")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", token):
        raise ValueError("Set BRIDGE_TOKEN in the environment")
    return url, {"Authorization": "Bearer " + token, "Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream"}


def message(method, params=None, request_id=1):
    doc = {"jsonrpc": "2.0", "method": method}
    if request_id is not None:
        doc["id"] = request_id
    if params is not None:
        doc["params"] = params
    return doc


def call_params(name, arguments):
    return {"name": name, "arguments": arguments}


def unpack(doc):
    if "error" in doc:
        raise ValueError(doc["error"]["message"])
    result = doc["result"]
    if result.get("isError"):
        raise ValueError(result["content"][0]["text"])
    return json.loads(result["content"][0]["text"])


def sync_rpc(url, headers, doc):
    req = Request(url, json.dumps(doc).encode(), headers=headers, method="POST")
    with build_opener(NoRedirect()).open(req, timeout=15) as response:
        return None if response.status == 202 else json.load(response)


def run_bridge_sync(name, arguments):
    url, headers = config()
    init = sync_rpc(url, headers, message("initialize", {"protocolVersion": "2025-11-25",
                    "capabilities": {}, "clientInfo": {"name": "kalshi-sync-example", "version": "1.0"}}))
    headers = {**headers, "MCP-Protocol-Version": init["result"]["protocolVersion"]}
    sync_rpc(url, headers, message("notifications/initialized", request_id=None))
    return unpack(sync_rpc(url, headers, message("tools/call", call_params(name, arguments), 2)))


def fixture_call(name, arguments):
    doc = message("tools/call", call_params(name, arguments))
    return unpack(handle(json.dumps(doc), Reader({"DEMO_FIXTURES": "1"})))


def preview_public_get(name, arguments):
    captured = []
    def capture(url, headers):
        captured.append(url)
        return {"series": []}
    call_prediction(Reader({"KALSHI_ENV": "demo"}, capture), name, arguments)
    return captured[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", nargs="?", choices=EXAMPLES)
    parser.add_argument("--args", help="Replace example arguments with a JSON object (for real tickers, dates, etc.)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--bridge", action="store_true", help="Call one running /mcp server")
    mode.add_argument("--show-get", action="store_true", help="Print the public demo REST URL; no network call")
    mode.add_argument("--check", action="store_true", help="Run all examples using offline fixtures")
    mode.add_argument("--list", action="store_true", help="List example names")
    opts = parser.parse_args()
    if opts.list:
        print("\n".join(EXAMPLES))
        return
    if opts.check:
        for name, arguments in EXAMPLES.items():
            if fixture_call(name, arguments)["source"] != "FIXTURE - NOT LIVE":
                raise SystemExit(f"{name}: expected fixture")
        print(f"{len(EXAMPLES)}/{len(EXAMPLES)} offline examples passed")
        return
    if not opts.tool:
        parser.error("choose a tool, --list, or --check")
    try:
        arguments = json.loads(opts.args) if opts.args is not None else EXAMPLES[opts.tool]
        if not isinstance(arguments, dict):
            raise ValueError("--args must be a JSON object")
        if opts.show_get:
            if opts.tool not in ROUTES:
                raise ValueError("--show-get is for public Predictions REST routes")
            print("GET", preview_public_get(opts.tool, arguments))
        else:
            output = (run_bridge_sync if opts.bridge else fixture_call)(opts.tool, arguments)
            print(json.dumps(output, indent=2))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()

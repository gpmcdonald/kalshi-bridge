# Kalshi Bridge Python examples

The [example runner](endpoint_examples.py) has an original runnable Python
recipe for every bridge tool. For the 45 Predictions GETs, I checked 44
individual Python examples in the Kalshi docs. The remaining flight
availability route comes from the supplied OpenAPI spec; the standalone
documentation example could not be verified. Provider examples often leave
required arguments out. The runner shows the complete request and never
sends a provider request in preview or fixture mode.

```sh
python -m examples.endpoint_examples --check
python -m examples.endpoint_examples get_market_orderbooks --show-get
python -m examples.endpoint_examples get_market_candlesticks --show-get
python -m examples.endpoint_examples get_exchange_status --bridge
```

By default the script returns offline fixtures. Use `--bridge` for one call
to a running server and `--args` to replace placeholder arguments. Set
`BRIDGE_TOKEN` on the client and server; see the [main setup](../README.md).
The Claude app uses the same MCP interface, not this Python client.

## Predictions REST pages

All paths below begin at `/trade-api/v2`. For any tool in the table, pass
its name to `endpoint_examples.py` with `--show-get` to see the exact
example URL. No secret is needed for these previews.

| Tool | Upstream GET path | Provider example |
| --- | --- | --- |
| `get_exchange_status` | `/exchange/status` | [Python tab](https://docs.kalshi.com/api-reference/exchange/get-exchange-status) |
| `get_exchange_schedule` | `/exchange/schedule` | [Python tab](https://docs.kalshi.com/api-reference/exchange/get-exchange-schedule) |
| `get_user_data_timestamp` | `/exchange/user_data_timestamp` | [Python tab](https://docs.kalshi.com/api-reference/exchange/get-user-data-timestamp) |
| `get_series_fee_changes` | `/series/fee_changes` | [Python tab](https://docs.kalshi.com/api-reference/exchange/get-series-fee-changes) |
| `get_series` | `/series/{series_ticker}` | [Python tab](https://docs.kalshi.com/api-reference/market/get-series) |
| `list_series` | `/series` | [Python tab](https://docs.kalshi.com/api-reference/market/get-series-list) |
| `get_market` | `/markets/{ticker}` | [Python tab](https://docs.kalshi.com/api-reference/market/get-market) |
| `list_markets` | `/markets` | [Python tab](https://docs.kalshi.com/api-reference/market/get-markets) |
| `get_trades` | `/markets/trades` | [Python tab](https://docs.kalshi.com/api-reference/market/get-trades) |
| `get_market_orderbook` | `/markets/{ticker}/orderbook` | [Python tab](https://docs.kalshi.com/api-reference/market/get-market-orderbook) |
| `get_market_orderbooks` | `/markets/orderbooks` | [Python tab](https://docs.kalshi.com/api-reference/market/get-multiple-market-orderbooks) |
| `get_market_candlesticks` | `/series/{series_ticker}/markets/{ticker}/candlesticks` | [Python tab](https://docs.kalshi.com/api-reference/market/get-market-candlesticks) |
| `get_market_candlesticks_batch` | `/markets/candlesticks` | [Python tab](https://docs.kalshi.com/api-reference/market/batch-get-market-candlesticks) |
| `get_event_candlesticks` | `/series/{series_ticker}/events/{ticker}/candlesticks` | [Python tab](https://docs.kalshi.com/api-reference/events/get-event-candlesticks) |
| `list_events` | `/events` | [Python tab](https://docs.kalshi.com/api-reference/events/get-events) |
| `list_multivariate_events` | `/events/multivariate` | [Python tab](https://docs.kalshi.com/api-reference/events/get-multivariate-events) |
| `get_event_fee_changes` | `/events/fee_changes` | [Python tab](https://docs.kalshi.com/api-reference/events/get-event-fee-changes) |
| `get_event` | `/events/{event_ticker}` | [Python tab](https://docs.kalshi.com/api-reference/events/get-event) |
| `get_event_metadata` | `/events/{event_ticker}/metadata` | [Python tab](https://docs.kalshi.com/api-reference/events/get-event-metadata) |
| `get_public_endpoint_costs` | `/account/endpoint_costs` | [Python tab](https://docs.kalshi.com/api-reference/account/list-non-default-endpoint-costs) |
| `get_tags_for_series_categories` | `/search/tags_by_categories` | [Python tab](https://docs.kalshi.com/api-reference/search/get-tags-for-series-categories) |
| `get_filters_for_sports` | `/search/filters_by_sport` | [Python tab](https://docs.kalshi.com/api-reference/search/get-filters-for-sports) |
| `get_live_data_by_milestone` | `/live_data/milestone/{milestone_id}` | [Python tab](https://docs.kalshi.com/api-reference/live-data/get-live-data) |
| `get_live_data` | `/live_data/{type}/milestone/{milestone_id}` | [Python tab](https://docs.kalshi.com/api-reference/live-data/get-live-data-with-type) |
| `get_live_data_batch` | `/live_data/batch` | [Python tab](https://docs.kalshi.com/api-reference/live-data/get-multiple-live-data) |
| `get_game_stats` | `/live_data/milestone/{milestone_id}/game_stats` | [Python tab](https://docs.kalshi.com/api-reference/live-data/get-game-stats) |
| `get_event_live_data` | `/live_data/events/{event_ticker}` | [Python tab](https://docs.kalshi.com/api-reference/live-data/get-event-live-data) |
| `get_weather_index` | `/live_data/weather/{city}` | [Python tab](https://docs.kalshi.com/api-reference/live-data/get-weather-index) |
| `get_weather_index_calibrations` | `/live_data/weather/{city}/calibrations` | [Python tab](https://docs.kalshi.com/api-reference/live-data/get-weather-index-calibrations) |
| `list_structured_targets` | `/structured_targets` | [Python tab](https://docs.kalshi.com/api-reference/structured-targets/get-structured-targets) |
| `get_structured_target` | `/structured_targets/{structured_target_id}` | [Python tab](https://docs.kalshi.com/api-reference/structured-targets/get-structured-target) |
| `get_milestone` | `/milestones/{milestone_id}` | [Python tab](https://docs.kalshi.com/api-reference/milestone/get-milestone) |
| `list_milestones` | `/milestones` | [Python tab](https://docs.kalshi.com/api-reference/milestone/get-milestones) |
| `get_weather_point_availability` | `/weather_point_markets/availability` | [Python tab](https://docs.kalshi.com/api-reference/markets/get-weather-point-market-availability) |
| `get_concert_cancellation_availability` | `/concert_cancellation_markets/availability` | [Python tab](https://docs.kalshi.com/api-reference/markets/get-concert-cancellation-market-availability) |
| `get_flight_disruption_availability` | `/flight_disruption_markets/availability` | Supplied OpenAPI only; live availability not verified |
| `get_multivariate_event_collection` | `/multivariate_event_collections/{collection_ticker}` | [Python tab](https://docs.kalshi.com/api-reference/multivariate/get-multivariate-event-collection) |
| `list_multivariate_event_collections` | `/multivariate_event_collections` | [Python tab](https://docs.kalshi.com/api-reference/multivariate/get-multivariate-event-collections) |
| `get_incentive_programs` | `/incentive_programs` | [Python tab](https://docs.kalshi.com/api-reference/incentive-programs/get-incentives) |
| `get_incentive_schedules` | `/incentive_schedules` | [Python tab](https://docs.kalshi.com/api-reference/incentive-programs/get-incentive-schedules) |
| `get_historical_cutoff` | `/historical/cutoff` | [Python tab](https://docs.kalshi.com/api-reference/historical/get-historical-cutoff-timestamps) |
| `get_historical_candlesticks` | `/historical/markets/{ticker}/candlesticks` | [Python tab](https://docs.kalshi.com/api-reference/historical/get-historical-market-candlesticks) |
| `get_historical_trades` | `/historical/trades` | [Python tab](https://docs.kalshi.com/api-reference/historical/get-historical-trades) |
| `list_historical_markets` | `/historical/markets` | [Python tab](https://docs.kalshi.com/api-reference/historical/get-historical-markets) |
| `get_historical_market` | `/historical/markets/{ticker}` | [Python tab](https://docs.kalshi.com/api-reference/historical/get-historical-market) |

## Perps, CF Benchmarks, and WebSocket pages

| Recipe | Provider reference |
| --- | --- |
| `list_perps` | [Perps markets](https://docs.kalshi.com/margin-rest/market/get-markets) |
| `get_index_value`, `get_benchmark_history` | [CF Benchmarks via Kalshi](https://docs.kalshi.com/cfbenchmarks/rest-passthrough) |
| `list_benchmark_indices` | [CF Benchmarks index catalog](https://docs.cfbenchmarks.com/api/rest/get-indices/) |
| `sample_market_ticker` | [Ticker channel](https://docs.kalshi.com/websockets/market-ticker) |
| `sample_public_trades` | [Public trade channel](https://docs.kalshi.com/websockets/public-trades) |

The screenshot shows **WebSocket message bodies**, not separate HTTP
endpoints. After the [signed handshake](https://docs.kalshi.com/getting_started/quick_start_websockets),
send JSON frames on that one connection. Here are Python dictionaries showing
the protocol, not commands that the Claude app sends directly. The SID is
assigned by Kalshi inside the `subscribed` response, and is local to that connection.

```python
subscribe = {"id": 1, "cmd": "subscribe",
             "params": {"channels": ["ticker"], "market_tickers": ["EXAMPLE-MARKET"]}}
list_subscriptions = {"id": 2, "cmd": "list_subscriptions"}

# Use the sid from the actual subscribed response, never the example value.
sid = 42
add_market = {"id": 3, "cmd": "update_subscription", "params": {
    "sid": sid, "action": "add_markets", "market_tickers": ["EXAMPLE-MARKET-2"],
}}
remove_market = {"id": 4, "cmd": "update_subscription", "params": {
    "sids": [sid], "action": "delete_markets", "market_tickers": ["EXAMPLE-MARKET-2"],
}}
unsubscribe = {"id": 5, "cmd": "unsubscribe", "params": {"sids": [sid]}}
```

The [message reference](https://docs.kalshi.com/websockets/websocket-connection)
also describes `indexlist` and `underlying_list`. Those belong to existing
CF Benchmarks and Pyth channel subscriptions respectively, not the ticker
SID above. The current bridge does not open those channels or expose private
feeds. Its implemented [socket client](../bridge/public_socket.py) subscribes only to
`ticker` or `trade`, reads a bounded sample, and closes the connection.

See [Sync Python, async Python, and TypeScript](SYNC_ASYNC_TYPESCRIPT.md) to
compare three clients that speak to the same bridge.

# API coverage

The supplied ForBridge YAML and 15-page endpoint PDF both list **123 distinct
paths**. A path can have more than one HTTP method. The YAML describes **145
operations**. This table counts operations, not just URLs.

| Scope | Count | Status |
| --- | ---: | --- |
| Predictions public GET | 45 | Implemented as 45 read-only MCP tools |
| Predictions authenticated GET | 48 | Not exposed through the shared bearer-token connector |
| Predictions write operations | 52 | Not implemented |
| Additional read-only tools outside that Predictions spec | 6 | Perps listing; three CF Benchmarks reads; two public WebSocket sampling tools |

The signed Predictions GET group is not all the same: it includes sensitive
account, portfolio, order, communications, credential and FCM data, but also
some signed market-data or discovery endpoints. None of those 48 are enabled
by the public endpoint catalog. Public GETs do not send account credentials.
There is no generic signed request tool, order action, wager submission,
transfer, credential management, or arbitrary subscription.

## Predictions REST allowlist

The routes below are relative to `/trade-api/v2`. Upstream timestamps are
not converted unless a tool explicitly says so. Lists return one page or a
bounded sample, and provider responses are size-limited.

| Claude tool | GET route |
| --- | --- |
| `get_exchange_status` | `/exchange/status` |
| `get_exchange_schedule` | `/exchange/schedule` |
| `get_user_data_timestamp` | `/exchange/user_data_timestamp` |
| `get_series_fee_changes` | `/series/fee_changes` |
| `get_series` | `/series/{series_ticker}` |
| `list_series` | `/series` |
| `get_market` | `/markets/{ticker}` |
| `list_markets` | `/markets` |
| `get_trades` | `/markets/trades` |
| `get_market_orderbook` | `/markets/{ticker}/orderbook` |
| `get_market_orderbooks` | `/markets/orderbooks` |
| `get_market_candlesticks` | `/series/{series_ticker}/markets/{ticker}/candlesticks` |
| `get_market_candlesticks_batch` | `/markets/candlesticks` |
| `get_event_candlesticks` | `/series/{series_ticker}/events/{ticker}/candlesticks` |
| `list_events` | `/events` |
| `list_multivariate_events` | `/events/multivariate` |
| `get_event_fee_changes` | `/events/fee_changes` |
| `get_event` | `/events/{event_ticker}` |
| `get_event_metadata` | `/events/{event_ticker}/metadata` |
| `get_public_endpoint_costs` | `/account/endpoint_costs` |
| `get_tags_for_series_categories` | `/search/tags_by_categories` |
| `get_filters_for_sports` | `/search/filters_by_sport` |
| `get_live_data_by_milestone` | `/live_data/milestone/{milestone_id}` |
| `get_live_data` | `/live_data/{type}/milestone/{milestone_id}` |
| `get_live_data_batch` | `/live_data/batch` |
| `get_game_stats` | `/live_data/milestone/{milestone_id}/game_stats` |
| `get_event_live_data` | `/live_data/events/{event_ticker}` |
| `get_weather_index` | `/live_data/weather/{city}` |
| `get_weather_index_calibrations` | `/live_data/weather/{city}/calibrations` |
| `list_structured_targets` | `/structured_targets` |
| `get_structured_target` | `/structured_targets/{structured_target_id}` |
| `get_milestone` | `/milestones/{milestone_id}` |
| `list_milestones` | `/milestones` |
| `get_weather_point_availability` | `/weather_point_markets/availability` |
| `get_concert_cancellation_availability` | `/concert_cancellation_markets/availability` |
| `get_flight_disruption_availability` | `/flight_disruption_markets/availability` |
| `get_multivariate_event_collection` | `/multivariate_event_collections/{collection_ticker}` |
| `list_multivariate_event_collections` | `/multivariate_event_collections` |
| `get_incentive_programs` | `/incentive_programs` |
| `get_incentive_schedules` | `/incentive_schedules` |
| `get_historical_cutoff` | `/historical/cutoff` |
| `get_historical_candlesticks` | `/historical/markets/{ticker}/candlesticks` |
| `get_historical_trades` | `/historical/trades` |
| `list_historical_markets` | `/historical/markets` |
| `get_historical_market` | `/historical/markets/{ticker}` |

## Other material in ForBridge

- The WebSocket examples cover more than this bridge supports. It only samples
  the public ticker and public trade channels, with a short time limit and
  an authenticated handshake. It does not keep a feed running or subscribe
  to private channels.
- The CF Benchmarks examples are a separate licensed API. The bridge supports
  latest index values, index discovery, and one-hour index history only.
- Perps listing remains a separate read-only tool. The rest of the Perps API,
  Kalshi's external-feed integration, and the broader CF Benchmarks catalog
  are not exposed by this release.
- AWS setup and PrivateLink are infrastructure references, not requirements for
  Claude's custom HTTPS connector. This update does not install AWS tooling,
  create credentials, configure PrivateLink, or deploy to a host.

## Compatibility checked against the changelog

Predictions batch order books use repeated `tickers` parameters, not the
comma-separated form used by Perps. Historical markets reject a series
filter combined with tickers, an event filter, or the multivariate filter.
Public socket frames keep the provider's fields, including `ts_ms` when present.
See [Kalshi's API changelog](https://docs.kalshi.com/changelog) for changes
beyond the supplied specification.

See [Kalshi's API reference](https://docs.kalshi.com/llms.txt) for provider
documentation and [the README](../README.md) for Claude setup and fixture testing.

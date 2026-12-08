# Verified data source coverage (Phase 1A)

Checked live on **2026-12-08**. Do not treat older “to confirm” notes as current.

| Source | Free? | Auth | Earliest verified BTC/USD | Granularity notes |
| --- | --- | --- | --- | --- |
| **Bitstamp** public OHLC | Yes | None | **Daily from 2011-08-18**; **1h and 4h available by 2011-10-01** (earlier intraday not exhaustively scanned); **1m from at least 2012-01-01** | Native `step` includes 60, 3600, 14400, 86400. Max 1000 candles/request. |
| **Coinbase Exchange** public candles | Yes | None | **2015-07-20** (daily and 1h verified) | Allowed granularities only: 60, 300, 900, 3600, 21600, 86400. **No native 4h** — we aggregate from 1h. Max 300 candles/request. Array order `[time, low, high, open, close, volume]`. |
| **Alpaca** crypto bars (`alpaca-py`) | Yes for crypto market data | **No keys required** for `CryptoHistoricalDataClient()` | **2021-01-01** (unauthenticated probe) | Native 1h and 4h work. Support page says “~5 years”; unauthenticated feed returned nothing before 2021-01-01 in this check. |
| **Mt. Gox** trade archive | Offline | N/A | **Archive CSVs from 2011-04 through early 2014** (`MtGox2014Leak` `trades.zip` listing) | Live `api.bitcoincharts.com/v1/csv/mtgoxUSD.csv.gz` was **unreachable** during verification (HTTP 502 / timeout). Importer accepts an offline `unixtime,price,amount` CSV via `MTGOX_TRADES_CSV` and aggregates to bars. Volume quality is historically dubious. |
| **Fear & Greed** (alternative.me) | Yes | None | **2018-02-01** | `GET https://api.alternative.me/fng/?limit=0`. Daily; **gaps exist** — look up by date, never by list position. |

## Primary series

Default primary source: **Bitstamp** (`PRIMARY_BAR_SOURCE=bitstamp`) after overlap checks against Coinbase/Alpaca where they overlap. Each source is stored with a `source` column; `is_primary` marks the series used for pattern study.

## Unverified / deferred

- Exhaustive Bitstamp intraday earliest candle between 2011-08-18 and 2011-10-01
- Authenticated Alpaca history before 2021-01-01 (if any)
- Live download of bitcoincharts Mt. Gox CSV (endpoint down during verification)
- Funding-rate public history source (out of Phase 1A study scope)

## Read-only DB role (native Postgres)

`python manage.py ensure_db_roles` grants `SELECT` to `POSTGRES_READONLY_USER` and runs
`ALTER DEFAULT PRIVILEGES FOR ROLE <app_user> …` so tables created later stay visible to MCP.

If the app user is not a superuser (typical outside Docker), `CREATE ROLE` / `ALTER ROLE`
may fail with “permission denied”. The command prints the manual SQL to run once as a
superuser, then re-run `ensure_db_roles` for the grants.

"""Coinbase Exchange public candles — no API key.

Verified (2026-12-08):
- BTC-USD from 2015-07-20 (daily and 1h)
- Granularities: 60, 300, 900, 3600, 21600, 86400 only — NO native 4h
- 4h bars are aggregated from 1h
- Max 300 candles/request; array order [time, low, high, open, close, volume]
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from trading.importers.base import BarImporter
from trading.services.aggregate import aggregate_ohlcv
from trading.services.eras import era_for
from trading.services.http_retry import request_with_retries

GRANULARITY = {"1m": 60, "1h": 3600, "1d": 86400}
EARLIEST = datetime(2015, 7, 20, tzinfo=timezone.utc)


class CoinbaseImporter(BarImporter):
    source = "coinbase"
    base_url = "https://api.exchange.coinbase.com/products/BTC-USD/candles"

    def fetch(
        self,
        *,
        timeframe: str,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[dict]:
        if timeframe == "4h":
            # Fetch 1h then aggregate
            hourly = self.fetch(timeframe="1h", start=start, end=end, limit=None if limit is None else limit * 4)
            bars = aggregate_ohlcv(hourly, target_seconds=14400, timeframe="4h")
            return bars[:limit] if limit is not None else bars
        if timeframe not in GRANULARITY:
            raise ValueError(f"unsupported timeframe {timeframe}")
        gran = GRANULARITY[timeframe]
        resume = self.resume_start(timeframe)
        cursor = start or resume or EARLIEST
        if resume and (start is None or start <= resume):
            cursor = resume + timedelta(seconds=gran)
        end = end or datetime.now(tz=timezone.utc)
        out: list[dict] = []
        # 300 candles max per request
        window = timedelta(seconds=gran * 300)
        with httpx.Client(timeout=30.0, headers={"User-Agent": "trading-bot/1A"}) as client:
            while cursor < end:
                if limit is not None and len(out) >= limit:
                    break
                chunk_end = min(cursor + window, end)
                params = {
                    "granularity": gran,
                    "start": cursor.isoformat().replace("+00:00", "Z"),
                    "end": chunk_end.isoformat().replace("+00:00", "Z"),
                }
                r = request_with_retries(client, "GET", self.base_url, params=params)
                r.raise_for_status()
                raw = r.json()
                if not raw:
                    cursor = chunk_end
                    continue
                batch = []
                for row in sorted(raw, key=lambda x: x[0]):
                    # [time, low, high, open, close, volume]
                    ts = datetime.fromtimestamp(int(row[0]), tz=timezone.utc)
                    if resume and ts <= resume and start is None:
                        continue
                    batch.append(
                        {
                            "source": self.source,
                            "symbol": "BTC/USD",
                            "timeframe": timeframe,
                            "ts": ts,
                            "open": row[3],
                            "high": row[2],
                            "low": row[1],
                            "close": row[4],
                            "volume": row[5],
                            "era": era_for(ts),
                        }
                    )
                out.extend(batch)
                cursor = chunk_end if not batch else batch[-1]["ts"] + timedelta(seconds=gran)
                if cursor >= end:
                    break
        if limit is not None:
            out = out[:limit]
        return out

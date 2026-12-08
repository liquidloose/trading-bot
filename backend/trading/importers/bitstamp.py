"""Bitstamp public OHLC — no API key.

Verified (2026-12-08):
- Daily BTC/USD from 2011-08-18
- 1h and 4h available by 2011-10-01 (earlier intraday not exhaustively scanned)
- Native steps include 60, 3600, 14400, 86400; max 1000 candles/request
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from trading.importers.base import BarImporter
from trading.services.eras import era_for
from trading.services.http_retry import request_with_retries

STEP = {"1m": 60, "1h": 3600, "4h": 14400, "1d": 86400}
EARLIEST = {
    "1d": datetime(2011, 8, 18, tzinfo=timezone.utc),
    "4h": datetime(2011, 10, 1, tzinfo=timezone.utc),
    "1h": datetime(2011, 10, 1, tzinfo=timezone.utc),
    "1m": datetime(2012, 1, 1, tzinfo=timezone.utc),
}


class BitstampImporter(BarImporter):
    source = "bitstamp"
    base_url = "https://www.bitstamp.net/api/v2/ohlc/btcusd/"

    def fetch(
        self,
        *,
        timeframe: str,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[dict]:
        if timeframe not in STEP:
            raise ValueError(f"unsupported timeframe {timeframe}")
        step = STEP[timeframe]
        resume = self.resume_start(timeframe)
        cursor = start or resume or EARLIEST[timeframe]
        if resume and (start is None or start <= resume):
            cursor = resume + timedelta(seconds=step)
        end = end or datetime.now(tz=timezone.utc)
        out: list[dict] = []
        with httpx.Client(timeout=30.0, headers={"User-Agent": "trading-bot/1A"}) as client:
            while cursor < end:
                if limit is not None and len(out) >= limit:
                    break
                params = {
                    "step": step,
                    "limit": 1000,
                    "start": int(cursor.timestamp()),
                    "exclude_current_candle": "true",
                }
                r = request_with_retries(client, "GET", self.base_url, params=params)
                r.raise_for_status()
                candles = r.json().get("data", {}).get("ohlc", [])
                if not candles:
                    break
                batch = []
                for c in candles:
                    ts = datetime.fromtimestamp(int(c["timestamp"]), tz=timezone.utc)
                    if ts >= end:
                        continue
                    if resume and ts <= resume and start is None:
                        continue
                    batch.append(
                        {
                            "source": self.source,
                            "symbol": "BTC/USD",
                            "timeframe": timeframe,
                            "ts": ts,
                            "open": c["open"],
                            "high": c["high"],
                            "low": c["low"],
                            "close": c["close"],
                            "volume": c["volume"],
                            "era": era_for(ts),
                        }
                    )
                if not batch:
                    # advance past empty / all-filtered page
                    cursor = cursor + timedelta(seconds=step * 1000)
                    continue
                out.extend(batch)
                cursor = batch[-1]["ts"] + timedelta(seconds=step)
                if len(candles) < 1000:
                    break
        if limit is not None:
            out = out[:limit]
        return out

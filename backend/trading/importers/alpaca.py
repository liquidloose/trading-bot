"""Alpaca crypto bars via alpaca-py — no API keys required for public crypto data.

Verified (2026-12-08):
- Unauthenticated CryptoHistoricalDataClient returns BTC/USD from 2021-01-01
- Native 1h and 4h timeframes work
- Do not use trading account keys for Phase 1A market data
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from alpaca.data.historical import CryptoHistoricalDataClient
from alpaca.data.requests import CryptoBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

from trading.importers.base import BarImporter
from trading.services.eras import era_for
from trading.services.http_retry import call_with_retries

TF_MAP = {
    "1m": TimeFrame(1, TimeFrameUnit.Minute),
    "1h": TimeFrame(1, TimeFrameUnit.Hour),
    "4h": TimeFrame(4, TimeFrameUnit.Hour),
    "1d": TimeFrame(1, TimeFrameUnit.Day),
}
EARLIEST = datetime(2021, 1, 1, tzinfo=timezone.utc)


class AlpacaImporter(BarImporter):
    source = "alpaca"

    def __init__(self) -> None:
        # Explicitly no keys — public crypto market data only.
        self.client = CryptoHistoricalDataClient()

    def fetch(
        self,
        *,
        timeframe: str,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[dict]:
        if timeframe not in TF_MAP:
            raise ValueError(f"unsupported timeframe {timeframe}")
        resume = self.resume_start(timeframe)
        cursor = start or resume or EARLIEST
        if resume and (start is None or start <= resume):
            step = {"1m": 60, "1h": 3600, "4h": 14400, "1d": 86400}[timeframe]
            cursor = resume + timedelta(seconds=step)
        end = end or datetime.now(tz=timezone.utc)
        req = CryptoBarsRequest(
            symbol_or_symbols=["BTC/USD"],
            timeframe=TF_MAP[timeframe],
            start=cursor,
            end=end,
            limit=limit or 10000,
        )
        bars = call_with_retries(lambda: self.client.get_crypto_bars(req))
        out: list[dict] = []
        for bar in bars.get("BTC/USD", []):
            ts = bar.timestamp
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            out.append(
                {
                    "source": self.source,
                    "symbol": "BTC/USD",
                    "timeframe": timeframe,
                    "ts": ts,
                    "open": bar.open,
                    "high": bar.high,
                    "low": bar.low,
                    "close": bar.close,
                    "volume": bar.volume,
                    "era": era_for(ts),
                }
            )
        if limit is not None:
            out = out[:limit]
        return out

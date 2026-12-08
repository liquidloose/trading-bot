"""Build coarser bars (e.g. 4h) from finer bars where a source lacks native timeframe."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal


def floor_bucket(ts: datetime, seconds: int) -> datetime:
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    epoch = int(ts.timestamp())
    floored = epoch - (epoch % seconds)
    return datetime.fromtimestamp(floored, tz=timezone.utc)


def aggregate_ohlcv(bars: list[dict], *, target_seconds: int, timeframe: str) -> list[dict]:
    buckets: dict[datetime, list[dict]] = defaultdict(list)
    for b in bars:
        buckets[floor_bucket(b["ts"], target_seconds)].append(b)

    out: list[dict] = []
    for ts in sorted(buckets):
        group = sorted(buckets[ts], key=lambda x: x["ts"])
        out.append(
            {
                "source": group[0]["source"],
                "symbol": group[0].get("symbol", "BTC/USD"),
                "timeframe": timeframe,
                "ts": ts,
                "open": group[0]["open"],
                "high": max(Decimal(str(g["high"])) for g in group),
                "low": min(Decimal(str(g["low"])) for g in group),
                "close": group[-1]["close"],
                "volume": sum(Decimal(str(g.get("volume", 0))) for g in group),
                "era": group[0].get("era", ""),
            }
        )
    return out

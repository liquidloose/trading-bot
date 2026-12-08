"""Mt. Gox trade archive importer.

Verified notes (2026-12-08):
- MtGox2014Leak trades.zip contains monthly CSVs from 2011-04 through early 2014
- bitcoincharts mtgoxUSD.csv.gz (unixtime,price,amount) was unreachable during
  verification (HTTP 502 / connection timeout) — do not invent live download success
- This importer reads an offline CSV in bitcoincharts format: unixtime,price,amount
  and aggregates to OHLCV bars. Set MTGOX_TRADES_CSV to the file path.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from django.conf import settings

from trading.importers.base import BarImporter
from trading.services.aggregate import floor_bucket
from trading.services.eras import era_for

SECONDS = {"1m": 60, "1h": 3600, "4h": 14400, "1d": 86400}
# Archive coverage from trades.zip listing (not re-downloaded here)
COVERAGE_START = datetime(2011, 4, 1, tzinfo=timezone.utc)
COVERAGE_END = datetime(2014, 2, 28, tzinfo=timezone.utc)


class MtGoxImporter(BarImporter):
    source = "mtgox"

    def __init__(self, csv_path: str | None = None) -> None:
        self.csv_path = csv_path or getattr(settings, "MTGOX_TRADES_CSV", "") or ""

    def fetch(
        self,
        *,
        timeframe: str,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[dict]:
        if timeframe not in SECONDS:
            raise ValueError(f"unsupported timeframe {timeframe}")
        if not self.csv_path:
            return []
        path = Path(self.csv_path)
        if not path.exists():
            raise FileNotFoundError(f"Mt. Gox trades CSV not found: {path}")

        buckets: dict[datetime, list[tuple[Decimal, Decimal]]] = defaultdict(list)
        with path.open(newline="") as f:
            reader = csv.reader(f)
            for row in reader:
                if not row or len(row) < 3:
                    continue
                try:
                    ts = datetime.fromtimestamp(int(float(row[0])), tz=timezone.utc)
                    price = Decimal(row[1])
                    amount = Decimal(row[2])
                except (ValueError, IndexError):
                    continue
                if start and ts < start:
                    continue
                if end and ts >= end:
                    continue
                if ts < COVERAGE_START or ts > COVERAGE_END:
                    # Keep rows anyway if present; coverage note is documentation.
                    pass
                key = floor_bucket(ts, SECONDS[timeframe])
                buckets[key].append((price, amount))

        out: list[dict] = []
        for ts in sorted(buckets):
            trades = buckets[ts]
            prices = [p for p, _ in trades]
            vol = sum(a for _, a in trades)
            out.append(
                {
                    "source": self.source,
                    "symbol": "BTC/USD",
                    "timeframe": timeframe,
                    "ts": ts,
                    "open": prices[0],
                    "high": max(prices),
                    "low": min(prices),
                    "close": prices[-1],
                    "volume": vol,
                    "era": era_for(ts),
                }
            )
        if limit is not None:
            out = out[:limit]
        return out

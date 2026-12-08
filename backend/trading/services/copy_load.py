"""Bulk-load bars via Postgres COPY (not ORM row inserts)."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence
from datetime import datetime
from decimal import Decimal

from django.db import connection, transaction

BAR_COPY_COLUMNS = (
    "source",
    "symbol",
    "timeframe",
    "ts",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "is_primary",
    "era",
)


def _fmt_ts(ts: datetime) -> str:
    if ts.tzinfo is None:
        raise ValueError("timestamps must be timezone-aware UTC")
    return ts.isoformat()


def bars_to_copy_rows(
    rows: Iterable[dict],
    *,
    is_primary: bool = False,
) -> list[tuple]:
    out: list[tuple] = []
    for r in rows:
        out.append(
            (
                r["source"],
                r.get("symbol", "BTC/USD"),
                r["timeframe"],
                _fmt_ts(r["ts"]),
                str(r["open"]),
                str(r["high"]),
                str(r["low"]),
                str(r["close"]),
                str(r.get("volume", 0)),
                "t" if (r.get("is_primary", is_primary)) else "f",
                r.get("era", ""),
            )
        )
    return out


def copy_bars(rows: Sequence[tuple]) -> int:
    """COPY into a temp table then upsert into trading_bar (idempotent)."""
    if not rows:
        return 0

    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow(row)
    payload = buf.getvalue()

    cols = ", ".join(BAR_COPY_COLUMNS)
    # Keep CREATE TEMP ... ON COMMIT DROP inside one transaction so the table
    # survives until the upsert finishes (Django autocommit would drop it).
    with transaction.atomic():
        with connection.cursor() as cur:
            # Avoid ON COMMIT DROP: Django tests keep an outer transaction open,
            # so a prior staging table can still exist on the same connection.
            cur.execute("DROP TABLE IF EXISTS bars_staging")
            cur.execute(
                """
                CREATE TEMP TABLE bars_staging (
                    source varchar(32),
                    symbol varchar(16),
                    timeframe varchar(8),
                    ts timestamptz,
                    open numeric,
                    high numeric,
                    low numeric,
                    close numeric,
                    volume numeric,
                    is_primary boolean,
                    era varchar(64)
                )
                """
            )
            with cur.copy(f"COPY bars_staging ({cols}) FROM STDIN WITH (FORMAT csv)") as copy:
                copy.write(payload)
            cur.execute(
                f"""
                INSERT INTO trading_bar ({cols})
                SELECT {cols} FROM bars_staging
                ON CONFLICT (source, symbol, timeframe, ts) DO UPDATE SET
                  open = EXCLUDED.open,
                  high = EXCLUDED.high,
                  low = EXCLUDED.low,
                  close = EXCLUDED.close,
                  volume = EXCLUDED.volume,
                  is_primary = EXCLUDED.is_primary,
                  era = EXCLUDED.era
                """
            )
            return cur.rowcount


def decimalize(value) -> Decimal:
    return Decimal(str(value))

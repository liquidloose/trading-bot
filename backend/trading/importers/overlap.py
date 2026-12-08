"""Overlap agreement check between sources; mark primary series."""

from __future__ import annotations

from statistics import median

from django.conf import settings
from django.db.models import Count

from trading.models import Bar, OverlapCheck


def compare_sources(source_a: str, source_b: str, timeframe: str = "4h") -> OverlapCheck:
    a = {
        b.ts: float(b.close)
        for b in Bar.objects.filter(source=source_a, timeframe=timeframe, symbol="BTC/USD").only(
            "ts", "close"
        )
    }
    b = {
        b.ts: float(b.close)
        for b in Bar.objects.filter(source=source_b, timeframe=timeframe, symbol="BTC/USD").only(
            "ts", "close"
        )
    }
    common = sorted(set(a) & set(b))
    diffs = []
    for ts in common:
        if a[ts] == 0:
            continue
        diffs.append(abs(a[ts] - b[ts]) / a[ts] * 100.0)
    diffs_sorted = sorted(diffs)
    p95 = diffs_sorted[int(0.95 * (len(diffs_sorted) - 1))] if diffs_sorted else 0.0
    return OverlapCheck.objects.create(
        source_a=source_a,
        source_b=source_b,
        timeframe=timeframe,
        overlap_bars=len(common),
        median_abs_close_diff_pct=median(diffs) if diffs else 0.0,
        p95_abs_close_diff_pct=p95,
        details={"sample_diffs_head": diffs[:20]},
    )


def mark_primary(source: str | None = None, timeframe: str = "4h") -> int:
    source = source or settings.PRIMARY_BAR_SOURCE
    Bar.objects.filter(timeframe=timeframe, symbol="BTC/USD").update(is_primary=False)
    return Bar.objects.filter(source=source, timeframe=timeframe, symbol="BTC/USD").update(
        is_primary=True
    )


def source_coverage() -> list[dict]:
    qs = (
        Bar.objects.values("source", "timeframe")
        .annotate(n=Count("id"))
        .order_by("source", "timeframe")
    )
    out = []
    for row in qs:
        first = (
            Bar.objects.filter(source=row["source"], timeframe=row["timeframe"])
            .order_by("ts")
            .values_list("ts", flat=True)
            .first()
        )
        last = (
            Bar.objects.filter(source=row["source"], timeframe=row["timeframe"])
            .order_by("-ts")
            .values_list("ts", flat=True)
            .first()
        )
        out.append({**row, "first": first, "last": last})
    return out

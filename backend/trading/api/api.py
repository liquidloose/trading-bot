"""Django Ninja API for the React dashboard (Phase 1A research)."""

from __future__ import annotations

from datetime import datetime

from django.conf import settings
from ninja import NinjaAPI, Query, Schema

from trading.models import BacktestRun, Bar, Detection, FearGreed, PatternDefinition
from trading.similarity import search as sim
from trading.similarity.search import find_similar

api = NinjaAPI(title="Trading Bot Research API", version="1A")


class BarOut(Schema):
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    source: str
    era: str


@api.get("/health")
def health(request):
    return {"status": "ok", "phase": "1A", "trading_enabled": settings.TRADING_ENABLED}


@api.get("/bars", response=list[BarOut])
def get_bars(
    request,
    timeframe: str = "4h",
    source: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    primary_only: bool = True,
    limit: int = 2000,
):
    """Return bars ascending.

    When ``start`` is omitted, returns the **latest** ``limit`` bars (not the oldest),
    so the dashboard chart lines up with recent detections.
    """
    qs = Bar.objects.filter(symbol="BTC/USD", timeframe=timeframe)
    if primary_only and source is None:
        qs = qs.filter(is_primary=True)
    if source:
        qs = qs.filter(source=source)
    if start:
        qs = qs.filter(ts__gte=start)
    if end:
        qs = qs.filter(ts__lte=end)

    if start is None:
        # Latest first, then reverse to ascending for the chart/API contract
        newest = list(qs.order_by("-ts")[:limit])
        bars = list(reversed(newest))
    else:
        bars = list(qs.order_by("ts")[:limit])

    return [
        {
            "ts": b.ts,
            "open": float(b.open),
            "high": float(b.high),
            "low": float(b.low),
            "close": float(b.close),
            "volume": float(b.volume),
            "source": b.source,
            "era": b.era,
        }
        for b in bars
    ]


@api.get("/fear-greed")
def get_fear_greed(request, start: datetime | None = None, end: datetime | None = None):
    qs = FearGreed.objects.all()
    if start:
        qs = qs.filter(day__gte=start.date())
    if end:
        qs = qs.filter(day__lte=end.date())
    return [{"day": x.day.isoformat(), "value": x.value, "label": x.label} for x in qs.order_by("day")]


@api.get("/detections")
def get_detections(
    request,
    pattern: str | None = None,
    period: str | None = None,
    limit: int = 500,
):
    qs = Detection.objects.select_related("definition", "outcome").order_by("-detected_at")
    if pattern:
        qs = qs.filter(definition__key=pattern)
    out = []
    for d in qs[:limit]:
        outcome = getattr(d, "outcome", None)
        if period and outcome and outcome.period_label != period:
            continue
        out.append(
            {
                "id": d.id,
                "pattern": d.definition.key,
                "version": d.definition.version,
                "detected_at": d.detected_at.isoformat(),
                "pole_rise_pct": d.pole_rise_pct,
                "pole_length_bars": d.pole_length_bars,
                "pennant_length_bars": d.pennant_length_bars,
                "convergence": d.convergence,
                "volume_drop": d.volume_drop,
                "breakout_strength": d.breakout_strength,
                "chart": d.chart_payload,
                "near_event": d.near_event,
                "era": d.era,
                "is_weekend": d.is_weekend,
                "fear_greed": d.fear_greed,
                "rsi": d.rsi,
                "ma_trend": d.ma_trend,
                "outcome": None
                if outcome is None
                else {
                    "net_return_pct": outcome.net_return_pct,
                    "is_winner": outcome.is_winner,
                    "period_label": outcome.period_label,
                    "max_favorable_pct": outcome.max_favorable_pct,
                    "max_adverse_pct": outcome.max_adverse_pct,
                },
            }
        )
    return out


@api.get("/results")
def get_results(request, pattern: str | None = None):
    qs = BacktestRun.objects.select_related("definition").order_by("-created_at")
    if pattern:
        qs = qs.filter(definition__key=pattern)
    run = qs.first()
    if not run:
        return {"report": None}
    return {
        "id": run.id,
        "pattern": run.definition.key,
        "version": run.definition.version,
        "created_at": run.created_at.isoformat(),
        "settings": run.settings,
        "report": run.report,
    }


def _report_random(report: dict, period: str) -> dict | None:
    """Resolve Random stats for a period.

    Prefers ``random_{period}``; falls back to legacy ``random_baseline_{period}``.
    """
    for key in (f"random_{period}", f"random_baseline_{period}"):
        value = report.get(key)
        if value is not None:
            return value
    return None


def _period_metric(period: dict | None, random_avg: float | None, min_n: int) -> dict:
    period = period or {}
    n = int(period.get("n") or 0)
    avg = float(period.get("avg_net_pct") or 0.0)
    thin = n < min_n
    vs_random = None if random_avg is None else avg - float(random_avg)
    return {
        "avg_net_pct": avg,
        "n": n,
        "win_rate": float(period.get("win_rate") or 0.0),
        "thin": thin,
        "vs_random": vs_random,
        # Legacy alias
        "vs_baseline": vs_random,
    }


def _random_metric(random_stats: dict | None, min_n: int) -> dict:
    if not random_stats:
        return {
            "available": False,
            "avg_net_pct": None,
            "n": None,
            "win_rate": None,
            "thin": True,
            "vs_random": None,
            "vs_baseline": None,
        }
    n = int(random_stats.get("n") or 0)
    avg = float(random_stats.get("avg_net_pct") or 0.0)
    return {
        "available": True,
        "avg_net_pct": avg,
        "n": n,
        "win_rate": float(random_stats.get("win_rate") or 0.0),
        "thin": n < min_n,
        "vs_random": 0.0,
        "vs_baseline": 0.0,
    }


@api.get("/compare")
def compare(request, patterns: str | None = Query(None)):
    """Compare pattern study results.

    ``patterns`` is a comma-separated list of keys. Omit or pass ``all`` to include
    every active pattern definition (pennant + indicators + each MA length).
    Thin flags are per period (tuning / held-out / Random) using MIN_SLICE_SAMPLES.
    Each period's vs-Random delta uses that period's own Random buys series.
    """
    min_n = settings.MIN_SLICE_SAMPLES
    available = sorted(
        set(PatternDefinition.objects.filter(is_active=True).values_list("key", flat=True))
    )
    # Prefer keys that actually have a backtest, still listed in definition order
    if patterns is None or patterns.strip() == "" or patterns.strip().lower() == "all":
        keys = available
    else:
        keys = [p.strip() for p in patterns.split(",") if p.strip()]

    items = []
    for key in keys:
        run = (
            BacktestRun.objects.filter(definition__key=key)
            .select_related("definition")
            .order_by("-created_at")
            .first()
        )
        if not run:
            items.append({"pattern": key, "version": None, "report": None, "metrics": None})
            continue
        report = run.report or {}
        random_tuning = _report_random(report, "tuning")
        random_held_out = _report_random(report, "held_out")
        tuning_avg = None if not random_tuning else random_tuning.get("avg_net_pct")
        held_avg = None if not random_held_out else random_held_out.get("avg_net_pct")
        random_tuning_metric = _random_metric(random_tuning, min_n)
        random_held_out_metric = _random_metric(random_held_out, min_n)
        items.append(
            {
                "pattern": key,
                "version": run.definition.version,
                "report": {
                    "tuning": report.get("tuning"),
                    "held_out": report.get("held_out"),
                    "random_tuning": random_tuning,
                    "random_held_out": random_held_out,
                    # Legacy aliases
                    "random_baseline_tuning": random_tuning,
                    "random_baseline_held_out": random_held_out,
                    "n_detections": report.get("n_detections"),
                },
                "metrics": {
                    "tuning": _period_metric(report.get("tuning"), tuning_avg, min_n),
                    "held_out": _period_metric(report.get("held_out"), held_avg, min_n),
                    "random_tuning": random_tuning_metric,
                    "random_held_out": random_held_out_metric,
                    # Legacy single-baseline alias → tuning Random
                    "baseline": random_tuning_metric,
                },
            }
        )
    return {
        "items": items,
        "available": available,
        "min_slice_samples": min_n,
    }


@api.get("/heatmap")
def heatmap(request, pattern: str = "bull_pennant"):
    run = (
        BacktestRun.objects.filter(definition__key=pattern)
        .order_by("-created_at")
        .first()
    )
    if not run:
        return {"cells": {}}
    return {"pattern": pattern, "cells": run.report.get("shape_heatmap", {})}


@api.get("/patterns")
def patterns(request):
    return [
        {"key": p.key, "version": p.version, "name": p.name, "params": p.params}
        for p in PatternDefinition.objects.filter(is_active=True).order_by("key", "-version")
    ]


@api.get("/similar")
def similar(
    request,
    as_of: datetime,
    window_end: datetime | None = None,
    top_k: int = 20,
):
    """Find similar past moments as of a timestamp (point-in-time)."""
    # Build vector from primary bars ending at as_of
    bars = list(
        Bar.objects.filter(
            symbol="BTC/USD", timeframe="4h", is_primary=True, ts__lte=as_of
        )
        .order_by("-ts")
        .values("ts", "close")[: sim.WINDOW_BARS]
    )
    bars = list(reversed(bars))
    if len(bars) < sim.WINDOW_BARS:
        return {"matches": [], "error": "not enough bars"}
    import numpy as np

    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    from trading.importers.fear_greed import fear_greed_on

    fg = fear_greed_on(bars[-1]["ts"].date())
    vec, _ = sim._fingerprint(closes, float(fg.value) if fg else None)
    matches = find_similar(as_of=as_of, vector=vec.tolist(), top_k=top_k)
    return {
        "matches": [
            {
                "window_start": m.window_start.isoformat(),
                "window_end": m.window_end.isoformat(),
                "forward_return_pct": m.forward_return_pct,
                "volatility": m.volatility,
                "fear_greed": m.fear_greed,
            }
            for m in matches
        ]
    }

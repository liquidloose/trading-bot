"""Run pattern study: detect → measure → slice → baselines → held-out → lookalike with/without."""

from __future__ import annotations

from datetime import datetime
from typing import Sequence

import numpy as np
from django.conf import settings
from django.db import transaction

from trading.backtest.outcomes import (
    attach_context,
    buy_and_hold,
    is_near_event,
    measure_forward,
    persist_outcome,
    random_baseline,
    summarize_slices,
)
from trading.models import BacktestRun, Bar, Detection, PatternDefinition
from trading.patterns.indicators import (
    DETECTORS,
    _sma,
    ensure_indicator_definitions,
    refresh_detectors,
)
from trading.patterns.pennant import detect_bull_pennants, ensure_definition, hit_to_chart
from trading.similarity.search import (
    build_windows,
    evaluate_lookalike_filter,
)


def load_primary_bars(timeframe: str = "4h") -> list[dict]:
    qs = (
        Bar.objects.filter(symbol="BTC/USD", timeframe=timeframe, is_primary=True)
        .order_by("ts")
        .values("ts", "open", "high", "low", "close", "volume", "source", "era")
    )
    if not qs.exists():
        qs = (
            Bar.objects.filter(
                symbol="BTC/USD",
                timeframe=timeframe,
                source=settings.PRIMARY_BAR_SOURCE,
            )
            .order_by("ts")
            .values("ts", "open", "high", "low", "close", "volume", "source", "era")
        )
    return list(qs)


def _held_out_split(bars: Sequence[dict]) -> tuple[list[dict], list[dict], datetime]:
    if not bars:
        return [], [], datetime.utcnow()
    cut = int(len(bars) * (1 - settings.HELD_OUT_FRACTION))
    cut = max(cut, 1)
    boundary = bars[cut]["ts"]
    return list(bars[:cut]), list(bars[cut:]), boundary


def _random_report_fields(
    tuning: Sequence[dict],
    held: Sequence[dict],
    *,
    forward_bars: int,
    take_profit_pct: float | None = None,
    stop_loss_pct: float | None = None,
) -> dict:
    """Per-period Random (random buys) stats. Writes new + legacy keys."""
    tuning_random = random_baseline(
        tuning,
        forward_bars=forward_bars,
        take_profit_pct=take_profit_pct,
        stop_loss_pct=stop_loss_pct,
        seed=42,
    )
    held_random = random_baseline(
        held,
        forward_bars=forward_bars,
        take_profit_pct=take_profit_pct,
        stop_loss_pct=stop_loss_pct,
        seed=43,
    )
    return {
        "random_tuning": tuning_random,
        "random_held_out": held_random,
        # Legacy aliases for older report readers
        "random_baseline_tuning": tuning_random,
        "random_baseline_held_out": held_random,
    }


@transaction.atomic
def run_pennant_study(
    *,
    forward_bars: int | None = None,
    take_profit_pct: float | None = None,
    stop_loss_pct: float | None = None,
) -> BacktestRun:
    forward_bars = forward_bars or settings.DEFAULT_FORWARD_BARS
    definition = ensure_definition()
    bars = load_primary_bars("4h")
    tuning, held, boundary = _held_out_split(bars)
    hits = detect_bull_pennants(bars, definition.params)

    Detection.objects.filter(definition=definition).delete()
    slice_rows = []
    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    ts_to_idx = {b["ts"]: i for i, b in enumerate(bars)}

    for hit in hits:
        idx = ts_to_idx.get(hit.detected_at)
        if idx is None:
            continue
        ctx = attach_context(hit.detected_at, closes[: idx + 1])
        near = is_near_event(hit.detected_at)
        det = Detection.objects.create(
            definition=definition,
            symbol="BTC/USD",
            timeframe="4h",
            source=bars[idx].get("source", settings.PRIMARY_BAR_SOURCE),
            detected_at=hit.detected_at,
            pole_start=hit.pole_start,
            pole_end=hit.pole_end,
            pennant_start=hit.pennant_start,
            pennant_end=hit.pennant_end,
            breakout_at=hit.breakout_at,
            pole_rise_pct=hit.pole_rise_pct,
            pole_length_bars=hit.pole_length_bars,
            pennant_length_bars=hit.pennant_length_bars,
            convergence=hit.convergence,
            volume_drop=hit.volume_drop,
            breakout_strength=hit.breakout_strength,
            measurements=hit_to_chart(hit)["measurements"],
            chart_payload=hit_to_chart(hit),
            near_event=near,
            era=ctx["era"],
            weekday=ctx["weekday"],
            is_weekend=ctx["is_weekend"],
            fear_greed=ctx["fear_greed"],
            rsi=ctx["rsi"],
            ma_trend=ctx["ma_trend"],
        )
        future = bars[idx + 1 : idx + 1 + forward_bars]
        if len(future) < forward_bars:
            continue
        result = measure_forward(
            float(bars[idx]["close"]),
            future,
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
            near_event=near,
        )
        period = "held_out" if hit.detected_at >= boundary else "tuning"
        persist_outcome(
            det,
            result,
            period_label=period,
            extras={
                "forward_bars": forward_bars,
                "take_profit_pct": take_profit_pct,
                "stop_loss_pct": stop_loss_pct,
                **ctx,
            },
        )
        slice_rows.append({"net_return_pct": result.net_return_pct, **ctx, "period": period})

    # Similarity windows + lookalike with vs without
    build_windows(bars, forward_bars=forward_bars)
    lookalike = evaluate_lookalike_filter(
        definition,
        bars,
        forward_bars=forward_bars,
        take_profit_pct=take_profit_pct,
        stop_loss_pct=stop_loss_pct,
    )

    tuning_rows = [r for r in slice_rows if r["period"] == "tuning"]
    held_rows = [r for r in slice_rows if r["period"] == "held_out"]
    report = {
        "pattern": "bull_pennant",
        "version": definition.version,
        "n_detections": len(hits),
        "n_outcomes": len(slice_rows),
        "forward_bars": forward_bars,
        "fees_note": "~0.25% taker per side + slippage_bps",
        "tuning": _period_stats(tuning_rows),
        "held_out": _period_stats(held_rows),
        "slices": summarize_slices(tuning_rows),
        **_random_report_fields(
            tuning,
            held,
            forward_bars=forward_bars,
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
        ),
        "buy_and_hold_full": buy_and_hold(bars),
        "fomc_cpi_policies": _policy_stats(definition),
        "lookalike": lookalike,
        "held_out_boundary": boundary.isoformat(),
        "shape_heatmap": _shape_heatmap(definition),
    }
    return BacktestRun.objects.create(
        definition=definition,
        start=bars[0]["ts"] if bars else boundary,
        end=bars[-1]["ts"] if bars else boundary,
        settings={
            "forward_bars": forward_bars,
            "take_profit_pct": take_profit_pct,
            "stop_loss_pct": stop_loss_pct,
            "notional_usd": settings.DEFAULT_NOTIONAL_USD,
            "max_positions": settings.MAX_SIMULTANEOUS_POSITIONS,
        },
        report=report,
        label="pennant phase1a",
    )


def _future_for_signal(
    bars: Sequence[dict],
    closes: np.ndarray,
    idx: int,
    forward_bars: int,
    definition: PatternDefinition,
) -> tuple[list[dict], str | None]:
    """Build the forward window; Detzel MA rules exit when close falls back below the SMA."""
    end = idx + 1 + forward_bars
    if end > len(bars):
        return [], None
    future = list(bars[idx + 1 : end])
    if definition.params.get("family") != "price_above_ma":
        return future, None
    period = int(definition.params["period"])
    ma = _sma(closes, period)
    truncated: list[dict] = []
    early = None
    for j, bar in enumerate(future):
        bi = idx + 1 + j
        truncated.append(bar)
        if not np.isnan(ma[bi]) and closes[bi] < ma[bi]:
            early = "ma_cross_below"
            break
    return truncated, early


def run_indicator_studies(
    *,
    forward_bars: int | None = None,
    take_profit_pct: float | None = None,
    stop_loss_pct: float | None = None,
) -> list[BacktestRun]:
    forward_bars = forward_bars or settings.DEFAULT_FORWARD_BARS
    refresh_detectors()
    ensure_indicator_definitions()
    bars = load_primary_bars("4h")
    tuning, held, boundary = _held_out_split(bars)
    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    ts_to_idx = {b["ts"]: i for i, b in enumerate(bars)}
    runs = []
    for key, detector in DETECTORS.items():
        definition = PatternDefinition.objects.get(key=key, version=1)
        hits = detector(bars, definition.params)
        Detection.objects.filter(definition=definition).delete()
        slice_rows = []
        for hit in hits:
            idx = ts_to_idx.get(hit.detected_at) or hit.bar_index
            ctx = attach_context(bars[idx]["ts"], closes[: idx + 1])
            near = is_near_event(bars[idx]["ts"])
            det = Detection.objects.create(
                definition=definition,
                symbol="BTC/USD",
                timeframe="4h",
                source=bars[idx].get("source", settings.PRIMARY_BAR_SOURCE),
                detected_at=bars[idx]["ts"],
                pole_start=bars[idx]["ts"],
                pole_end=bars[idx]["ts"],
                breakout_at=bars[idx]["ts"],
                measurements=hit.measurements,
                chart_payload={"signal": hit.key, **hit.measurements},
                near_event=near,
                era=ctx["era"],
                weekday=ctx["weekday"],
                is_weekend=ctx["is_weekend"],
                fear_greed=ctx["fear_greed"],
                rsi=ctx["rsi"],
                ma_trend=ctx["ma_trend"],
            )
            future, early_exit = _future_for_signal(bars, closes, idx, forward_bars, definition)
            if not future:
                continue
            # Require a full forward window available; early MA exits still need that runway known
            if idx + 1 + forward_bars > len(bars):
                continue
            result = measure_forward(
                float(bars[idx]["close"]),
                future,
                take_profit_pct=take_profit_pct,
                stop_loss_pct=stop_loss_pct,
                near_event=near,
            )
            if early_exit and result.exit_reason == "time":
                result.exit_reason = early_exit
            period = "held_out" if bars[idx]["ts"] >= boundary else "tuning"
            persist_outcome(
                det,
                result,
                period_label=period,
                extras={
                    "forward_bars": forward_bars,
                    "held_bars": len(future),
                    "multiple_test_family": definition.params.get("family"),
                    **ctx,
                },
            )
            slice_rows.append({"net_return_pct": result.net_return_pct, **ctx, "period": period})
        report = {
            "pattern": key,
            "version": 1,
            "n_detections": len(hits),
            "tuning": _period_stats([r for r in slice_rows if r["period"] == "tuning"]),
            "held_out": _period_stats([r for r in slice_rows if r["period"] == "held_out"]),
            "slices": summarize_slices([r for r in slice_rows if r["period"] == "tuning"]),
            **_random_report_fields(tuning, held, forward_bars=forward_bars),
            "buy_and_hold_full": buy_and_hold(bars),
            "fomc_cpi_policies": _policy_stats(definition),
            "held_out_boundary": boundary.isoformat(),
            "multiple_test_note": (
                "Each price_above_ma_N length is a separate labeled test (multiple comparisons)."
                if definition.params.get("family") == "price_above_ma"
                else None
            ),
            "exit_note": (
                "Detzel rule: exit when close crosses back below SMA(N) within the forward window; "
                "otherwise hold to forward_bars. Random still uses the full forward hold."
                if definition.params.get("family") == "price_above_ma"
                else None
            ),
        }
        runs.append(
            BacktestRun.objects.create(
                definition=definition,
                start=bars[0]["ts"] if bars else boundary,
                end=bars[-1]["ts"] if bars else boundary,
                settings={
                    "forward_bars": forward_bars,
                    "params": definition.params,
                },
                report=report,
                label=f"{key} phase1a",
            )
        )
    return runs


def _period_stats(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0, "avg_net_pct": 0.0, "win_rate": 0.0, "median_net_pct": 0.0}
    nets = [r["net_return_pct"] for r in rows]
    return {
        "n": len(nets),
        "avg_net_pct": float(np.mean(nets)),
        "median_net_pct": float(np.median(nets)),
        "win_rate": float(np.mean([n > 0 for n in nets])),
        "worst_pct": float(np.min(nets)),
    }


def _policy_stats(definition: PatternDefinition) -> dict:
    from trading.models import Outcome

    qs = Outcome.objects.filter(detection__definition=definition)
    normal = [o.policy_normal_net_pct for o in qs if o.policy_normal_net_pct is not None]
    # For halt policy: skipped event-day trades contribute 0 (no new buy)
    halt_all = []
    reduced = []
    for o in qs:
        if o.detection.near_event:
            halt_all.append(0.0)
            reduced.append(o.policy_reduced_net_pct or 0.0)
        else:
            halt_all.append(o.policy_normal_net_pct or 0.0)
            reduced.append(o.policy_normal_net_pct or 0.0)
    return {
        "trade_normally": {
            "n": len(normal),
            "avg_net_pct": float(np.mean(normal)) if normal else 0.0,
        },
        "halt_new_buys_on_event_days": {
            "n": len(halt_all),
            "avg_net_pct": float(np.mean(halt_all)) if halt_all else 0.0,
            "note": "Event-day detections skipped (0); exits would still be active in Phase 1B",
        },
        "reduced_size_on_event_days": {
            "n": len(reduced),
            "avg_net_pct": float(np.mean(reduced)) if reduced else 0.0,
            "note": "Event-day PnL scaled by 0.5 as reduced-notional proxy",
        },
        "decision": "undecided — compare the three policies; results decide",
    }


def _shape_heatmap(definition: PatternDefinition) -> dict:
    from trading.models import Outcome

    cells: dict[str, list[float]] = {}
    for o in Outcome.objects.filter(detection__definition=definition).select_related("detection"):
        d = o.detection
        if d.pole_rise_pct is None or d.pennant_length_bars is None or o.net_return_pct is None:
            continue
        # bucket pole steepness and pennant length
        pr = int(d.pole_rise_pct // 5) * 5
        pl = int(d.pennant_length_bars // 3) * 3
        key = f"{pr}:{pl}"
        cells.setdefault(key, []).append(o.net_return_pct)
    return {
        k: {"n": len(v), "avg_net_pct": float(np.mean(v)), "thin": len(v) < settings.MIN_SLICE_SAMPLES}
        for k, v in cells.items()
    }

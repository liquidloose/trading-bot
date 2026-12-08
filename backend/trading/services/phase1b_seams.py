"""Phase 1B seams — intentionally no-ops in Phase 1A.

Paper/live order placement, the trading loop, risk-limit enforcement on orders,
and webhook alerts land here later. Research code should call these helpers so
the wiring stays stable.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings


@dataclass
class RiskLimits:
    max_notional_per_order: float
    max_simultaneous_positions: int
    daily_loss_cap: float | None = None
    kill_switch: bool = False


def current_risk_limits() -> RiskLimits:
    return RiskLimits(
        max_notional_per_order=settings.DEFAULT_NOTIONAL_USD,
        max_simultaneous_positions=settings.MAX_SIMULTANEOUS_POSITIONS,
    )


def place_paper_order(*_args, **_kwargs):
    """Phase 1B: submit a notional crypto order to Alpaca paper."""
    raise NotImplementedError("Phase 1B — paper order placement not enabled in Phase 1A")


def run_live_trading_loop(*_args, **_kwargs):
    """Phase 1B: detect patterns on new bars and manage open positions."""
    raise NotImplementedError("Phase 1B — live/paper trading loop not enabled in Phase 1A")


def enforce_risk_limits_on_order(*_args, **_kwargs):
    """Phase 1B: hard risk checks before any broker call."""
    raise NotImplementedError("Phase 1B — order risk enforcement not enabled in Phase 1A")


def send_webhook_alert(*_args, **_kwargs):
    """Phase 1B: notify Grok Bot chat webhook."""
    if not settings.WEBHOOK_URL:
        return False
    raise NotImplementedError("Phase 1B — webhook alerts not enabled in Phase 1A")

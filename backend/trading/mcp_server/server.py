"""Read-only MCP server (official MCP Python SDK v2 MCPServer), mounted at /mcp.

- Uses the separate Postgres readonly DB alias for queries
- No Alpaca trading keys
- Requires access token (tool arg + optional Authorization bearer)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.conf import settings
from mcp.server.mcpserver import MCPServer
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

mcp = MCPServer(
    name="trading-bot-research",
    instructions=(
        "Read-only research tools for BTC pattern study: bars, Fear & Greed, "
        "detections, slice results, and find-similar-moments. No trading."
    ),
)


def _check_token(token: str | None) -> None:
    expected = settings.MCP_ACCESS_TOKEN
    if not expected:
        raise PermissionError("MCP_ACCESS_TOKEN is not configured")
    if not token or token != expected:
        raise PermissionError("invalid MCP access token")


@mcp.tool()
def query_bars(
    access_token: str,
    start: str,
    end: str,
    timeframe: str = "4h",
    source: str | None = None,
    limit: int = 1000,
) -> list[dict[str, Any]]:
    """Query BTC OHLCV bars by date range (read-only)."""
    _check_token(access_token)
    from trading.models import Bar

    qs = Bar.objects.using("readonly").filter(
        symbol="BTC/USD",
        timeframe=timeframe,
        ts__gte=datetime.fromisoformat(start.replace("Z", "+00:00")),
        ts__lte=datetime.fromisoformat(end.replace("Z", "+00:00")),
    )
    if source:
        qs = qs.filter(source=source)
    else:
        qs = qs.filter(is_primary=True)
    return [
        {
            "ts": b.ts.isoformat(),
            "open": float(b.open),
            "high": float(b.high),
            "low": float(b.low),
            "close": float(b.close),
            "volume": float(b.volume),
            "source": b.source,
        }
        for b in qs.order_by("ts")[:limit]
    ]


@mcp.tool()
def query_fear_greed(access_token: str, start: str, end: str) -> list[dict[str, Any]]:
    """Query Fear & Greed daily values by date range (read-only)."""
    _check_token(access_token)
    from trading.models import FearGreed

    start_d = datetime.fromisoformat(start.replace("Z", "+00:00")).date()
    end_d = datetime.fromisoformat(end.replace("Z", "+00:00")).date()
    qs = FearGreed.objects.using("readonly").filter(day__gte=start_d, day__lte=end_d)
    return [
        {"day": x.day.isoformat(), "value": x.value, "label": x.label}
        for x in qs.order_by("day")
    ]


@mcp.tool()
def query_detections(
    access_token: str,
    pattern: str = "bull_pennant",
    limit: int = 100,
) -> list[dict[str, Any]]:
    """List pattern detections and their outcomes (read-only)."""
    _check_token(access_token)
    from trading.models import Detection

    qs = (
        Detection.objects.using("readonly")
        .filter(definition__key=pattern)
        .select_related("definition", "outcome")
        .order_by("-detected_at")[:limit]
    )
    out = []
    for d in qs:
        o = getattr(d, "outcome", None)
        out.append(
            {
                "detected_at": d.detected_at.isoformat(),
                "pattern": d.definition.key,
                "measurements": d.measurements,
                "near_event": d.near_event,
                "outcome": None
                if o is None
                else {
                    "net_return_pct": o.net_return_pct,
                    "period_label": o.period_label,
                    "is_winner": o.is_winner,
                },
            }
        )
    return out


@mcp.tool()
def query_slice_results(access_token: str, pattern: str = "bull_pennant") -> dict[str, Any]:
    """Return the latest backtest report / slice results for a pattern (read-only)."""
    _check_token(access_token)
    from trading.models import BacktestRun

    run = (
        BacktestRun.objects.using("readonly")
        .filter(definition__key=pattern)
        .order_by("-created_at")
        .first()
    )
    if not run:
        return {"report": None}
    return {
        "pattern": pattern,
        "created_at": run.created_at.isoformat(),
        "report": run.report,
    }


@mcp.tool()
def find_similar_moments(
    access_token: str,
    as_of: str,
    top_k: int = 20,
) -> dict[str, Any]:
    """Find past windows similar to the moment at as_of (point-in-time, read-only)."""
    _check_token(access_token)
    import numpy as np

    from trading.models import Bar, FearGreed
    from trading.similarity import search as sim

    as_of_dt = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
    bars = list(
        Bar.objects.using("readonly")
        .filter(symbol="BTC/USD", timeframe="4h", is_primary=True, ts__lte=as_of_dt)
        .order_by("-ts")
        .values("ts", "close")[: sim.WINDOW_BARS]
    )
    bars = list(reversed(bars))
    if len(bars) < sim.WINDOW_BARS:
        return {"matches": [], "error": "not enough bars"}
    closes = np.array([float(b["close"]) for b in bars], dtype=float)
    fg = FearGreed.objects.using("readonly").filter(day=bars[-1]["ts"].date()).first()
    vec, _ = sim._fingerprint(closes, float(fg.value) if fg else None)
    matches = sim.find_similar(as_of=as_of_dt, vector=vec.tolist(), top_k=top_k)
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


class MCPTokenMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        auth = request.headers.get("authorization", "")
        token = auth.split(" ", 1)[1].strip() if auth.lower().startswith("bearer ") else ""
        request.state.mcp_token = token
        if settings.MCP_ACCESS_TOKEN and request.method == "POST" and auth:
            if token != settings.MCP_ACCESS_TOKEN:
                return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)


mcp_asgi_app = mcp.streamable_http_app(streamable_http_path="/")
mcp_asgi_app.add_middleware(MCPTokenMiddleware)

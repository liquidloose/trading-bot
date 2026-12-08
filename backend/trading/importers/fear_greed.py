"""Fear & Greed daily history from alternative.me.

Verified: https://api.alternative.me/fng/?limit=0 starts 2018-02-01; gaps exist.
Lookup by date, never by list position.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import httpx

from trading.models import FearGreed
from trading.services.http_retry import request_with_retries


def import_fear_greed(*, limit: int = 0) -> int:
    url = f"https://api.alternative.me/fng/?limit={limit}"
    with httpx.Client(timeout=60.0, headers={"User-Agent": "trading-bot/1A"}) as client:
        r = request_with_retries(client, "GET", url)
        r.raise_for_status()
        payload = r.json().get("data", [])

    upserted = 0
    for item in payload:
        day = datetime.fromtimestamp(int(item["timestamp"]), tz=timezone.utc).date()
        value = int(item["value"])
        label = item.get("value_classification", "")
        _, created = FearGreed.objects.update_or_create(
            day=day, defaults={"value": value, "label": label}
        )
        upserted += 1 if created else 0
    return upserted


def fear_greed_on(day: date) -> FearGreed | None:
    return FearGreed.objects.filter(day=day).first()

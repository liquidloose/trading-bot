from datetime import datetime, timedelta, timezone

import pytest
from django.test import Client

from trading.models import Bar


@pytest.mark.django_db
def test_bars_without_start_returns_latest_ascending():
    base = datetime(2024, 1, 1, tzinfo=timezone.utc)
    for i in range(10):
        ts = base + timedelta(hours=4 * i)
        Bar.objects.create(
            source="bitstamp",
            symbol="BTC/USD",
            timeframe="4h",
            ts=ts,
            open=100 + i,
            high=101 + i,
            low=99 + i,
            close=100.5 + i,
            volume=1,
            is_primary=True,
            era="etf_era",
        )

    client = Client()
    resp = client.get("/api/bars", {"timeframe": "4h", "limit": 3})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 3
    times = [row["ts"] for row in data]
    assert times == sorted(times)
    # Latest three: i=7,8,9
    assert data[0]["close"] == pytest.approx(107.5)
    assert data[-1]["close"] == pytest.approx(109.5)


@pytest.mark.django_db
def test_bars_with_start_still_oldest_first_in_range():
    base = datetime(2024, 1, 1, tzinfo=timezone.utc)
    for i in range(5):
        Bar.objects.create(
            source="bitstamp",
            symbol="BTC/USD",
            timeframe="4h",
            ts=base + timedelta(hours=4 * i),
            open=1,
            high=2,
            low=0.5,
            close=1.5,
            volume=1,
            is_primary=True,
        )
    client = Client()
    resp = client.get(
        "/api/bars",
        {
            "timeframe": "4h",
            "limit": 10,
            "start": (base + timedelta(hours=8)).isoformat(),
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 3
    assert data[0]["ts"].startswith("2024-01-01T08:00:00")

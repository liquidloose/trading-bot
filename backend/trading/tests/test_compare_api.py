import pytest
from django.test import Client

from trading.models import BacktestRun, PatternDefinition


@pytest.mark.django_db
def test_compare_marks_thin_per_period_and_vs_baseline():
    definition = PatternDefinition.objects.create(
        key="golden_cross",
        version=1,
        name="Golden cross",
        description="test",
        params={},
        is_active=True,
    )
    from datetime import datetime, timezone

    BacktestRun.objects.create(
        definition=definition,
        start=datetime(2020, 1, 1, tzinfo=timezone.utc),
        end=datetime(2024, 1, 1, tzinfo=timezone.utc),
        settings={},
        report={
            "tuning": {"n": 40, "avg_net_pct": -1.0, "win_rate": 0.4},
            "held_out": {"n": 2, "avg_net_pct": 1.7, "win_rate": 0.5},
            "random_baseline_tuning": {"n": 500, "avg_net_pct": -2.5, "win_rate": 0.3},
            "n_detections": 42,
        },
        label="test",
    )

    client = Client()
    resp = client.get("/api/compare", {"patterns": "golden_cross"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["min_slice_samples"] == 20
    item = body["items"][0]
    assert item["metrics"]["tuning"]["thin"] is False
    assert item["metrics"]["tuning"]["n"] == 40
    assert item["metrics"]["held_out"]["thin"] is True
    assert item["metrics"]["held_out"]["n"] == 2
    assert item["metrics"]["baseline"]["n"] == 500
    # vs baseline = avg - baseline
    assert item["metrics"]["tuning"]["vs_baseline"] == pytest.approx((-1.0) - (-2.5))
    assert item["metrics"]["held_out"]["vs_baseline"] == pytest.approx(1.7 - (-2.5))


@pytest.mark.django_db
def test_compare_all_returns_available_keys():
    PatternDefinition.objects.create(
        key="bull_pennant", version=1, name="Pennant", description="", params={}, is_active=True
    )
    PatternDefinition.objects.create(
        key="price_above_ma_50",
        version=1,
        name="MA50",
        description="",
        params={},
        is_active=True,
    )
    client = Client()
    resp = client.get("/api/compare", {"patterns": "all"})
    assert resp.status_code == 200
    body = resp.json()
    assert "bull_pennant" in body["available"]
    assert "price_above_ma_50" in body["available"]
    assert {i["pattern"] for i in body["items"]} >= {"bull_pennant", "price_above_ma_50"}

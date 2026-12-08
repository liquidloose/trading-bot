import pytest
from django.test import Client

from trading.models import BacktestRun, PatternDefinition


def _run(definition, report, label="test"):
    from datetime import datetime, timezone

    return BacktestRun.objects.create(
        definition=definition,
        start=datetime(2020, 1, 1, tzinfo=timezone.utc),
        end=datetime(2024, 1, 1, tzinfo=timezone.utc),
        settings={},
        report=report,
        label=label,
    )


@pytest.mark.django_db
def test_compare_per_period_random_and_vs_random():
    definition = PatternDefinition.objects.create(
        key="golden_cross",
        version=1,
        name="Golden cross",
        description="test",
        params={},
        is_active=True,
    )
    _run(
        definition,
        {
            "tuning": {"n": 40, "avg_net_pct": -1.0, "win_rate": 0.4},
            "held_out": {"n": 2, "avg_net_pct": 1.7, "win_rate": 0.5},
            "random_tuning": {"n": 500, "avg_net_pct": -2.5, "win_rate": 0.3},
            "random_held_out": {"n": 500, "avg_net_pct": 0.5, "win_rate": 0.45},
            "n_detections": 42,
        },
    )

    client = Client()
    resp = client.get("/api/compare", {"patterns": "golden_cross"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["min_slice_samples"] == 20
    item = body["items"][0]
    assert item["metrics"]["tuning"]["thin"] is False
    assert item["metrics"]["held_out"]["thin"] is True
    assert item["metrics"]["random_tuning"]["available"] is True
    assert item["metrics"]["random_tuning"]["n"] == 500
    assert item["metrics"]["random_held_out"]["available"] is True
    assert item["metrics"]["random_held_out"]["avg_net_pct"] == pytest.approx(0.5)
    # vs Random uses the matching period's Random
    assert item["metrics"]["tuning"]["vs_random"] == pytest.approx((-1.0) - (-2.5))
    assert item["metrics"]["held_out"]["vs_random"] == pytest.approx(1.7 - 0.5)
    # Legacy alias still present
    assert item["metrics"]["tuning"]["vs_baseline"] == item["metrics"]["tuning"]["vs_random"]
    assert item["report"]["random_tuning"]["n"] == 500


@pytest.mark.django_db
def test_compare_old_run_missing_held_out_random_is_na():
    """Legacy reports only have random_baseline_tuning — held-out Random is n/a."""
    definition = PatternDefinition.objects.create(
        key="macd_bullish_cross",
        version=1,
        name="MACD",
        description="test",
        params={},
        is_active=True,
    )
    _run(
        definition,
        {
            "tuning": {"n": 40, "avg_net_pct": -1.0, "win_rate": 0.4},
            "held_out": {"n": 25, "avg_net_pct": 1.7, "win_rate": 0.5},
            "random_baseline_tuning": {"n": 500, "avg_net_pct": -2.5, "win_rate": 0.3},
            "n_detections": 42,
        },
        label="legacy",
    )

    client = Client()
    resp = client.get("/api/compare", {"patterns": "macd_bullish_cross"})
    assert resp.status_code == 200
    item = resp.json()["items"][0]
    assert item["metrics"]["random_tuning"]["available"] is True
    assert item["metrics"]["tuning"]["vs_random"] == pytest.approx((-1.0) - (-2.5))
    assert item["metrics"]["random_held_out"]["available"] is False
    assert item["metrics"]["random_held_out"]["avg_net_pct"] is None
    assert item["metrics"]["held_out"]["vs_random"] is None
    assert item["report"]["random_held_out"] is None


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

from unittest.mock import MagicMock

import httpx
import pytest

from trading.services.http_retry import call_with_retries, request_with_retries


def test_request_with_retries_retries_timeout_then_succeeds(monkeypatch):
    client = MagicMock()
    ok = httpx.Response(200, json={"ok": True}, request=httpx.Request("GET", "https://example.test"))
    client.request.side_effect = [
        httpx.ConnectTimeout("boom"),
        ok,
    ]
    sleeps: list[float] = []
    monkeypatch.setattr("trading.services.http_retry.time.sleep", lambda s: sleeps.append(s))
    resp = request_with_retries(client, "GET", "https://example.test", retries=2, base_delay=0.01)
    assert resp.status_code == 200
    assert client.request.call_count == 2
    assert sleeps


def test_request_with_retries_retries_502(monkeypatch):
    client = MagicMock()
    bad = httpx.Response(502, request=httpx.Request("GET", "https://example.test"))
    ok = httpx.Response(200, request=httpx.Request("GET", "https://example.test"))
    client.request.side_effect = [bad, ok]
    monkeypatch.setattr("trading.services.http_retry.time.sleep", lambda _s: None)
    resp = request_with_retries(client, "GET", "https://example.test", retries=2, base_delay=0.01)
    assert resp.status_code == 200


def test_call_with_retries_raises_non_transient_immediately():
    calls = {"n": 0}

    def boom():
        calls["n"] += 1
        raise ValueError("invalid request 400")

    with pytest.raises(ValueError):
        call_with_retries(boom, retries=3, base_delay=0.01)
    assert calls["n"] == 1

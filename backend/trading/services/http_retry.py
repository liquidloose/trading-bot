"""HTTP helpers with retry/backoff for transient network and gateway errors."""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from typing import Any

import httpx

TRANSIENT_STATUS = {408, 425, 429, 500, 502, 503, 504}
TRANSIENT_EXC = (
    httpx.TimeoutException,
    httpx.NetworkError,
    httpx.RemoteProtocolError,
)


def request_with_retries(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    retries: int = 4,
    base_delay: float = 0.75,
    **kwargs: Any,
) -> httpx.Response:
    """GET/POST with exponential backoff + jitter on timeouts, TLS/network blips, and 5xx/429."""
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = client.request(method, url, **kwargs)
            if response.status_code in TRANSIENT_STATUS and attempt < retries:
                _sleep(base_delay, attempt)
                continue
            return response
        except TRANSIENT_EXC as exc:
            last_exc = exc
            if attempt >= retries:
                raise
            _sleep(base_delay, attempt)
    if last_exc:
        raise last_exc
    raise RuntimeError("request_with_retries exhausted without response")


def call_with_retries(
    fn: Callable[[], Any],
    *,
    retries: int = 4,
    base_delay: float = 0.75,
    retry_on: tuple[type[BaseException], ...] = (Exception,),
) -> Any:
    """Retry a callable (e.g. alpaca-py) on transient failures."""
    last_exc: BaseException | None = None
    for attempt in range(retries + 1):
        try:
            return fn()
        except retry_on as exc:
            last_exc = exc
            # Don't retry obvious client/auth mistakes
            name = type(exc).__name__.lower()
            msg = str(exc).lower()
            if any(x in name or x in msg for x in ("unauthorized", "forbidden", "invalid", "400")):
                raise
            if attempt >= retries:
                raise
            _sleep(base_delay, attempt)
    assert last_exc is not None
    raise last_exc


def _sleep(base_delay: float, attempt: int) -> None:
    delay = base_delay * (2**attempt) + random.uniform(0, 0.25)
    time.sleep(delay)

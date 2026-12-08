"""Read-only client for Hyperliquid's public info API.

Only POST /info is used, and only the read types listed in READ_TYPES. There is
no code path to the exchange endpoint, no signing and no key handling.
"""
from __future__ import annotations

import time
from typing import Any

import requests

INFO_URL = "https://api.hyperliquid.xyz/info"
USER_AGENT = "hip3-weekend-board/0.1 (+https://github.com/PrafullJ0shi/hip3-weekend-board)"

READ_TYPES = {
    "perpDexs", "meta", "metaAndAssetCtxs", "candleSnapshot", "fundingHistory",
    "perpCategories", "perpAnnotation", "clearinghouseState", "userFillsByTime",
    "allMids", "l2Book",
}

# Hyperliquid's published budget is 1200 weight per minute per IP.
import os
import threading

_PER_MIN = float(os.environ.get("HIP3_WEIGHT_PER_MIN", "700"))   # stay well under the published 1200/min
_CAPACITY = min(600.0, _PER_MIN)
_REFILL_PER_SEC = _PER_MIN / 60.0
_tokens = _CAPACITY
_last = time.monotonic()
_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT, "Content-Type": "application/json"})


_lock = threading.Lock()


def _acquire(weight: float) -> None:
    """Token bucket shared by all threads."""
    global _tokens, _last
    with _lock:
        now = time.monotonic()
        _tokens = min(_CAPACITY, _tokens + (now - _last) * _REFILL_PER_SEC)
        _last = now
        if _tokens < weight:
            time.sleep((weight - _tokens) / _REFILL_PER_SEC)
            _tokens = 0.0
            _last = time.monotonic()
        else:
            _tokens -= weight


def info(body: dict[str, Any], weight: float = 20.0, retries: int = 6) -> Any:
    """POST one read-only query. Retries 429 and 5xx with exponential backoff."""
    if body.get("type") not in READ_TYPES:
        raise ValueError(f"refusing non-read info type: {body.get('type')!r}")
    last: Exception | None = None
    for attempt in range(retries):
        _acquire(weight)
        try:
            r = _session.post(INFO_URL, json=body, timeout=60)
        except requests.RequestException as exc:  # network blip
            last = exc
            time.sleep(min(30, 2 ** attempt))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            last = RuntimeError(f"{r.status_code} {r.text[:120]}")
            time.sleep(min(60, 3 * 2 ** attempt))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"info {body.get('type')} failed after {retries} tries: {last}")


def candles(coin: str, interval: str = "1h", start_ms: int = 0, end_ms: int | None = None) -> list[dict]:
    end_ms = end_ms or int(time.time() * 1000)
    out = info({"type": "candleSnapshot", "req": {"coin": coin, "interval": interval,
                                                   "startTime": start_ms, "endTime": end_ms}}, weight=20 + 5000 / 60)
    return out or []


def funding_history(coin: str, start_ms: int, end_ms: int | None = None) -> list[dict]:
    """Hourly funding rate and premium. 500 rows per call; pages forward by time."""
    rows: list[dict] = []
    cur = start_ms
    while True:
        body = {"type": "fundingHistory", "coin": coin, "startTime": cur}
        if end_ms:
            body["endTime"] = end_ms
        page = info(body, weight=20 + 500 / 20)
        if not page:
            break
        rows.extend(page)
        last_t = page[-1]["time"]
        if len(page) < 500:
            break
        cur = last_t + 1
    return rows

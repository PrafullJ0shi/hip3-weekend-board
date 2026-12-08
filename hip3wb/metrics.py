"""Per-market, per-weekend metrics from hourly candles and hourly funding premium.

Definitions (also written out in METHOD.md):
  friday_px   price at the stop time (close of the hourly candle that ends then)
  low, high   lowest low and highest high of the hourly candles inside the window
  range_pct   (high - low) / friday_px
  move_pct    last in-window price / friday_px - 1       (the weekend drift of the price)
  gap_pct     price at Monday 10:00 ET (30 min after the US cash open) / last in-window price - 1
              (signed reopen gap: how far the weekend price was from where the stock reopened)
  premium_*   hourly funding-history premium readings inside the window (premium of the mark's
              impact prices to the oracle, a proxy for mark minus oracle; see METHOD.md)
"""
from __future__ import annotations

import bisect
import math
from datetime import date

from . import config, windows

HOUR = windows.HOUR
MAX_STALE_H = 3


class Series:
    """Hourly candles with forward-filled price lookup."""

    def __init__(self, candles: list[list]):
        self.c = sorted(candles, key=lambda r: r[0])
        self.t = [r[0] for r in self.c]

    def price_at(self, ms: int) -> tuple[float, int] | None:
        """Close of the latest candle that ended at or before ms. Returns (price, hours_stale)."""
        i = bisect.bisect_right(self.t, ms - HOUR) - 1
        if i < 0:
            return None
        stale = (ms - HOUR - self.t[i]) // HOUR
        return self.c[i][4], int(stale)

    def between(self, start: int, end: int) -> list[list]:
        """Candles that start at or after `start` and end at or before `end`."""
        i = bisect.bisect_left(self.t, start)
        j = bisect.bisect_right(self.t, end - HOUR)
        return self.c[i:j]


def _pct(a: float, b: float) -> float:
    return (a / b - 1.0) * 100.0


def weekend_row(coin: str, dex: str, friday: date, s: Series, funding: list[list]) -> dict | None:
    stop, resume = windows.weekend_bounds(friday, dex)
    floor_resume = resume - resume % HOUR
    fri = s.price_at(stop)
    last = s.price_at(floor_resume)
    post = s.price_at(windows.monday_open_ms(friday))
    inside = s.between(stop, floor_resume)
    expected = (floor_resume - stop) // HOUR
    if not (fri and last and post) or not inside:
        return None
    if fri[1] > MAX_STALE_H or last[1] > MAX_STALE_H or post[1] > MAX_STALE_H:
        return None
    if len(inside) < 0.5 * expected:      # a market that barely traded: not a usable reading
        return None
    fpx, lpx, qpx = fri[0], last[0], post[0]
    lo = min(r[3] for r in inside)
    hi = max(r[2] for r in inside)
    usd_vol = sum(r[5] * r[4] for r in inside)
    trades = sum(r[6] for r in inside)
    prem = [p * 100 for (t, _r, p) in funding if stop < t <= resume]
    row = {
        "weekend": friday.isoformat(),           # the Friday's date; the weekend is the one after it
        "coin": coin, "dex": dex,
        "stop_ms": stop, "resume_ms": resume,
        "friday_px": fpx, "last_px": lpx, "post_px": qpx,
        "low": lo, "high": hi,
        "range_pct": (hi - lo) / fpx * 100.0,
        "up_pct": _pct(hi, fpx), "down_pct": _pct(lo, fpx),
        "move_pct": _pct(lpx, fpx),
        "gap_pct": _pct(qpx, lpx),
        "fri_to_post_pct": _pct(qpx, fpx),
        "candles": len(inside), "expected": int(expected),
        "usd_volume": usd_vol, "trades": trades,
    }
    if prem:
        row.update({"prem_max_pct": max(prem), "prem_min_pct": min(prem),
                    "prem_mean_pct": sum(prem) / len(prem), "prem_last_pct": prem[-1], "prem_n": len(prem)})
    return row


def market_rows(m: dict, candles: list[list], funding: list[list]) -> list[dict]:
    if m["dex"] not in config.WINDOWS or not candles:
        return []
    s = Series(candles)
    out = []
    for f in windows.fridays(s.t[0], s.t[-1] + HOUR):
        r = weekend_row(m["coin"], m["dex"], f, s, funding)
        if r:
            r["holiday"] = windows.holiday_adjacent(f)
            out.append(r)
    return out


def median(xs: list[float]) -> float:
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return math.nan
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])

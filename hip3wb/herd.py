"""Herd positioning over each weekend, from the public fills of the top-trader cohort.

Cohort and weights come from metal-future-forecast / herd-of-top-traders (same method):
  w_i = ln(1 + max(0, month_pnl_i)) * min(1, equity_i / 100000)
(the third factor of the published weight, conviction = notional / equity, is dropped here because it
needs a position at one instant; the flow measure below uses every fill in the window instead).

What is read from each wallet: userFillsByTime. Every fill carries `startPosition` (the signed size before
the fill), so a wallet's position in a coin at any time is the position after its last fill before then.
"""
from __future__ import annotations

import json
import math
import time

from . import api, config

HOUR = 3_600_000


def load_cohort() -> list[dict]:
    d = json.loads((config.DATA / "cohort.json").read_text())
    out = []
    for t in d["traders"]:
        eq = float(t.get("leaderboard_equity") or 0)
        pnl = float(t.get("perp_month_pnl") or t.get("leaderboard_month_pnl") or 0)
        w = math.log1p(max(0.0, pnl)) * min(1.0, eq / 100_000.0)
        out.append({"address": t["address"], "equity": eq, "pnl": pnl, "w": w})
    return out


BOT_FILLS_PER_DAY = 150.0     # the herd project's human test uses 100/day; looser here so only clear bots are skipped


def bot_like(page: list[dict]) -> bool:
    span_days = max(1e-6, (page[-1]["time"] - page[0]["time"]) / 86_400_000)
    return len(page) / span_days > BOT_FILLS_PER_DAY


def fetch_fills(addr: str, start_ms: int, end_ms: int | None = None, max_pages: int = 5) -> list[dict]:
    """All fills from start_ms on (oldest first). 2000 per page; the API keeps ~10000 most recent."""
    out: list[dict] = []
    cur = start_ms
    for pg in range(max_pages):
        body = {"type": "userFillsByTime", "user": addr, "startTime": cur, "aggregateByTime": False}
        if end_ms:
            body["endTime"] = end_ms
        page = api.info(body, weight=20 + 2000 / 20)
        if not page:
            break
        out.extend(page)
        if len(page) < 2000:
            break
        if pg == 0 and bot_like(page):
            return page            # more than BOT_FILLS_PER_DAY: not a person clicking; stop paying for it
        cur = page[-1]["time"] + 1
    return out


def compact(fills: list[dict], coins: set[str]) -> list[list]:
    """[time, coin, signed_size, px, startPosition] for the coins we track, oldest first."""
    rows = []
    for f in fills:
        c = f["coin"]
        if c not in coins:
            continue
        sz = float(f["sz"]) * (1 if f["side"] == "B" else -1)
        rows.append([f["time"], c, sz, float(f["px"]), float(f["startPosition"])])
    rows.sort(key=lambda r: r[0])
    return rows


def position_at(rows: list[list], coin: str, ms: int):
    """Signed size right after the last fill in `coin` strictly before ms, or None if no fill before ms."""
    pos = None
    for t, c, sz, _px, sp in rows:
        if c != coin:
            continue
        if t >= ms:
            break
        pos = sp + sz
    return pos

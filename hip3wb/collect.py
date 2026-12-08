"""Download hourly candles and funding history for every US-listed stock perp."""
from __future__ import annotations

import json
import sys
import time

from . import api, config, markets

WEEK_MS = 7 * 86_400_000


def _save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":")))


def refresh_markets() -> dict:
    old = {}
    p = config.DATA / "markets.json"
    if p.exists():
        old = json.loads(p.read_text())
    found = markets.classify(markets.discover(), old)
    markets.save(found)
    return found


def candles_for(coin: str, max_age_h: float = 6.0, force: bool = False) -> list[list]:
    p = config.RAW / "candles" / (coin.replace(":", "_") + ".json")
    if p.exists() and not force and time.time() - p.stat().st_mtime < max_age_h * 3600:
        return json.loads(p.read_text())
    rows = api.candles(coin, "1h", 0, int(time.time() * 1000))
    out = [[r["t"], float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"]), float(r["v"]), r["n"]] for r in rows]
    _save(p, out)
    return out


def funding_for(coin: str, since_ms: int, max_age_h: float = 6.0, force: bool = False) -> list[list]:
    p = config.RAW / "funding" / (coin.replace(":", "_") + ".json")
    if p.exists() and not force and time.time() - p.stat().st_mtime < max_age_h * 3600:
        return json.loads(p.read_text())
    rows = api.funding_history(coin, since_ms)
    out = [[r["time"], float(r["fundingRate"]), float(r["premium"])] for r in rows]
    _save(p, out)
    return out


def run(with_funding: bool = True, force: bool = False) -> None:
    found = refresh_markets()
    cand = [m for m in markets.stock_candidates(found)
            if not m["delisted"] and m["dex"] in config.WINDOWS and m["oi_usd"] >= config.MIN_OI_USD]
    cand.sort(key=lambda m: -m["oi_usd"])
    print(f"{len(cand)} US-listed stock perps to fetch", flush=True)
    for i, m in enumerate(cand, 1):
        coin = m["coin"]
        c = candles_for(coin, force=force)
        first = c[0][0] if c else int(time.time() * 1000)
        n_f = 0
        if with_funding and c:
            n_f = len(funding_for(coin, first - 3_600_000, force=force))
        print(f"{i:3d}/{len(cand)} {coin:<14} candles={len(c):5d} funding={n_f:5d} oi=${m['oi_usd']/1e6:7.2f}M", flush=True)


if __name__ == "__main__":
    run(with_funding="--no-funding" not in sys.argv, force="--force" in sys.argv)

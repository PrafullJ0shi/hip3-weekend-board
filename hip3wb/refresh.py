"""Refresh entry points.

  python -m hip3wb.refresh snapshot   one cheap read of mark, oracle and open interest (run hourly Fri-Mon)
  python -m hip3wb.refresh full       markets, recent candles and funding, herd fills for the latest weekend,
                                      then the build (writes site/data and the weekend archive)
  python -m hip3wb.refresh build      only the build, from what is on disk
"""
from __future__ import annotations

import json
import sys
import time

from . import build, collect, config, herd_collect, markets, snapshot, windows

RECENT_DAYS = 12


def snap() -> None:
    p = config.DATA / "markets.json"
    found = json.loads(p.read_text()) if p.exists() else collect.refresh_markets()
    uni = [m for m in markets.stock_candidates(found) if not m["delisted"] and m["dex"] in config.WINDOWS and m["oi_usd"] >= config.MIN_OI_USD]
    print("wrote", snapshot.save(snapshot.take(uni)), len(uni), "markets")


def full() -> None:
    found = collect.refresh_markets()
    uni = [m for m in markets.stock_candidates(found) if not m["delisted"] and m["dex"] in config.WINDOWS and m["oi_usd"] >= config.MIN_OI_USD]
    now = int(time.time() * 1000)
    for m in uni:
        c = collect.candles_for(m["coin"], force=True)
        since = max(c[0][0] if c else now, now - RECENT_DAYS * 86_400_000)
        collect.funding_for(m["coin"], since, force=True)
    if (config.DATA / "cohort.json").exists():
        try:
            herd_collect.run(now - RECENT_DAYS * 86_400_000, recent=True)
        except Exception as exc:    # the herd step is optional: a failure must not stop the board
            print("herd step skipped:", exc)
    snapshot.save(snapshot.take(uni))
    build.run()


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "build"
    {"snapshot": snap, "full": full, "build": build.run}[mode]()

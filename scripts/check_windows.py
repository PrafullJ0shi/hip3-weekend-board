"""Sanity check of the documented weekend windows: hourly activity by hour of the week (New York time).

For every xyz stock perpetual with hourly candles, average over all weeks of
  - dollar volume in the hour, as a share of the market's average hour (1.00 = average)
  - mean absolute hourly return, in percent
and print the hours around the window's edges. If the documented window were wrong, the step in activity would
sit at a different hour.
"""
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from hip3wb import config  # noqa: E402

NY = ZoneInfo(config.TZ)
mk = json.loads((config.DATA / "markets.json").read_text())["markets"]
vol = defaultdict(list)
ret = defaultdict(list)
for f in sorted((config.RAW / "candles").glob("xyz_*.json")):
    coin = f.stem.replace("_", ":", 1)
    m = mk.get(coin)
    if not m or not m.get("us_listed") or m["oi_usd"] < config.MIN_OI_USD:
        continue
    c = json.loads(f.read_text())
    if len(c) < 1500:
        continue
    usd = [r[5] * r[4] for r in c]
    avg = sum(usd) / len(usd)
    for r, u in zip(c, usd):
        d = datetime.fromtimestamp(r[0] / 1000, NY)
        k = (d.weekday(), d.hour)
        vol[k].append(u / avg)
        if r[1] > 0:
            ret[k].append(abs(r[4] / r[1] - 1) * 100)
names = "Mon Tue Wed Thu Fri Sat Sun".split()
rows = [(4, h) for h in range(14, 24)] + [(5, h) for h in (0, 6, 12, 18)] + [(6, h) for h in range(14, 24)] + [(0, h) for h in range(6, 12)]
print("hour (ET)      volume vs avg hour   mean |hourly return| %")
for k in rows:
    v = sum(vol[k]) / len(vol[k])
    r = sum(ret[k]) / len(ret[k])
    print(f"{names[k[0]]} {k[1]:02d}:00        {v:5.2f}                {r:5.2f}")

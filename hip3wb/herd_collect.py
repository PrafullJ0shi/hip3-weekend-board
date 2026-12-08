"""Fetch the cohort's fills in stock perps (only wallets that hold an xyz account) and cache them."""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from . import api, config, herd


def prefilter() -> dict:
    """Cohort wallets that hold an xyz (HIP-3) account: only they can have traded the stock perps."""
    out = {}
    for t in herd.load_cohort():
        s = api.info({"type": "clearinghouseState", "user": t["address"], "dex": "xyz"}, weight=2)
        out[t["address"]] = {"xyz_equity": float(s["marginSummary"]["accountValue"])}
    (config.RAW / "xyz_prefilter.json").parent.mkdir(parents=True, exist_ok=True)
    (config.RAW / "xyz_prefilter.json").write_text(json.dumps(out))
    return out


def run(start_ms: int, limit: int | None = None, recent: bool = False) -> None:
    found = json.loads((config.DATA / "markets.json").read_text())["markets"]
    coins = {k for k, m in found.items() if m.get("stock")}
    pre_p = config.RAW / "xyz_prefilter.json"
    if not pre_p.exists() or recent:
        pre = prefilter()
    else:
        pre = json.loads(pre_p.read_text())
    cohort = {c["address"]: c for c in herd.load_cohort()}
    todo = [a for a, v in pre.items() if v["xyz_equity"] > 0]
    todo.sort(key=lambda a: -cohort[a]["w"])
    if limit:
        todo = todo[:limit]
    out_dir = config.RAW / "fills"
    out_dir.mkdir(parents=True, exist_ok=True)

    def one(item):
        i, a = item
        p = out_dir / f"{a}.json"
        if p.exists() and time.time() - p.stat().st_mtime < (3 * 3600 if recent else 20 * 3600):
            return
        fills = herd.fetch_fills(a, start_ms)
        rows = herd.compact(fills, coins)
        meta = {"bot_like": len(fills) == 2000 and herd.bot_like(fills), "n_all": len(fills),
                "oldest": fills[0]["time"] if fills else None, "newest": fills[-1]["time"] if fills else None}
        p.write_text(json.dumps({"meta": meta, "rows": rows}, separators=(",", ":")))
        print(f"{i}/{len(todo)} {a[:8]} fills={len(fills)} stock_fills={len(rows)}", flush=True)

    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(one, enumerate(todo, 1)))


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 1778731200000)

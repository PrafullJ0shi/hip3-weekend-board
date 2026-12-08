"""Turn cached fills into per-market, per-weekend herd readings and keep them (the API forgets old fills)."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date

from . import config, herd

MIN_POS_USD = 5_000.0     # a position or a move below this is noise


def _cache() -> dict:
    return {}


def wallet_count() -> int:
    d = config.RAW / "fills"
    return len(list(d.glob("*.json"))) if d.exists() else 0


def aggregate(rows: list[dict]) -> dict[tuple[str, str], dict]:
    """Per (friday, coin): positions of every cohort wallet at the stop and just before the resume."""
    cohort = {c["address"]: c for c in herd.load_cohort()}
    d = config.RAW / "fills"
    if not d.exists():
        return {}
    wins = {(r["weekend"], r["coin"]): (r["stop_ms"], r["resume_ms"], r["friday_px"], r["last_px"]) for r in rows}
    coins = {c for (_, c) in wins}
    acc: dict[tuple[str, str], list] = defaultdict(list)
    for p in d.glob("*.json"):
        addr = p.stem
        blob = json.loads(p.read_text())
        meta = blob["meta"]
        if meta.get("bot_like"):
            continue
        oldest, newest = meta["oldest"], meta.get("newest")
        by_coin = defaultdict(list)
        for r in blob["rows"]:
            by_coin[r[1]].append(r)
        w = cohort.get(addr, {}).get("w", 0.0)
        for coin, fr in by_coin.items():
            for (wk, c), (stop, resume, fpx, lpx) in wins.items():
                if c != coin:
                    continue
                if oldest is None or oldest > stop:      # history does not reach back to this weekend: unobserved
                    continue
                if newest is not None and newest < resume and meta["n_all"] >= 10000:
                    continue                          # fetch stopped before this weekend
                ps = herd.position_at(fr, coin, stop)
                pe = herd.position_at(fr, coin, resume)
                ps = 0.0 if ps is None else ps          # no earlier fill in the retrievable history: flat before it
                pe = ps if pe is None else pe
                acc[(wk, coin)].append((addr, w, ps * fpx, pe * lpx, (pe - ps) * (fpx + lpx) / 2))
    out = {}
    for key, lst in acc.items():
        active = [x for x in lst if abs(x[2]) >= MIN_POS_USD or abs(x[3]) >= MIN_POS_USD or abs(x[4]) >= MIN_POS_USD]
        if not active:
            continue
        flow = sum(x[4] for x in active)
        gross = sum(abs(x[4]) for x in active)
        wlong_s = sum(x[1] for x in active if x[2] > MIN_POS_USD)
        wshort_s = sum(x[1] for x in active if x[2] < -MIN_POS_USD)
        wlong_e = sum(x[1] for x in active if x[3] > MIN_POS_USD)
        wshort_e = sum(x[1] for x in active if x[3] < -MIN_POS_USD)
        movers = [x for x in active if abs(x[4]) >= MIN_POS_USD]
        out[key] = {
            "herd_n": len(active), "herd_movers": len(movers), "herd_flow_usd": flow,
            "herd_flow_share": (flow / gross) if gross > 0 else 0.0,
            "herd_wflow_share": (sum(x[1] * x[4] for x in active) / sum(x[1] * abs(x[4]) for x in active)) if gross > 0 and sum(x[1] * abs(x[4]) for x in active) > 0 else 0.0,
            "herd_long_share_stop": (wlong_s / (wlong_s + wshort_s)) if wlong_s + wshort_s > 0 else None,
            "herd_long_share_end": (wlong_e / (wlong_e + wshort_e)) if wlong_e + wshort_e > 0 else None,
            "herd_longs_end": sum(1 for x in active if x[3] > MIN_POS_USD),
            "herd_shorts_end": sum(1 for x in active if x[3] < -MIN_POS_USD),
        }
    return out


def attach(rows: list[dict]) -> None:
    store = config.DATA / "herd"
    store.mkdir(exist_ok=True)
    agg = aggregate(rows)
    # persisted aggregates: new ones overwrite, old weekends the API has forgotten stay
    by_w: dict[str, dict] = {}
    for p in store.glob("*.json"):
        by_w[p.stem] = json.loads(p.read_text())
    for (w, coin), v in agg.items():
        by_w.setdefault(w, {})[coin] = v
    for w, d in by_w.items():
        (store / f"{w}.json").write_text(json.dumps(d, separators=(",", ":")))
    for r in rows:
        v = by_w.get(r["weekend"], {}).get(r["coin"])
        if v and v["herd_n"] >= config.HERD_MIN_WALLETS:
            r.update(v)

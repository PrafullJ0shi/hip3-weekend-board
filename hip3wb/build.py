"""Assemble the weekend archive, run the tests and write the files the site reads."""
from __future__ import annotations

import csv
import json
import math
import os
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np

from . import analysis, config, herd_agg, metrics, perpys, snapshot, windows

DEXES = tuple(config.WINDOWS)


def _read(p, default=None):
    return json.loads(p.read_text()) if p.exists() else default


def load_raw(coin: str, kind: str) -> list:
    p = config.RAW / kind / (coin.replace(":", "_") + ".json")
    return _read(p, [])


def clean(o):
    if isinstance(o, float):
        return None if (math.isnan(o) or math.isinf(o)) else round(o, 6)
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.floating):
        return clean(float(o))
    if isinstance(o, np.integer):
        return int(o)
    return o


def build_rows(found: dict) -> tuple[list[dict], list[dict]]:
    markets = found["markets"]
    cand = [m for m in markets.values() if m.get("stock") and m.get("us_listed") and not m["delisted"] and m["dex"] in DEXES]
    universe = {m["coin"] for m in cand if m["oi_usd"] >= config.MIN_OI_USD}
    snaps = snapshot.load_all()
    pp = perpys.load()
    # archive of earlier builds: weekends the API has forgotten stay here
    archive: dict[tuple[str, str], dict] = {}
    if config.WEEKENDS.exists():
        for p in sorted(config.WEEKENDS.glob("*.json")):
            for r in json.loads(p.read_text())["rows"]:
                archive[(r["weekend"], r["coin"])] = r
    fresh: dict[tuple[str, str], dict] = {}
    for m in cand:
        coin = m["coin"]
        for r in metrics.market_rows(m, load_raw(coin, "candles"), load_raw(coin, "funding")):
            fresh[(r["weekend"], coin)] = r
    for k, r in fresh.items():          # fresh values win, but fields only older runs had (e.g. premium) are kept
        archive[k] = {**archive.get(k, {}), **r}
    rows = []
    for (w, coin), r in archive.items():
        r = dict(r)
        m = markets.get(coin, {})
        r["ticker"] = coin.split(":", 1)[1]
        r["in_universe"] = coin in universe or bool(r.get("in_universe"))
        fri = date.fromisoformat(w)
        stop, resume = r["stop_ms"], r["resume_ms"]
        r.update(snapshot.weekend_fields(coin, snaps, stop, resume, windows.monday_open_ms(fri)))
        r.update(pp.get((w, coin), {}))
        if "pp_oi_fri_close_usd" in r and "pp_oi_mon_close_usd" in r and "oi_change_pct" not in r:
            r["oi_change_pct"] = (r["pp_oi_mon_close_usd"] / r["pp_oi_fri_close_usd"] - 1) * 100
            r["oi_source"] = "Perpys archive (Friday 16:07 ET to Monday 16:07 ET)"
        rows.append(r)
    herd_agg.attach(rows)
    rows.sort(key=lambda r: (r["weekend"], r["coin"]))
    return rows, snaps


def save_archive(rows: list[dict]) -> None:
    config.WEEKENDS.mkdir(parents=True, exist_ok=True)
    by = defaultdict(list)
    for r in rows:
        keep = {k: v for k, v in r.items() if not k.startswith("pp_") and not k.startswith("herd_")
                and not k.startswith("snap_") and k not in ("oi_change_pct", "oi_source", "oracle_gap_pct",
                                                           "oi_stop_contracts", "oracle_stop")}
        by[r["weekend"]].append(keep)
    for w, rs in by.items():
        (config.WEEKENDS / f"{w}.json").write_text(json.dumps({"friday": w, "rows": clean(rs)}, separators=(",", ":")))


def weekend_summaries(rows: list[dict]) -> list[dict]:
    by = defaultdict(list)
    for r in rows:
        if r["in_universe"]:
            by[r["weekend"]].append(r)
    out = []
    for w in sorted(by):
        rs = by[w]
        g = [abs(r["gap_pct"]) for r in rs]
        rng = [r["range_pct"] for r in rs]
        wide = max(rs, key=lambda r: r["range_pct"])
        big = max(rs, key=lambda r: abs(r["gap_pct"]))
        out.append({
            "weekend": w, "holiday": bool(rs[0].get("holiday")), "n": len(rs),
            "median_abs_gap": metrics.median(g), "mean_abs_gap": float(np.mean(g)),
            "median_range": metrics.median(rng), "median_abs_move": metrics.median([abs(r["move_pct"]) for r in rs]),
            "widest_range": {"coin": wide["coin"], "pct": wide["range_pct"]},
            "largest_gap": {"coin": big["coin"], "pct": big["gap_pct"]},
        })
    return out


def verify(rows: list[dict]) -> dict:
    """Check the numbers a third party published for 5-6 Dec 2026 against what the Hyperliquid candles say."""
    ppr = perpys.load()
    out: dict = {"source": "https://perpys.com/markets/weekend/ (weekends.csv, CC BY 4.0)"}
    fri = "2026-12-04"
    theirs = {c: v for (w, c), v in ppr.items() if w == fri and "pp_oracle_gap_pct" in v}
    mine = {r["coin"]: r for r in rows if r["weekend"] == fri}
    if theirs:
        # the 24 markets the Perpys page shows: the 20 largest trade.xyz markets by open interest plus every other venue's
        xyz = sorted((c for c in theirs if c.startswith("xyz:")), key=lambda c: -theirs[c]["pp_fri_oi_usd"])
        shown = xyz[:20] + [c for c in theirs if not c.startswith("xyz:")]
        wide = max(theirs.items(), key=lambda kv: kv[1]["pp_range_pct"])
        absgap = lambda cs: metrics.median([abs(theirs[c]["pp_oracle_gap_pct"]) for c in cs])
        out["perpys_csv_recomputed"] = {
            "markets_all": len(theirs), "median_abs_oracle_gap_all_pct": absgap(theirs),
            "markets_shown": len(shown), "median_abs_oracle_gap_shown_pct": absgap(shown),
            "median_abs_oracle_gap_xyz_only_pct": absgap(xyz), "xyz_markets": len(xyz),
            "widest_range": {"coin": wide[0], "pct": wide[1]["pp_range_pct"]},
        }
        both = [c for c in shown if c in mine]
        if both:
            out["candles_same_markets"] = {
                "markets": len(both),
                "perpys_median_abs_oracle_gap_pct": absgap(both),
                "median_abs_gap_to_monday_open_pct": metrics.median([abs(mine[c]["gap_pct"]) for c in both]),
                "median_abs_weekend_move_pct": metrics.median([abs(mine[c]["move_pct"]) for c in both]),
                "median_range_pct": metrics.median([mine[c]["range_pct"] for c in both]),
                "perpys_median_range_pct": metrics.median([theirs[c]["pp_range_pct"] for c in both]),
            }
        if "xyz:MSTR" in mine and "xyz:MSTR" in theirs:
            out["mstr"] = {"candle_range_pct": mine["xyz:MSTR"]["range_pct"], "perpys_range_pct": theirs["xyz:MSTR"]["pp_range_pct"],
                           "candle_gap_to_monday_open_pct": mine["xyz:MSTR"]["gap_pct"],
                           "perpys_oracle_gap_pct": theirs["xyz:MSTR"]["pp_oracle_gap_pct"]}
    # across every weekend both cover
    pairs = [(r["range_pct"], r["pp_range_pct"], r["move_pct"], r["pp_move_pct"]) for r in rows if "pp_range_pct" in r]
    if len(pairs) > 5:
        a = np.array(pairs)
        out["overlap"] = {
            "market_weekends": len(pairs),
            "range_corr": float(np.corrcoef(a[:, 0], a[:, 1])[0, 1]),
            "range_ratio_median": float(np.median(a[:, 0] / a[:, 1])),
            "move_corr": float(np.corrcoef(a[:, 2], a[:, 3])[0, 1]),
        }
        g = [(r["gap_pct"], r["pp_oracle_gap_pct"]) for r in rows if "pp_oracle_gap_pct" in r]
        b = np.array(g)
        out["overlap"]["gap_corr_monday_vs_oracle_resume"] = float(np.corrcoef(b[:, 0], b[:, 1])[0, 1])
    return out


def run_analysis(rows: list[dict]) -> dict:
    data = [r for r in rows if r["in_universe"] and not r.get("holiday")]
    res = {
        "universe_rows": len(data), "weekends": len({r["weekend"] for r in data}), "markets": len({r["coin"] for r in data}),
        "signed_drift": analysis.test_signed(data, "move_pct"),
        "signed_premium": analysis.test_signed(data, "prem_last_pct"),
        "size_range": analysis.test_size(data, "range_pct"),
        "herd": analysis.test_herd(data),
    }
    xyz = [r for r in data if r["dex"] == "xyz"]
    res["xyz_only"] = {"n_rows": len(xyz), "signed_drift": analysis.test_signed(xyz, "move_pct"),
                       "size_range": analysis.test_size(xyz, "range_pct")}
    return res


def write_csv(rows: list[dict], path) -> None:
    cols = ["weekend", "coin", "dex", "friday_px", "last_px", "post_px", "low", "high", "range_pct", "move_pct", "gap_pct",
            "fri_to_post_pct", "prem_max_pct", "prem_min_pct", "prem_mean_pct", "prem_last_pct", "usd_volume", "trades",
            "oi_change_pct", "oi_source", "oracle_gap_pct", "pp_oracle_gap_pct", "pp_fri_oi_usd",
            "herd_n", "herd_flow_usd", "herd_flow_share", "herd_long_share_stop", "herd_long_share_end",
            "in_universe", "holiday"]
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([("" if r.get(c) is None else (round(r[c], 4) if isinstance(r[c], float) else r[c])) for c in cols])


def run() -> None:
    found = _read(config.DATA / "markets.json")
    rows, snaps = build_rows(found)
    save_archive(rows)
    config.SITE_DATA.mkdir(parents=True, exist_ok=True)
    summaries = weekend_summaries(rows)
    res = run_analysis(rows)
    ver = verify(rows)
    last_w = max(r["weekend"] for r in rows)
    meta = {
        "built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "latest_weekend": last_w,
        "weekends": sorted({r["weekend"] for r in rows}),
        "n_rows": len(rows), "n_universe_markets": len({r["coin"] for r in rows if r["in_universe"]}),
        "snapshots": len(snaps), "windows": {k: v["doc"] for k, v in config.WINDOWS.items()},
        "oi_floor_usd": config.MIN_OI_USD, "train_min_weekends": config.TRAIN_MIN_WEEKENDS,
        "bootstrap_n": config.BOOTSTRAP_N, "cohort": _read(config.DATA / "cohort.json", {}).get("built_at_utc"),
        "herd_wallets": herd_agg.wallet_count(),
    }
    mk = {m["coin"]: {"dex": m["dex"], "ticker": m["ticker"], "oi_usd": m["oi_usd"],
                      "name": (m.get("annotation") or "").split(" references ")[0][:40]} for m in found["markets"].values()
          if m.get("stock") and m.get("us_listed") and not m["delisted"] and m["dex"] in DEXES}
    for name, obj in {"meta": meta, "weekends": summaries, "rows": [r for r in rows], "analysis": res, "verify": ver, "markets": mk}.items():
        (config.SITE_DATA / f"{name}.json").write_text(json.dumps(clean(obj), separators=(",", ":")))
    write_csv(rows, config.SITE_DATA / "weekends.csv")
    print("built", meta["n_rows"], "rows,", len(summaries), "weekends,", len(snaps), "snapshots")


if __name__ == "__main__":
    run()

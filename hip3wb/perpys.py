"""Optional supplement and cross-check: Perpys's open weekend archive (CC BY 4.0, https://perpys.com/data/).

Used for two things only:
  1. Verification: its oracle-based reopen gap and range are compared with the candle-based numbers here.
  2. Backfill of what the Hyperliquid API cannot give: the oracle's jump at the resume and open interest, for
     the five weekends since 7 Nov 2026 that Perpys archived. Every row taken from it is labelled.
"""
from __future__ import annotations

import csv
from datetime import date, timedelta

import requests

from . import config

BASE = "https://perpys.com/data/"


def download() -> None:
    d = config.RAW / "perpys"
    d.mkdir(parents=True, exist_ok=True)
    for name in ("weekends.csv", "after-hours.csv"):
        r = requests.get(BASE + name, timeout=60, headers={"User-Agent": "hip3-weekend-board (+https://github.com/PrafullJ0shi/hip3-weekend-board)"})
        r.raise_for_status()
        (d / name).write_bytes(r.content)


def load() -> dict:
    """{(friday_iso, coin): {...}} from the downloaded CSVs."""
    d = config.RAW / "perpys"
    out: dict = {}
    wk = d / "weekends.csv"
    if wk.exists():
        for r in csv.DictReader(wk.open()):
            sat = date.fromisoformat(r["weekend_saturday"])
            fri = (sat - timedelta(days=1)).isoformat()
            if r["status"] != "done":
                continue
            out[(fri, r["market"])] = {
                "pp_range_pct": float(r["range_pct"]), "pp_move_pct": float(r["weekend_move_pct"]),
                "pp_oracle_gap_pct": float(r["reopen_gap_pct"]), "pp_fri_oi_usd": float(r["friday_oi_usd"]),
                "pp_max_prem_pct": float(r["max_premium_pct"]), "pp_max_disc_pct": float(r["max_discount_pct"]),
                "pp_fri_oracle": float(r["friday_oracle"]),
            }
    ah = d / "after-hours.csv"
    if ah.exists():
        rows = list(csv.DictReader(ah.open()))
        by = {(r["closed_after"], r["market"], r["kind"]): r for r in rows if r["status"] == "done"}
        for (closed, coin, kind), r in by.items():
            if kind != "weekend":
                continue
            fri = date.fromisoformat(closed)
            mon = (fri + timedelta(days=3)).isoformat()
            o = by.get((mon, coin, "overnight"))
            e = out.setdefault((fri.isoformat(), coin), {})
            e["pp_oi_fri_close_usd"] = float(r["close_reading_oi_usd"])
            if o and o["close_reading_oi_usd"]:
                e["pp_oi_mon_close_usd"] = float(o["close_reading_oi_usd"])
    return out
